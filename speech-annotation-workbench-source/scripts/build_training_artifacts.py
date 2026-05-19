#!/usr/bin/env python3
import argparse
import json
import re
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse
from urllib.request import urlretrieve


STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "but",
    "by",
    "for",
    "from",
    "has",
    "have",
    "he",
    "her",
    "his",
    "i",
    "in",
    "is",
    "it",
    "its",
    "of",
    "on",
    "or",
    "she",
    "that",
    "the",
    "their",
    "them",
    "they",
    "this",
    "to",
    "was",
    "were",
    "will",
    "with",
    "you",
    "your",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build delivery training/adaptation artifacts from Label Studio export JSON.")
    parser.add_argument("--export-json", required=True, help="Path to the exported Label Studio JSON file")
    parser.add_argument("--repo-root", required=True, help="Repository root mounted inside the container")
    parser.add_argument("--version", required=True, help="Version label for output artifacts")
    parser.add_argument("--apply-current", action="store_true", help="Copy the generated model artifact into artifacts/models/current")
    parser.add_argument("--download-remote", action="store_true", help="Download remote audio URLs into the dataset package")
    parser.add_argument("--glossary", action="append", default=[], help="Optional glossary file (TXT/CSV/TSV/XLSX) to merge into hotwords")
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


def parse_annotation(annotation: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    results = annotation.get("result") or []
    region_map: dict[str, dict[str, Any]] = {}
    task_meta: dict[str, Any] = {
        "emotion": None,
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
            elif from_name == "event_region" and labels:
                region["event_labels"] = labels
        elif item_type == "textarea" and from_name == "transcription":
            text = normalize_text(value.get("text"))
            if text:
                region["transcription"] = text

    orphan_transcriptions: list[str] = []
    speaker_segments: list[dict[str, Any]] = []
    event_regions: list[dict[str, Any]] = []
    for region in region_map.values():
        if region.get("speaker"):
            speaker_segments.append(region)
        if region.get("event_labels"):
            event_regions.append(region)
        if (
            region.get("transcription")
            and region.get("start") is None
            and region.get("end") is None
            and not region.get("speaker")
            and not region.get("event_labels")
        ):
            orphan_transcriptions.append(region["transcription"])

    speaker_segments.sort(key=lambda item: (float(item.get("start") or 0.0), item["id"]))
    event_regions.sort(key=lambda item: (float(item.get("start") or 0.0), item["id"]))
    if not speaker_segments and not task_meta["overall_transcription"] and orphan_transcriptions:
        task_meta["overall_transcription"] = orphan_transcriptions[-1]
    return speaker_segments, event_regions, task_meta


def local_path_from_data_value(audio_value: str, repo_root: Path) -> tuple[Path | None, str | None]:
    parsed = urlparse(audio_value)
    candidate = audio_value
    remote_url = None

    if parsed.scheme in {"http", "https"}:
        candidate = parsed.path or audio_value
        remote_url = audio_value

    if candidate.startswith("/data/upload/"):
        relative = candidate.removeprefix("/data/upload/").lstrip("/")
        return repo_root / "var" / "label-studio-data" / "media" / "upload" / relative, remote_url

    if candidate.startswith("/static/"):
        return repo_root / "label_studio" / "core" / candidate.lstrip("/"), remote_url

    if candidate.startswith("/data/local-files/"):
        query = parse_qs(parsed.query)
        file_value = (query.get("d") or [""])[0]
        if file_value:
            local_candidate = Path(file_value)
            if local_candidate.is_absolute():
                return local_candidate, remote_url

    local_candidate = Path(audio_value)
    if local_candidate.is_absolute():
        return local_candidate, remote_url

    return None, remote_url


def materialize_audio(task_id: Any, audio_value: str, repo_root: Path, audio_dir: Path, download_remote: bool) -> tuple[str | None, str]:
    local_source, remote_url = local_path_from_data_value(audio_value, repo_root)
    suffix = Path(urlparse(audio_value).path).suffix or ".wav"
    output_path = audio_dir / f"task-{task_id}{suffix}"

    if local_source and local_source.exists():
        shutil.copy2(local_source, output_path)
        return str(output_path), "copied-local"

    if remote_url and download_remote:
        urlretrieve(remote_url, output_path)
        return str(output_path), "downloaded-remote"

    if remote_url:
        return None, f"remote-skipped:{remote_url}"

    return None, "unresolved"


def extract_hotwords(texts: list[str], limit: int = 200) -> list[str]:
    counter: Counter[str] = Counter()
    for text in texts:
        tokens = re.findall(r"[A-Za-z][A-Za-z'-]{2,}", text)
        for token in tokens:
            lowered = token.lower()
            if lowered in STOPWORDS:
                continue
            counter[lowered] += 1

    hotwords = [word for word, count in counter.most_common() if count >= 2]
    return hotwords[:limit]


def parse_xlsx_terms(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as archive:
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in archive.namelist():
            root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            namespace = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
            for item in root.findall("m:si", namespace):
                text_parts = [node.text or "" for node in item.findall(".//m:t", namespace)]
                shared_strings.append("".join(text_parts).strip())

        worksheet_name = "xl/worksheets/sheet1.xml"
        if worksheet_name not in archive.namelist():
            worksheet_name = next(
                (name for name in archive.namelist() if name.startswith("xl/worksheets/sheet") and name.endswith(".xml")),
                "",
            )
        if not worksheet_name:
            return []

        root = ET.fromstring(archive.read(worksheet_name))
        namespace = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        values: list[str] = []
        for cell in root.findall(".//m:c", namespace):
            cell_type = cell.attrib.get("t")
            value_node = cell.find("m:v", namespace)
            inline_node = cell.find("m:is/m:t", namespace)
            if cell_type == "s" and value_node is not None:
                index = int(value_node.text or "0")
                if 0 <= index < len(shared_strings):
                    values.append(shared_strings[index])
            elif inline_node is not None and inline_node.text:
                values.append(inline_node.text.strip())
            elif value_node is not None and value_node.text:
                values.append(value_node.text.strip())
        return values


def load_glossary_terms(path: Path) -> list[str]:
    suffix = path.suffix.lower()
    if suffix == ".txt":
        return [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if suffix in {".csv", ".tsv"}:
        separator = "," if suffix == ".csv" else "\t"
        values: list[str] = []
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            for item in raw_line.split(separator):
                item = item.strip()
                if item:
                    values.append(item)
        return values
    if suffix == ".xlsx":
        return [item for item in parse_xlsx_terms(path) if item]
    raise ValueError(f"Unsupported glossary format: {path}")


def merge_unique_terms(*term_groups: list[str]) -> list[str]:
    merged: list[str] = []
    for group in term_groups:
        for item in group:
            normalized = re.sub(r"\s+", " ", str(item).strip())
            if not normalized:
                continue
            if normalized not in merged:
                merged.append(normalized)
    return merged


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> int:
    args = parse_args()
    repo_root = Path(args.repo_root).resolve()
    export_path = Path(args.export_json).resolve()
    version = args.version

    if not export_path.exists():
        raise FileNotFoundError(f"Export JSON not found: {export_path}")

    dataset_dir = repo_root / "artifacts" / "datasets" / version
    model_dir = repo_root / "artifacts" / "models" / version
    current_dir = repo_root / "artifacts" / "models" / "current"
    logs_dir = repo_root / "artifacts" / "logs"
    audio_dir = dataset_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)

    tasks = json.loads(export_path.read_text(encoding="utf-8"))
    task_rows: list[dict[str, Any]] = []
    segment_rows: list[dict[str, Any]] = []
    event_rows: list[dict[str, Any]] = []
    manifest_rows: list[dict[str, Any]] = []
    transcript_corpus: list[str] = []
    unresolved_audio: list[dict[str, Any]] = []

    for task in tasks:
        task_id = task.get("id")
        audio_value = (
            (task.get("data") or {}).get("audio")
            or (task.get("data") or {}).get("audio_url")
            or (task.get("data") or {}).get("file")
        )
        if not audio_value:
            continue

        annotation = choose_annotation(task)
        if annotation is None:
            continue

        materialized_audio, resolution = materialize_audio(task_id, str(audio_value), repo_root, audio_dir, args.download_remote)
        if materialized_audio is None:
            unresolved_audio.append({"task_id": task_id, "audio": audio_value, "resolution": resolution})

        speaker_segments, event_regions, task_meta = parse_annotation(annotation)
        record = {
            "task_id": task_id,
            "audio": audio_value,
            "audio_local_path": materialized_audio,
            "audio_resolution": resolution,
            "emotion": task_meta["emotion"],
            "overall_audio_events": task_meta["overall_audio_events"],
            "overall_transcription": task_meta["overall_transcription"],
            "speaker_segment_count": len(speaker_segments),
            "event_region_count": len(event_regions),
        }
        task_rows.append(record)

        if task_meta["overall_transcription"]:
            transcript_corpus.append(task_meta["overall_transcription"])

        for index, segment in enumerate(speaker_segments, start=1):
            row = {
                "task_id": task_id,
                "segment_index": index,
                "audio_local_path": materialized_audio,
                "speaker": segment.get("speaker"),
                "start": segment.get("start"),
                "end": segment.get("end"),
                "text": segment.get("transcription", ""),
            }
            segment_rows.append(row)
            if row["text"]:
                transcript_corpus.append(row["text"])
                manifest_rows.append(
                    {
                        "audio_filepath": materialized_audio,
                        "text": row["text"],
                        "offset": row["start"],
                        "duration": None if row["start"] is None or row["end"] is None else max(float(row["end"]) - float(row["start"]), 0.0),
                        "utt": f"{task_id}-{index}",
                        "speaker": row["speaker"],
                    }
                )

        for index, region in enumerate(event_regions, start=1):
            event_rows.append(
                {
                    "task_id": task_id,
                    "region_index": index,
                    "audio_local_path": materialized_audio,
                    "start": region.get("start"),
                    "end": region.get("end"),
                    "labels": region.get("event_labels", []),
                }
            )

        if not speaker_segments and task_meta["overall_transcription"]:
            manifest_rows.append(
                {
                    "audio_filepath": materialized_audio,
                    "text": task_meta["overall_transcription"],
                    "offset": 0.0,
                    "duration": None,
                    "utt": f"{task_id}-full",
                    "speaker": None,
                }
            )

    glossary_terms: list[str] = []
    glossary_paths = [Path(item).resolve() for item in args.glossary]
    default_glossary = repo_root / "artifacts" / "glossary" / "current_terms.txt"
    if default_glossary.exists():
        glossary_paths.append(default_glossary)
    for glossary_path in glossary_paths:
        glossary_terms.extend(load_glossary_terms(glossary_path))

    normalized_glossary = merge_unique_terms(glossary_terms)
    hotwords = merge_unique_terms(extract_hotwords(transcript_corpus), normalized_glossary)
    generated_at = datetime.now(timezone.utc).isoformat()

    write_json(dataset_dir / "dataset_summary.json", {
        "version": version,
        "generated_at": generated_at,
        "task_count": len(task_rows),
        "segment_count": len(segment_rows),
        "event_region_count": len(event_rows),
        "manifest_count": len(manifest_rows),
        "unresolved_audio_count": len(unresolved_audio),
        "glossary_term_count": len(normalized_glossary),
        "source_export": str(export_path),
    })
    write_jsonl(dataset_dir / "tasks.jsonl", task_rows)
    write_jsonl(dataset_dir / "segments.jsonl", segment_rows)
    write_jsonl(dataset_dir / "event_regions.jsonl", event_rows)
    write_jsonl(dataset_dir / "asr_manifest.jsonl", manifest_rows)
    write_json(dataset_dir / "unresolved_audio.json", unresolved_audio)

    model_dir.mkdir(parents=True, exist_ok=True)
    (model_dir / "hotwords.txt").write_text("\n".join(hotwords) + ("\n" if hotwords else ""), encoding="utf-8")
    (model_dir / "custom_terms.txt").write_text(
        "\n".join(normalized_glossary) + ("\n" if normalized_glossary else ""),
        encoding="utf-8",
    )
    write_json(model_dir / "adaptation.json", {
        "version": version,
        "generated_at": generated_at,
        "base_model": "VoiceSenseSmall-ASR",
        "adaptation_type": "hotword-adaptation",
        "source_export": str(export_path),
        "dataset_dir": str(dataset_dir),
        "task_count": len(task_rows),
        "segment_count": len(segment_rows),
        "hotword_count": len(hotwords),
        "glossary_term_count": len(normalized_glossary),
    })
    (model_dir / "README.md").write_text(
        "\n".join(
            [
                f"# {version}",
                "",
                "这是交付版生成的语音识别适配包。",
                "",
                "- 该版本基于人工标注语料提取热词，并保留完整训练数据清单。",
                "- 适配包会被 ML backend 读取，用于改进领域词识别。",
                "- 如需后续做权重微调，可直接复用同版本下的数据集产物。",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    (model_dir / "activation.env").write_text(
        "ASR_ADAPTATION_DIR=/opt/workbench-models/current\n",
        encoding="utf-8",
    )

    if args.apply_current:
        if current_dir.exists():
            shutil.rmtree(current_dir)
        shutil.copytree(model_dir, current_dir)

    print(json.dumps({
        "version": version,
        "dataset_dir": str(dataset_dir),
        "model_dir": str(model_dir),
        "current_dir": str(current_dir if args.apply_current else ""),
        "task_count": len(task_rows),
        "segment_count": len(segment_rows),
        "hotword_count": len(hotwords),
        "glossary_term_count": len(normalized_glossary),
        "unresolved_audio_count": len(unresolved_audio),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
