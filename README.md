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

## Phase 2: entity and relation extraction

Branch: `phase2-extraction` (owner: Prakruti). Phase 2 turns the Phase 1 chunks into
evidence-grounded triplets for the Phase 3 knowledge graph. Extraction reads only the
parser text in `ingestion/chunks.jsonl`. The Phase 1 references are used only for scoring
and for development-only prompt design.

### Status

| Item | State |
| --- | --- |
| Ontology (insurance + form), built from development references | done: `config/ontology_insurance.json`, `config/ontology_mapping.md` |
| Regex + spaCy baseline | done, frozen (threshold 0.65) |
| Validator (grounding / hallucination control) | done |
| Qwen 2.5 7B / Mistral 7B: ontology few-shot (v1, v2), zero-shot, open-ended; baseline ∪ LLM hybrid | done: development and test |
| Final triplets for Phase 3 | **published**: `handoff/phase2/triplets_validated.jsonl` from the frozen baseline (rules beat the LLMs on dev for every dataset) |
| Sealed test evaluation | done once, 2026-11-26: `reports/phase2_test.json`, `reports/phase2_test_tables.md`. Criterion (ii) not met |
| Report | `docs/phase2_report.md` |
| Human audit and Cohen's kappa | sheets in `reports/audit/`; labels pending |

Progress checklist: `docs/phase2_progress.md`.

### Pipeline

1. **Extract.** Three extractors produce raw triplets `{subject, subject_type, predicate, field, object, object_type, evidence, confidence}`:
   - the regex + spaCy baseline (`src/extraction/baseline_regex.py`, `baseline_spacy.py`)
   - Qwen and Mistral, served by Ollama at temperature 0 with JSON-schema output (`src/extraction/llm_extract.py`). Every raw response is cached in `data/processed/extraction/raw/`.
2. **Validate** (`src/extraction/validator.py`). A triplet is kept only if its JSON is valid, its types, predicate and field are in the ontology, and its confidence meets the threshold. Its evidence span, subject and object must also appear in the chunk text. The validator recomputes the evidence offsets and records every rejection reason.
3. **Evaluate** (`src/extraction/align.py`, `evaluate.py`). Metrics are strict and relaxed entity and triplet F1, a parser-ceiling recall, a vocabulary ceiling, and the unsupported-triplet rate before and after validation. Confidence intervals are 95% grouped-bootstrap intervals; method comparisons use Wilcoxon tests with Holm correction; confidences get a calibration check. Everything is reported per dataset and per split.
4. **Hand off** (`src/extraction/handoff.py`). Records follow the Phase 3 input contract (`docs/phase2_handoff_for_phase3.md`).

### Setup

```sh
# Phase 1 inputs: unzip the handoff (its SHA-256 is in data/handoff/README.md; the folder is gitignored).
unzip group32-phase1-handoff.zip -d data/handoff/phase1/
.venv/bin/python -m pip install -r requirements.txt -r requirements-phase2.txt
brew install ollama && ollama serve &          # Ollama 0.40.18
ollama pull qwen2.5:7b-instruct && ollama pull mistral:7b-instruct   # Q4_K_M
```

### Run

```sh
# Ontology and few-shot examples (development references only).
.venv/bin/python scripts/build_phase2_ontology.py
# LLM extraction: cached and resumable, one model at a time.
caffeinate -i .venv/bin/python scripts/run_phase2_llm.py --split development \
    --configs qwen:ontology,mistral:ontology,qwen:ontologyv2,mistral:ontologyv2,qwen:ontozero,qwen:open,mistral:open
# Development scores, threshold curves and statistics -> reports/phase2_development.json
.venv/bin/python scripts/run_phase2.py --split development
.venv/bin/python scripts/render_phase2_tables.py development
# Freeze a method, then write its triplets for all 70 chunks to handoff/phase2/.
.venv/bin/python scripts/run_phase2.py --freeze baseline
.venv/bin/python scripts/run_phase2.py --handoff baseline --name triplets_validated --rejected-name rejected_triplets
# Sealed test evaluation, frozen settings only -> reports/phase2_test.json (already run once)
caffeinate -i .venv/bin/python scripts/run_phase2_llm.py --split test --frozen \
    --configs qwen:ontology,qwen:ontozero,qwen:open,mistral:ontology,mistral:open
.venv/bin/python scripts/run_phase2.py --split test --frozen
.venv/bin/python scripts/render_phase2_tables.py test > reports/phase2_test_tables.md
# Tests
.venv/bin/python -m pytest -q tests
```

### Rules that protect the evaluation

- The test split is sealed. Test chunks are refused unless the method's prompts, ontology,
  code and threshold match `config/phase2_freeze.json`, and `--split test` requires `--frozen`.
- Few-shot examples and thresholds come from development data only. The three few-shot
  chunks are excluded from development scoring for every method.
- Results are reported per dataset and never pooled: Strata is synthetic, MassMutual is one
  real proposal (development only), and FUNSD is a non-insurance control.
- Records are joined across documents only through printed claim and policy numbers, never by name.
