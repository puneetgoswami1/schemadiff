import csv
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set


NULL_TOKENS = {"", "null", "none", "na", "n/a", "nan", "-"}


@dataclass
class ColumnStats:
    name: str
    row_count: int = 0
    null_count: int = 0
    inferred_type: str = "empty"

    @property
    def null_rate(self) -> float:
        if self.row_count == 0:
            return 0.0
        return round((self.null_count / self.row_count) * 100, 2)


@dataclass
class DriftReport:
    added_columns: List[str] = field(default_factory=list)
    removed_columns: List[str] = field(default_factory=list)
    type_changes: Dict[str, tuple] = field(default_factory=dict)
    null_spikes: Dict[str, tuple] = field(default_factory=dict)
    baseline_rows: int = 0
    target_rows: int = 0

    @property
    def has_drift(self) -> bool:
        return bool(
            self.added_columns
            or self.removed_columns
            or self.type_changes
            or self.null_spikes
        )


def _detect_scalar_type(raw_val: str) -> str:
    val = raw_val.strip()
    if val.lower() in NULL_TOKENS:
        return "null"

    if val.lower() in {"true", "false"}:
        return "bool"

    try:
        int(val)
        return "int"
    except ValueError:
        pass

    try:
        float(val)
        return "float"
    except ValueError:
        pass

    return "str"


def _merge_types(current: str, observed: str) -> str:
    if observed == "null":
        return current
    if current == "empty":
        return observed
    if current == observed:
        return current

    # int and float can safely widen to float without breaking numeric pipelines
    if {current, observed} == {"int", "float"}:
        return "float"

    return "str"


def profile_csv(file_path: Path, sample_limit: Optional[int] = None) -> tuple[int, Dict[str, ColumnStats]]:
    if not file_path.exists():
        raise FileNotFoundError(f"CSV file not found: {file_path}")

    with file_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError(f"File has no header row: {file_path}")

        stats: Dict[str, ColumnStats] = {
            col: ColumnStats(name=col) for col in reader.fieldnames
        }
        total_rows = 0

        for row in reader:
            if sample_limit is not None and total_rows >= sample_limit:
                break

            total_rows += 1
            for col in reader.fieldnames:
                cell = row.get(col)
                col_stat = stats[col]
                col_stat.row_count += 1

                if cell is None or cell.strip().lower() in NULL_TOKENS:
                    col_stat.null_count += 1
                    continue

                scalar_type = _detect_scalar_type(cell)
                col_stat.inferred_type = _merge_types(col_stat.inferred_type, scalar_type)

    return total_rows, stats


def compare_csv_files(
    baseline_path: Path,
    target_path: Path,
    null_threshold: float = 5.0,
    sample_limit: Optional[int] = None,
) -> DriftReport:
    base_rows, base_stats = profile_csv(baseline_path, sample_limit=sample_limit)
    target_rows, target_stats = profile_csv(target_path, sample_limit=sample_limit)

    base_cols: Set[str] = set(base_stats.keys())
    target_cols: Set[str] = set(target_stats.keys())

    report = DriftReport(
        added_columns=sorted(target_cols - base_cols),
        removed_columns=sorted(base_cols - target_cols),
        baseline_rows=base_rows,
        target_rows=target_rows,
    )

    shared_cols = sorted(base_cols & target_cols)
    for col in shared_cols:
        b_col = base_stats[col]
        t_col = target_stats[col]

        if (
            b_col.inferred_type != "empty"
            and t_col.inferred_type != "empty"
            and b_col.inferred_type != t_col.inferred_type
            and not (b_col.inferred_type == "int" and t_col.inferred_type == "float")
        ):
            report.type_changes[col] = (b_col.inferred_type, t_col.inferred_type)

        null_diff = round(t_col.null_rate - b_col.null_rate, 2)
        if null_diff > null_threshold:
            report.null_spikes[col] = (b_col.null_rate, t_col.null_rate)

    return report