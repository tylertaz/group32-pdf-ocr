# Group 32 — Insurance Document Parsing and Grounded QA

CSE 573, Fall 2026, Group 32, Project 14 (PDF/OCR processing).

This project turns insurance PDFs and scanned forms into answers that cite their
source. It runs in four phases:

1. **Parse.** Route each page to native text extraction (pdfplumber) or Tesseract OCR,
   then split it into source-linked chunks.
2. **Extract.** Turn the chunks into evidence-grounded (subject, predicate, object)
   triplets with a regex + spaCy baseline and local LLMs, then keep only triplets
   whose evidence appears in the text.
3. **Build the graph.** Load the triplets into a Neo4j knowledge graph in which every
   fact links back to its evidence and source document.
4. **Answer.** Retrieve passages with BM25, semantic and graph search, answer with a
   local LLM, and keep an answer only if its quote and numbers appear in a cited
   passage. Otherwise the system declines.

All four phases are merged into `main`. The branches named below are kept for history.

## Team

| Phase | Owner | Merged from |
| --- | --- | --- |
| 1. Data preparation, parsing and OCR | Aarav Shah | `aarav/data-inventory` (PRs #1, #2) |
| 2. Entity and relation extraction | Prakruti Dangi | `phase2-extraction` (PR #3) |
| 3. Knowledge graph | Tyler Sheets | `tyler/phase3-kg` (PR #4) |
| 4. Retrieval, cited answers and web demo | Jayati Ghori | `jayati/phase4-retrieval` (PR #5) |

## Results at a glance

The Phase 1, 2 and 4 numbers come from the sealed test split, which was run once with
frozen settings. The Phase 3 numbers cover the whole graph. The committed files in
`reports/` are the official results.

| Phase | Result | Details |
| --- | --- | --- |
| 1. Parsing | The page router reaches 24.57% CER and 35.77% WER on 26 test pages, against 29.17% / 41.00% for OCR only | [docs/phase1_report.md](docs/phase1_report.md) |
| 2. Extraction | The rules baseline reaches 0.775 relaxed triplet F1 on Strata. No LLM method beat it significantly (best hybrid +0.008, Holm p = 1.0) | [docs/phase2_report.md](docs/phase2_report.md) |
| 3. Knowledge graph | All 457 triplets were loaded as 1,273 nodes and 2,027 relationships. Verification found no differences and no facts without a source | [docs/phase3_handoff.md](docs/phase3_handoff.md) |
| 4. Retrieval and QA | Hybrid + graph retrieval reaches Recall@5 1.000 and MRR 0.924. 20 of 33 answerable questions were answered correctly and 6 of 7 unanswerable ones were declined | [docs/phase4_handoff.md](docs/phase4_handoff.md) |

## How to reproduce

The command examples below were written on macOS. On Windows, use
`.venv\Scripts\python` instead of `.venv/bin/python`, install Tesseract and Ollama from
their own installers, and skip `caffeinate` (it only keeps a Mac awake). On Windows, also
set `PYTHONUTF8=1` before running the tests.

- **Tests only.** No data, database or model is needed:
  `python -m unittest discover -s tests`. Tests that need Neo4j, Tesseract or the
  Phase 1 output are skipped when those are missing.
- **Phase 1** needs Python 3 and Tesseract, and downloads its data with
  `scripts/prepare_data.py` (see [Phase 1](#phase-1-data-preparation-parsing-and-ocr)).
- **Phases 2 and 4** read the Phase 1 handoff, which is not committed because it holds
  the reference answers. Ask the team for `group32-phase1-handoff.zip` and check it
  against the SHA-256 in [data/handoff/README.md](data/handoff/README.md). Phase 2 reads
  it from `data/handoff/phase1/`. Phase 4 reads it from `data/processed/phase1/` and the
  triplets from `data/processed/phase2/triplets_validated.jsonl` (copy them from
  `handoff/phase2/`). `python scripts/check_phase4_inputs.py` checks that everything is in place.
- **Phases 2 and 4** need [Ollama](https://ollama.com) with `qwen2.5:7b-instruct`
  (Phase 2 also uses `mistral:7b-instruct`).
- **Phases 3 and 4** need Neo4j 5.26. One way to start it is with Docker:

  ```sh
  docker run -d --name kg-neo4j \
    -e NEO4J_AUTH=neo4j/<your-password> \
    -p 7474:7474 -p 7687:7687 \
    neo4j:5.26-community
  export NEO4J_URI=bolt://localhost:7687 NEO4J_USER=neo4j
  export NEO4J_PASSWORD='<your-password>'   # at least 8 characters; never commit it
  ```

  Then load the graph with the [Phase 3](#phase-3-knowledge-graph) commands before running Phase 4.

## Repository layout

The repository is organized into code, data, and evaluations.

**Code**
- `src/` holds the library code for every phase:
  - Phase 1 parsing and page routing: `parsing.py`, `routing.py`, `preprocessing.py`
  - Phase 2 extraction: `src/extraction/`
  - Phase 3 knowledge graph: `src/kg/`
  - Phase 4 retrieval and answering: `src/retrieval/`
  - The web demo: `src/app/`
- `scripts/` holds the command-line entry points for each phase.
- `tests/` holds unit and integration tests.
- `config/` holds the ontology, the router model, prompts and frozen settings.

**Data**
- `data/selection/` holds the document selection and the frozen development and test splits.
- `data/handoff/` explains how to restore the Phase 1 output that later phases read.
- `handoff/phase2/` holds the 457 validated triplets loaded into the knowledge graph.
- The raw PDFs are not committed. `scripts/prepare_data.py` downloads them into `data/raw/` (see [Datasets](#datasets)).

**Evaluations**
- `reports/` holds every evaluation result as JSON or Markdown tables:
  - parsing and OCR
  - router
  - extraction (dev and test)
  - knowledge-graph verification
  - retrieval and answering (dev and test)
- `docs/` holds the phase reports that explain those results.

## Phase 1: data preparation, parsing and OCR

Owner: Aarav. Merged from `aarav/data-inventory` (PRs #1, #2). Phase 1 prepares PDFs
and scanned forms for extraction and question answering. The parser routes each page to
native text extraction or Tesseract OCR and produces page records and source-linked chunks.

### Quick start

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

### Datasets

- [Strata](https://huggingface.co/datasets/NikolaiSachok/strata-insurance-corpus)
  provides synthetic insurance policies and claims.
- MassMutual provides public examples of real group-life insurance documents.
- [FUNSD](https://guillaumejaume.github.io/FUNSD/download/) provides scanned forms
  for OCR and layout evaluation.

Keep evaluation references under `data/reference/` separate from extraction,
graph construction, and retrieval inputs.

### Results and handoff

- [Phase 1 report](docs/phase1_report.md) covers the datasets, parser comparisons,
  and held-out results.
- [Handoff manifest](reports/final_handoff.json) describes the package for the team.
- [Annotation guide](docs/annotation_guide.md) explains the extraction and QA
  benchmarks.

## Phase 2: entity and relation extraction

Owner: Prakruti. Merged from `phase2-extraction` (PR #3). Phase 2 turns the Phase 1 chunks into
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
| Human audit and Cohen's kappa | not completed: the sampled sheets are in `reports/audit/` and the scoring scripts are `scripts/score_audit.py` and `scripts/cohen_kappa.py`, but the sheets were not labeled, so no audit results are reported |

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

## Phase 3: knowledge graph

Owner: Tyler. Merged from `tyler/phase3-kg` (PR #4). Phase 3 loads the Phase 2 triplets into a Neo4j knowledge graph. Every fact in the graph links back to its supporting text and source document. Phase 4 uses the graph for retrieval.

### Pipeline

1. **Plan** (`src/kg/contract.py`). This step checks each triplet against the Phase 3 input contract (`docs/phase3_input_contract.md`) and builds the import plan offline.
2. **Load** (`src/kg/loader.py`). This step creates constraints and indexes, then merges the documents, entities, facts and evidence into Neo4j.
3. **Verify** (`src/kg/verify.py`). Using read-only transactions, this step checks that every expected node, property, link and citation is in the database.
4. **Query** (`src/kg/queries.py`). This step finds the source text for a claim or policy field, or the facts connected to a retrieved chunk.

### Results

The final Phase 2 file has 457 triplets, and all 457 were accepted, with none flagged. Loaded into a fresh Neo4j 5.26 instance, they gave 1,273 nodes and 2,027 relationships. Read-only verification found no differences, no facts without a source and no orphan nodes.

The graph covers 50 source documents and 395 entities. They support 371 distinct facts backed by 457 pieces of evidence. Details are in `docs/phase3_handoff.md` and `reports/phase3_corpus.json`.

### Run

```sh
.venv/bin/python -m pip install -r requirements-kg.txt
# Set NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD (and NEO4J_DATABASE if needed) locally; never commit them.
.venv/bin/python scripts/kg_cli.py plan handoff/phase2/triplets_validated.jsonl
.venv/bin/python scripts/kg_cli.py load handoff/phase2/triplets_validated.jsonl
.venv/bin/python scripts/kg_cli.py verify handoff/phase2/triplets_validated.jsonl --report tmp/phase3_verify.json
# Example lookups
.venv/bin/python scripts/kg_cli.py cite C-1047 --predicate has_field --field paid_to_date --split development
.venv/bin/python scripts/kg_cli.py counts
```

## Phase 4: retrieval and cited question answering

Owner: Jayati. Merged from `jayati/phase4-retrieval` (PR #5). Phase 4 answers questions about the documents. It finds the best passages with BM25, semantic and knowledge-graph search, asks a local model to answer from those passages only, and checks the answer before showing it. When the documents do not support an answer, it declines. Retrieval reads the Phase 1 chunks and the Phase 3 Neo4j graph. The Phase 1 references are used only for scoring.

### Status

| Item | State |
| --- | --- |
| BM25, MiniLM semantic and graph retrievers, RRF fusion | done, frozen: BM25 k1 1.5 / b 0.75, RRF k 60, pool 50, weights BM25 3 / vector 1 / graph 2, top 5 |
| Cited answers (Qwen 2.5 7B through Ollama) with answer checker | done |
| Web demo (FastAPI, chat-style page) | done: `src/app/` |
| Development evaluation | done: `reports/phase4_retrieval_development.json`, `reports/phase4_answers_development.json` |
| Sealed test evaluation | done once: `reports/phase4_retrieval_test.json`, `reports/phase4_answers_test.json` |
| Results, failure analysis, limitations | `docs/phase4_handoff.md` |

### Pipeline

1. **Retrieve** (`src/retrieval/`). Three retrievers each rank the 70 chunks: BM25 with a tokenizer that keeps IDs and amounts, MiniLM-L6-v2 over 150-word windows (best window per chunk, embeddings cached), and a graph retriever that follows claim and policy numbers in Neo4j to the chunks that support them. Reciprocal rank fusion merges the lists into the top 5 passages.
2. **Answer** (`src/retrieval/pipeline.py`). Qwen 2.5 7B, served by Ollama at temperature 0 with seed 42, returns JSON with an answer and a quote from a cited chunk.
3. **Check.** An answer is kept only if its quote appears in the cited chunk and every number in the answer appears in that quote. Otherwise the system declines and records the reason.
4. **Serve** (`src/app/main.py`). `GET /` is the chat page, `GET /api/health` reports the model and graph status, and `POST /api/ask` takes `{"question": "...", "k": 5}`.
5. **Evaluate.** Strict scoring needs the exact gold chunk. Twin-aware scoring also accepts the scanned copy (`-SCAN`) of the same document.

### Setup

```sh
conda create -n phase4 python=3.12 -y && conda activate phase4
pip install -r requirements-phase4.txt
brew services start ollama && ollama pull qwen2.5:7b-instruct
docker start kg-neo4j          # container from "How to reproduce", loaded in Phase 3; wait about 30 seconds
export NEO4J_URI=bolt://localhost:7687 NEO4J_USER=neo4j
export NEO4J_PASSWORD='your-own-password'   # never commit it
```

### Run

```sh
# Checks and tests
python scripts/check_phase4_inputs.py
python scripts/phase4_neo4j_smoke.py
python -m unittest discover -s tests -p "test_*.py"
# Web demo, then open http://127.0.0.1:8000
uvicorn src.app.main:app --port 8000
# One question from the command line
python scripts/ask_question.py "What is the gross repair estimate for claim C-1047?"
# Development evaluation
python scripts/run_retrieval_eval.py --split development --graph --bm25-weight 3 --graph-weight 2 --k 5
python scripts/run_answer_eval.py --split development
```

### Results

Retrieval on the sealed test split (33 answerable questions, strict scoring):

| Method | Recall@1 | Recall@5 | MRR | Mean ms |
| --- | --- | --- | --- | --- |
| BM25 | 0.727 | 1.000 | 0.909 | 0.21 |
| Vector (MiniLM) | 0.273 | 0.758 | 0.492 | 6.83 |
| Graph only | 0.606 | 0.818 | 0.773 | 25.21 |
| Hybrid (BM25 + vector) | 0.727 | 1.000 | 0.909 | 6.63 |
| Hybrid + graph | 0.758 | 1.000 | 0.924 | 15.98 |

Hybrid + graph is nominally best, but only one question ahead of BM25. On the development split BM25 is slightly ahead on Recall@1. Answers on the test split: 20 of 33 answerable questions correct, 4 flagged for review, 9 declined; 6 of 7 unanswerable questions declined. Multi-document questions are the weak point (3 of 14 correct across both splits). Details are in `docs/phase4_handoff.md`.

### Rules that protect the evaluation

- The test split was run once with `--final` and settings frozen at the commit recorded in `docs/phase4_handoff.md`. Do not run it again.
- Retrieval settings come from development data only.
- Answers must come from retrieved passages. The model never sees the gold answers.
- Results are reported per question type (single page, multi-document, unanswerable) and never pooled.
