import argparse
import json
import sys
from pathlib import Path
from .analyzer import compare_csv_files


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="schemadiff",
        description="Detect schema and null-rate drift between two CSV snapshots.",
    )
    parser.add_argument("baseline", type=Path, help="Path to reference CSV file")
    parser.add_argument("target", type=Path, help="Path to new CSV file to validate")
    parser.add_argument(
        "--null-threshold",
        type=float,
        default=5.0,
        help="Allowed percentage increase in null values before flagging (default: 5.0)",
    )
    parser.add_argument(
        "--sample",
        type=int,
        default=None,
        help="Only scan first N rows for fast checks on large files",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output machine-readable JSON instead of text",
    )

    args = parser.parse_args()

    try:
        report = compare_csv_files(
            baseline_path=args.baseline,
            target_path=args.target,
            null_threshold=args.null_threshold,
            sample_limit=args.sample,
        )
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        payload = {
            "has_drift": report.has_drift,
            "baseline_rows": report.baseline_rows,
            "target_rows": report.target_rows,
            "added_columns": report.added_columns,
            "removed_columns": report.removed_columns,
            "type_changes": {
                k: {"from": v[0], "to": v[1]} for k, v in report.type_changes.items()
            },
            "null_spikes": {
                k: {"baseline_pct": v[0], "target_pct": v[1]}
                for k, v in report.null_spikes.items()
            },
        }
        print(json.dumps(payload, indent=2))
        return 1 if report.has_drift else 0

    print(f"Compared {report.baseline_rows} baseline rows against {report.target_rows} target rows.\n")

    if not report.has_drift:
        print("OK: No schema or null-rate drift detected.")
        return 0

    if report.added_columns:
        print(f"[+] Added columns: {', '.join(report.added_columns)}")
    if report.removed_columns:
        print(f"[-] Removed columns: {', '.join(report.removed_columns)}")
    if report.type_changes:
        print("[!] Type mismatches:")
        for col, (old_t, new_t) in report.type_changes.items():
            print(f"    - {col}: {old_t} -> {new_t}")
    if report.null_spikes:
        print("[!] Null-rate spikes:")
        for col, (old_n, new_n) in report.null_spikes.items():
            print(f"    - {col}: {old_n}% -> {new_n}%")

    return 1


if __name__ == "__main__":
    sys.exit(main())