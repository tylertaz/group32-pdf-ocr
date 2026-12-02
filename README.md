# Group 32 — Insurance Document Parsing and Grounded QA

Phase 1 prepares PDFs and scanned forms for information extraction and
source-grounded question answering. The parser routes pages to native text
extraction or Tesseract OCR and produces page records and source-linked chunks.

## Quick start

Install Python 3 and Tesseract first. On macOS, use `brew install tesseract`.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/prepare_data.py
.venv/bin/python scripts/inventory.py
.venv/bin/python scripts/parse_project.py
```

The parser runs the pilot selection by default and writes `pages.jsonl`,
`chunks.jsonl`, and `summary.json` to `data/processed/project/auto/`.
Use `--selection` and `--output-root` to run a different selection in its own
directory.

## Datasets

- [Strata](https://huggingface.co/datasets/NikolaiSachok/strata-insurance-corpus)
  provides synthetic insurance policies and claims.
- MassMutual provides public examples of real group-life insurance documents.
- [FUNSD](https://guillaumejaume.github.io/FUNSD/download/) provides scanned forms
  for OCR and layout evaluation.

Keep evaluation references under `data/reference/` separate from extraction,
graph construction, and retrieval inputs.

## Results and handoff

- [Phase 1 report](docs/phase1_report.md) covers the datasets, parser comparisons,
  and held-out results.
- [Handoff manifest](reports/final_handoff.json) describes the package for the team.
- [Annotation guide](docs/annotation_guide.md) explains the extraction and QA
  benchmarks.
