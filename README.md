# Group 32: Insurance document parsing and grounded QA

Working datasets and implementation plan for Project 14. Report real and
synthetic results separately.

## Selected data

| Collection | Role | Access / next action |
| --- | --- | --- |
| Public MassMutual proposal and application | Real group-life case study | Downloaded; these are independent examples, not proven linked records |
| [Strata](https://huggingface.co/datasets/NikolaiSachok/strata-insurance-corpus) | Synthetic linked policies/claims; graph and QA experiments | Initial downloader below; CC BY 4.0; reference metadata is kept outside ingestion |
| [FUNSD](https://guillaumejaume.github.io/FUNSD/download/) | Scanned-form OCR and form-link evaluation | Initial downloader fetches ZIP; read its included license before redistribution |

## Start here

```sh
python3 scripts/prepare_data.py
```

This downloads the smaller initial collections, pins the Strata revision, checks
PDF/ZIP signatures and records source URLs, sizes and SHA-256 hashes in
`data/downloads.json`. It does not unpack archives or execute downloaded code.
Raw files and references are excluded from Git.

## Step 1: local inventory

Work on branch `aarav/data-inventory`. Set up the isolated environment and run:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/inventory.py
```

The script safely unpacks FUNSD (skipping macOS metadata), scans the current raw
files and produces:

- `data/processed/inventory.csv`: one row per document, with dataset, document ID,
  type, format, page count, original FUNSD split, source URL, size, SHA-256 hash,
  interactive form field count and available form annotation counts.
- `data/processed/pages.csv`: one row per PDF page or image frame, with dimensions,
  extracted non-whitespace character count and detected image XObjects.
- `data/processed/inventory_summary.json`: dataset/format/page totals, errors and
  snapshot time. Rerun after additional downloads finish.

`native_text_with_images` is a detection label, not proof of a mixed page: a logo
can create it. Native text can also be an existing OCR layer. Blank-field cues
are candidates only, and language/tables need manual review. Images receive no
OCR in this step. DOCX/spreadsheets have no inferred PDF page count. Strata's
manifest supplies inventory IDs/types only, not extracted facts or answers.

Inspect representative source pages next, confirm document languages and tables,
and select a pilot before writing the native parser.

## Aarav's parsing pilot

For ordinary project parsing, use the learned-router entry point:

```sh
.venv/bin/python scripts/parse_project.py
# Or pass a different frozen selection and an isolated output directory.
.venv/bin/python scripts/parse_project.py --selection data/selection/reference_pool.json --output-root data/processed/project_reference_pool
```

The default output is `data/processed/project/auto/`. The command explicitly loads
`config/page_router.json` at 300 dpi, English and baseline preprocessing, and
fails if the model is missing. `scripts/check_project_entrypoint.py` verifies this
path with real OCR on native, image-only and mixed PDFs. The legacy text-length
heuristic can miss a scanned body when a digital header supplies enough native
text; the standard project command uses the learned router.

The baseline commands below reproduce the original pilot experiments.

The frozen pilot is `data/selection/pilot.json`: nine related Strata policy/claim
files, the six-page MassMutual proposal and five FUNSD training forms (20 pages).
All pilot records are development data. The parser reads source documents only.

```sh
brew install tesseract
.venv/bin/python scripts/select_pilot.py
.venv/bin/python scripts/parse_documents.py --mode native
.venv/bin/python scripts/parse_documents.py --mode auto
.venv/bin/python scripts/parse_documents.py --mode ocr
.venv/bin/python scripts/prepare_references.py
.venv/bin/python scripts/evaluate_parsing.py --mode auto
.venv/bin/python -m unittest discover -s tests -v
```

The Python dependencies are listed in `requirements.txt`. Token chunking uses
`cl100k_base`; its first run downloads the public vocabulary into `.cache/tiktoken`.
Later runs use the local cache. Tesseract must also be installed on the system.

Each mode writes `pages.jsonl`, `chunks.jsonl` and `summary.json` under
`data/processed/<mode>/`. PDF coordinates use points with a top-left origin; image
coordinates use pixels. Blocks and chunks contain exact start/end offsets into
their page's extracted text. Native tables retain their cell grid and bounding
box. Tesseract line confidence is an OCR score, not a probability of factual truth.
Chunks are at most 800 tokens; short pages and final tails are kept. To re-chunk
saved output without repeating OCR, run `scripts/chunk_pages.py --mode auto`.

The legacy `scripts/parse_documents.py --mode auto` defaults to a text-length heuristic. Pass
`--router-model config/page_router.json` to use the trained logistic regression router described
below. OCR applies grayscale, contrast normalization and a
median filter; the deskewing and threshold comparisons below evaluate additional
preprocessing options. OCR does not reconstruct table cells. The evaluation
below measures text accuracy on development references; a successful pipeline
run alone is not an accuracy result.

## Reference text review

Source-checked references are accepted for project work. Independent manual
verification is optional and is not a prerequisite for training or evaluation.
The policy is recorded in `config/reference_policy.json`; review provenance and
unresolved-page exclusions remain explicit. `verified` denotes an actual human
review, while source-checked drafts retain their `provisional_review` status.

Run `prepare_references.py` after parsing. It creates a CSV and one reference text
file per page under `data/reference/parsing/`. Parser predictions are separate
`.prediction.txt` drafts. FUNSD reference candidates come from its annotations,
but their serialization order still requires checking against the image.

For optional independent human review of a CSV row:

1. Open the original PDF page/image. Transcribe all printed text into the listed
   reference file; do not copy predictions without checking every line.
2. Use top-to-bottom reading order within each column, then move left to right
   across columns. For forms, read each field label before its value. For tables,
   record headers followed by rows left to right. Preserve amounts, punctuation,
   IDs, visible placeholder underscores and visible redaction labels. Never infer
   hidden text. Record illegible regions in `notes` for exclusion/adjudication.
3. Set `reading_order_checked=yes`, record table checks and reviewer name, then
   set `status=verified`. Ask a second reviewer to adjudicate ambiguous pages.
4. Run evaluation for all three modes against the same references. CER/WER use
   NFKC, line-break dehyphenation and collapsed whitespace with case preserved.
   Table structure/numeric accuracy need separate checks; CER alone is insufficient.

Source-checked and human-verified pages can be scored; unchecked and ambiguous
pages are excluded. With no checked transcripts the report says
`awaiting_verified_transcripts` and produces no fabricated CER/WER scores.

### Current reference review and preliminary results

`data/selection/reference_pool.json` freezes 40 development pages: the 20-page
pilot plus 10 additional clean/scan pairs from distinct claims. They cover FNOL,
settlement, denial and accident forms. Native/scanned twins remain together;
shared templates mean this is not an independent test set.

Thirty-nine reference pages have `provisional_review` status and one
FUNSD page is `needs_adjudication` because of ambiguous handwriting. Corrected
references include missing graphic text, ordered columns and table rows, and
corrected FUNSD annotation errors. `review_log.json` records reviewer type,
source/reference hashes and page-specific notes. These are provisional reference
candidates, **not independently human-verified ground truth**. Do not change the
status to `verified` until a human actually checks the page.

Saved native-only, OCR-only and heuristic-routing runs cover all 40 pages. Reports
score the same 39 pages, keeping real and synthetic data separate:

| Dataset | Scored pages | Native CER | Heuristic CER | OCR-only CER |
| --- | ---: | ---: | ---: | ---: |
| Strata (synthetic) | 29 | 44.19% | 14.67% | 21.39% |
| MassMutual (one real document) | 6 | 19.84% | 19.84% | 9.42% |
| FUNSD (real scanned forms) | 4 | 100.00% | 59.28% | 59.28% |

These preliminary corpus CER scores include reading-order differences. Native
extraction has no text on image files, so its 100% score on FUNSD is expected.
Small scans lose footers/header text; native extraction interleaves columns and
wrapped table/form fields. The difficult FUNSD pages need better preprocessing
or layout-aware parsing. None of these results measures held-out generalization
or establishes statistical significance.

### OCR preprocessing comparison

The same development pool has been processed with five fixed alternatives to the
original grayscale/contrast/median baseline. Only the 17 image inputs were
reprocessed; 23 native PDF pages were reused. One ambiguous handwriting page is
excluded, leaving 16 scored image pages with provisional references.

| Image preprocessing | Corpus CER | Corpus WER | Improved / worsened pages by CER |
| --- | ---: | ---: | ---: |
| Original baseline | 39.32% | 51.25% | — |
| Deskew | 36.73% | 49.00% | 11 / 3 (2 tied) |
| Otsu threshold | 45.27% | 65.05% | 0 / 16 |
| Adaptive threshold (Sauvola) | 38.31% | 64.09% | 10 / 6 |
| Deskew + Otsu | 41.50% | 60.68% | 5 / 11 |
| Deskew + adaptive | 34.95% | 60.56% | 13 / 3 |

**Preferred development candidate: deskew.** It improves both CER and WER over
the original baseline overall. It does not improve every dataset: FUNSD corpus
CER changes from 59.28% to 60.01%. Deskew+adaptive improves overall CER further
but harms word accuracy. No variant is selected using a page's reference answer.
The default remains the original baseline for reproducible comparisons; select
deskew explicitly for the candidate run. Reserved-test evaluation is still
needed before treating it as the final configuration; independent human review
can provide an additional check on reference quality.

Deskew searches rotations from -5 to +5 degrees using projection profiles, with
coarse and refined steps and a 5% score-gain safeguard. Expanded canvases preserve
page content. OCR boxes are mapped back to source-page coordinates, including
inverse rotation and PDF/pixel scaling. Original files remain immutable. Threshold
settings are fixed across pages; Sauvola uses a 31-pixel window, k=0.2 and R=128.
The process does not correct 90-degree orientation or reconstruct OCR tables.

```sh
# Run the complete preprocessing experiment.
.venv/bin/python scripts/compare_preprocessing.py
# Refresh reports from completed outputs without repeating OCR.
.venv/bin/python scripts/compare_preprocessing.py --summarize-only
# Apply the preferred candidate to a separate full reference-pool run.
.venv/bin/python scripts/parse_documents.py --selection data/selection/reference_pool.json --mode auto --preprocessing deskew --output-root data/processed/deskew_candidate
```

Detailed dataset/per-page scores, rotations and descriptive timings are in
`reports/ocr_preprocessing.json`. Timings are not a controlled speed benchmark:
the cached baseline came from an earlier run. Variant outputs and page-linked
chunks are under `data/processed/preprocessing/<variant>/auto/`. Source references
and transcripts were not modified during this experiment.

### Docling comparison

Docling standard PDF/image conversion was run locally on all 40 reference-pool
pages, with its layout/table models and the existing Tesseract engine (English,
PSM 3, OCR scale 300/72). CPU execution uses four threads. No remote document
service is enabled. The model weights are cached under `.cache/huggingface`.
The model revisions and pipeline options are recorded in the report.

| Dataset | Pages scored | Initial heuristic CER / WER | Deskew heuristic CER / WER | Docling CER / WER |
| --- | ---: | ---: | ---: | ---: |
| Strata | 29 | 14.67% / 17.24% | 12.98% / 15.58% | 13.15% / 17.72% |
| MassMutual | 6 | 19.84% / 24.21% | 19.84% / 24.21% | 14.75% / 18.16% |
| FUNSD | 4 | 59.28% / 87.06% | 60.01% / 88.62% | 52.02% / 64.01% |

These are preliminary scores on 39 provisional development references, excluding
the same ambiguous handwriting page. Docling improves MassMutual/FUNSD relative
to the initial heuristic, but does not uniformly beat the baselines: deskew is
slightly better on Strata, and OCR-only has lower MassMutual CER (9.42%) than
Docling. No default parser was replaced based on these development results.

Currency-value retention is also checked per page, matching normalized numeric
€/$/£ values with occurrence counts. Docling retained 46/47 Strata reference
amounts and 15/15 MassMutual amounts. In the scanned C-1009 settlement letter,
the printed €1,000.00 deductible was truncated to €1. This is a text-value check,
not proof that amounts are associated with the correct table row or column.

Docling detected 13 tables; the native baseline detected 17. Counts alone do not
measure table correctness. The model emitted small-region orientation-detection
errors and warnings about dropped table cells on scanned accident forms. These
events are retained in the report despite successful document conversions.

The adapter preserves page IDs, source hashes, coordinates and reading order.
Detected headers and footers surround body content; table text is serialized
row by row without Markdown delimiters. Multiple spans on one page share a
union box; merged items spanning pages fail explicitly pending proper splitting.
Raw Docling JSON is retained so adapter changes can be checked without rerunning
the models. Block/chunk offsets refer to the resulting plain page text.

Use a separate Python 3.13 environment:

```sh
/opt/anaconda3/bin/python3 -m venv .venv-docling
.venv-docling/bin/python -m pip install -r requirements-docling.txt
# Download public model weights once, then run locally offline.
.venv-docling/bin/python scripts/parse_docling.py --initialize-only
.venv-docling/bin/python scripts/parse_docling.py --offline
.venv/bin/python scripts/compare_docling.py
```

`requirements-docling-lock.txt` records the installed environment. For a completed
run, `--resume --offline` reuses raw conversion JSON and reapplies the adapter.
Configuration mismatches are rejected when the cache contains a configuration
hash. Outputs are in `data/processed/docling/`; the shareable comparison is
`reports/docling_comparison.json`. Whole-document conversion time is amortized
over pages and must not be compared directly with baseline extractor-only time.

Implementation references: [Docling installation](https://docling-project.github.io/docling/getting_started/installation/),
[custom conversion example](https://github.com/docling-project/docling/blob/main/docs/examples/custom_convert.py).
The PDF-Extract-Kit layout/OCR component comparison is documented below.

### SmolDocling comparison

All 40 development pages converted, with no conversion failures and one truncated
FUNSD output. The same 39 provisional references are scored for every method;
the ambiguous handwritten page remains excluded. Lower CER/WER is better.

| Dataset | Pages scored | Deskew heuristic CER / WER | Docling CER / WER | SmolDocling CER / WER |
| --- | ---: | ---: | ---: | ---: |
| Strata | 29 | 12.98% / 15.58% | 13.15% / 17.72% | 4.88% / 8.41% |
| MassMutual | 6 | 19.84% / 24.21% | 14.75% / 18.16% | 14.13% / 17.39% |
| FUNSD | 4 | 60.01% / 88.62% | 52.02% / 64.01% | 54.77% / 74.54% |

SmolDocling improves Strata text accuracy substantially on this development pool,
and slightly improves MassMutual text accuracy relative to Docling. Docling is
better on FUNSD; OCR-only still has lower MassMutual CER/WER (9.42% / 12.62%).
These results do not establish performance on unseen documents or justify a
universal replacement of the default parser.

SmolDocling retains all 47 Strata reference currency occurrences, with one extra
€0 occurrence. It retains only 13/15 MassMutual occurrences: proposal page 4
omits the $50,000 face amount and $1,380 premium, and repeats four dividend
amounts. Currency scoring ignores LaTeX superscript-only math delimiters such as
`$^{8}$`; these are footnote formatting, not dollar signs. The model detects
13 tables, which does not establish that their cells or associations are correct.

On FUNSD `0000989556`, generation repeats `Date:` 81 times and `May 1, 1985`
79 times before reaching the time limit. The truncated prediction is included in
the reported scores. This demonstrates why generated output needs explicit
failure/limit flags even when document conversion itself succeeds. All results
remain preliminary, with provisional development references and no human-gold
or held-out accuracy claim.

This comparison uses the original
[SmolDocling-256M-preview](https://huggingface.co/docling-project/SmolDocling-256M-preview),
pinned to the revision in `config/smoldocling.json`. It runs locally with Apple
MPS, float32, SDPA attention, four CPU threads and deterministic greedy decoding.
PDFs are rendered at 300 dpi; source images retain their original dimensions
before the model processor resizes/tiles them. Every page receives the same
prompt, `Convert this page to docling.`, with limits of 8,192 generated tokens
and 120 seconds. The time limit is checked between generation steps and is not
a hard process timeout. Runs use cached weights with Hugging Face offline mode.

Use a separate Python 3.13 environment:

```sh
/opt/anaconda3/bin/python3 -m venv .venv-smoldocling
.venv-smoldocling/bin/python -m pip install -r requirements-smoldocling.txt
# Download the pinned public weights once.
.venv-smoldocling/bin/python scripts/download_smoldocling.py
.venv-smoldocling/bin/python scripts/parse_smoldocling.py --device mps --resume
.venv/bin/python scripts/compare_smoldocling.py
```

`--device cpu` supports machines without MPS. The lock file records the installed
environment. Raw DocTags and parsed document JSON are saved per page under
`data/processed/smoldocling/raw/`. `--resume` checks source and configuration
hashes before reusing a page. Common page/chunk output is under
`data/processed/smoldocling/auto/`; the shareable report is
`reports/smoldocling_comparison.json`.

Text and locations carry `model_generated` and `model_predicted` flags, propagated
into chunks. A source-page link does not verify the generated text or its boxes.
Failed pages remain empty predictions in scoring; truncated pages remain in
scoring with warnings. Table serialization follows the same fixed row-major
policy as Docling. Per-page time includes processor execution, generation and
DocTags parsing, excluding rendering and model initialization; it is not a
controlled speed comparison with the earlier methods.

### PDF-Extract-Kit layout/OCR comparison

All 40 pages completed without conversion failures; the same 39 provisional
development references were scored. Lower CER/WER is better.

| Dataset | Pages scored | Docling CER / WER | SmolDocling CER / WER | PDF-Extract-Kit layout/OCR CER / WER |
| --- | ---: | ---: | ---: | ---: |
| Strata | 29 | 13.15% / 17.72% | 4.88% / 8.41% | 13.08% / 27.54% |
| MassMutual | 6 | 14.75% / 18.16% | 14.13% / 17.39% | 18.69% / 26.46% |
| FUNSD | 4 | 52.02% / 64.01% | 54.77% / 74.54% | 36.05% / 59.60% |

This layout/OCR configuration improves FUNSD text accuracy relative to all the
earlier methods on this pool. It does not improve Strata relative to SmolDocling,
and it is worse on MassMutual than Docling, SmolDocling or the OCR-only baseline.
Its Strata currency retention is only 16/47 reference occurrences: repeated
euro-to-pound substitutions, dropped values and number errors matter even when
overall character error appears reasonable. All 15/15 MassMutual reference
amounts are retained. Both currency symbol and value must match on the same
page; this check does not validate field/table-row associations. Pound signs
are included in the common metric so substitutions also count as extra values.
The same metric was refreshed for all methods; no currency correction was
applied to the OCR output.

The layout detector produced 27 table-region detections across all 40 pages.
It extracted zero structured tables in this configuration. Counts are not table
accuracy, and the FUNSD result covers only four scored pages. Results remain
preliminary, using provisional development references rather than human-gold or
held-out annotations. The default parser is unchanged.

This is a custom assembly of the official
[PDF-Extract-Kit](https://github.com/opendatalab/PDF-Extract-Kit) model toolbox,
using DocLayout-YOLO and its modified PaddleOCR implementation. It is not a run
of MinerU or a benchmark of every toolkit module. Source and model revisions
are pinned in `config/pdf_extract_kit.json`.

The detector uses the official `doclayout_yolo_ft.pt` weights at image size
1024, confidence 0.25 and IoU 0.45. PDFs render at 300 dpi with PDFium, matching
the earlier runs; source images retain their dimensions. OCR uses the English
PP-OCRv3 text detector and official Latin-script PP-OCRv3 recognizer with its
matching dictionary. The English recognizer's dictionary lacks `€`; the Latin
recognizer supports it and English text. This choice was made before the full
benchmark based on the corpus character set. OCR detection limits the longest
side to 960 pixels, drops recognition scores below 0.5, uses a box threshold of
0.3 and disables angle classification. Original files are not preprocessed.

Native Paddle 2.6.2 CPU inference crashed on this Mac, including an isolated OCR
check. Both original OCR models were converted locally to ONNX opset 14 without
quantization, using Paddle2ONNX 1.3.1. The toolkit's supported `use_onnx` option
runs them with ONNX Runtime's CPU provider. Hashes for original and converted
weights and the character dictionary are recorded. Numerical parity with native
Paddle could not be verified here; these scores apply to the ONNX configuration.

Full-page OCR spans are assigned to layout regions when at least half of their
area overlaps. The greatest overlap wins, with smaller regions breaking ties.
Regions sort top-to-bottom then left-to-right; spans sort within their region.
Unassigned OCR spans are retained at their own position. This fixed geometric
ordering adapter is not a learned reading-order model. Every OCR span appears
once, with its original source polygon, bounding box, confidence and offsets.

Table regions are retained as layout detections. `tables` is empty because the
upstream StructEqTable implementation requires NVIDIA CUDA; table cells are not
inferred from detections. Formula recognition is disabled. These limitations
are explicit in the page records and report.

Use a separate Python 3.11 environment:

```sh
python3.11 -m venv .venv-pdf-extract-kit
.venv-pdf-extract-kit/bin/python -m pip install -r requirements-pdf-extract-kit-lock.txt
git clone https://github.com/opendatalab/PDF-Extract-Kit.git .cache/pdf-extract-kit
git -C .cache/pdf-extract-kit checkout fdb25fd4bd9058ba4e13ac16cb68d4f06b23df56
.venv-pdf-extract-kit/bin/python scripts/download_pdf_extract_kit.py
.venv-pdf-extract-kit/bin/python scripts/prepare_pdf_extract_kit_onnx.py
.venv-pdf-extract-kit/bin/python scripts/parse_pdf_extract_kit.py --resume
.venv/bin/python scripts/compare_pdf_extract_kit.py
```

The original requirements pin DocLayout-YOLO 0.0.2, which was unavailable in the
package index used here; this run uses 0.0.3. Selected upstream model files are
imported directly because the toolkit's task-package initializer also imports
unused formula/CUDA modules. No upstream inference code is edited. The installed
dependencies are frozen in `requirements-pdf-extract-kit-lock.txt`.

Raw layout/OCR predictions are under `data/processed/pdf_extract_kit/raw/`;
adapted page/chunk JSON and detailed evaluation are under its `auto/` directory.
`--resume` checks source, model, version and configuration hashes. The shareable
report is `reports/pdf_extract_kit_comparison.json`. Failed pages remain empty
predictions for evaluation. OCR confidence does not establish factual truth.
Timing includes layout and OCR inference, excluding rendering and initialization;
the runs across methods are not a controlled speed comparison.

### Frozen partitions and reference review

Open `data/reference/human_review/index.html` in a browser to start source review.
The local packet contains 70 source previews: the existing 40 development pages
plus a new 30-page sample from the reserved test cohort. Development pages are
populated with provisional source-checked drafts; test transcripts stay blank.
At initial packet preparation, no test predictions or reference drafts existed.
The final test annotation and evaluation below were performed only after model
settings were frozen. The optional
development candidate draft is also available separately. Drafts remain
unverified; the previously ambiguous handwritten development page still needs
adjudication. The old provisional references and benchmark results are preserved.

The frozen parsing selections are:

| Selection | Documents | Pages | Role |
| --- | ---: | ---: | --- |
| `data/selection/development.json` | 993 | 1,013 | Training/development candidate corpus |
| `data/selection/test_reserved.json` | 232 | 232 | Reserved test corpus; 30 pages now evaluated |
| `data/selection/test_review.json` | 30 | 30 | Source-review and evaluation sample within the reserve |

`data/selection/splits.json` also assigns the locally available DOCX documents to
their related cohorts; they are not eligible for the current PDF/image parsers.
Strata has 64 development and 16 test policyholder groups, selected with a fixed
SHA-256 ranking seed. Policyholder, policy and claim IDs, clean/scanned links and
exact file duplicates stay together. All previously parsed or referenced groups
are forced into development. FUNSD retains its official 149 training / 50 test
images. Both MassMutual examples remain one development case study. Seven global
or aggregate Strata documents, including the corpus-wide registers, are excluded
from this experiment so they cannot expose test records through training input.

The test review sample contains eight clean/scan pairs, four native policy
declaration/schedule pages and ten official FUNSD test forms. Selection uses
document metadata and a fixed seed, never parser errors or answer facts. Shared
Strata templates, staff IDs and insurer branding remain across partitions; this
is not an unseen-template or independent-insurance-publisher test. Report the
synthetic insurance and real form tasks separately. Inventory metadata and source
renderings were used to prepare the reserve; at split freezing no known parser
output for it was found in this repository. External access history cannot be established.

Optional independent human-review workflow:

1. Start with the Development batch in the viewer. Transcribe the visible source,
   including headings, footers, table text and currency symbols. Check reading
   order explicitly. Do not fill unclear scan text from its clean twin.
2. Enter the reviewer name, complete the source/reading-order/table-text checks
   and human attestation, then mark the page reviewed. Use adjudication for any
   unresolved text. Checking table text does not create table-structure gold;
   optional `*.structure.json` sidecars remain explicitly unannotated until filled.
3. Download progress JSON frequently. Browser storage is a convenience; the
   downloaded file is the backup and can be loaded back into the viewer.
4. Validate and import the file from the repository root:

```sh
.venv/bin/python scripts/import_human_review.py --input /path/to/group32-review-submission.json --validate-only
.venv/bin/python scripts/import_human_review.py --input /path/to/group32-review-submission.json
```

The importer checks packet/source identities, human attestation, reviewer details,
reading-order/table checks and source/transcript hashes before changing any
references. It writes a review audit log and separate development/test CSVs under
`data/reference/human_review/`. Unreviewed or ambiguous entries are not scored.
Only an actual person can perform this review; nothing is automatically promoted
from a draft to a human-verified reference.

Score the source-checked development predictions with:

```sh
.venv/bin/python scripts/evaluate_parsing.py --output-root data/processed/reference_pool --references data/reference/human_review/development/references.csv --split development
```

Reference annotation of the test sample should be independent of model predictions.
Keep test answers out of model/router/preprocessing choices, freeze those choices
before final test inference, and score partitions separately with `--split test`
and the test reference CSV. The evaluator rejects mixed-partition pooling,
prediction/reference split mismatches and changed human transcript/source hashes.
There is no human-gold test score yet.

Default evaluation accepts source-checked references and records their provenance.
Use `--require-human-review` only when deliberately requesting the optional strict
human-only report. `--include-provisional` remains supported for reproducing the
existing comparison-report filenames.

Development drafts can be populated from the existing source-check log:

```sh
.venv/bin/python scripts/populate_development_drafts.py
```

The script validates source/transcript hashes, preserves independent edits and
human reviews, and never seeds a test transcript or a human attestation. Drafts
remain `provisional_review`; the ambiguous handwriting page remains
`needs_adjudication`. Optional local corrections are bound to source/reference
hashes. The review page loads these drafts while preserving actual browser edits.
`reports/development_reference_review.json` records this provisional preparation.

To reproduce preparation without running test parsers:

```sh
.venv/bin/python scripts/freeze_splits.py
.venv/bin/python scripts/prepare_human_review.py
```

Existing frozen partitions and review files are preserved on reruns; changed
frozen inputs/sources are rejected. Preparation audits are in
`reports/split_audit.json` and `reports/reference_review_preparation.json`.

To reproduce the reference extension and baseline reports:

```sh
.venv/bin/python scripts/select_reference_pool.py
.venv/bin/python scripts/parse_documents.py --selection data/selection/reference_extension.json --output-root data/processed/reference_extension --mode native
.venv/bin/python scripts/parse_documents.py --selection data/selection/reference_extension.json --output-root data/processed/reference_extension --mode auto
.venv/bin/python scripts/parse_documents.py --selection data/selection/reference_extension.json --output-root data/processed/reference_extension --mode ocr
.venv/bin/python scripts/assemble_reference_results.py
.venv/bin/python scripts/prepare_references.py --selection data/selection/reference_pool.json --pages data/processed/reference_pool/auto/pages.jsonl
.venv/bin/python scripts/evaluate_parsing.py --mode auto --output-root data/processed/reference_pool --include-provisional
.venv/bin/python scripts/summarize_parsing.py
```

Evaluate `native` and `ocr` with the same flags to regenerate their preliminary
reports before summarizing. Reference edits require a fresh visual review and
updated review-log hashes. `--require-human-review` restricts scoring to human
reviews; the default also accepts source-checked drafts. The shareable summary
is `reports/parsing_baseline.json`; raw
pages, reference text and detailed outputs remain local under `data/`.

### Learned page router

The logistic regression router is trained on 39 source-checked development pages
from 14 frozen related-record groups. Its four inputs are log text character
count, log text density per million page units, image coverage and log image
count. It does not read transcript answers, document IDs or dataset labels at
inference. Labels indicate which cached baseline extractor has lower normalized
CER on a development page; ties prefer native extraction.

Five-fold stratified group cross-validation keeps every group within one fold.
Scaling and classifier fitting use only that fold's training pages. The C=1
regularization, 0.5 threshold and baseline OCR preprocessing are fixed; no
reserved-test pages are used. Images require OCR because native image extraction
is unavailable, so learned-decision accuracy is reported separately for PDFs.

| Method | Corpus CER | Corpus WER | Correct PDF routes | OCR pages / 39 |
| --- | ---: | ---: | ---: | ---: |
| Native only | 44.25% | 45.98% | 18/23 | 0 |
| OCR only | 22.56% | 29.08% | 5/23 | 39 |
| Text-length heuristic | 20.82% | 26.95% | 18/23 | 16 |
| Learned router, out-of-fold | 20.73% | 27.02% | 19/23 | 19 |

The learned router improves CER and PDF routing accuracy slightly, while WER is
slightly worse and three more pages use OCR. It misses the large reading-order
error on MassMutual page 3 and the two native accident forms where OCR is better.
This is development cross-validation on shared template families, not a final
reserved-test result or evidence of a general improvement. The image scan
examples are not scanned PDFs. The heuristic remains the default; the learned
model is available explicitly for the project comparison.

```sh
.venv/bin/python scripts/train_router.py
.venv/bin/python scripts/parse_documents.py --selection data/selection/reference_pool.json --mode auto --router-model config/page_router.json --output-root data/processed/router_fit
```

`config/page_router.json` stores scaler statistics, coefficients and training
provenance as transparent JSON. Runtime inference uses the standard library and
matches fitted scikit-learn probabilities. `reports/router_evaluation.json`
contains fold membership, page-level decisions and regret, oracle lower-bound
scores and dataset-specific CER/WER. The oracle reads reference errors only for
evaluation and cannot select extractors at inference.

Out-of-fold pages/chunks are under `data/processed/router_cv/auto/`. The final
model is separately fitted on all 39 checked pages. Its 40-page live inference
check is under `data/processed/router_fit/auto/`; those training-fit predictions
are not the reported cross-validation results. The model configuration pins
300 dpi, English and baseline preprocessing so the two-extractor comparison is
consistent. OCR confidence and routing scores do not establish factual truth.

Implementation references: [logistic regression](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LogisticRegression.html),
[group cross-validation](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.StratifiedGroupKFold.html).

### Frozen reserved-test evaluation

The final native/OCR/heuristic/router settings were sealed in
`data/selection/evaluation_protocol.json` before test annotation or inference.
All 30 selected test source pages were inspected without candidate OCR outputs.
Native PDF text or supplied FUNSD annotations assisted draft construction; source
images determined the final text and reading order. References and auxiliary
annotations were sealed locally in `data/reference/test_parsing/freeze.json`.

Twenty-six pages are scored: 20 synthetic insurance pages and six real FUNSD
forms. Four FUNSD forms were excluded before parser results were examined because
of unresolved signatures, tiny footer text or physically obscured fax characters.
All 30 candidate outputs remain available. Source-checked references are accepted
under the current project policy, with provenance retained; these are not
independently annotated human-gold results. No test-driven tuning was performed.

| Method | Corpus CER | Corpus WER | Correct PDF routes | OCR pages / 26 scored |
| --- | ---: | ---: | ---: | ---: |
| Native only | 57.66% | 59.54% | 11/12 | 0 |
| OCR only | 29.17% | 41.00% | 1/12 | 26 |
| Text-length heuristic | 24.57% | 35.77% | 11/12 | 14 |
| Learned router | 24.57% | 35.77% | 11/12 | 14 |

The learned router makes the same decisions as the heuristic on this sample;
the experiment does not establish a reserved-test improvement. Both routed
methods obtain Strata CER/WER of 16.93% / 19.87% and FUNSD CER/WER of 46.50% /
77.19%. They retain all 38 explicit Strata currency occurrences and all 18
annotated numeric cells from four policy tables, checking row and column labels
as well as currency/value. OCR-only retains those amounts in text but reconstructs
none of the table cells. Currency-like OCR artifacts on FUNSD are recorded as
extra values rather than accepted facts.

Reading-order checks find 95 of 130 source anchors and zero inversions among 159
matched pairs for both routed methods; three pages have too few matched anchors
to determine order. Missing anchors prevent a claim of perfect reading order.
These anchors do not assess every text span or complete table structure.

The 5,000-sample bootstrap resamples related-record groups, keeping clean/scan
twins together. The routed corpus CER 95% interval is 17.55%–32.88%; the paired
group-level Wilcoxon comparison has no nonzero differences (p=1). These intervals
condition on the selected groups and do not capture annotation uncertainty or
shared-template dependence. The other 202 reserved pages remain unprocessed.

```sh
# Run each fixed extractor on all 30 test inputs, retaining excluded-source outputs.
.venv/bin/python scripts/parse_documents.py --selection data/selection/test_review.json --mode native --output-root data/processed/heldout_test
.venv/bin/python scripts/parse_documents.py --selection data/selection/test_review.json --mode ocr --output-root data/processed/heldout_test
# Validate frozen hashes, compose fixed routes and regenerate all test metrics.
.venv/bin/python scripts/evaluate_heldout.py
.venv/bin/python scripts/build_handoff.py
```

The shareable test report is `reports/heldout_evaluation.json`. Auxiliary checks
are implemented in `src/layout_metrics.py`. Altering a frozen model/parser input
causes evaluation to fail rather than silently relabel a tuned run as the same
test experiment.

### Extraction and QA reference benchmarks

The source-checked reference preparation now includes 65 annotated chunks: 39
development and 26 test, covering 49 Strata, six MassMutual and 10 FUNSD pages.
The chunks contain 691 role-specific entity mentions and 626 evidence-linked
relationships within a declared field inventory. They do not claim exhaustive
annotation of every free-text mention. Five ambiguous source pages remain
excluded. The starter schema is `config/reference_schema.json`, and
`docs/annotation_guide.md` defines scope, offsets, evidence and scoring rules.

Reference version 2 contains **40 held-out test questions**, meeting the proposal's
40-60 target, plus 28 development questions. Across the 68 questions there are 42
single-page, 14 requiring distinct documents and 12 unanswerable cases.
Answers contain source passages, and negative cases have null answers with
explicit absence reasons. Clean/scan twins do not count as two reasoning hops.
These references were prepared after the parser experiment for future extraction
and retrieval evaluation; they were not used for parser selection. Source-checked
provenance is explicit, and no independent second annotation or Cohen kappa is
claimed.

The local files are under `data/reference/benchmarks/`. They must remain separate
from ingestion, graph loading and retrieval indexing. Reference text is corrected
source text, with exact-match visibility flags bound to the original parser
output; 93 role-specific mentions are absent or different in that output. Do not
silently repair parser evidence using reference answers.

```sh
# Prepare ingestion inputs first when rebuilding the handoff from saved parses.
.venv/bin/python scripts/build_handoff.py --inputs-only
# Build/check the current reference version; exact reruns preserve its freeze.
.venv/bin/python scripts/prepare_benchmarks.py
.venv/bin/python scripts/prepare_benchmarks.py --freeze
```

Sealed references reject unversioned changes to their content or construction inputs.
The authorized version 2 extension appended 18 test questions, preserving the
original 50 questions, 65 extraction chunks and all source partitions. Version 1
and its exact construction inputs remain in `data/reference/benchmarks/versions/v1/`.
The version 2 freeze records its parent hash and revision reason. A changed freeze
requires `--freeze --revision-reason` and an archived prior version; this revision
path only permits an append-only test-question extension.
`reports/reference_benchmarks.json` records counts, hashes, scope and limitations.
The reference schema is a starter evaluation schema; any mapping to the
extraction owner's ontology must be documented separately.

### Controlled scan-degradation experiment

`data/selection/scan_degradation.json` fixes eight native PDF pages from seven
development groups. Rendering at 300 dpi produces five conditions per page:
clean, 3-degree rotation, blur/low contrast/noise, half-resolution JPEG followed
by upsampling, and a fixed combination. Baseline and deskew preprocessing produce
80 OCR runs on 40 images. No reserved-test pages or tuning decisions are involved.

| Condition | Baseline CER | Deskew CER |
| --- | ---: | ---: |
| Clean 300 dpi | 15.88% | 15.88% |
| Rotation, 3 degrees | 12.27% | 5.03% |
| Blur and low contrast | 24.40% | 24.40% |
| Lower resolution and JPEG | 28.51% | 28.51% |
| Combined | 26.48% | 22.82% |

All 22 explicit currency occurrences remain matched for each condition/method on
this sample. Layout/reading-order effects can make CER non-monotonic; these
results do not establish robustness to all real scanner defects. The report
includes WER, dataset/per-page scores, parameters, versions and descriptive timing.

```sh
.venv/bin/python scripts/scan_degradation.py
```

The script verifies sources and construction inputs, saves rendered images and
reuses only matching cached predictions. Results are in
`reports/scan_degradation.json`; original sources and the sealed parser protocol
remain unchanged.

### Statistical coverage of saved comparisons

```sh
.venv/bin/python scripts/statistical_comparisons.py
.venv/bin/python scripts/check_project_entrypoint.py
```

`reports/statistical_comparisons.json` adds 5,000 source-group bootstrap resamples
for CER/WER estimates and paired corpus differences. All saved methods are
compared: 28 pairs on the 39-page development parser pool, 15 pairs on 16 scored
development image pages, six pairs on the 26-page reserved test, and 45 pairs on
the controlled-scan sample. Each pair has group-level Wilcoxon tests, with Holm
correction separately within its comparison family and metric.

Every method in a family uses the same reference pages and bootstrap draws.
Intervals estimate corpus-weighted error rates; signed-rank tests use equally
weighted group differences. Development analyses remain exploratory, and these
post-hoc summaries do not change saved predictions or frozen model settings.
Shared templates, small group counts and annotation uncertainty limit inference.
The learned/heuristic reserved-test difference remains zero.

`reports/project_entrypoint.json` records a separate real-OCR regression check of
the standard command on three generated development PDF page types. It verifies
that the mixed page's scanned identifiers survive extraction, not population
accuracy on every mixed layout.

## Handoff and remaining scope

The core Phase 1 implementation and sample evaluation are packaged in
`data/processed/handoff/`: 70 source pages from 65 documents, with common page
and chunk JSON, source hashes, group IDs and partition labels. The tracked
`reports/phase1_handoff.json` lists artifacts, checksums, completed components
and limitations. These ingestion files contain parser output. Development-fit
output and reserved-test output retain distinct labels. Sample layout/type/length
tags are in `data/selection/handoff_tags.json`.

The complete sharing ZIP is generated by:

```sh
.venv/bin/python scripts/build_handoff.py
.venv/bin/python scripts/package_handoff.py
```

`data/processed/handoff/group32-phase1-handoff.zip` contains separate ingestion
and evaluation folders, the 65 selected original documents, answer-free question
files, answer keys, source attribution, schema, annotation guide and reports.
`START_HERE.txt` explains usage. `package_manifest.json` lists member hashes, and
`reports/final_handoff.json` records the archive checksum. Neither archive data nor
reference answers are committed to Git. The prepared Phase 1 report section is
`docs/phase1_report.md`.
`docs/proposal_updates.md` supplies replacement wording for the dataset,
reference-set, chunking and Phase 1 evaluation sections. The source proposal PDF
remains the original document supplied by the team.

The extraction teammate can consume these page-linked chunks while preserving
`split` and `group_id`. Entity/relation extraction, ontology modeling, graph
construction, retrieval and the web interface are later phases. The remaining
corpus can be processed with the same pipeline after the team agrees on scope.
Broader language/layout/license audits and expanded table/reading-order
annotations remain possible improvements; the evaluated sample does not imply
that every raw document has been parsed or inspected.

Never feed `data/reference/`, entity rosters, golden answers or the Strata manifest's
reference facts into extraction, retrieval or graph construction. These score the
system; they must not provide its answers. FUNSD's form links are not insurance
relation labels. Do not infer cross-document identity from similar names alone.

## First handoff

The current deliverables include the inventory, frozen split, source-checked
reference transcripts, extraction JSON, CER/WER and router results, and page-linked
chunks. The team should
update the proposal's dataset section, counts, domain ontology and limitations to
match the actual corpus. This plan does not guarantee graph retrieval will beat
hybrid retrieval; report the measured outcome.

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
