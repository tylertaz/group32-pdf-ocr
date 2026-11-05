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

`auto` currently uses a text-length heuristic. It is not the proposed trained
logistic regression router. OCR applies grayscale, contrast normalization and a
median filter; the deskewing and threshold comparisons below evaluate additional
preprocessing options. OCR does not reconstruct table cells. The evaluation
below measures text accuracy on development references; a successful pipeline
run alone is not an accuracy result.

## Reference text review

Run `prepare_references.py` after parsing. It creates a CSV and one reference text
file per page under `data/reference/parsing/`. Parser predictions are separate
`.prediction.txt` drafts. FUNSD reference candidates come from its annotations,
but their serialization order still requires checking against the image.

For each CSV row:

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

Unverified pages are excluded; with no checked transcripts the report says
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
deskew explicitly for the candidate run. Human reference verification and a
separate test set are still needed before treating it as the final configuration.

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

### Frozen partitions and human reference review

Open `data/reference/human_review/index.html` in a browser to start source review.
The local packet contains 70 source previews and blank transcripts: the existing
40 development pages plus a new 30-page sample from the reserved test cohort.
No test parser predictions or test reference drafts were generated. The optional
development candidate draft starts hidden. All references in this packet start
unverified; the previously ambiguous handwritten development page still needs
adjudication. The old provisional references and benchmark results are preserved.

The frozen parsing selections are:

| Selection | Documents | Pages | Role |
| --- | ---: | ---: | --- |
| `data/selection/development.json` | 993 | 1,013 | Training/development candidate corpus |
| `data/selection/test_reserved.json` | 232 | 232 | Reserved final test corpus; no current predictions |
| `data/selection/test_review.json` | 30 | 30 | Human annotation sample within the test reserve |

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
renderings were used to prepare the reserve; no known parser output for it was
found in this repository. External access history cannot be established.

Human workflow:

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

After human development review, score the existing development predictions with:

```sh
.venv/bin/python scripts/evaluate_parsing.py --output-root data/processed/reference_pool --references data/reference/human_review/development/references.csv --split development
```

Human annotation of the test sample should be independent of model predictions.
Keep test answers out of model/router/preprocessing choices, freeze those choices
before final test inference, and score partitions separately with `--split test`
and the test reference CSV. The evaluator rejects mixed-partition pooling,
prediction/reference split mismatches and changed human transcript/source hashes.
There is no human-gold test score yet.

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
updated review-log hashes. Without `--include-provisional`, only human-verified
rows are scored. The shareable summary is `reports/parsing_baseline.json`; raw
pages, reference text and detailed outputs remain local under `data/`.

## Next steps, in order

1. Have a human independently verify reference transcripts and adjudicate the
   excluded handwritten page. Add annotations for table cell/row associations
   and reading order; text CER/WER and currency retention do not measure these.
2. Keep the frozen test reserve separate while tuning. The 40 prior development
   pages remain development. The 30-page test annotation sample must not supply
   answers to the router, extraction or retrieval pipeline. Shared templates
   remain a limitation of this split.
3. Train and evaluate the proposed logistic regression router using development
   features and measured extractor errors. Compare with native-only, OCR-only
   and the existing heuristic on an untouched, verified test set.
4. Confirm the implemented page/chunk contract with the extraction teammate,
   finish the corpus audit for language, mixed pages, blanks and licenses, then
   process the agreed corpus. Keep source hashes, units, dimensions, offsets and
   model-generation flags in the handoff. Entity extraction, graph construction,
   retrieval and the web app are outside Aarav's current implementation scope.

Never feed `data/reference/`, entity rosters, golden answers or the Strata manifest's
reference facts into extraction, retrieval or graph construction. These score the
system; they must not provide its answers. FUNSD's form links are not insurance
relation labels. Do not infer cross-document identity from similar names alone.

## First handoff

Aarav should deliver a page inventory, frozen page split, reference transcripts,
baseline extraction JSON, CER/WER results and page-linked chunks. The team should
update the proposal's dataset section, counts, domain ontology and limitations to
match the actual corpus. This plan does not guarantee graph retrieval will beat
hybrid retrieval; report the measured outcome.
