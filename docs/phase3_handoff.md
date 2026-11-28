# Phase 3 knowledge graph handoff

Prakruti’s final file contains 457 accepted triplets. The baseline and final files have identical bytes. On November 27, 2026 (Phoenix), Tyler’s Phase 3 code loaded the final file into a fresh, isolated Neo4j Community 5.26.33 instance. Read-only verification matched 1,273 nodes and 2,027 relationships, with zero discrepancies, untraceable facts or orphan nodes. The shared/demo database is still unverified.

| Measure | Corpus result |
| --- | ---: |
| Accepted / flagged by Phase 3 | 457 / 0 |
| Source documents / entities | 50 / 395 |
| Distinct facts / evidence | 371 / 457 |
| Identifier / document-local / value entities | 37 / 182 / 176 |
| Strata synthetic development / test records | 283 / 166 |
| MassMutual public proposal development records | 8 |
| FUNSD control records | 0 |

The [corpus report](../reports/phase3_corpus.json) records the isolated run and sample citations. The [earlier fixture report](../reports/phase3_FIXTURE_slice.json) covers 15 synthetic test inputs. Historic graph counts by label include 59 Document-labeled nodes on the corpus because nine entities also carry the ontology type Document. Count source documents using their document_id and exclude Entity nodes.

## Reproduce the input

Run from the repository root. The offline plan uses Python’s standard library. The 25 upstream rejections are outside the validated input.

```sh
git fetch origin phase2-extraction
triplets=$(mktemp)
git show afb9f28218200248063eff3037f8f41998fead4c:handoff/phase2/triplets_validated.jsonl > "$triplets"
shasum -a 256 "$triplets"
python3 scripts/kg_cli.py plan "$triplets"
```

Expected SHA-256 is `83057825ea345d5200377af78f3e9dc76886810b0bfd794cd081fa97a6c89fe6`.

## Verify a team database

Confirm the intended URI, database and owner with whoever provisioned the demo. Ask which branch or loader last wrote it, if known. The earlier localhost:7687 address was used for fixture tests. Configure NEO4J_URI, NEO4J_DATABASE, NEO4J_USER and NEO4J_PASSWORD locally. Prefer a read-only account for verification.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-kg.txt
.venv/bin/python scripts/kg_cli.py verify "$triplets" --report /tmp/phase3_verify.json
```

Verification uses read transactions and checks expected labels, stored properties, evidence keys, triplet IDs, subject/object links, shortcut edges and document citations. A historical import may omit the optional evidence_match property. A complete match exits zero. Missing paths and conflicts are listed in the JSON report. A connection failure leaves status unknown.

| Result | Action |
| --- | --- |
| complete | Record the report and skip import. |
| empty | On the confirmed target, run `load "$triplets"` with write credentials, then verify. |
| partial | Inspect missing nodes and edges. Use `load "$triplets" --reviewed-target` only after confirming compatible existing data. |
| unrecognized_or_unrelated | Identify schema and owner before deciding whether these graphs belong together. |
| conflict | Investigate the reported keys before any replay or migration. |

The loader creates constraints and indexes, sets document and evidence properties, and initializes entity properties on creation. Use an exclusive write window for a corpus import. Another writer could change the graph between preflight verification and the load transaction. Fixture integration tests require both NEO4J_URI and KG_TEST_DISPOSABLE=1. Run them only against an isolated test instance.

## Retrieval examples for Jayati

```sh
.venv/bin/python scripts/kg_cli.py cite C-1047 --predicate has_field --field paid_to_date --split development
.venv/bin/python scripts/kg_cli.py chunk DOC-C-1047-ADJ:p1:c1 --split development
```

Both commands ran against the isolated corpus. The first returns the printed paid-to-date value with source text and offsets. The second starts from the retrieved chunk and expands to facts with development citations. Split filtering applies to seed chunks and returned evidence. Document and group counts reflect only visible citations. Keep the 166 test rows out of development tuning.

Preserve source context when interpreting results. Strata is synthetic. MassMutual values describe a proposal or illustration under the recorded fact_scope. FUNSD yielded zero accepted facts. Clean/scan twins are distinct document IDs. Report the distinct group count alongside document counts. Group membership can encompass several documents and does not establish independent corroboration.
