# Phase 2 proposal amendments

Replacement text for the proposal's Phase 2 parts: Section V-B, Section VI-A (b) and (c),
and Prakruti's row in Table IV. It describes what was actually built and measured. The
numbers are in `docs/phase2_report.md`; this text cites them rather than repeating them.

## Section V-B: entity and relation extraction

Extraction reads only the Phase 1 parser output (`ingestion/chunks.jsonl`, 70 page-bounded
chunks). It never sees corrected reference text, gold entities or QA answers.

**Ontology.** The draft group-life ontology (Table II) no longer fits the corpus. We use a
minimal ontology aligned with the Phase 1 reference schema: 14 entity types (Document, Policy,
Claim, Person, Insurer, Organization, Product, Coverage, Money, Date, Vehicle, Identifier,
TextValue, Number) and 5 predicates. The predicates are `has_field` with a field qualifier,
`under_policy`, `provides_coverage`, `limit` and `deductible`. The insurance ontology (Strata,
MassMutual) has a closed field vocabulary built from development references only, with
parameterized families for coverage rows, rating agencies and dividend-illustration years. A
separate form ontology for the FUNSD controls uses snake_case printed labels. The mapping from
Table II is documented in `config/ontology_mapping.md`.

**Classical baseline.** Regular expressions handle claim and policy numbers, dates, amounts,
registrations and labelled field lines. spaCy `en_core_web_sm` handles PERSON, ORG, DATE and
MONEY. Rules assemble the relations: the page's claim or policy number is the subject of each
labelled value, and schedule rows give `provides_coverage`, `limit` and `deductible`. The
baseline emits evidence spans and confidences, so the same validator and evaluator apply to it.

**LLM extraction.** Qwen 2.5 7B Instruct and Mistral 7B Instruct run locally through Ollama at
4-bit quantization (Q4_K_M), temperature 0, a fixed seed and JSON-schema output. Each triplet
carries an evidence span and a confidence score. There are three prompt modes:
- *Ontology-constrained (few-shot):* the ontology, the field vocabulary and three development few-shot examples.
  Two prompt versions were tried on development data. v2 asks for graded confidences and allows a list of
  1–3 verbatim evidence spans; it was written after the v1 runs showed stitched evidence and a constant 0.95
  confidence copied from the examples. v2 was the last prompt iteration. It did not beat v1 for either model,
  so v1 is each model's frozen ontology method.
- *Ontology-constrained zero-shot (ablation, Qwen):* the same ontology prompt with no examples.
- *Open-ended:* the same output shape, with no ontology and no examples.

Comparing open-ended with zero-shot isolates the effect of the ontology; comparing zero-shot
with few-shot isolates the effect of the examples.

Unparseable output gets one repair retry, and JSON failures are counted. All raw responses are
cached, with model digests, latency and token counts.

**Validator.** A triplet is accepted only if:
1. its JSON is valid;
2. its types, predicate and field belong to the ontology;
3. its confidence meets a threshold chosen on development data;
4. its evidence appears verbatim in the chunk, with offsets recomputed by the validator, and Unicode/whitespace normalization reported;
5. its subject and object strings appear in the chunk.

Masked and placeholder values and duplicates are rejected, and every rejection reason is recorded.

Evidence may be one span or a list of 1–3 spans, matching how the gold relations store
evidence. Each span must appear verbatim in the chunk, with its offsets recomputed, so this
does not loosen grounding. The rule applies to every method, and false-rejection rates are
reported under both the original single-span rule and the multi-span rule.

The confidence threshold is chosen on development data. If more than 80% of an LLM method's
confidences share one value, its threshold is set to 0, and the verbalized confidence is
reported as carrying no signal.

**Hybrid.** A hybrid method keeps every validated baseline triplet and adds validated LLM
triplets only for (subject, predicate, field) slots that the baseline left empty. It is built
from cached outputs and scored like every other method. The method that scores best on
development data after prompt v2 — LLM, baseline or hybrid — is frozen and handed to Phase 3.
That was the regex + spaCy baseline: rules beat the LLMs on development data for every dataset.

**Fine-tuning.** QLoRA fine-tuning was planned only if prompting stopped improving. It was not
performed: see the report for the hardware and data reasons.

## Section VI-A (b): extraction metrics

The evaluation set is the 65 Phase 1 reference chunks: 39 development and 26 test. The five
FUNSD pages without a reference are extracted like every other page, and their accepted
triplets are handed off to Phase 3, but they are not scored. Predictions are aligned to the
gold reference through `linked_input_chunk_ids` and matched by normalized string value, never
by offsets, because the gold offsets index corrected text.

We report entity and triplet precision, recall and F1:
- *Strict:* exact type and text.
- *Relaxed:* case, whitespace, punctuation and currency formatting are normalized. A Document anchor matches any anchor on the same page; the number of matches that depend on this rule is reported.

A triplet counts as correct only if its subject, predicate, field and object match and its
evidence span contains the object.

Open-ended mode invents its own relation and field names, so its triplet F1 is not reported.
Every method, open mode included, is scored like-for-like on two measures:
- *pair-level F1:* (subject value, object value), relaxed, ignoring predicate and field;
- *entity-value F1:* entity values, ignoring types.

Triplet F1 is reported for the baseline and the ontology modes only. These scoring rules were
fixed in `config/phase2_freeze.json` before any LLM result was inspected. Recall is also reported over the gold mentions observable
in the parser output (the "parser ceiling"; 93 reference entities are not observable) and
against a vocabulary ceiling (the gold relations expressible in the development-only
vocabulary).

Every metric is reported separately for Strata (synthetic), MassMutual (one real proposal,
development only) and FUNSD (non-insurance control), and never pooled. The three few-shot
chunks are excluded from development scoring for all methods. Test results are computed once,
after all prompts, thresholds and model settings were frozen in `config/phase2_freeze.json`.

## Section VI-A (c): hallucination control and statistics

"Unsupported" means not grounded in the chunk: the evidence, subject or object is absent from
the text. We report the unsupported-triplet rate before and after validation, and the
false-rejection rate (gold-matching triplets the validator rejected). For open-ended mode, the
"after validator" numbers apply the grounding checks only: valid JSON, confidence, evidence,
subject and object in the chunk, masks and duplicates. The ontology type, predicate and field
checks are skipped for it.

The automatic check can't judge whether a grounded triplet is actually right, so a manual
audit of 100 accepted triplets is prepared: stratified by dataset, fixed seed, labelled
supported, inferable or unsupported. A double annotation of 20% of development chunks is also
prepared, for Cohen's kappa. Both are pending team labels, and no agreement value is claimed.

Uncertainty follows Phase 1: 95% bootstrap intervals with 5,000 resamples of whole source
groups and identical draws across methods. Paired Wilcoxon signed-rank tests on group-level F1,
with Holm correction within each metric and dataset, cover these comparisons:
- baseline vs each LLM, and baseline vs each hybrid;
- Qwen vs Mistral;
- prompt v2 vs v1;
- open-ended vs zero-shot ontology (the ontology effect);
- zero-shot vs few-shot ontology (the few-shot effect).

Comparisons involving open-ended mode use pair-level F1. LLM confidences are checked with a
reliability table and ECE.

Success criterion (ii) asks whether validated LLM extraction improves relation F1 over regex +
spaCy without raising the unsupported-triplet rate. It is judged on the frozen test results,
separately for Strata and FUNSD. MassMutual has no test pages, so its result can only be a
development-only observation, and it is labelled as such. On the frozen test results the
criterion is not met: on Strata no LLM method beat the baseline significantly (the best hybrid
gained +0.008 F1, Holm p = 1.0), and on FUNSD every method scored 0. On MassMutual, as a
development-only observation, the baseline also led. Details are in `docs/phase2_report.md`.

## Table IV: Prakruti's row

| Member | Role | Deliverables |
| --- | --- | --- |
| Prakruti Chaitanya Dangi | Entity and relation extraction, Phase 2 | Minimal insurance and form ontologies with a documented mapping to the reference schema; regex + spaCy baseline; baseline ∪ LLM hybrid; Qwen 2.5 7B and Mistral 7B prompting (ontology-constrained few-shot in two prompt versions, zero-shot ablation, and open-ended) with evidence spans and confidences; grounding validator with rejection reasons; strict/relaxed entity and triplet evaluation with parser and vocabulary ceilings, grouped bootstrap CIs, Holm-corrected Wilcoxon tests and calibration; frozen test evaluation; human-audit and double-annotation tooling (labels pending); validated triplet handoff to Phase 3 and the Phase 2 write-up |
