# Phase 2: entity and relation extraction

## Summary

Phase 2 turns the 70 Phase 1 parser chunks into evidence-grounded triplets for the
Phase 3 knowledge graph. We compared a regex + spaCy baseline with Qwen 2.5 7B and
Mistral 7B, prompted locally through Ollama in several modes, and with a hybrid that
adds LLM triplets to the baseline. All of them run through the same grounding
validator and the same evaluator.

**Rules beat the LLMs on development data for every dataset**, so the frozen baseline
is the method handed to Phase 3 (`handoff/phase2/triplets_validated.jsonl`). The
decision was made on development data and frozen before the sealed test split was
run. The test results did not change it.

On the sealed test split, success criterion (ii) is **not met** for any dataset:

- **Strata:** No LLM method improved relation F1 significantly over the baseline. The
  Qwen + baseline hybrid was 0.008 F1 higher, which is within noise: Holm p = 1.0.
- **FUNSD:** Every method scores 0.
- **MassMutual:** It has no test pages. On development data the baseline also leads.

The validator removed every unsupported triplet for every method on both splits. The "after" rate is 0 by construction, because the validator removes every ungrounded triplet. Grounding does not prove a triplet is correct; that will be measured by the 100-triplet human audit, which is pending.

## Scope and inputs

- **Input.** Extraction reads only the `text` field of `ingestion/chunks.jsonl`
  (70 chunks: 49 Strata, 6 MassMutual, 15 FUNSD; 40 development, 30 test).
  - Corrected reference text, gold entities and QA answers never reach an extractor, a prompt or the handoff.
  - The Phase 1 zip was verified against its SHA-256: 102 of 102 members match.
- **Scoring.** We score on the 65 chunks that have a Phase 1 reference.
  - The 5 FUNSD pages without a reference (1 development, 4 test) are extracted and
    handed off, but not scored.
  - The three few-shot chunks are excluded from development scoring for every method.
  - That leaves 36 scored development chunks and 26 scored test chunks.
- **Separate reporting.** Datasets are reported separately and never pooled:
  - Strata is synthetic;
  - MassMutual is one real proposal, development only;
  - FUNSD is a non-insurance control.

| Split | Dataset | Scored chunks | Source groups | Gold triplets | Observable in parser text | Expressible in the dev vocabulary |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| development | Strata | 26 | 9 | 268 | 235 | 268 (1.000) |
| development | MassMutual | 6 | 1 | 42 | 41 | 42 (1.000) |
| development | FUNSD | 4 | 4 | 18 | 1 | 18 (1.000) |
| test | Strata | 20 | 10 | 226 | 193 | 188 (0.832) |
| test | FUNSD | 6 | 6 | 35 | 6 | 35 (1.000) |

The field vocabulary was built from development references only. As a result, 38 of the
226 Strata test triplets (17%) use a field no method is allowed to emit. This vocabulary
ceiling is a property of the design, not a failure of a method.

## Ontology

The draft group-life ontology no longer fits the corpus. We use Phase 1's 14 entity
types and 5 predicates:
- `has_field` + field;
- `under_policy`;
- `provides_coverage` `coverage:<row>`;
- `limit` `limit:<row>`;
- `deductible` `coverage_deductible:<row>`.

The insurance ontology (Strata and MassMutual) has a closed development-only vocabulary
of 80 fields, with parameterized families for coverage rows, rating agencies and
dividend-illustration years. The form ontology (FUNSD) uses snake_case printed labels.
The mapping is in `config/ontology_mapping.md`.

## Methods

- **Baseline (`regex_spacy/v0`):**
  - regular expressions for claim and policy numbers, dates, amounts and `Label: value` lines;
  - spaCy 3.8.18 with `en_core_web_sm` 3.8.0 for PERSON, ORG, DATE and MONEY;
  - rules that attach each value to the page's claim or policy number, or to the page's Document anchor.

  It emits evidence spans and rule confidences. Its threshold, 0.65, was selected on
  development data.
- **LLMs:**
  - Models: `qwen2.5:7b-instruct` (digest `845dbda0ea48…`) and `mistral:7b-instruct`
    (`6577803aa9a0…`), both Q4_K_M, on Ollama 0.40.18.
  - Settings: temperature 0, seed 42, top_k 1, and JSON-schema output with one repair
    retry. Every raw response is cached by request hash.
  - Modes:
    - *Ontology few-shot (v1):* the ontology and field list, plus three development examples (none for FUNSD).
    - *Ontology few-shot (v2):* the last allowed prompt iteration. It asks for graded confidences and allows a list of 1–3 evidence spans.
    - *Ontology zero-shot (Qwen):* the v1 prompt with no examples.
    - *Open-ended:* the same output shape, with no ontology and no examples.
- **Hybrid:** every validated baseline triplet, plus validated LLM triplets for
  (subject, predicate, field) slots the baseline left empty on that chunk.
- **Validator:** a triplet is accepted only if:
  - its JSON is valid;
  - its type, predicate and field are in the ontology (open mode skips this check);
  - its confidence is at or above the threshold;
  - every evidence span appears verbatim in the chunk, with offsets recomputed;
  - its subject and object appear in the chunk;
  - it is not a mask, a placeholder or a duplicate.
- **Metrics:**
  - *Triplet F1:* relaxed and strict. Reported only for the baseline, the ontology modes and the hybrids.
  - *Pair F1:* (subject value, object value), ignoring predicate and field. Reported for every method, including open mode.
  - *Entity-value F1.*
  - *Ceilings:* the parser ceiling and the vocabulary ceiling.
  - *Unsupported-triplet rate*, before and after validation.
  - *False-rejection rate*, under the single-span and multi-span rules.

  A prediction is correct only if its evidence contains the object.
- **Statistics:**
  - 95% bootstrap intervals over whole source groups: 5,000 resamples with identical draws for every method.
  - Paired Wilcoxon tests on group-level F1, with Holm correction within each metric and dataset.
  - Calibration: a reliability table and ECE.
- **Scoring rules:** these were recorded in `config/phase2_freeze.json` before any LLM
  result was inspected. The four later amendments are dated and listed in the same
  file: multi-span evidence, the confidence rule, the hybrid and prompt v2.
- **Evaluator fix (2026-11-26):** relaxed and pair matching now use two passes,
  first with the Document-anchor key and then with the exact subject text.
  - Before the fix, one development count of anchor-dependent matches came out
    negative, which is impossible.
  - Every development number in this report comes from the fixed evaluator, and the
    evaluator files are hashed into every freeze entry.

## Development results and the freeze decision

These are Strata results; per-dataset tables for every method are in
`reports/phase2_development_tables.md`. There were 0 JSON failures for every method,
and the unsupported rate after validation was 0 for every method (0 by construction; see Hallucination control).

| Method | Pair F1 [95% CI] | Triplet F1 relaxed [95% CI] | P / R (relaxed) | Unsupported before → after | Mean latency (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| baseline | 0.891 [0.802, 0.948] | **0.891** [0.802, 0.948] | 0.931 / 0.855 | 0.000 → 0.000 | ~0 |
| hybrid+mistral-ontology | 0.869 [0.745, 0.946] | 0.869 [0.745, 0.946] | 0.872 / 0.866 | 0.108 → 0.000 | 53.5 |
| hybrid+qwen-ontology | 0.838 [0.742, 0.896] | 0.838 [0.742, 0.896] | 0.811 / 0.866 | 0.102 → 0.000 | 42.3 |
| qwen-ontology (v1) | 0.758 [0.591, 0.857] | 0.734 [0.574, 0.841] | 0.784 / 0.690 | 0.121 → 0.000 | 42.3 |
| qwen-ontologyv2 | 0.748 [0.587, 0.842] | 0.712 [0.551, 0.814] | — | 0.130 → 0.000 | 34.0 |
| mistral-ontology (v1) | 0.689 [0.520, 0.798] | 0.658 [0.450, 0.782] | 0.813 / 0.552 | 0.142 → 0.000 | 53.5 |
| mistral-ontologyv2 | 0.665 [0.514, 0.769] | 0.639 [0.456, 0.756] | — | 0.122 → 0.000 | 58.5 |
| qwen-ontozero | 0.044 [0.000, 0.158] | 0.035 [0.000, 0.120] | — | 0.130 → 0.000 | 29.2 |
| qwen-open | 0.000 | — | — | 0.140 → 0.000 | 30.5 |
| mistral-open | 0.008 [0.000, 0.025] | — | — | 0.084 → 0.000 | 36.8 |

MassMutual development triplet F1 (relaxed): baseline 0.320, best hybrid (Qwen v1)
0.286, Qwen v1 0.130, Mistral v1 0.035. FUNSD development: 0.000 for every method.

These are the Strata development paired tests (9 groups, Holm-corrected):

| Comparison | Metric | Mean group ΔF1 | Holm p |
| --- | --- | ---: | ---: |
| Mistral v1 − baseline | triplet | −0.271 | **0.039** |
| Qwen v1 − baseline | triplet | −0.183 | 0.625 |
| hybrid+Mistral v1 − baseline | triplet | −0.022 | 0.938 |
| hybrid+Qwen v1 − baseline | triplet | −0.045 | 0.625 |
| Qwen v2 − Qwen v1 | triplet | −0.020 | 0.750 |
| Mistral v2 − Mistral v1 | triplet | −0.009 | 0.938 |
| Qwen few-shot − zero-shot | triplet | +0.633 | **0.039** |
| Qwen zero-shot − open (ontology effect) | pair | +0.071 | 1.000 |

**Decision.** On development data, no LLM and no hybrid beat the baseline on any
dataset.
- **Mistral** is significantly worse: −0.27 triplet F1, Holm p = 0.039.
- **The hybrid** adds recall but loses more precision. Hybrid + Mistral raised Strata
  recall from 0.855 to 0.866, but precision fell from 0.931 to 0.872.
- **Prompt v2** did not improve on v1 for either model, so v1 is each model's frozen
  ontology method.

The baseline was therefore chosen as the method for Phase 3. Re-freezing it after the
code changes reproduced the published `triplets_baseline_v0.jsonl` exactly: 457 of 457
records, with 0 added, 0 removed and 0 changed.

These methods were frozen as test comparators on 2026-11-26:
- the baseline;
- Qwen and Mistral ontology v1;
- hybrid + Qwen v1 and hybrid + Mistral v1;
- the ablations Qwen zero-shot, Qwen open and Mistral open.

The sealed test split was then run once, at 2026-11-26T13:55-0700.

## Test results (sealed, frozen settings)

Full tables are in `reports/phase2_test_tables.md`, and the raw report is
`reports/phase2_test.json`. There were 0 JSON failures for every method, and the
unsupported rate after validation was 0 for every method (0 by construction; see Hallucination control).

### Strata (20 chunks, 10 source groups)

| Method | Pair F1 [95% CI] | Triplet F1 relaxed [95% CI] | Strict | P / R (relaxed) | Unsupported before → after | False rejections | Latency (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | 0.775 [0.600, 0.898] | 0.775 [0.600, 0.898] | 0.770 | 0.916 / 0.673 | 0.000 → 0.000 | 0.000 | ~0 |
| hybrid+qwen-ontology | 0.783 [0.598, 0.910] | **0.783** [0.598, 0.910] | 0.773 | 0.850 / 0.726 | 0.093 → 0.000 | 0.068 | 38.3 |
| hybrid+mistral-ontology | 0.766 [0.591, 0.894] | 0.766 [0.591, 0.894] | 0.761 | 0.833 / 0.708 | 0.111 → 0.000 | 0.086 | 48.3 |
| qwen-ontology | 0.780 [0.599, 0.912] | 0.744 [0.576, 0.881] | 0.739 | 0.870 / 0.650 | 0.103 → 0.000 | 0.075 | 38.3 |
| mistral-ontology | 0.598 [0.440, 0.744] | 0.587 [0.428, 0.739] | 0.587 | 0.785 / 0.469 | 0.139 → 0.000 | 0.118 | 48.3 |
| qwen-ontozero | 0.000 | 0.000 | 0.000 | 0.000 / 0.000 | 0.250 → 0.000 | 0.833 | 35.4 |
| qwen-open | 0.064 [0.000, 0.166] | — | — | — | 0.201 → 0.000 | — | 38.7 |
| mistral-open | 0.077 [0.000, 0.176] | — | — | — | 0.088 → 0.000 | — | 33.9 |

| Comparison (Strata test, 10 groups) | Metric | Mean group ΔF1 | Corpus ΔF1 95% CI | Holm p |
| --- | --- | ---: | ---: | ---: |
| Qwen v1 − baseline | triplet | −0.025 | [−0.103, +0.052] | 1.000 |
| Mistral v1 − baseline | triplet | −0.156 | [−0.292, −0.055] | 0.188 |
| Qwen v1 − Mistral v1 | triplet | +0.131 | [+0.095, +0.201] | **0.047** |
| Qwen few-shot − zero-shot | triplet | +0.687 | [+0.576, +0.881] | **0.047** |
| hybrid+Qwen v1 − baseline | triplet | +0.012 | [−0.034, +0.062] | 1.000 |
| hybrid+Mistral v1 − baseline | triplet | +0.001 | [−0.048, +0.049] | 1.000 |
| Qwen v1 − baseline | pair | +0.009 | [−0.040, +0.067] | 0.844 |
| Qwen zero-shot − open (ontology effect) | pair | −0.086 | [−0.166, +0.000] | 0.500 |

- **Mistral.** On test, Mistral is again clearly below the baseline: its bootstrap
  interval excludes 0, and the unadjusted Wilcoxon p is 0.047. After Holm correction
  it is not significant (p = 0.188).
- **Hybrid + Qwen.** It is numerically the best Strata test method, at +0.008 corpus
  F1. That margin is well within noise. It repeats the development pattern: more recall
  (0.673 → 0.726), less precision (0.916 → 0.850). Choosing it now would mean choosing
  on test results, so the frozen decision stands.
- **Qwen open, pair matches.** On test, Qwen open has 9 pair matches that rely on the
  Document-anchor rule. Every other method has 0 on Strata test.

### FUNSD (6 chunks, 6 source groups)

Every method has triplet F1 0.000. Pair F1 is at most 0.066 (the Qwen ontology modes),
against 0.000 for the baseline (Holm p = 1.0). Only 6 of the 35 gold triplets are
observable in the Tesseract text, and the baseline accepts no FUNSD triplets.

### Success criterion (ii)

Criterion (ii): validated LLM extraction improves relation F1 over regex + spaCy without
raising the unsupported-triplet rate.

| Dataset | Outcome | Evidence |
| --- | --- | --- |
| Strata (test) | **Not met** | The best LLM, Qwen v1, scores 0.744 against the baseline's 0.775 (Holm p = 1.0). The best hybrid gains +0.008 F1 (Holm p = 1.0), which is not significant. The unsupported rate after validation is 0 for every method; before validation it is 0.09–0.14 for LLM output and 0 for the baseline. |
| FUNSD (test) | **Not met** | Triplet F1 is 0 for every method. |
| MassMutual | **Not met (development-only observation)** | No test pages exist. On development data the baseline scores 0.320 against 0.130 for Qwen v1 and 0.286 for the best hybrid. |

## Findings

1. **Few-shot examples, not the ontology alone, drove LLM performance.**
   - Few-shot vs zero-shot Qwen: +0.63 triplet F1 on development (Holm p = 0.039) and
     +0.69 on test (Holm p = 0.047).
   - Zero-shot vs open (the ontology effect): not significant on either split.
   - Without examples, Qwen:
     - writes the subject as "Claim number C-1000" instead of the printed ID;
     - invents fields such as `date_of_loss`.

     The validator rejects those invented fields, so the few-shot examples are what teach the conventions.
2. **Verbalized confidence carried no signal, even when the prompt asked for graded
   values.**
   - On development data, every LLM run put 85–100% of its confidences on one value.
     Qwen v2 gave 0.9 to every triplet, although v2 explicitly asked for graded
     confidences. By the confidence rule, every LLM threshold is 0 (grounding only).
   - ECE for the ontology modes is 0.24–0.38 on development and 0.20–0.31 on test. In
     the reliability tables, nearly all mass falls in the 0.9–1.0 bin, whose accuracy is
     0.66–0.75.
   - ECE is about 0.99 for open and zero-shot modes. That mostly reflects their
     near-zero triplet correctness, not miscalibration in the usual sense.
3. **The models almost never used multi-span evidence.** The v2 schema allowed 1–3
   spans.
   - Qwen v2 used one span in all 386 development triplets.
   - Mistral v2 used two spans in 4 of 500.
   - So false-rejection rates are identical under the single-span and multi-span rules.

   The multi-span rule therefore neither helped nor hurt.
4. **MassMutual errors come from the choice of subject, not from field names.** On
   development data:
   - Qwen v1's entity-value F1 is 0.449, but its pair F1 is only 0.130. Skipping the
     ontology checks barely changes pair F1 (0.132).
   - So the models find the right values but attach the proposal terms to the insurer
     or product, not to the page heading (the Document anchor) that the reference uses.
     Mistral v1 shows the same pattern: pair F1 0.035, entity-value F1 0.233.
5. **Qwen is the stronger 7B model.** It beats Mistral on Strata test (+0.13 triplet F1,
   Holm p = 0.047) and is faster (38 s vs 48 s per chunk). Mistral loses more triplets to
   fields outside the vocabulary: on test, 67 `field_not_in_vocabulary` rejections against Qwen's 37.
6. **The baseline's limits are OCR and coverage, not hallucination.**
   - Across the Strata and FUNSD test chunks, 61 of the baseline's 109 missed gold
     triplets have OCR-damaged values. The other 48 were not extracted by any rule.
   - It produced no unsupported triplets before validation on any split.

## Hallucination control

"Unsupported" means the evidence, subject or object is not found in the chunk. The
validator brings the unsupported rate to 0 for every method on both splits. That 0 is by
construction, not a measured result: the validator removes every ungrounded triplet, so
nothing ungrounded can remain.

On Strata test, raw LLM output was 10–14% unsupported in ontology mode and 9–20% in open
mode. The price is false rejections: gold-matching triplets that the validator rejected.
On Strata test those were 7.5% for Qwen and 11.8% for Mistral, mostly invented field
names and evidence the models paraphrased.

Grounding is necessary but not sufficient. A triplet can quote a real span and still be
wrong, for example a correct value attached to the wrong field. Correctness of accepted
triplets will be measured by the 100-triplet human audit (next section), which is pending.

## Human audit and agreement (pending)

`scripts/make_audit_sheets.py` drew a stratified sample of 100 accepted triplets from
the final baseline output (seed 32; 95 Strata, 5 MassMutual, no FUNSD because the
baseline accepts none). It also prepared a double-annotation sheet covering 20% of
development chunks (8 chunks, 65 items).

Both are in `reports/audit/`, and both are **unlabelled**. `scripts/score_audit.py` and
`scripts/cohen_kappa.py` report "pending" until team members fill them. No audit rate or
kappa value is claimed here.

## LoRA / QLoRA fine-tuning

The plateau trigger fired: prompt v2 did not improve on v1 for either model (Qwen −0.020,
Mistral −0.009 triplet F1). QLoRA was still not run, for two reasons:

- There is no NVIDIA GPU. The work ran on an Apple-silicon Mac, and the standard QLoRA
  stack (bitsandbytes 4-bit) needs CUDA.
- The only labelled training data is the 39 development chunks. Training on them would
  leave nothing to choose epochs, rank or a threshold on without touching the sealed
  test split.

Future work: fine-tune with QLoRA on a CUDA machine, using more annotated Strata pages
as a training split separate from development.

## Limitations

- **Small samples.**
  - Strata has 9 development and 10 test source groups, so intervals are wide and
    Wilcoxon p-values have a floor of about 0.004.
  - MassMutual is one document with no test pages.
  - FUNSD is too OCR-damaged to score: 1 of 18 development and 6 of 35 test gold
    triplets are observable in the parser text.
- **Templates are shared** between splits, so the test split does not measure unseen-template generalization.
- **The vocabulary is development-only by design**, which caps Strata test recall at 0.832.
- **Recall drop from development to test (baseline 0.855 → 0.673 on Strata).** This is analysis
  of test results only; no method or setting was changed because of it.
  - On development data, the vocabulary ceiling is 1.000 by construction (268/268), because the
    vocabulary was built from those references. The parser ceiling is 235/268 (0.877).
  - On test, the vocabulary ceiling is 188/226 (0.832) and the parser ceiling is 193/226 (0.854).
    Only 167 of the 226 gold triplets (0.739) are both expressible and visible in the parser text.
  - The baseline matched 152 of 226 test triplets. Each of its 74 misses falls into exactly one
    of these groups, checked in this order:

    | Reason for the miss | Triplets | Share of gold |
    | --- | ---: | ---: |
    | Field not expressible in the dev-only vocabulary | 38 | 16.8% |
    | Field expressible, but the value is not visible in the parser text | 20 | 8.8% |
    | Genuinely missed (expressible and visible, no rule extracted it) | 16 | 7.1% |
    | **Total misses** | **74** | **32.7%** |

    Of the 38 non-expressible triplets, 12 are also not visible in the parser text.
  - So most of the drop comes from the design (test-only field names) and from OCR, not from the
    rules failing. On the 167 reachable test triplets, the baseline misses only 16.
- **Model scope.** Both LLMs are 7B, 4-bit models. Larger or differently quantized models were not tested.
- **The hybrid's fill-empty-slots rule** was fixed in advance and not tuned.

## Handoff to Phase 3

`handoff/phase2/triplets_validated.jsonl` comes from the frozen baseline over all 70
chunks:
- 457 records on 52 chunks: Strata 283 development and 166 test, MassMutual 8.
- The validator's rejections are in `rejected_triplets.jsonl` (25 records).
- It is byte-identical to `triplets_baseline_v0.jsonl`.

All 457 records pass Tyler's `src/kg/contract.py::validate`, from `tyler/phase3-kg` at
`17ac05b`. His `build_plan` gives 50 documents, 395 entities, 371 facts, 457 evidence
links and 0 flagged.

Format and merge-key details are in `docs/phase2_handoff_for_phase3.md`.

## Reproducing

```sh
.venv/bin/python scripts/run_phase2.py --split development
.venv/bin/python scripts/render_phase2_tables.py development > reports/phase2_development_tables.md
caffeinate -i .venv/bin/python scripts/run_phase2_llm.py --split test --frozen \
    --configs qwen:ontology,qwen:ontozero,qwen:open,mistral:ontology,mistral:open
.venv/bin/python scripts/run_phase2.py --split test --frozen
.venv/bin/python scripts/render_phase2_tables.py test > reports/phase2_test_tables.md
.venv/bin/python scripts/run_phase2.py --handoff baseline --name triplets_validated --rejected-name rejected_triplets
```

Cached raw responses reproduce every LLM number without calling the models again.
`config/phase2_freeze.json` holds:
- the prompt, code and evaluator hashes;
- the thresholds;
- the model digests;
- the timestamp of the test run.

After that timestamp, `freeze()` refuses any change to the frozen settings.
