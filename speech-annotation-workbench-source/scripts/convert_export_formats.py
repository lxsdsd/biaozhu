#!/usr/bin/env python3
import argparse
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Convert Label Studio JSON export into delivery-friendly TXT/Excel/XML files.")
    parser.add_argument("--export-json", required=True, help="Path to Label Studio JSON export")
    parser.add_argument("--format", required=True, choices=["txt", "excel", "xml", "word"], help="Target output format")
    parser.add_argument("--output", required=True, help="Output file path")
    parser.add_argument("--task-fields", default="", help="Comma-separated task fields to export")
    parser.add_argument("--segment-fields", default="", help="Comma-separated segment fields to export")
    parser.add_argument("--event-fields", default="", help="Comma-separated event fields to export")
    return parser.parse_args()


TASK_COLUMNS = ["task_id", "audio", "emotion", "overall_audio_events", "overall_transcription", "segment_count", "event_count"]
SEGMENT_COLUMNS = ["task_id", "audio", "segment_index", "speaker", "start", "end", "text"]
EVENT_COLUMNS = ["task_id", "audio", "event_index", "start", "end", "labels"]


def parse_columns(raw: str, defaults: list[str], label: str) -> list[str]:
    if not raw.strip():
        return defaults

    values = [item.strip() for item in raw.split(",") if item.strip()]
    invalid = [item for item in values if item not in defaults]
    if invalid:
        raise ValueError(f"Unsupported {label} fields: {', '.join(invalid)}")
    return values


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


def parse_annotation(annotation: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    results = annotation.get("result") or []
    region_map: dict[str, dict[str, Any]] = {}
    task_meta: dict[str, Any] = {
        "emotion": "",
        "overall_audio_events": [],
        "overall_transcription": "",
    }

    for item in results:
        from_name = item.get("from_name")
        item_type = item.get("type")
        value = item.get("value") or {}
        result_id = str(item.get("id") or "")

        if item_type == "choices":
            choices = value.get("choices") or []
            if from_name == "emotion" and choices:
                task_meta["emotion"] = choices[0]
            elif from_name == "audio_events" and choices:
                task_meta["overall_audio_events"] = choices
            elif result_id:
                region = region_map.setdefault(result_id, {"id": result_id})
                if from_name in {"event_region", "audio_events"} and choices:
                    region["event_labels"] = choices
            continue

        if item_type == "textarea" and from_name == "transcription" and not result_id:
            task_meta["overall_transcription"] = normalize_text(value.get("text"))
            continue

        if not result_id:
            continue

        region = region_map.setdefault(result_id, {"id": result_id})
        if "start" in value:
            region["start"] = value.get("start")
        if "end" in value:
            region["end"] = value.get("end")

        if item_type == "labels":
            labels = value.get("labels") or []
            if from_name == "speaker" and labels:
                region["speaker"] = labels[0]
            elif labels:
                region["event_labels"] = labels
        elif item_type == "textarea" and from_name == "transcription":
            text = normalize_text(value.get("text"))
            if text:
                region["transcription"] = text

    speaker_segments = [item for item in region_map.values() if item.get("speaker") or item.get("transcription")]
    event_regions = [item for item in region_map.values() if item.get("event_labels")]
    speaker_segments.sort(key=lambda item: (float(item.get("start") or 0.0), item["id"]))
    event_regions.sort(key=lambda item: (float(item.get("start") or 0.0), item["id"]))
    return speaker_segments, event_regions, task_meta


def flatten_export(tasks: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    task_rows: list[dict[str, Any]] = []
    segment_rows: list[dict[str, Any]] = []
    event_rows: list[dict[str, Any]] = []

    for task in tasks:
        annotation = choose_annotation(task)
        if annotation is None:
            continue

        data = task.get("data") or {}
        task_id = task.get("id")
        audio = data.get("audio") or data.get("audio_url") or data.get("file") or ""
        speaker_segments, event_regions, task_meta = parse_annotation(annotation)

        task_rows.append(
            {
                "task_id": task_id,
                "audio": audio,
                "emotion": task_meta["emotion"],
                "overall_audio_events": ",".join(task_meta["overall_audio_events"]),
                "overall_transcription": task_meta["overall_transcription"],
                "segment_count": len(speaker_segments),
                "event_count": len(event_regions),
            }
        )

        for index, segment in enumerate(speaker_segments, start=1):
            segment_rows.append(
                {
                    "task_id": task_id,
                    "audio": audio,
                    "segment_index": index,
                    "speaker": segment.get("speaker", ""),
                    "start": segment.get("start", ""),
                    "end": segment.get("end", ""),
                    "text": segment.get("transcription", ""),
                }
            )

        for index, event in enumerate(event_regions, start=1):
            event_rows.append(
                {
                    "task_id": task_id,
                    "audio": audio,
                    "event_index": index,
                    "start": event.get("start", ""),
                    "end": event.get("end", ""),
                    "labels": ",".join(event.get("event_labels", [])),
                }
            )

    return task_rows, segment_rows, event_rows


def write_txt(
    path: Path,
    task_rows: list[dict[str, Any]],
    segment_rows: list[dict[str, Any]],
    event_rows: list[dict[str, Any]],
    task_columns: list[str],
    segment_columns: list[str],
    event_columns: list[str],
) -> None:
    lines: list[str] = []
    for task in task_rows:
        for column in task_columns:
            lines.append(f"{column}: {task.get(column, '') or '-'}")
        related_segments = [row for row in segment_rows if row["task_id"] == task["task_id"]]
        related_events = [row for row in event_rows if row["task_id"] == task["task_id"]]
        if related_segments:
            lines.append("分段:")
            for row in related_segments:
                values = [f"{column}={row.get(column, '') or '-'}" for column in segment_columns]
                lines.append(f"  {'; '.join(values)}")
        if related_events:
            lines.append("事件:")
            for row in related_events:
                values = [f"{column}={row.get(column, '') or '-'}" for column in event_columns]
                lines.append(f"  {'; '.join(values)}")
        lines.append("")
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def build_xml(
    path: Path,
    task_rows: list[dict[str, Any]],
    segment_rows: list[dict[str, Any]],
    event_rows: list[dict[str, Any]],
    task_columns: list[str],
    segment_columns: list[str],
    event_columns: list[str],
) -> None:
    root = ET.Element("annotationExport")
    tasks_node = ET.SubElement(root, "tasks")
    for task in task_rows:
        task_node = ET.SubElement(tasks_node, "task", id=str(task["task_id"]))
        for key in task_columns:
            if key == "task_id":
                continue
            ET.SubElement(task_node, key).text = str(task.get(key, ""))
        segments_node = ET.SubElement(task_node, "segments")
        for row in [item for item in segment_rows if item["task_id"] == task["task_id"]]:
            segment_node = ET.SubElement(segments_node, "segment", index=str(row["segment_index"]))
            for key in segment_columns:
                if key == "task_id":
                    continue
                ET.SubElement(segment_node, key).text = str(row.get(key, ""))
        events_node = ET.SubElement(task_node, "events")
        for row in [item for item in event_rows if item["task_id"] == task["task_id"]]:
            event_node = ET.SubElement(events_node, "event", index=str(row["event_index"]))
            for key in event_columns:
                if key == "task_id":
                    continue
                ET.SubElement(event_node, key).text = str(row.get(key, ""))
    path.write_text(ET.tostring(root, encoding="unicode"), encoding="utf-8")


def xml_escape(value: Any) -> str:
    text = str(value if value is not None else "")
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def sheet_xml(name: str, rows: list[dict[str, Any]], columns: list[str]) -> str:
    header_cells = "".join(
        f'<Cell><Data ss:Type="String">{xml_escape(column)}</Data></Cell>' for column in columns
    )
    body_rows = []
    for row in rows:
        cells = []
        for column in columns:
            value = row.get(column, "")
            cell_type = "Number" if isinstance(value, (int, float)) and value != "" else "String"
            cells.append(f'<Cell><Data ss:Type="{cell_type}">{xml_escape(value)}</Data></Cell>')
        body_rows.append(f"<Row>{''.join(cells)}</Row>")
    return (
        f'<Worksheet ss:Name="{xml_escape(name)}"><Table>'
        f"<Row>{header_cells}</Row>{''.join(body_rows)}</Table></Worksheet>"
    )


def write_excel_xml(
    path: Path,
    task_rows: list[dict[str, Any]],
    segment_rows: list[dict[str, Any]],
    event_rows: list[dict[str, Any]],
    task_columns: list[str],
    segment_columns: list[str],
    event_columns: list[str],
) -> None:
    workbook = (
        '<?xml version="1.0"?>'
        '<?mso-application progid="Excel.Sheet"?>'
        '<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet" '
        'xmlns:o="urn:schemas-microsoft-com:office:office" '
        'xmlns:x="urn:schemas-microsoft-com:office:excel" '
        'xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet">'
        f"{sheet_xml('Tasks', task_rows, task_columns)}"
        f"{sheet_xml('Segments', segment_rows, segment_columns)}"
        f"{sheet_xml('Events', event_rows, event_columns)}"
        "</Workbook>"
    )
    path.write_text(workbook, encoding="utf-8")


def html_escape(value: Any) -> str:
    text = str(value if value is not None else "")
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def write_word_html(
    path: Path,
    task_rows: list[dict[str, Any]],
    segment_rows: list[dict[str, Any]],
    event_rows: list[dict[str, Any]],
    task_columns: list[str],
    segment_columns: list[str],
    event_columns: list[str],
) -> None:
    parts = [
        "<html><head><meta charset='utf-8'><title>Annotation Export</title>",
        "<style>body{font-family:Calibri,Arial,sans-serif;font-size:11pt;} h1{font-size:16pt;} h2{font-size:13pt;margin-top:18px;} table{border-collapse:collapse;width:100%;margin:8px 0 16px;} th,td{border:1px solid #999;padding:6px;vertical-align:top;} th{background:#f0f0f0;text-align:left;}</style>",
        "</head><body><h1>Annotation Export</h1>",
    ]
    for task in task_rows:
        parts.append(f"<h2>Task {html_escape(task.get('task_id', ''))}</h2>")
        parts.append("<table><tbody>")
        for column in task_columns:
            parts.append(
                f"<tr><th>{html_escape(column)}</th><td>{html_escape(task.get(column, '') or '-')}</td></tr>"
            )
        parts.append("</tbody></table>")

        related_segments = [row for row in segment_rows if row["task_id"] == task["task_id"]]
        if related_segments:
            parts.append("<h3>Segments</h3><table><thead><tr>")
            parts.extend(f"<th>{html_escape(column)}</th>" for column in segment_columns)
            parts.append("</tr></thead><tbody>")
            for row in related_segments:
                parts.append("<tr>")
                parts.extend(f"<td>{html_escape(row.get(column, '') or '-')}</td>" for column in segment_columns)
                parts.append("</tr>")
            parts.append("</tbody></table>")

        related_events = [row for row in event_rows if row["task_id"] == task["task_id"]]
        if related_events:
            parts.append("<h3>Events</h3><table><thead><tr>")
            parts.extend(f"<th>{html_escape(column)}</th>" for column in event_columns)
            parts.append("</tr></thead><tbody>")
            for row in related_events:
                parts.append("<tr>")
                parts.extend(f"<td>{html_escape(row.get(column, '') or '-')}</td>" for column in event_columns)
                parts.append("</tr>")
            parts.append("</tbody></table>")
    parts.append("</body></html>")
    path.write_text("".join(parts), encoding="utf-8")


def main() -> int:
    args = parse_args()
    export_path = Path(args.export_json).resolve()
    output_path = Path(args.output).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    task_columns = parse_columns(args.task_fields, TASK_COLUMNS, "task")
    segment_columns = parse_columns(args.segment_fields, SEGMENT_COLUMNS, "segment")
    event_columns = parse_columns(args.event_fields, EVENT_COLUMNS, "event")

    tasks = json.loads(export_path.read_text(encoding="utf-8"))
    task_rows, segment_rows, event_rows = flatten_export(tasks)

    if args.format == "txt":
        write_txt(output_path, task_rows, segment_rows, event_rows, task_columns, segment_columns, event_columns)
    elif args.format == "xml":
        build_xml(output_path, task_rows, segment_rows, event_rows, task_columns, segment_columns, event_columns)
    elif args.format == "word":
        write_word_html(output_path, task_rows, segment_rows, event_rows, task_columns, segment_columns, event_columns)
    else:
        write_excel_xml(output_path, task_rows, segment_rows, event_rows, task_columns, segment_columns, event_columns)

    print(json.dumps({
        "format": args.format,
        "output": str(output_path),
        "task_count": len(task_rows),
        "segment_count": len(segment_rows),
        "event_count": len(event_rows),
        "task_fields": task_columns,
        "segment_fields": segment_columns,
        "event_fields": event_columns,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
