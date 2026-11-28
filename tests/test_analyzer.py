from pathlib import Path
from schemadiff.analyzer import compare_csv_files


def _write_csv(path: Path, content: str) -> Path:
    path.write_text(content.strip() + "\n", encoding="utf-8")
    return path


def test_detects_type_widening_as_safe(tmp_path: Path) -> None:
    base = _write_csv(tmp_path / "base.csv", "id,price\n1,100\n2,200")
    target = _write_csv(tmp_path / "target.csv", "id,price\n1,100.50\n2,200")

    report = compare_csv_files(base, target)
    assert not report.has_drift


def test_flags_breaking_type_and_removed_column(tmp_path: Path) -> None:
    base = _write_csv(tmp_path / "base.csv", "id,amount,region\n1,500,north\n2,600,south")
    target = _write_csv(tmp_path / "target.csv", "id,amount\n1,500\n2,pending")

    report = compare_csv_files(base, target)
    assert report.has_drift
    assert report.removed_columns == ["region"]
    assert report.type_changes["amount"] == ("int", "str")