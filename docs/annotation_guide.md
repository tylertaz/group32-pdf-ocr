# Phase 1 reference annotation guide

This guide covers the datasets actually used: Strata synthetic insurance records,
the public MassMutual proposal, and FUNSD scanned forms. References are accepted as
source-checked under `config/reference_policy.json`. Independent human review is
optional. These records never claim independent human annotation or measured
inter-rater agreement.

## Files and separation

`data/processed/handoff/pages.jsonl` and `chunks.jsonl` are extracted input for the
next phase. They contain parser errors and must not be replaced by answer text.

`data/reference/benchmarks/extraction_development.jsonl` and
`extraction_test.jsonl` contain corrected source text with entity and relationship
annotations. `qa_development.jsonl` and `qa_test.jsonl` contain questions, answers
and evidence. These are evaluation files. Do not index them in retrieval, ingest
them into the knowledge graph, or expose test answers while developing an
extractor. Development references may be used for documented training or prompt
examples; test references are for the final evaluation only.

The 65 reference chunks correspond to 65 checked pages among the 70 parsed pages.
Five pages with unresolved source text remain excluded. Each reference page fits
within 800 cl100k_base tokens. Short pages are retained instead of being padded or
merged across documents. The `linked_input_chunk_ids` field links each reference
to the original extracted chunk.

## Entity and relationship scope

Use the types in `config/reference_schema.json`. Annotate exact visible values,
preserving capitalization, punctuation, currency, leading zeros, and source
spellings. Offsets are zero-based, half-open character offsets into that record's
`text`. Dates stay as printed; ambiguous day/month formats are not resolved by
guessing. Amounts without a printed currency keep their original representation.

The field inventory covers claim/policy identifiers; insureds, adjusters and
correspondence recipients; loss/report/letter dates; causes, statuses, reserves,
settlements, deductibles and premiums; policy periods; coverage rows and numeric
limits; vehicle registrations; explicit specimen fields; selected proposal terms;
and named administrative fields in FUNSD. Names within unrelated prose are outside
this focused annotation scope. Score recall only within the declared field scope,
not against every possible mention in free text.

The subject of an insurance record is the explicit claim or policy identifier.
Other pages use the document heading as a document anchor. A `has_field` edge must
retain its `field` qualifier. A limit or deductible edge uses the coverage row as
its subject, preventing values from one row from being assigned to another.
Every relation contains exact supporting source spans for both endpoints. Entity
IDs are local to a chunk and are not cross-document identity assertions. Fields
may reuse a surface value in different roles; preserve the role and context when
scoring. This is a starter reference schema, not an implementation of the Phase 2
ontology or extractor.

Each entity also records exact matches in the uncorrected parser output. An empty
`input_mentions` list is an upstream extraction miss or difference; it does not
authorize inserting the reference value into the extracted input. Component
evaluation can use source text. End-to-end evaluation must retain these parser
misses as errors and use only evidence actually present in parser output.

## Facts that require context

Keep Strata's `synthetic=true` flag, including deliberately invalid specimen
identifiers. Do not attempt to validate them as real national identifiers or
recover hidden information. Do not infer that similarly named people are the same
person. Join records only through explicit identifiers or perform an explicitly
named comparison without claiming shared identity.

MassMutual is a proposal, not an issued employee certificate. Preserve distinctions
between proposed terms, illustrations, stated guarantees, optional features and
underwriting questions. A health question is not a diagnosis. Dividend examples
are not promised payments. Record these distinctions in `fact_scope`.

FUNSD pages are non-insurance form controls. Their fields test recognition and
document understanding, not insurance relations. A blank field receives no value
entity. An explicit `None` is different from a blank. Unchecked boxes do not assert
the option, and missing quantities are not zero.

## Questions and evidence

Reference version 2 contains 68 questions: 28 development and 40 held-out test.
The 40 held-out questions satisfy the proposal's 40-60 test-question target;
development examples are additional. Across both partitions there are 42
single-page questions, 14 requiring distinct documents and 12 unanswerable cases.
Each question has an explicit page
context, split and source groups. Answer parts point to exact annotated source
spans. Report single-page, multi-document, synthetic insurance, real insurance and
non-insurance form results separately.

Multi-document questions must require at least one answer part from each named
document. Clean/scan twins of the same content do not count as two reasoning hops.
Where a policy or claim links documents, retain that explicit identifier.
Comparison questions do not imply entity identity. Multi-part answers are correct
only when all required parts are supported. Additional unsupported claims remain
errors even if the required values appear somewhere in the answer.

Unanswerable means the requested information is absent from the listed context,
not absent from every raw document. Reference answers are null, with an explicit
absence reason. A blank filing date cannot be replaced with the served date; a
payment amount does not establish a bank account; a denial does not establish a
settlement value. The expected system response is a supported abstention.

## Reproducibility and review

The frozen source-document split applies to both annotation sets. Preserve every
`split` and `group_id`; questions may reference several groups only within one
partition. Original templates remain shared across groups, so results do not prove
generalization to unseen template families or new insurance carriers.

`freeze.json` records source/reference hashes, the parser protocol, construction
time and benchmark hashes. These extraction/QA references were prepared after the
parser experiment and are intended for future extraction/retrieval evaluation.
They were not used to select parser settings. Do not silently rewrite a frozen
set after inspecting downstream predictions: record a version and change reason.

Version 2 appends 18 source-checked held-out questions without changing the
original 50 questions, the extraction annotations or source partitions. The prior
freeze, reference files and exact construction inputs are retained under
`versions/v1/`. Its reason and parent freeze hash appear in the new `freeze.json`.
The extension does not alter the previously sealed parser evaluation.

Template-assisted selectors are checked against already source-reviewed
transcripts. Validation checks offsets, evidence, counts, source hashes and split
consistency; it is not a new independent annotation. Optional second annotation
should be performed without seeing the first labels. Only then report agreement
on the overlapping subset; no Cohen kappa is currently available.

The separate scan-degradation experiment uses eight development PDF pages,
fixed transformations and the same source references. It never alters the
reserved-test parser/model settings or original documents.
