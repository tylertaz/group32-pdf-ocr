# Phase 1 handoff (input to Phase 2)

`phase1/` holds the unzipped Phase 1 sharing archive from Aarav. It is **not committed**
(`data/handoff/.gitignore`), following the Phase 1 rule that raw documents, reference
sets and answer keys stay out of Git.

| Item | Value |
| --- | --- |
| Archive | `group32-phase1-handoff.zip` (Phase 1, reference version 2) |
| Size | 4,794,042 bytes |
| SHA-256 | `205706b415c057070a4edf75cf1662d615acf0b05ea61b8872839b9b0bc0e6b7` |
| Members | 103 (102 hashed in `package_manifest.json` + the manifest) |
| Verification | all 102 member hashes matched on 2026-11-25; no missing or extra files |

To recreate: `unzip group32-phase1-handoff.zip -d data/handoff/phase1/`.

Phase 2 extraction reads only `phase1/ingestion/chunks.jsonl` (and `pages.jsonl`).
`phase1/evaluation/` is read only by the evaluator and the development-only ontology
builder; the test references are opened only by `scripts/run_phase2.py --split test --frozen`.
