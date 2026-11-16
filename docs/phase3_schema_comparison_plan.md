# Phase 3 schema comparison: outline

Next step after the runnable slice (RQ3). Nothing in the "document-centric"
half is implemented yet; only the entity-centric query at the end has been run,
and only on the synthetic fixture.

## Loading the same records into both schemas

`contract.build_plan` already separates validation and identity from writing.
Both schemas are written from the same `LoadPlan`, so they see the same accepted
records and the same flagged records.

**Entity-centric** (built): entities are the main nodes; documents are evidence.

    (:Entity)<-[:SUBJECT]-(:Fact)-[:OBJECT]->(:Entity)
    (:Fact)-[:SUPPORTED_BY]->(:Evidence)-[:FROM_DOCUMENT]->(:Document)

**Document-centric** (to build): documents and chunks are the main nodes;
mentions live inside the chunk that printed them and are never merged.

    (:Document)-[:HAS_PAGE]->(:Page)-[:HAS_CHUNK]->(:Chunk)-[:MENTIONS]->(:Mention)
    (:Mention)-[:<PREDICATE> {supporting_text, method, confidence}]->(:Mention)

Work needed: a second writer (`load_document_centric`) that keys each mention
by evidence row instead of by entity key, plus Page/Chunk nodes from Phase 1's
`chunks.jsonl`. Neo4j Community has one user database, so the two graphs will
share it under separate label prefixes (`Ec…` / `Dc…`) rather than two databases.

## Metrics, defined the same way for both

| Metric | Definition | What I expect to differ |
| --- | --- | --- |
| Provenance completeness | Facts with at least one citation that resolves to document + page + supporting text, over all facts. Reported next to the input-side rate (accepted / received). | Should be 100% in both by construction; the check exists to catch loader bugs and partial records. |
| Duplicates | Nodes that share a type and normalized printed identifier but are separate nodes, over entity nodes. Same-name-no-identifier pairs are reported separately as *candidates*, never auto-merged. | High in document-centric (one mention per document), near zero in entity-centric. |
| Orphans | Nodes with no relationship, plus entities with no path to any Document. | Mentions without relations in document-centric; should be zero in entity-centric. |
| Conflicts | Same subject + predicate + field with more than one distinct value across documents. | Directly countable in entity-centric. In document-centric it needs a query-time join on identifier text, so some will be missed. |
| Questions answered | Share of Phase 1's multi-document development questions answerable by a graph query with correct citations. Test questions stay untouched until the final run. | The RQ3 result. |

Each metric is reported per dataset (`strata`, `massmutual`, fixture) and with
`synthetic` kept visible, never pooled.

## One cross-document query

"Which policy is claim X under, and what limit does that policy list for each
coverage? Cite every step."

Entity-centric, **run on the synthetic fixture** (not the team corpus):

```cypher
MATCH (c:Claim {identifier_value: $claim})-[u:UNDER_POLICY]->(p:Policy)
      -[pc:PROVIDES_COVERAGE]->(cov:Coverage)-[l:LIMIT]->(amount)
UNWIND [u.fact_key, pc.fact_key, l.fact_key] AS fact_key
MATCH (f:Fact {key: fact_key})-[:SUPPORTED_BY]->(ev:Evidence)-[:FROM_DOCUMENT]->(d:Document)
RETURN c.name, p.name, cov.name, amount.name,
       collect(DISTINCT {fact: f.predicate, document_id: d.document_id, page: ev.page,
                         supporting_text: ev.supporting_text}) AS citations
```

Fixture result for `SYN-C-9001`: policy `SYN-POL-7001`, coverage `Collision`,
limit `$25,000`, with four citations across three documents (FNOL p1 and
SETTLEMENT p2 for the claim-policy link, DEC p2 for coverage and limit).

Document-centric equivalent (**not run**): there is no shared Policy node, so
the claim document's policy mention has to be matched to the declarations
document's policy mention by comparing text:

```cypher
MATCH (c:Mention {type: 'Claim', text: $claim})-[:UNDER_POLICY]->(p1:Mention {type: 'Policy'})
MATCH (p2:Mention {type: 'Policy'})-[:PROVIDES_COVERAGE]->(cov:Mention)-[:LIMIT]->(amount:Mention)
WHERE toLower(p2.text) = toLower(p1.text)
...
```

What this is meant to show: the document-centric graph can answer it only by
redoing entity resolution inside every query, and it will join on any equal
string, including masked or ambiguous ones that the entity-centric loader
deliberately keeps apart.

## Open points before running on team data

- Clean/scan twins (`DOC-C-1047-FNOL` and `-FNOL-SCAN`) are two `document_id`s
  with the same content. They currently count as two supporting documents. I
  need a twin marker from Phase 1 so corroboration counts distinct sources.
- Conflict counting needs normalized values from Phase 2, or it will report
  format differences as conflicts.
- Which predicates are single-valued (one loss date per claim) has to come
  from the ontology; multi-valued ones (coverages per policy) are not conflicts.
