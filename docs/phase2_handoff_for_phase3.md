# Phase 2 → Phase 3 handoff: validated triplets

Written for Tyler (Phase 3, Neo4j). This answers `docs/phase3_input_contract.md`
on `tyler/phase3-kg`. The files are in `handoff/phase2/`, and the format is your contract
v0.1-proposed. Nothing you have built needs to change.

## Files

| File | Status |
| --- | --- |
| `handoff/phase2/triplets_validated.jsonl` | **Final.** The frozen regex + spaCy baseline over all 70 chunks: 457 records, 0 flagged by your `validate()`. Load this one. |
| `handoff/phase2/rejected_triplets.jsonl` | Validator rejections for the final file, with reasons (25 records). Do not load these. |
| `handoff/phase2/triplets_baseline_v0.jsonl` (+ `_rejected`) | The early copy published on 2026-11-25. Byte-identical to the final files (same SHA-256), kept so anything you already loaded stays valid. |
| `MANIFEST.json`, `SHA256SUMS` | Record counts and hashes. |

### Why the final file comes from the baseline

Rules beat the LLMs on development data for every dataset:

| Dataset (dev) | Baseline triplet F1 | Best LLM | Best hybrid |
| --- | ---: | ---: | ---: |
| Strata | **0.891** | Qwen 0.734 | baseline + Mistral 0.869 |
| MassMutual | **0.320** | Qwen 0.130 | baseline + Qwen 0.286 |
| FUNSD | 0.000 | 0.000 | 0.000 |

Mistral was significantly worse than the baseline on Strata development data (−0.27 F1,
Holm p = 0.039). The hybrid, which adds LLM triplets to slots the baseline left empty,
adds recall but loses more precision. The decision was frozen before the sealed test run.

On test, the best hybrid was 0.008 F1 above the baseline on Strata, which is not
significant (Holm p = 1.0), so the decision stands. Details are in `docs/phase2_report.md`.

### Changes since v0

None. Re-freezing the baseline after the code changes produced the same output:

| Change | Records |
| --- | ---: |
| Added | 0 |
| Removed | 0 |
| Changed | 0 |
| Total | 457 → 457, same `triplet_id`s |

Those code changes were:
- multi-span evidence support in the validator;
- an optional `provenance.additional_spans` field;
- the evaluator's two-pass matching fix.

The baseline never emits multi-span evidence, so `additional_spans` does not occur in this file.

Working copies are in `data/processed/extraction/<method>/` (not committed).
`handoff/phase2/` is the tracked copy.

## One record

This is a real record from `triplets_validated.jsonl`, with the source hash shortened:

```json
{"contract_version": "0.1-proposed", "triplet_id": "p2-1e280ed1eef03d3a",
 "subject": {"type": "Claim", "text": "C-1047", "kind": "entity",
             "identifier": {"scheme": "claim_number", "value": "C-1047"}},
 "predicate": "has_field", "field": "paid_to_date", "fact_scope": "document_statement",
 "object": {"type": "Money", "text": "€44,700.00", "kind": "value", "normalized": "€ 44700.00"},
 "provenance": {"document_id": "DOC-C-1047-ADJ", "page": 1, "chunk_id": "DOC-C-1047-ADJ:p1:c1",
                "supporting_text": "Paid to date €44,700.00", "start": 335, "end": 358,
                "evidence_match": "exact", "parse_method": "pdfplumber",
                "dataset": "strata", "split": "development", "group_id": "group-dc8899e3868ec4e5",
                "synthetic": true, "source_sha256": "d868363e31c4…",
                "source_path": "data/raw/strata/docs/claim/C-1047-adjuster-report.pdf"},
 "extraction": {"method": "baseline", "model": "regex_spacy/v0+spacy-3.8.18/en_core_web_sm-3.8.0", "confidence": 0.95},
 "validator": "passed",
 "dataset": "strata", "split": "development", "group_id": "group-dc8899e3868ec4e5", "synthetic": true}
```

This is the proposal's fact f = (h, r, t, π, c). `subject` is h; `predicate` + `field` is r;
`object` is t; `provenance` is π = (document, page, span); `extraction.confidence` is c.

Fields beyond your contract:
- `evidence_match`: `exact`, or `normalized` when the span only matched after Unicode/whitespace normalization. Offsets always index the original chunk text.
- `subject.scope_identifier` on Coverage endpoints (see Q3).
- `validator`.
- `dataset`, `split`, `group_id` and `synthetic` repeated at the top level.

`provenance.start`/`end` are offsets into the chunk `text`. The validator recomputes them;
they never come from a model. `text[start:end] == supporting_text` always holds.

## Vocabulary

Entity types are Phase 1's 14: Document, Policy, Claim, Person, Insurer, Organization, Product,
Coverage, Money, Date, Vehicle, Identifier, TextValue and Number. The predicates are:
- `has_field`, with `field` taken from the development field list in `config/ontology_insurance.json`
- `under_policy` (`field` = `policy_number`)
- `provides_coverage` (`field` = `coverage:<row>`)
- `limit` (`field` = `limit:<row>`)
- `deductible` (`field` = `coverage_deductible:<row>`)

FUNSD uses `has_field` with snake_case printed labels. See `config/ontology_mapping.md`.

## Answers to your questions

**1. Does the validator output look like your contract?**
Yes. It is your contract, plus the extra fields listed above. All 457 records
in `triplets_validated.jsonl` pass `src/kg/contract.py::validate` (checked against `tyler/phase3-kg`
at `17ac05b`). Your `build_plan` on it gives 50 documents, 395 entities, 371 facts, 457
evidence links and 0 flagged.

**2. Which types carry a printed identifier, and with which schemes?**
Only two types get one, and only when the printed value matches the ID pattern:
- `Claim` uses scheme `claim_number`, pattern `C-\d{4}`.
- `Policy` uses scheme `policy_number`, pattern `[A-Z]{2,3}-\d{7}`, for example `COM-`, `MOT-` or `HH-`.

These are the only cross-document merge keys. Phone numbers, emails, registrations and
endorsement codes are `Identifier`-typed values without an `identifier` block. They stay
document-local unless the team decides otherwise.

The data has no group, certificate or employee numbers: MassMutual is a proposal, not an
issued certificate.

Caveat: on OCR pages an ID can be misread. One dev scan prints `HOT-0000024` for
`MOT-0000024`. That still matches the pattern and would create a separate, wrong Policy
node, never a wrong merge. If you want to be strict, treat identifiers from
`parse_method == "tesseract"` that occur in only one document as suspect.

**3. Should coverage identity be scoped to the policy?**
Yes, I suggest scoping it to the policy. Each `Coverage` endpoint on a schedule or
declarations page carries `scope_identifier: {"scheme": "policy_number", "value": "<policy>"}`,
taken from the `provides_coverage` triplet on the same chunk. A suggested MERGE key is
(`Coverage`, `scope_identifier.value`, normalized row label). The same row label under two
policies must stay two nodes. Without a scope it stays per document, as you have it now.

**4. Do you emit normalized dates and amounts?**
- **Amounts:** yes. `object.normalized` holds currency + plain decimal, for example `€ 44700.00` or `$ 1380.00`.
- **Dates:** only when the month is written out (`May 1, 1985` becomes `1985-05-01`). Numeric dates
  like `05/11/95` or `24/07/2024` get no `normalized`. Strata uses day/month and MassMutual
  uses month/day, and the annotation guide forbids guessing the order. So two documents that
  print the same date differently stay separate values. That's the conservative choice.

**5. Can you mark `ambiguous` and `redacted`?**
- **Redacted:** masked, redacted or placeholder values (`XXX`, `***`, `###`, `[REDACTED]`,
  `<…>`, `____`) are rejected by the validator (`placeholder_or_masked`), so no accepted record is
  redacted. Keep your mask detection as a second safety net.
- **Ambiguous:** I don't emit `ambiguous` yet. Neither the regex baseline nor the LLMs give a
  reliable per-mention ambiguity signal, and I'd rather not invent one. `evidence_match: "normalized"`
  and `parse_method: "tesseract"` are the honest weak signals.

## Suggested MERGE keys

| Node | Key |
| --- | --- |
| Claim / Policy with `identifier` | (`type`, `identifier.scheme`, `identifier.value`), exactly as in your contract |
| Coverage | (`Coverage`, `scope_identifier.value`, normalized row text), or per document if there is no scope |
| Values (Money/Date/TextValue/Number) | your existing rule: subject + predicate + field + (`normalized` or text) |
| Everything else (Person, Insurer, Organization, Document, …) | per document. **Never merge on a name.** |

## Caveats

- **Synthetic vs real.** Strata (`synthetic: true`) is synthetic. MassMutual is one real public
  proposal: its facts are proposal terms and illustrations (`fact_scope`), not customer facts.
  FUNSD is a non-insurance control: its `has_field` edges describe forms, not insurance.
  Report and query these separately.
- **No linking by name.** "Danny Mahedy" appears on claims C-1005 and C-1008, under different
  policies. They are linked only if a printed claim or policy number links them.
- **Clean/scan twins.** Strata has native and scanned (`-SCAN`) versions of the same document,
  as separate `document_id`s in the same `group_id`. They produce repeated facts. That's correct,
  but it means two evidence links, not two independent sources.
- **Recall is limited.** The baseline does not extract free-text proposal statements or most
  FUNSD fields. At the frozen threshold, FUNSD has no accepted triplets.
- **Test-split chunks.** Records with `split: "test"` are extraction output on sealed test pages.
  They belong in the graph, but must not be used to tune anything.
