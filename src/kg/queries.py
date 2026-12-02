"""Read queries for retrieval (Phase 4) and for load checks."""
from .loader import database

_CITATIONS = '''
    MATCH (f)-[:SUPPORTED_BY]->(ev:Evidence)-[:FROM_DOCUMENT]->(d:Document)
    WHERE $split IS NULL OR d.split = $split
    WITH s, f, o, ev, d ORDER BY d.document_id, ev.page, ev.key
    RETURN f.key AS fact_key,
           {type: s.type, name: s.name, key: s.key, identity_basis: s.identity_basis} AS subject,
           f.predicate AS predicate, f.field AS field, f.fact_scope AS fact_scope,
           {type: o.type, name: o.name, key: o.key, identity_basis: o.identity_basis} AS object,
           count(DISTINCT d) AS document_count,
           count(DISTINCT d.group_id) AS group_count,
           collect({document_id: d.document_id, page: ev.page, supporting_text: ev.supporting_text,
                    chunk_id: ev.chunk_id, start: ev.start, end: ev.end, dataset: d.dataset,
                    synthetic: d.synthetic, split: d.split, group_id: d.group_id,
                    evidence_match: ev.evidence_match, parse_method: ev.parse_method, extraction_method: ev.method,
                    confidence: ev.confidence}) AS citations
    ORDER BY fact_key
'''

FACTS_ABOUT = '''
    MATCH (s:Entity)<-[:SUBJECT]-(f:Fact)-[:OBJECT]->(o:Entity)
    WHERE (s.identifier_value = $subject OR s.key = $subject)
      AND ($predicate IS NULL OR f.predicate = $predicate)
      AND ($field IS NULL OR f.field = $field)
''' + _CITATIONS

FACTS_FOR_CHUNK = '''
    MATCH (hit:Evidence {chunk_id: $chunk_id})<-[:SUPPORTED_BY]-(f:Fact)
    MATCH (hit)-[:FROM_DOCUMENT]->(source:Document)
    WHERE $split IS NULL OR source.split = $split
    WITH DISTINCT f
    MATCH (s:Entity)<-[:SUBJECT]-(f)-[:OBJECT]->(o:Entity)
''' + _CITATIONS

COUNTS = '''
    MATCH (n) UNWIND labels(n) AS label RETURN 'node:' + label AS what, count(*) AS n
    UNION ALL
    MATCH ()-[r]->() RETURN 'rel:' + type(r) AS what, count(*) AS n
'''

TOTALS = '''
    MATCH (n) WITH count(n) AS nodes
    OPTIONAL MATCH ()-[r]->()
    RETURN nodes, count(r) AS relationships
'''

# A fact is traceable when at least one citation has a document, page and text.
UNTRACEABLE_FACTS = '''
    MATCH (f:Fact)
    WHERE NOT EXISTS {
        MATCH (f)-[:SUPPORTED_BY]->(ev:Evidence)-[:FROM_DOCUMENT]->(:Document)
        WHERE ev.page IS NOT NULL AND ev.supporting_text IS NOT NULL }
    RETURN f.key AS fact_key ORDER BY fact_key
'''

ORPHAN_NODES = '''
    MATCH (n) WHERE NOT (n)--()
    RETURN labels(n) AS labels, coalesce(n.key, n.document_id) AS id ORDER BY id
'''


def _rows(driver, query, **parameters):
    records, _, _ = driver.execute_query(query, parameters, database_=database())
    return [record.data() for record in records]


def facts_about(driver, subject, predicate=None, field=None, split=None):
    """Facts whose subject has this identifier value (or entity key), each with all citations."""
    return _rows(driver, FACTS_ABOUT, subject=subject, predicate=predicate, field=field, split=split)


def facts_for_chunk(driver, chunk_id, split=None):
    """Facts that cite a Phase 1 chunk: the bridge from a retrieved chunk into the graph."""
    return _rows(driver, FACTS_FOR_CHUNK, chunk_id=chunk_id, split=split)


def counts(driver):
    """Per-label and per-relationship-type counts plus totals."""
    result = {row['what']: row['n'] for row in _rows(driver, COUNTS)}
    result.update(_rows(driver, TOTALS)[0])
    return dict(sorted(result.items()))


def untraceable_facts(driver):
    return [row['fact_key'] for row in _rows(driver, UNTRACEABLE_FACTS)]


def orphan_nodes(driver):
    return _rows(driver, ORPHAN_NODES)
