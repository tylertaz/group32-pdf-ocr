# Phase 2 → Phase 3 handoff

Validated triplets extracted from the 70 Phase 1 chunks (parser text only).
Format: Tyler's Phase 3 input contract v0.1-proposed, plus Phase 2 extras.
Full documentation and answers to Tyler's questions: `docs/phase2_handoff_for_phase3.md`.

| File | What it is |
| --- | --- |
| `triplets_baseline_v0.jsonl` | Regex + spaCy baseline, frozen 2026-11-25 (threshold 0.65). Use it to start loading now. |
| `triplets_baseline_v0_rejected.jsonl` | What the validator rejected from the baseline, with reasons. |
| `triplets_validated.jsonl` | Best frozen LLM method. **Not yet published**; same format as v0. |
| `rejected_triplets.jsonl` | Rejections for `triplets_validated.jsonl` (published with it). |
| `MANIFEST.json`, `SHA256SUMS` | Record counts and SHA-256 of every file. Check with `shasum -a 256 -c SHA256SUMS`. |

All 457 baseline records pass `src/kg/contract.py::validate` from `tyler/phase3-kg`
(0 flagged). Every record carries `dataset`, `split`, `group_id` and `synthetic`.

Caveats, in short:
- Strata is synthetic (`synthetic: true`), MassMutual is one real proposal (terms, not customer facts),
  and FUNSD is a non-insurance control. Keep them apart.
- Join across documents only on `identifier` (claim and policy numbers). Never join on names.
- Test-split chunks are included because the graph needs every page. That is extraction output, not scoring.
  Don't use the test-split triplets to tune anything.
