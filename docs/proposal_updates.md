# Phase 1 proposal amendments

These replacement sections align Aarav's part with the datasets and reference
policy agreed for the project. They are supplied for the team's proposal revision;
the original supplied PDF is preserved. Other members' implementation commitments
remain their respective phases.

## Section III: working datasets and evaluation sets

We use three accessible collections. Strata provides synthetic, explicitly linked
insurance policies, claims and related documents. Public MassMutual PDFs provide
a real insurance case study. FUNSD provides real scanned forms for OCR and form
understanding; it is a non-insurance control rather than an insurance relation
benchmark. Real and synthetic results will be reported separately. We will not
infer cross-document identity from matching names alone.

The current local inventory contains 1,352 files, including supporting formats,
and 1,245 PDF/image pages. The selected Phase 1 handoff contains 70 pages from 65
source documents: 49 Strata pages, six pages of one MassMutual proposal and 15
FUNSD forms. Document type, layout and text-length tags are recorded for the
selected sample. Original source files remain unchanged and carry source URLs and
SHA-256 hashes. These sample counts do not imply full-corpus processing.

Development and test assignments are frozen by related source-record groups,
keeping exact duplicates and native/scan twins together. The handoff contains 40
development and 30 test pages; 39 development and 26 test pages have usable
source-checked text references. Five pages with unresolved source text are
excluded from scoring. Templates remain shared across groups, so this split does
not establish unseen-template or new-carrier generalization.

The reference preparation includes 65 chunks annotated with entities,
field-oriented relationships and exact supporting spans. Annotation scope is the
declared field inventory rather than every possible free-text concept. For later
QA evaluation, we prepare **40 held-out test questions**, plus 28 additional
development questions. The 68-question pool includes 42 single-page, 14
multi-document and 12 unanswerable cases. Answers contain supporting passages;
unanswerable cases have null answers and explicit reasons tied to their stated
source context. The 18-question extension is versioned, preserving the original
50 questions and source partitions. Test answers must not be used for tuning.

Source-checked references are accepted under the revised project policy.
Independent human verification is optional and must be recorded truthfully when
performed. No independent double annotation or inter-rater agreement is currently
claimed. Extraction/QA reference preparation follows the parser experiment and is
intended for future extraction/retrieval evaluation. References and answer keys
are never ingestion documents or retrieval/graph facts.

## Section V-A: document parsing pipeline

Native PDFs are parsed with pdfplumber; scanned pages are rendered at 300 dpi and
processed with Tesseract. Fixed development experiments compare baseline
preprocessing, deskewing and thresholding. Docling, SmolDocling and the available
PDF-Extract-Kit layout/OCR components are compared on the same development source
pages. PDF-Extract-Kit table/formula recognition is not claimed for the evaluated
hardware configuration; this limitation is reported.

A logistic regression router uses text count, density, image coverage and image
count to choose native extraction or OCR. The standard project command explicitly
loads the frozen learned router. The original heuristic command remains available
for reproducing baseline experiments. Actual OCR regression checks cover native,
image-only and mixed PDFs, including a digital header above a scanned body.

All paths produce source-linked page/block JSON, bounding boxes, applicable table
grids and exact text offsets. Chunks contain **at most 800 tokens**. A 400-800
token target applies where enough source text exists; short pages and final tails
are preserved below 400 tokens without padding or merging unrelated documents.
The handoff has 65 short chunks and five chunks in the 400-800 range.

Controlled scan robustness is tested on eight development PDF pages from seven
groups, rendered at 300 dpi. Five fixed image conditions and two preprocessing
methods yield 40 images and 80 OCR runs. This additional experiment does not alter
the original frozen parser or reserved-test predictions.

## Section VI: Phase 1 metrics and comparisons

Native-only, OCR-only, heuristic and learned routing use the same normalized
CER/WER definitions. Correct routing means selecting the lower-CER extractor.
We report OCR-page counts, reading-order anchor coverage/inversions and selected
table-row/column numeric checks separately. Currency retention alone does not
establish complete table structure or factual correctness.

For each saved comparison family, both CER and WER receive 95% confidence
intervals from 5,000 bootstrap resamples of complete related-record groups.
Paired corpus-difference intervals use identical resampling draws across methods.
Group-level Wilcoxon tests compare equally weighted group error-rate differences;
Holm correction is applied within each family and metric. The four families cover
development parsers, development image preprocessing, reserved-test parsers and
controlled scans. Development and post-hoc analyses are identified explicitly.
Shared templates, few independent groups and reference uncertainty limit claims.

The revised reference policy does not assert mandatory independent human checks
or measured Cohen kappa. If the team later obtains genuinely independent labels,
their overlap, procedure and agreement must be reported separately. Parser and
model confidence scores do not certify factual truth. Unmet performance
expectations will be reported rather than treated as implementation failures.

## Section VIII: Aarav's responsibility row

| Member | Role | Deliverables |
| --- | --- | --- |
| Aarav Tejash Shah | Data and document parsing, Phase 1 | Dataset inventory and sample tagging; annotation guide and versioned source-checked reference sets; preprocessing and controlled degradation; pdfplumber/Tesseract baselines; available modern-parser comparisons; learned page routing and mixed-PDF regression checks; source-linked chunking; CER/WER, uncertainty estimates and statistical comparisons; parsing/reference handoff and Phase 1 write-up |

The extraction owner maps the starter reference schema to the team's ontology.
The remaining phases implement and evaluate extraction, validation, graph loading,
retrieval and the interface. Their result metrics are not claimed by Phase 1.

## Dataset references for the revised proposal

- Strata insurance corpus: https://huggingface.co/datasets/NikolaiSachok/strata-insurance-corpus
- FUNSD: https://guillaumejaume.github.io/FUNSD/
- MassMutual source URLs and hashes: `sources.json` in the handoff ZIP.
- Exact experimental provenance and limitations: the shareable JSON reports.
