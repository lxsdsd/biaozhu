#!/usr/bin/env python3
import argparse
import json
import re
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate exported annotations and generate a quality report.")
    parser.add_argument("--export-json", required=True, help="Path to Label Studio JSON export")
    parser.add_argument("--output", required=True, help="Output report path")
    parser.add_argument("--format", choices=["json", "jsonl"], default="json", help="Output format")
    parser.add_argument("--glossary", default="", help="Optional glossary TXT/CSV/TSV file")
    return parser.parse_args()


def choose_annotation(task: dict[str, Any]) -> dict[str, Any] | None:
    annotations = [item for item in (task.get("annotations") or []) if not item.get("was_cancelled")]
    if not annotations:
        return None
    annotations.sort(key=lambda item: (item.get("updated_at") or "", item.get("created_at") or "", item.get("id") or 0))
    return annotations[-1]


def normalize_text(value: Any) -> str:
    if isinstance(value, list):
        return " ".join(str(item).strip() for item in value if str(item).strip()).strip()
    if value is None:
        return ""
    return str(value).strip()


def parse_regions(annotation: dict[str, Any]) -> list[dict[str, Any]]:
    regions: dict[str, dict[str, Any]] = {}
    for item in annotation.get("result") or []:
        region_id = str(item.get("id") or "")
        value = item.get("value") or {}
        if not region_id:
            continue
        region = regions.setdefault(region_id, {"id": region_id})
        if "start" in value:
            region["start"] = value.get("start")
        if "end" in value:
            region["end"] = value.get("end")
        if item.get("type") == "labels":
            labels = value.get("labels") or []
            if item.get("from_name") == "speaker" and labels:
                region["speaker"] = labels[0]
            elif labels:
                region.setdefault("labels", []).extend(labels)
        elif item.get("type") == "choices":
            choices = value.get("choices") or []
            if choices:
                region.setdefault("labels", []).extend(choices)
        elif item.get("type") == "textarea" and item.get("from_name") == "transcription":
            region["text"] = normalize_text(value.get("text"))
    parsed = list(regions.values())
    parsed.sort(key=lambda item: (float(item.get("start") or 0.0), item["id"]))
    return parsed


def load_glossary(path: str) -> list[str]:
    if not path:
        return []
    source = Path(path).resolve()
    suffix = source.suffix.lower()
    if suffix in {"", ".txt"}:
        return [line.strip() for line in source.read_text(encoding="utf-8").splitlines() if line.strip()]
    if suffix in {".csv", ".tsv"}:
        separator = "," if suffix == ".csv" else "\t"
        values: list[str] = []
        for line in source.read_text(encoding="utf-8").splitlines():
            values.extend(item.strip() for item in line.split(separator) if item.strip())
        return values
    return [line.strip() for line in source.read_text(encoding="utf-8").splitlines() if line.strip()]


def validate_task(task: dict[str, Any], glossary: list[str]) -> list[dict[str, Any]]:
    task_id = str(task.get("id") or "")
    findings: list[dict[str, Any]] = []
    annotation = choose_annotation(task)
    if annotation is None:
        return [
            {
                "task_id": task_id,
                "level": "error",
                "code": "missing_annotation",
                "message": "Task has no completed annotation",
            }
        ]

    regions = parse_regions(annotation)
    previous_end = None
    transcript_corpus: list[str] = []

    for region in regions:
        region_id = region["id"]
        text = region.get("text", "")
        speaker = region.get("speaker", "")
        start = region.get("start")
        end = region.get("end")

        if start is not None and end is not None:
            try:
                start_value = float(start)
                end_value = float(end)
                if start_value >= end_value:
                    findings.append(
                        {
                            "task_id": task_id,
                            "region_id": region_id,
                            "level": "error",
                            "code": "invalid_time_range",
                            "message": f"Invalid range: {start_value} >= {end_value}",
                        }
                    )
                if previous_end is not None and start_value < previous_end:
                    findings.append(
                        {
                            "task_id": task_id,
                            "region_id": region_id,
                            "level": "warning",
                            "code": "overlap",
                            "message": f"Region overlaps previous segment: {start_value} < {previous_end}",
                        }
                    )
                previous_end = end_value if previous_end is None else max(previous_end, end_value)
            except ValueError:
                findings.append(
                    {
                        "task_id": task_id,
                        "region_id": region_id,
                        "level": "error",
                        "code": "invalid_timestamp",
                        "message": "Region timestamp is not numeric",
                    }
                )

        if text and not speaker:
            findings.append(
                {
                    "task_id": task_id,
                    "region_id": region_id,
                    "level": "warning",
                    "code": "missing_speaker",
                    "message": "Transcription exists but speaker label is empty",
                }
            )
        if speaker and not text:
            findings.append(
                {
                    "task_id": task_id,
                    "region_id": region_id,
                    "level": "warning",
                    "code": "missing_text",
                    "message": "Speaker segment exists but transcription is empty",
                }
            )
        if text:
            transcript_corpus.append(text)
            if text != text.strip():
                findings.append(
                    {
                        "task_id": task_id,
                        "region_id": region_id,
                        "level": "warning",
                        "code": "trim_needed",
                        "message": "Transcription has leading or trailing whitespace",
                    }
                )
            if "  " in text:
                findings.append(
                    {
                        "task_id": task_id,
                        "region_id": region_id,
                        "level": "warning",
                        "code": "double_space",
                        "message": "Transcription contains repeated spaces",
                    }
                )

    if not regions:
        findings.append(
            {
                "task_id": task_id,
                "level": "warning",
                "code": "empty_result",
                "message": "Annotation result is empty",
            }
        )

    if glossary and transcript_corpus:
        merged_text = " ".join(transcript_corpus).lower()
        matched_terms = [term for term in glossary if term.lower() in merged_text]
        findings.append(
            {
                "task_id": task_id,
                "level": "info",
                "code": "glossary_hits",
                "message": f"Matched glossary terms: {len(matched_terms)}",
                "matched_terms": matched_terms,
            }
        )

    return findings


def write_report(path: Path, rows: list[dict[str, Any]], output_format: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if output_format == "jsonl":
        path.write_text(
            "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + ("\n" if rows else ""),
            encoding="utf-8",
        )
        return
    summary = {
        "finding_count": len(rows),
        "error_count": sum(1 for row in rows if row["level"] == "error"),
        "warning_count": sum(1 for row in rows if row["level"] == "warning"),
        "info_count": sum(1 for row in rows if row["level"] == "info"),
        "findings": rows,
    }
    path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> int:
    args = parse_args()
    export_path = Path(args.export_json).resolve()
    output_path = Path(args.output).resolve()
    tasks = json.loads(export_path.read_text(encoding="utf-8"))
    glossary = [re.sub(r"\s+", " ", term.strip()) for term in load_glossary(args.glossary)]

    rows: list[dict[str, Any]] = []
    for task in tasks:
        rows.extend(validate_task(task, glossary))

    write_report(output_path, rows, args.format)
    print(
        json.dumps(
            {
                "output": str(output_path),
                "format": args.format,
                "finding_count": len(rows),
                "error_count": sum(1 for row in rows if row["level"] == "error"),
                "warning_count": sum(1 for row in rows if row["level"] == "warning"),
                "info_count": sum(1 for row in rows if row["level"] == "info"),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
