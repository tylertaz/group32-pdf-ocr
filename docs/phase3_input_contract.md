# Phase 3 input contract (proposed, v0.1)

**Status: proposal from Tyler, not yet agreed with Prakruti.** As of 2026-11-16 the
repository has no Phase 2 branch, ontology file or sample triplets, so this is my
best guess at a format that needs the least extra work from the extractor. It
reuses Phase 1's chunk fields unchanged. If Phase 2 already emits something
different, send me a sample and I will adapt the loader to it instead.

Input is JSON Lines: one validated triplet per line, UTF-8.

## Fields

| Field | Required | Meaning |
| --- | --- | --- |
| `subject`, `object` | yes | Endpoints, see below. |
| `predicate` | yes | Relation name from the ontology (letters, digits, `_`). |
| `field` | no | Qualifier for field-style relations, e.g. `has_field` + `loss_date`. |
| `fact_scope` | no | Phase 1's scope label (`proposal`, `illustration_not_customer_fact`, ...). Facts with different scopes are kept apart. |
| `provenance.document_id` | yes | Phase 1 `document_id`. |
| `provenance.page` | yes | 1-based page number (integer). |
| `provenance.supporting_text` | yes | The exact span the validator matched in the chunk. |
| `provenance.chunk_id` | recommended | Phase 1 `chunk_id` (`<document_id>:p<page>:c<n>`). This is how retrieval hits reach the graph. |
| `provenance.start`, `.end` | no | Character offsets of the span in the page text. |
| `provenance.parse_method` | no | Phase 1 `method` (`pdfplumber` / `tesseract`). |
| `provenance.dataset`, `.split`, `.group_id`, `.synthetic`, `.source_sha256`, `.source_path` | recommended | Copied from the Phase 1 chunk. `synthetic` and `dataset` let results on Strata, MassMutual and fixtures be reported separately. |
| `extraction.method` | no | `regex`, `spacy`, `llm`, ... Stored when supplied. |
| `extraction.model` | no | Model name for LLM extraction. |
| `extraction.confidence` | no | Number in [0, 1]. Stored when supplied; never invented. |
| `triplet_id` | no | Your own id, echoed back in flag reports. |

Endpoint (`subject` / `object`):

| Field | Required | Meaning |
| --- | --- | --- |
| `type` | yes | Ontology type. |
| `text` | yes | The value exactly as printed. |
| `identifier` | no | `{"scheme": "policy_number", "value": "..."}`: an identifier printed in the document. The only thing that merges entities across documents. |
| `kind` | no | `entity` or `value`. Default: `Money`, `Date`, `Number`, `TextValue` are values. |
| `normalized` | no | Your normalized form of a value (ISO date, plain decimal). Used for matching when present; I do not normalize values myself. |
| `ambiguous` | no | `true` when the mention could not be resolved confidently (illegible character, two candidates). |
| `redacted` | no | `true` for masked content. Also detected from the text (`XXX`, `***`, `###`, `[REDACTED]`). |

## How identity is decided

| Case | Merge behaviour |
| --- | --- |
| Has `identifier`, not masked, not ambiguous | One node per (type, scheme, value) across all documents. Case and surrounding whitespace are ignored; hyphens and leading zeros are kept. |
| Value (`Money`, `Date`, ...) | One node per subject + predicate + field + value. Two documents giving the same loss date for one claim share a fact; different dates become two facts on the same claim, which is what the conflict check looks for. |
| No identifier | One node per document. The same name in two documents is **not** merged. |
| `ambiguous` | One node per mention. |
| Redacted / masked | One node per mention, never merged, even when the mask text is identical. |

## What gets flagged instead of loaded

A flagged record is left out of the graph and listed in the load report with
its `triplet_id` and reasons: `missing_provenance:<fields>`, `invalid_page`,
`invalid_confidence`, `invalid_predicate`, `invalid_<role>_type`,
`missing_<role>_text`, `invalid_<role>_identifier`, `subject_is_value`,
`not_an_object` (unparsable line).

The loader does not re-check that `supporting_text` occurs in the chunk; that is
the Phase 2 validator's job. Evaluation references and QA answers
(`data/reference/`) must never be sent through this format.

## Sample records (synthetic)

Full record:

```json
{"triplet_id": "fx-01",
 "subject": {"type": "Claim", "text": "SYN-C-9001",
             "identifier": {"scheme": "claim_number", "value": "SYN-C-9001"}},
 "predicate": "under_policy",
 "object": {"type": "Policy", "text": "SYN-POL-7001",
            "identifier": {"scheme": "policy_number", "value": "SYN-POL-7001"}},
 "provenance": {"document_id": "FIXTURE-C-9001-FNOL", "page": 1,
                "chunk_id": "FIXTURE-C-9001-FNOL:p1:c1",
                "supporting_text": "Claim Number: SYN-C-9001    Policy Number: SYN-POL-7001",
                "start": 42, "end": 96, "parse_method": "pdfplumber",
                "dataset": "synthetic-fixture", "split": "development",
                "group_id": "fixture-group-9001", "synthetic": true},
 "extraction": {"method": "llm", "model": "fixture-llm", "confidence": 0.94}}
```

Smallest record that loads:

```json
{"subject": {"type": "Policy", "text": "SYN-POL-7001",
             "identifier": {"scheme": "policy_number", "value": "SYN-POL-7001"}},
 "predicate": "has_field", "field": "effective_date",
 "object": {"type": "Date", "text": "03/01/2025"},
 "provenance": {"document_id": "FIXTURE-POL-7001-DEC", "page": 1,
                "supporting_text": "Policy Period: 03/01/2025 to 03/01/2026"}}
```

The full fixture (15 records, 2 deliberately broken) is
`tests/fixtures/phase3_SYNTHETIC_triplets.jsonl`. It uses Phase 1's starter
vocabulary (`config/reference_schema.json`) only because that is the vocabulary
in the repository today; the loader accepts any type and predicate names.

## Questions for Prakruti

1. Does your validator output already look like this? If not, a 10-line sample
   of the real thing is enough for me to switch.
2. Which entity types carry a printed identifier (policy, claim, group,
   certificate, employee numbers), and what are the scheme names?
3. Coverage rows have no identifier of their own. Should "Collision" under one
   policy be one coverage across that policy's documents (identity scoped to
   the policy) or stay per document as it is now?
4. Do you emit normalized dates and amounts? Without `normalized`, `01/15/2026`
   and `January 15, 2026` count as different values.
5. Can you mark `ambiguous` and `redacted`, or should I rely on mask detection?
