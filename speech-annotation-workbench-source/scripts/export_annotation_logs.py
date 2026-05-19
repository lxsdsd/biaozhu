#!/usr/bin/env python3
import argparse
import csv
import json
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export annotation operation logs from a Label Studio JSON export.")
    parser.add_argument("--export-json", required=True, help="Path to Label Studio JSON export")
    parser.add_argument("--output", required=True, help="Output file path")
    parser.add_argument("--format", choices=["jsonl", "csv"], default="jsonl", help="Output format")
    parser.add_argument("--annotator", default="", help="Filter by annotator id/email/username")
    parser.add_argument("--task-id", default="", help="Filter by task id")
    parser.add_argument("--review-result", default="", help="Filter by review result")
    return parser.parse_args()


def normalize_annotator(value: Any) -> tuple[str, str]:
    if isinstance(value, dict):
        annotator_id = str(value.get("id") or "")
        annotator_name = str(
            value.get("email")
            or value.get("username")
            or value.get("first_name")
            or value.get("id")
            or ""
        )
        return annotator_id, annotator_name
    if value is None:
        return "", ""
    return str(value), str(value)


def flatten_logs(tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for task in tasks:
        task_id = str(task.get("id") or "")
        annotations = task.get("annotations") or []
        for annotation in annotations:
            annotator_id, annotator_name = normalize_annotator(annotation.get("completed_by"))
            rows.append(
                {
                    "task_id": task_id,
                    "annotation_id": str(annotation.get("id") or ""),
                    "annotator_id": annotator_id,
                    "annotator": annotator_name,
                    "created_at": str(annotation.get("created_at") or ""),
                    "updated_at": str(annotation.get("updated_at") or ""),
                    "lead_time": annotation.get("lead_time") if annotation.get("lead_time") is not None else "",
                    "review_result": str(annotation.get("review_result") or ""),
                    "was_cancelled": bool(annotation.get("was_cancelled", False)),
                    "ground_truth": bool(annotation.get("ground_truth", False)),
                    "result_count": len(annotation.get("result") or []),
                }
            )
    return rows


def apply_filters(rows: list[dict[str, Any]], annotator: str, task_id: str, review_result: str) -> list[dict[str, Any]]:
    filtered = rows
    if annotator:
        filtered = [
            row
            for row in filtered
            if annotator in {row["annotator"], row["annotator_id"]}
        ]
    if task_id:
        filtered = [row for row in filtered if row["task_id"] == task_id]
    if review_result:
        filtered = [row for row in filtered if row["review_result"] == review_result]
    return filtered


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + ("\n" if rows else ""),
        encoding="utf-8",
    )


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fieldnames = [
        "task_id",
        "annotation_id",
        "annotator_id",
        "annotator",
        "created_at",
        "updated_at",
        "lead_time",
        "review_result",
        "was_cancelled",
        "ground_truth",
        "result_count",
    ]
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    args = parse_args()
    export_path = Path(args.export_json).resolve()
    output_path = Path(args.output).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    tasks = json.loads(export_path.read_text(encoding="utf-8"))
    rows = flatten_logs(tasks)
    rows = apply_filters(rows, args.annotator.strip(), args.task_id.strip(), args.review_result.strip())

    if args.format == "csv":
        write_csv(output_path, rows)
    else:
        write_jsonl(output_path, rows)

    print(
        json.dumps(
            {
                "format": args.format,
                "output": str(output_path),
                "row_count": len(rows),
                "filters": {
                    "annotator": args.annotator,
                    "task_id": args.task_id,
                    "review_result": args.review_result,
                },
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
