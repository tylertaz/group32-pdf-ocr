"""Write a LoadPlan into Neo4j using the entity-centric schema.

    (:Entity:<Type> {key})<-[:SUBJECT]-(:Fact {key})-[:OBJECT]->(:Entity:<Type> {key})
    (:Fact)-[:SUPPORTED_BY]->(:Evidence {key})-[:FROM_DOCUMENT]->(:Document {document_id})
    (:Entity)-[:<PREDICATE> {fact_key}]->(:Entity)      shortcut edge for 1-2 hop expansion

A fact is one node no matter how many documents state it; each statement is
its own Evidence node. Every write is a MERGE on a deterministic key backed by
a uniqueness constraint, so reloading a batch changes nothing.
"""
import os
import re

from neo4j import GraphDatabase

_SAFE = re.compile(r'^[A-Za-z][A-Za-z0-9_]*$')

CONSTRAINTS = [
    'CREATE CONSTRAINT kg_document_id IF NOT EXISTS FOR (d:Document) REQUIRE d.document_id IS UNIQUE',
    'CREATE CONSTRAINT kg_entity_key IF NOT EXISTS FOR (e:Entity) REQUIRE e.key IS UNIQUE',
    'CREATE CONSTRAINT kg_fact_key IF NOT EXISTS FOR (f:Fact) REQUIRE f.key IS UNIQUE',
    'CREATE CONSTRAINT kg_evidence_key IF NOT EXISTS FOR (ev:Evidence) REQUIRE ev.key IS UNIQUE',
    'CREATE INDEX kg_evidence_chunk IF NOT EXISTS FOR (ev:Evidence) ON (ev.chunk_id)',
    'CREATE INDEX kg_entity_identifier IF NOT EXISTS FOR (e:Entity) ON (e.identifier_value)',
]


def connect(uri=None, user=None, password=None):
    """Driver from arguments or NEO4J_URI / NEO4J_USER / NEO4J_PASSWORD."""
    uri = uri or os.environ.get('NEO4J_URI')
    if not uri:
        raise RuntimeError('Set NEO4J_URI (and NEO4J_USER / NEO4J_PASSWORD), e.g. bolt://localhost:7687')
    user = user or os.environ.get('NEO4J_USER', 'neo4j')
    password = password or os.environ.get('NEO4J_PASSWORD')
    auth = (user, password) if password else None
    # UNRECOGNIZED = "label/property does not exist yet" hints, expected on a new or sparse graph.
    return GraphDatabase.driver(uri, auth=auth, notifications_disabled_classifications=['UNRECOGNIZED'])


def database():
    return os.environ.get('NEO4J_DATABASE', 'neo4j')


def _identifier(name, upper=False):
    """Labels and relationship types cannot be parameters; allow only safe names."""
    if not _SAFE.match(name):
        raise ValueError(f'Unsafe label or relationship type: {name!r}')
    return name.upper() if upper else name


def _without_nulls(row, skip=()):
    return {k: v for k, v in row.items() if v is not None and k not in skip}


def ensure_schema(driver):
    for statement in CONSTRAINTS:
        driver.execute_query(statement, database_=database())


def _write(tx, plan):
    tx.run('UNWIND $rows AS row MERGE (d:Document {document_id: row.document_id}) SET d += row',
           rows=[_without_nulls(d) for d in plan.documents.values()])

    by_type = {}
    for entity in plan.entities.values():
        by_type.setdefault(entity['type'], []).append(entity)
    for kind, rows in by_type.items():
        tx.run(f'''
            UNWIND $rows AS row
            MERGE (e:Entity {{key: row.key}})
            ON CREATE SET e += row.props
            SET e:`{_identifier(kind)}`,
                e.surface_forms = [x IN coalesce(e.surface_forms, []) WHERE NOT x IN row.surface_forms]
                                  + row.surface_forms
            ''', rows=[dict(key=e['key'], surface_forms=e['surface_forms'],
                            props=_without_nulls(e, skip=('key', 'surface_forms'))) for e in rows])

    by_predicate = {}
    for fact in plan.facts.values():
        by_predicate.setdefault(fact['predicate'], []).append(fact)
    for predicate, rows in by_predicate.items():
        tx.run(f'''
            UNWIND $rows AS row
            MATCH (s:Entity {{key: row.subject_key}}), (o:Entity {{key: row.object_key}})
            MERGE (f:Fact {{key: row.key}})
            ON CREATE SET f += row.props
            MERGE (f)-[:SUBJECT]->(s)
            MERGE (f)-[:OBJECT]->(o)
            MERGE (s)-[r:`{_identifier(predicate, upper=True)}` {{fact_key: row.key}}]->(o)
            ON CREATE SET r.field = row.props.field, r.fact_scope = row.props.fact_scope
            ''', rows=[dict(key=f['key'], subject_key=f['subject_key'], object_key=f['object_key'],
                            props=_without_nulls(f, skip=('key', 'subject_key', 'object_key')))
                       for f in rows])

    tx.run('''
        UNWIND $rows AS row
        MATCH (f:Fact {key: row.fact_key}), (d:Document {document_id: row.document_id})
        MERGE (ev:Evidence {key: row.key})
        SET ev += row.props
        MERGE (f)-[:SUPPORTED_BY]->(ev)
        MERGE (ev)-[:FROM_DOCUMENT]->(d)
        ''', rows=[dict(key=e['key'], fact_key=e['fact_key'], document_id=e['document_id'],
                        props=_without_nulls(e, skip=('key', 'fact_key', 'document_id')))
                   for e in plan.evidence.values()])

    # Derived counts, recomputed from the graph so they stay correct across batches.
    tx.run('''
        UNWIND $keys AS key
        MATCH (f:Fact {key: key})-[:SUPPORTED_BY]->(ev:Evidence)-[:FROM_DOCUMENT]->(d:Document)
        WITH f, count(DISTINCT ev) AS evidence_count, count(DISTINCT d) AS document_count,
             max(ev.confidence) AS max_confidence
        SET f.evidence_count = evidence_count, f.document_count = document_count,
            f.max_confidence = max_confidence
        ''', keys=list(plan.facts))


def load(driver, plan):
    """Create constraints, then write the whole plan in one transaction."""
    ensure_schema(driver)
    with driver.session(database=database()) as session:
        session.execute_write(_write, plan)
    return plan.summary()
