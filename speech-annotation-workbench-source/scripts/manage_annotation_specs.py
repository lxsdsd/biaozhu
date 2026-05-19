#!/usr/bin/env python3
import argparse
import json
import re
import uuid
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timezone
from pathlib import Path


def slugify(value: str) -> str:
    text = re.sub(r"\s+", "-", value.strip().lower())
    text = re.sub(r"[^a-z0-9\-_]+", "-", text)
    text = re.sub(r"-{2,}", "-", text).strip("-")
    return text or f"spec-{uuid.uuid4().hex[:8]}"


def parse_docx_text(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        document_xml = archive.read("word/document.xml")
    root = ET.fromstring(document_xml)
    namespace = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    paragraphs: list[str] = []
    for paragraph in root.findall(".//w:p", namespace):
        parts = [node.text or "" for node in paragraph.findall(".//w:t", namespace)]
        text = "".join(parts).strip()
        if text:
            paragraphs.append(text)
    return "\n".join(paragraphs).strip()


def load_spec_content(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in {".txt", ".md"}:
        return path.read_text(encoding="utf-8").strip()
    if suffix == ".docx":
        return parse_docx_text(path)
    raise ValueError(f"Unsupported specification format: {path}")


def metadata_path(spec_root: Path) -> Path:
    return spec_root / "metadata.json"


def load_metadata(spec_root: Path) -> list[dict]:
    path = metadata_path(spec_root)
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def save_metadata(spec_root: Path, metadata: list[dict]) -> None:
    spec_root.mkdir(parents=True, exist_ok=True)
    metadata_path(spec_root).write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")


def resolve_repo_root(repo_root: str) -> Path:
    return Path(repo_root).resolve()


def resolve_spec_root(repo_root: Path) -> Path:
    return repo_root / "artifacts" / "annotation_specs"


def find_spec(metadata: list[dict], spec_id: str) -> dict:
    for item in metadata:
        if item["id"] == spec_id or item["slug"] == spec_id:
            return item
    raise KeyError(f"Specification not found: {spec_id}")


def import_spec(args: argparse.Namespace) -> int:
    repo_root = resolve_repo_root(args.repo_root)
    spec_root = resolve_spec_root(repo_root)
    source_path = Path(args.input).resolve()
    content = load_spec_content(source_path)
    title = args.title.strip() if args.title else source_path.stem.strip()
    category = args.category.strip() if args.category else "general"
    metadata = load_metadata(spec_root)

    spec_id = args.spec_id.strip() if args.spec_id else uuid.uuid4().hex[:12]
    slug = slugify(args.slug.strip() if args.slug else title)
    destination = spec_root / category / f"{slug}.txt"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(content + ("\n" if content else ""), encoding="utf-8")

    now = datetime.now(timezone.utc).isoformat()
    record = {
        "id": spec_id,
        "slug": slug,
        "title": title,
        "category": category,
        "source": str(source_path),
        "path": str(destination.relative_to(repo_root)),
        "updated_at": now,
    }

    existing = None
    for index, item in enumerate(metadata):
        if item["id"] == spec_id or item["slug"] == slug:
            existing = index
            record["created_at"] = item.get("created_at", now)
            break
    if existing is None:
        record["created_at"] = now
        metadata.append(record)
    else:
        metadata[existing] = record
    save_metadata(spec_root, metadata)
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return 0


def update_spec(args: argparse.Namespace) -> int:
    repo_root = resolve_repo_root(args.repo_root)
    spec_root = resolve_spec_root(repo_root)
    metadata = load_metadata(spec_root)
    record = find_spec(metadata, args.spec_id.strip())
    content = load_spec_content(Path(args.input).resolve()) if args.input else args.content.strip()
    repo_root.joinpath(record["path"]).write_text(content + ("\n" if content else ""), encoding="utf-8")
    if args.title:
        record["title"] = args.title.strip()
    if args.category:
        record["category"] = args.category.strip()
    record["updated_at"] = datetime.now(timezone.utc).isoformat()
    save_metadata(spec_root, metadata)
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return 0


def list_specs(args: argparse.Namespace) -> int:
    spec_root = resolve_spec_root(resolve_repo_root(args.repo_root))
    metadata = load_metadata(spec_root)
    if args.category:
        metadata = [item for item in metadata if item["category"] == args.category]
    print(json.dumps(metadata, ensure_ascii=False, indent=2))
    return 0


def search_specs(args: argparse.Namespace) -> int:
    repo_root = resolve_repo_root(args.repo_root)
    spec_root = resolve_spec_root(repo_root)
    metadata = load_metadata(spec_root)
    keyword = args.keyword.strip().lower()
    results = []
    for item in metadata:
        if args.category and item["category"] != args.category:
            continue
        content = repo_root.joinpath(item["path"]).read_text(encoding="utf-8")
        haystack = f"{item['title']}\n{content}".lower()
        if keyword not in haystack:
            continue
        index = haystack.index(keyword)
        start = max(index - 40, 0)
        end = min(index + len(keyword) + 80, len(haystack))
        snippet = content[start:end].replace("\n", " ").strip()
        results.append(
            {
                "id": item["id"],
                "slug": item["slug"],
                "title": item["title"],
                "category": item["category"],
                "path": item["path"],
                "snippet": snippet,
            }
        )
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


def show_spec(args: argparse.Namespace) -> int:
    repo_root = resolve_repo_root(args.repo_root)
    spec_root = resolve_spec_root(repo_root)
    metadata = load_metadata(spec_root)
    record = find_spec(metadata, args.spec_id.strip())
    content = repo_root.joinpath(record["path"]).read_text(encoding="utf-8")
    print(json.dumps({**record, "content": content}, ensure_ascii=False, indent=2))
    return 0


def delete_spec(args: argparse.Namespace) -> int:
    repo_root = resolve_repo_root(args.repo_root)
    spec_root = resolve_spec_root(repo_root)
    metadata = load_metadata(spec_root)
    record = find_spec(metadata, args.spec_id.strip())
    target = repo_root.joinpath(record["path"])
    if target.exists():
        target.unlink()
    metadata = [item for item in metadata if item["id"] != record["id"]]
    save_metadata(spec_root, metadata)
    print(json.dumps({"deleted": record["id"], "path": record["path"]}, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Manage annotation specification documents.")
    parser.add_argument("--repo-root", required=True, help="Repository root")
    subparsers = parser.add_subparsers(dest="command", required=True)

    import_parser = subparsers.add_parser("import", help="Import a specification")
    import_parser.add_argument("--input", required=True, help="TXT/MD/DOCX specification file")
    import_parser.add_argument("--category", default="general", help="Specification category")
    import_parser.add_argument("--title", default="", help="Display title")
    import_parser.add_argument("--slug", default="", help="Stable slug")
    import_parser.add_argument("--spec-id", default="", help="Existing specification id for replacement")
    import_parser.set_defaults(func=import_spec)

    update_parser = subparsers.add_parser("update", help="Update a specification")
    update_parser.add_argument("--spec-id", required=True, help="Specification id or slug")
    update_parser.add_argument("--input", default="", help="TXT/MD/DOCX specification file")
    update_parser.add_argument("--content", default="", help="Inline content")
    update_parser.add_argument("--title", default="", help="Optional new title")
    update_parser.add_argument("--category", default="", help="Optional new category")
    update_parser.set_defaults(func=update_spec)

    list_parser = subparsers.add_parser("list", help="List specifications")
    list_parser.add_argument("--category", default="", help="Optional category filter")
    list_parser.set_defaults(func=list_specs)

    search_parser = subparsers.add_parser("search", help="Search specifications")
    search_parser.add_argument("--keyword", required=True, help="Keyword to search")
    search_parser.add_argument("--category", default="", help="Optional category filter")
    search_parser.set_defaults(func=search_specs)

    show_parser = subparsers.add_parser("show", help="Show specification content")
    show_parser.add_argument("--spec-id", required=True, help="Specification id or slug")
    show_parser.set_defaults(func=show_spec)

    delete_parser = subparsers.add_parser("delete", help="Delete a specification")
    delete_parser.add_argument("--spec-id", required=True, help="Specification id or slug")
    delete_parser.set_defaults(func=delete_spec)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
