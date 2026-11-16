# Phase 3 knowledge graph: first slice and handoff

Tyler, 2026-11-16. Branch `tyler/phase3-kg`.

**Everything measured so far is on a 15-record synthetic fixture
(`dataset = synthetic-fixture`, document ids `FIXTURE-*`). There are no results
on the team corpus yet**, because no Phase 2 triplets exist in the repository.

## What works

Validated triplets (JSON Lines) are loaded into Neo4j, and one query returns a
fact with every document, page and supporting text that backs it.

| Check (fixture, Neo4j 5.26.33 local) | Result |
| --- | --- |
| Load 15 records | 13 loaded, 2 flagged; 41 nodes, 59 relationships |
| Load the same batch again | Every per-label and per-type count unchanged |
| Fact stated in two documents | One fact, two citations (FNOL p1, SETTLEMENT p2) |
| Record missing provenance | Flagged with reason, not in the graph; 0 untraceable facts |
| Extraction method and confidence | Stored when supplied, absent when not |
| Same printed identifier in two documents | One node |
| Same name, no identifier, two documents | Two nodes |
| Same masked value in two documents | Two nodes |
| Identifier flagged ambiguous | Own node, not merged with the clean identifier |

## Run it

```sh
python -m venv .venv
.venv/bin/python -m pip install -r requirements-kg.txt     # Windows: .venv\Scripts\python
export NEO4J_URI=bolt://localhost:7687 NEO4J_USER=neo4j NEO4J_PASSWORD=...
python scripts/kg_cli.py plan  tests/fixtures/phase3_SYNTHETIC_triplets.jsonl   # no database
python scripts/kg_cli.py load  tests/fixtures/phase3_SYNTHETIC_triplets.jsonl
python scripts/kg_cli.py cite  SYN-C-9001 --predicate under_policy
python -m unittest discover -s tests -p "test_kg_*.py" -v
```

`plan` and the 15 tests in `tests/test_kg_contract.py` need no database. The
other commands and the 7 tests in `tests/test_kg_neo4j_slice.py` need a running
Neo4j; those tests skip when `NEO4J_URI` is not set.

No Neo4j server is included in the repository. I used Neo4j Community 5.26.33
(the ZIP/TAR from neo4j.com/deployment-center, which needs Java 21): unpack it,
run `bin/neo4j-admin dbms set-initial-password <password>` once, then
`bin/neo4j console`. It listens on `localhost:7687` by default.

Tested only against that version with Python driver 6.4.1. The connection comes
from the environment, so a Docker or Aura instance should work the same way,
but that is untried. The integration test wipes its target database and refuses
if it finds non-fixture documents, so do not point it at a shared instance that
holds project data you have not labelled.

## For Prakruti (extraction)

`docs/phase3_input_contract.md` is my proposed input format and has five
questions for you. The short version of what I need per triplet:

- subject, predicate, object with ontology types and the text as printed;
- `document_id`, `page`, `supporting_text`, and the Phase 1 `chunk_id`;
- a printed **identifier** (scheme + value) wherever one exists, since that is
  the only thing I merge across documents;
- method and confidence if you have them.

If your validator already writes a different shape, send me ten real lines and
I will adapt the loader rather than ask you to change.

## For Jayati (retrieval)

Graph shape:

    (:Entity:<Type>)<-[:SUBJECT]-(:Fact)-[:OBJECT]->(:Entity:<Type>)
    (:Fact)-[:SUPPORTED_BY]->(:Evidence {page, supporting_text, chunk_id, method, confidence})
           -[:FROM_DOCUMENT]->(:Document {document_id, dataset, synthetic})
    (:Entity)-[:<PREDICATE> {fact_key}]->(:Entity)        direct edge for 1-2 hop expansion

Two entry points in `src/kg/queries.py`, both returning facts with a
`citations` list (`document_id`, `page`, `supporting_text`, `chunk_id`,
`extraction_method`, `confidence`, `dataset`, `synthetic`):

- `facts_about(driver, subject, predicate=None, field=None)`: start from an
  identifier such as a claim or policy number.
- `facts_for_chunk(driver, chunk_id)`: start from a chunk your BM25/vector
  search returned. This is the bridge for graph-aware expansion.

For multi-hop expansion follow the direct edges, then look up each edge's
`fact_key` to get citations (example in `docs/phase3_schema_comparison_plan.md`).

Things to know when answering from the graph:

- `Fact.document_count` counts distinct `document_id`s. Clean/scan twins of one
  document currently count as two.
- Entities with `identity_basis` of `document_local`, `ambiguous` or `redacted`
  are deliberately not merged. Two "Avery Example" nodes do not mean two people,
  and do not mean one.
- Conflicting values (two loss dates for one claim) are both kept, each with its
  own citation. Nothing picks a winner yet.

Tell me which other lookups you need (by entity type, by document, k-hop
neighbourhood with citations) and what return shape suits the answer prompt.

## Not done yet

- No team data loaded. Needs Phase 2 triplets, and Phase 1's `chunks.jsonl`
  (git-ignored, in the handoff ZIP) for Chunk nodes.
- Document-centric schema and the comparison metrics: outlined in
  `docs/phase3_schema_comparison_plan.md`, not built.
- No duplicate or conflict report yet; orphan and untraceable-fact checks exist.
- The team has not chosen a shared Neo4j instance for the demo.
- Based on `main`. Phase 1 is still on `aarav/data-inventory`; my files do not
  overlap with it. `.gitignore` here is an exact copy of the one on that branch,
  so the two merge without a conflict.
