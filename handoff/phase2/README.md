# Phase 2 → Phase 3 handoff

Validated triplets extracted from the 70 Phase 1 chunks (parser text only).
Format: Tyler's Phase 3 input contract v0.1-proposed, plus Phase 2 extras.
Full documentation and answers to Tyler's questions: `docs/phase2_handoff_for_phase3.md`.

| File | What it is |
| --- | --- |
| `triplets_validated.jsonl` | **Final.** Best method on development data: the frozen regex + spaCy baseline (threshold 0.65). 457 records. |
| `rejected_triplets.jsonl` | What the validator rejected for the final file, with reasons. Do not load. |
| `triplets_baseline_v0.jsonl` | Early copy from 2026-11-25. Byte-identical to `triplets_validated.jsonl` (0 added, removed or changed). |
| `triplets_baseline_v0_rejected.jsonl` | Byte-identical to `rejected_triplets.jsonl`. |
| `MANIFEST.json`, `SHA256SUMS` | Record counts and SHA-256 of every file. Check with `shasum -a 256 -c SHA256SUMS`. |

All 457 records pass `src/kg/contract.py::validate` from `tyler/phase3-kg` at `17ac05b`
(0 flagged). Why the baseline and not an LLM: rules beat the LLMs on development data for every
dataset (see `docs/phase2_handoff_for_phase3.md`). Every record carries `dataset`, `split`, `group_id` and `synthetic`.

Caveats, in short:
- Strata is synthetic (`synthetic: true`), MassMutual is one real proposal (terms, not customer facts),
  and FUNSD is a non-insurance control. Keep them apart.
- Join across documents only on `identifier` (claim and policy numbers). Never join on names.
- Test-split chunks are included because the graph needs every page. That is extraction output, not scoring.
  Don't use the test-split triplets to tune anything.
