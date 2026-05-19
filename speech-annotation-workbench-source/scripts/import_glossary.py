#!/usr/bin/env python3
import argparse
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path


def parse_args():
    parser = argparse.ArgumentParser(description="Import glossary terms and merge them into current delivery artifacts.")
    parser.add_argument("--input", required=True, help="Glossary file path (TXT/CSV/TSV/XLSX)")
    parser.add_argument("--repo-root", required=True, help="Repository root")
    parser.add_argument("--apply-current", action="store_true", help="Copy imported terms into artifacts/models/current/custom_terms.txt")
    return parser.parse_args()


def parse_xlsx_terms(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as archive:
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in archive.namelist():
            root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            namespace = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
            for item in root.findall("m:si", namespace):
                shared_strings.append("".join(node.text or "" for node in item.findall(".//m:t", namespace)).strip())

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


def load_terms(path: Path) -> list[str]:
    suffix = path.suffix.lower()
    if suffix == ".txt":
        return [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if suffix in {".csv", ".tsv"}:
        sep = "," if suffix == ".csv" else "\t"
        values = []
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            for item in raw_line.split(sep):
                item = item.strip()
                if item:
                    values.append(item)
        return values
    if suffix == ".xlsx":
        return [item for item in parse_xlsx_terms(path) if item]
    raise ValueError(f"Unsupported glossary format: {path}")


def normalize_terms(values: list[str]) -> list[str]:
    normalized: list[str] = []
    for value in values:
        item = re.sub(r"\s+", " ", str(value).strip())
        if len(item) < 2:
            continue
        if item not in normalized:
            normalized.append(item)
    return normalized


def write_terms(path: Path, values: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(values) + ("\n" if values else ""), encoding="utf-8")


def main() -> int:
    args = parse_args()
    repo_root = Path(args.repo_root).resolve()
    input_path = Path(args.input).resolve()

    imported_terms = normalize_terms(load_terms(input_path))
    glossary_dir = repo_root / "artifacts" / "glossary"
    current_terms_path = glossary_dir / "current_terms.txt"
    existing_terms = []
    if current_terms_path.exists():
        existing_terms = normalize_terms(current_terms_path.read_text(encoding="utf-8").splitlines())
    merged_terms = normalize_terms(existing_terms + imported_terms)
    write_terms(current_terms_path, merged_terms)

    if args.apply_current:
        write_terms(repo_root / "artifacts" / "models" / "current" / "custom_terms.txt", merged_terms)

    metadata = {
        "input": str(input_path),
        "imported_count": len(imported_terms),
        "merged_count": len(merged_terms),
        "glossary_path": str(current_terms_path),
    }
    (glossary_dir / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(metadata, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
