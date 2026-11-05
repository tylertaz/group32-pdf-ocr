# Phase 1: data preparation and document parsing

## Scope and datasets

This phase prepares source-linked document text for subsequent entity/relation
extraction. The working collections are Strata synthetic insurance documents,
public MassMutual insurance PDFs and FUNSD scanned forms. Strata supports linked
claim/policy experiments; MassMutual supplies a real insurance proposal; FUNSD
provides real, non-insurance form controls. Results from these sources are not
treated as interchangeable evidence of real-insurance performance.

The local inventory contains 1,352 files, including supporting formats, and 1,245
PDF/image pages. The evaluated handoff is a selected sample: 70 pages from 65
documents, producing 70 page-bounded chunks. It includes 49 Strata pages, six pages
from one MassMutual proposal, and 15 FUNSD pages. Original source documents are
unchanged and identified by SHA-256 hashes. Sample document types, layouts and
lengths are recorded in `data/selection/handoff_tags.json`.

Related claim/policy records, native/scan twins and exact duplicates remain in the
same partition. The handoff contains 40 development pages and 30 test pages.
Thirty-nine development pages and 26 test pages have usable source-checked
references; five pages with unresolved source text are excluded from scoring but
their uncorrected parser output is retained. Original templates remain shared
between groups, so the split does not test unseen-template generalization.

## Methods

The native baseline uses pdfplumber to recover embedded text, coordinates and
line-detected table grids. The scanned-page baseline uses Tesseract in English,
300 dpi PDF rendering and PSM 3. Grayscale, contrast normalization and median
filtering form the baseline preprocessing. Additional development experiments
compare deskewing, Otsu and adaptive thresholding.

The standard project entry point, `scripts/parse_project.py`, uses the frozen
logistic regression router. The original baseline command retains its text-length
heuristic for historical reproduction. The logistic regression model
uses log text count, log text density, image coverage and log image count. It is
trained on 39 development pages from 14 related-record groups using five-fold
grouped validation, fitting scaling and classification within each fold. Standalone
images necessarily use OCR. The final fitted model, rendering configuration and
test selection were frozen before reserved-test reference preparation and
inference. Reference text is never an inference feature.

A real-OCR regression check exercises the standard command on native, image-only
and mixed PDFs. The mixed fixture has a digital header and a scanned body. The
standard command retains the scanned claim/policy identifiers, while the legacy
heuristic can select only the header. These generated development fixtures verify
execution and guard against regression; they do not establish accuracy across all
mixed page layouts. The existing model and sealed parser inputs remain unchanged.

Docling, SmolDocling and PDF-Extract-Kit were compared on the development sample
using a common page/block format. Their reports distinguish recognition,
generated text, table structure and numeric retention. PDF-Extract-Kit table
recognition was unavailable on this machine because its implementation required
NVIDIA CUDA; its layout/OCR components were evaluated. No reserved-test claim is
made for these modern-parser comparisons.

All extraction paths preserve source document/page identity, top-left coordinates,
text blocks, applicable tables and exact character offsets. Chunks contain at most
800 cl100k_base tokens. Short pages and final tails are retained rather than
discarded or padded. The handoff has 33 native-extracted pages and 37 OCR pages.
Sixty-five of the 70 chunks are shorter than 400 tokens because their source pages
are short; the remaining five have 400-800 tokens. The proposal's chunking wording
should reflect this explicit short-page/tail exception.

## Parsing results

Normalized CER/WER use the same Unicode, whitespace and dehyphenation rules.
The fixed reserved-test comparison scores the same 26 pages for every method.

| Method | Corpus CER | Corpus WER | OCR pages / 26 |
| --- | ---: | ---: | ---: |
| Native only | 57.66% | 59.54% | 0 |
| OCR only | 29.17% | 41.00% | 26 |
| Text-length heuristic | 24.57% | 35.77% | 14 |
| Logistic regression router | 24.57% | 35.77% | 14 |

The learned router chooses the same extractors as the heuristic on this sample.
Development cross-validation produced a small CER change from 20.82% to 20.73%,
while WER changed from 26.95% to 27.02%; the evidence does not establish a general
improvement from learned routing. On the test sample, both routed methods obtain
Strata CER/WER of 16.93%/19.87% and FUNSD CER/WER of 46.50%/77.19%.

The routed outputs retain 38 of 38 explicit Strata currency occurrences and 18 of
18 annotated numeric cells from four policy tables, with row/column checks.
Reading-order checks match 95 of 130 source anchors, find no inversions among 159
matched pairs and leave three pages indeterminate. Missing anchors prevent a
claim of perfect reading order or complete table recovery.

A 5,000-sample bootstrap over related-record groups gives a routed CER interval of
17.55%–32.88%. All heuristic/router group differences are zero, producing p=1 in
the paired comparison. These estimates do not incorporate annotation uncertainty
or dependence between shared templates.

Additional statistical summaries cover every saved comparison family: development
parsers (28 pairs), image preprocessing (15 pairs), reserved-test parsers (six
pairs) and controlled scans (45 pairs). Each family uses 5,000 bootstrap samples
of whole related-record groups with identical draws for all methods. Both CER and
WER have nominal 95% corpus intervals, paired delta intervals and group-level
Wilcoxon tests with Holm correction within the family/metric. Corpus-weighted
bootstrap intervals and equally weighted group tests estimate different
summaries. These analyses are post-hoc; development results remain exploratory,
and neither predictions nor model settings are changed. The learned/heuristic
reserved-test difference remains zero, with adjusted p=1.

## Controlled scan robustness

Eight development PDF pages from seven groups were rendered at 300 dpi. Fixed
conditions add 3-degree rotation, blur/contrast/noise, half-resolution JPEG
compression followed by upsampling, or all transformations in sequence. Original
documents and reference facts remain unchanged. Five conditions and two
preprocessing methods produce 40 images and 80 OCR runs.

| Condition | Baseline CER | Deskew CER |
| --- | ---: | ---: |
| Clean 300 dpi | 15.88% | 15.88% |
| Rotation, 3 degrees | 12.27% | 5.03% |
| Blur and low contrast | 24.40% | 24.40% |
| Lower resolution and JPEG | 28.51% | 28.51% |
| Combined | 26.48% | 22.82% |

Deskew helps the rotated cases but does not address all degradation types.
Recognition and reading-order effects make CER non-monotonic: a transformed page
can have a better serialization than the clean raster. All 22 explicit currency
occurrences remain matched for each condition/method on this small sample. These
are development robustness results and do not change the frozen test model or
establish performance across real scanner defects.

## Reference preparation and handoff

The annotation guide and starter schema accompany 65 annotated reference chunks:
39 development and 26 test. They contain 691 role-specific entity mentions and
626 evidence-linked relationships. Annotation covers the declared field inventory,
including coverage-row values, rather than every possible free-text concept.
Reference version 2 has 68 document-scoped questions: 42 single-page, 14 requiring
distinct documents and 12 unanswerable, divided into 28 development and **40 test
questions**. The held-out count satisfies the proposal's 40-60 test-question
target. Version 2 appends 18 test questions and preserves all original 50
questions, extraction records and source partitions; the prior version and its
construction inputs are archived with parent hashes.
Answers include source passages; unanswerable cases have null answers and explicit
absence reasons. These references were prepared for future extraction/retrieval
evaluation after the parser experiment, not used to tune that experiment.

Source-checked references are accepted under the current project policy.
Template-assisted span selection and automated validation do not establish
independent human agreement. No second independent annotation or Cohen kappa is
claimed. Exact-match visibility flags identify 93 entity mentions absent or
different in parser output, preserving upstream errors for end-to-end evaluation.
Corrected reference text must not replace extracted evidence in the graph.

The final archive separates ingestion content from reference answers, includes
the 65 selected original source documents, and supplies reports, hashes, schema
and usage instructions. Entity/relation extraction, model F1, knowledge graph
construction, retrieval scores and the web application belong to subsequent
phases. This phase delivers their parsing inputs and evaluation references; it
does not claim those later systems have been implemented or evaluated.
