"""Inventory local documents without OCR or network access.

Run: .venv/bin/python scripts/inventory.py
PDF classifications describe detected text/images, not OCR quality. Table presence,
language and semantic blanks need manual inspection. Reference facts are not read.
"""
import csv
import hashlib
import json
import re
import shutil
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

from PIL import Image
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
OUT = ROOT / "data/processed"
SUPPORTED = {".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".docx", ".xlsx", ".csv", ".md"}


def unpack_funsd():
    archive = RAW / "funsd/dataset.zip"
    if not archive.exists():
        return
    with zipfile.ZipFile(archive) as zipped:
        for member in zipped.infolist():
            path = Path(member.filename)
            if member.is_dir() or path.parts[0] != "dataset" or any(p.startswith(".") for p in path.parts):
                continue
            target = RAW / "funsd" / path
            if not target.resolve().is_relative_to((RAW / "funsd").resolve()):
                raise ValueError(f"Unsafe archive path: {member.filename}")
            if (member.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError(f"Archive symlink: {member.filename}")
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                with zipped.open(member) as source, target.open("wb") as dest:
                    shutil.copyfileobj(source, dest)


def write_csv(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def image_count(resources, seen=None):
    """Count image XObjects, including those nested inside form XObjects."""
    seen = set() if seen is None else seen
    if not resources:
        return 0
    resources = resources.get_object()
    objects = resources.get("/XObject", {})
    if hasattr(objects, "get_object"):
        objects = objects.get_object()
    count = 0
    for reference in objects.values():
        obj = reference.get_object()
        identity = id(obj)
        if identity in seen:
            continue
        seen.add(identity)
        if obj.get("/Subtype") == "/Image":
            count += 1
        elif obj.get("/Subtype") == "/Form":
            count += image_count(obj.get("/Resources"), seen)
    return count


def main():
    unpack_funsd()
    OUT.mkdir(parents=True, exist_ok=True)
    log_path = ROOT / "data/downloads.json"
    downloads = json.loads(log_path.read_text()) if log_path.exists() else {}
    manifest_path = ROOT / "data/reference/strata/manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    metadata = {d["path"]: d for d in manifest.get("documents", [])}
    # Snapshot the file list; a separate downloader can still be adding documents.
    files = sorted(p for p in RAW.rglob("*") if p.is_file() and p.suffix.lower() in SUPPORTED
                   and p.name != "README.md")
    documents, pages = [], []
    for path in files:
        relative = path.relative_to(RAW)
        dataset = relative.parts[0]
        ext = path.suffix.lower()
        record = metadata.get(path.relative_to(RAW / "strata").as_posix(), {}) if dataset == "strata" else {}
        doc_id = dataset + ":" + (record.get("doc_id") or relative.with_suffix("").as_posix())
        source = downloads.get(path.relative_to(ROOT).as_posix(), {})
        doc = dict(document_id=doc_id, dataset=dataset, path=path.relative_to(ROOT).as_posix(),
                   format=ext[1:], document_type=record.get("doc_type", "form" if dataset == "funsd" else path.stem),
                   split=next((p for p in relative.parts if p in {"training_data", "testing_data"}), "unassigned"),
                   bytes=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                   source_url=source.get("url", downloads.get("data/raw/funsd/dataset.zip", {}).get("url", "") if dataset == "funsd" else ""),
                   synthetic=dataset == "strata", page_count="", page_types="", interactive_form_fields=0,
                   annotation_entities=0, annotation_links=0, tables="needs_manual_review",
                   language="needs_manual_review", status="ok", notes="")
        doc_pages = []
        try:
            if ext == ".pdf":
                reader = PdfReader(path)
                doc["page_count"] = len(reader.pages)
                doc["interactive_form_fields"] = len(reader.get_fields() or {})
                for number, page in enumerate(reader.pages, 1):
                    text = page.extract_text() or ""
                    chars = len(re.sub(r"\s", "", text))
                    images = image_count(page.get("/Resources"))
                    kind = ("native_text_with_images" if images else "native_text") if chars else ("image_only" if images else "no_detected_text_or_images")
                    doc_pages.append(dict(document_id=doc_id, page=number, page_type=kind,
                                          text_chars=chars, image_objects=images, width=float(page.mediabox.width),
                                          height=float(page.mediabox.height), units="pt", underscore_placeholder_candidate=bool(re.search(r"_{3,}", text)),
                                          tables="needs_manual_review", status="ok"))
            elif ext in {".png", ".jpg", ".jpeg", ".tif", ".tiff"}:
                with Image.open(path) as image:
                    doc["page_count"] = getattr(image, "n_frames", 1)
                    for index in range(doc["page_count"]):
                        image.seek(index)
                        doc_pages.append(dict(document_id=doc_id, page=index + 1, page_type="image_only",
                                              text_chars=0, image_objects=1, width=image.width, height=image.height,
                                              units="px", underscore_placeholder_candidate="not_assessed",
                                              tables="needs_manual_review", status="ok"))
                if dataset == "funsd":
                    annotation = path.parent.parent / "annotations" / (path.stem + ".json")
                    form = json.loads(annotation.read_text())["form"]
                    doc["annotation_entities"] = len(form)
                    doc["annotation_links"] = len({tuple(link) for item in form for link in item.get("linking", [])})
                    doc["notes"] = "FUNSD annotations available; these are form labels, not insurance triplets."
            elif ext == ".xlsx":
                with zipfile.ZipFile(path) as zipped:
                    tree = ET.fromstring(zipped.read("xl/workbook.xml"))
                    sheets = tree.findall(".//{*}sheet")
                    doc["notes"] = f"{len(sheets)} worksheets; spreadsheet has no fixed PDF page count."
                    doc["tables"] = "spreadsheet"
            elif ext == ".docx":
                with zipfile.ZipFile(path) as zipped:
                    tree = ET.fromstring(zipped.read("word/document.xml"))
                    doc["tables"] = len(tree.findall(".//{*}tbl"))
                    doc["notes"] = "DOCX pagination depends on rendering; page count not inferred."
            else:
                doc["notes"] = "Supporting text/tabular file; no fixed PDF page count."
        except Exception as error:
            doc["status"] = "error"
            doc["notes"] = f"{type(error).__name__}: {error}"
        doc["page_types"] = json.dumps(dict(Counter(p["page_type"] for p in doc_pages)), sort_keys=True)
        documents.append(doc)
        pages.extend(doc_pages)
    doc_fields = list(documents[0]) if documents else ["document_id", "dataset", "path", "status"]
    page_fields = ["document_id", "page", "page_type", "text_chars", "image_objects", "width", "height", "units", "underscore_placeholder_candidate", "tables", "status"]
    write_csv(OUT / "inventory.csv", documents, doc_fields)
    write_csv(OUT / "pages.csv", pages, page_fields)
    local_strata = {p.relative_to(RAW / "strata").as_posix() for p in files if p.is_relative_to(RAW / "strata")}
    summary = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "documents": len(documents), "documents_by_dataset": dict(Counter(d["dataset"] for d in documents)),
        "files_by_format": dict(Counter(d["format"] for d in documents)),
        "pages_inspected": len(pages), "page_types": dict(Counter(p["page_type"] for p in pages)),
        "errors": [d["path"] for d in documents if d["status"] == "error"],
        "strata_manifest_documents_present": sum(d["path"] in local_strata for d in manifest.get("documents", [])),
        "strata_manifest_documents_total": len(manifest.get("documents", [])),
        "notes": ["Snapshot of files present at run start; rerun after downloads finish.",
                  "PDF image counts exclude inline images; native text may be an existing OCR layer.",
                  "Text-plus-images does not prove a mixed scanned/digital page. No OCR is run.",
                  "Language, tables and semantic blanks require manual PDF/image review.",
                  "Reference metadata is used for inventory labels only; no reference facts are exported."],
    }
    (OUT / "inventory_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    return bool(summary["errors"])


if __name__ == "__main__":
    raise SystemExit(main())
