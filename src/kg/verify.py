"""Read-only comparison of a LoadPlan with the entity-centric graph."""
from collections import Counter, defaultdict

from .loader import database


def expected_graph(plan):
    nodes, edges = {}, {}
    for label, rows in [('Document', plan.documents), ('Entity', plan.entities),
                        ('Fact', plan.facts), ('Evidence', plan.evidence)]:
        for key, row in rows.items():
            props = dict(row)
            if label == 'Fact':
                subject = ('Entity', props.pop('subject_key'))
                obj = ('Entity', props.pop('object_key'))
                edges[(('Fact', key), 'SUBJECT', subject, None)] = {}
                edges[(('Fact', key), 'OBJECT', obj, None)] = {}
                edges[(subject, row['predicate'].upper(), obj, key)] = {
                    k: row[k] for k in ('field', 'fact_scope')}
            if label == 'Evidence':
                fact = ('Fact', props.pop('fact_key'))
                doc = ('Document', props.pop('document_id'))
                edges[(fact, 'SUPPORTED_BY', ('Evidence', key), None)] = {}
                edges[(('Evidence', key), 'FROM_DOCUMENT', doc, None)] = {}
            nodes[(label, key)] = props
    return nodes, edges


def compare(tx, plan, *, fixture_reset=False):
    expected, edges = expected_graph(plan)
    missing, conflicts, by_id = [], [], {}
    observed = defaultdict(list)
    for label, key_property in [('Entity', 'key'), ('Document', 'document_id'),
                                ('Fact', 'key'), ('Evidence', 'key')]:
        keys = [key for kind, key in expected if kind == label]
        condition = f'n.{key_property} IN $keys'
        params = dict(keys=keys)
        if label == 'Evidence':
            condition += ' OR n.triplet_id IN $triplets'
            params['triplets'] = [e['triplet_id'] for e in plan.evidence.values() if e['triplet_id']]
        query = (f'MATCH (n:{label}) WHERE ({condition}) RETURN elementId(n) AS id, '
                 f'n.{key_property} AS key, labels(n) AS labels, properties(n) AS props')
        for record in tx.run(query, **params):
            identity = (label, record['key'])
            observed[identity].append(record)
            by_id[record['id']] = identity

    for identity, records in observed.items():
        if identity not in expected or len(records) != 1:
            conflicts.append(['unexpected or duplicate node', identity])
            continue
        record, = records
        props = record['props']
        problems = []
        for k, v in expected[identity].items():
            if k == 'evidence_match' and k not in props:
                continue  # Historical baseline loader omitted this optional metadata.
            if k == 'surface_forms' and set(v).issubset(props.get(k) or []):
                continue
            if props.get(k) != v:
                problems.append(k)
        if identity[0] == 'Entity' and props.get('type') not in record['labels']:
            problems.append('entity label')
        if identity[0] == 'Document' and 'Entity' in record['labels']:
            problems.append('source document label')
        if problems:
            conflicts.append(['node properties', identity, problems])
    missing.extend(['node', key] for key in expected.keys() - observed.keys())

    seen = Counter()
    statement = """
        MATCH (a)-[r]->(b)
        WHERE (a:Fact AND a.key IN $facts) OR (b:Fact AND b.key IN $facts)
           OR (a:Evidence AND a.key IN $evidence) OR (b:Evidence AND b.key IN $evidence)
           OR r.fact_key IN $facts
           OR (a:Entity AND b:Entity AND a.key IN $entities AND b.key IN $entities)
        RETURN elementId(a) AS a, elementId(b) AS b, type(r) AS rel, properties(r) AS props,
               EXISTS { MATCH (a)<-[:SUBJECT]-(other:Fact)-[:OBJECT]->(b)
                        WHERE other.key = r.fact_key AND toUpper(other.predicate) = type(r) } AS valid_shortcut
    """
    endpoints = {edge[:3] for edge in edges if edge[3] is not None}
    for record in tx.run(statement, facts=list(plan.facts), evidence=list(plan.evidence),
                         entities=list(plan.entities)):
        a, b = by_id.get(record['a']), by_id.get(record['b'])
        props = record['props']
        edge = (a, record['rel'], b, props.get('fact_key'))
        if a and b and a[0] == b[0] == 'Entity' and edge[3] not in plan.facts and not fixture_reset:
            if edge[:3] not in endpoints or record['valid_shortcut']:
                continue
        # A shared fact can acquire additional evidence from another batch.
        if not fixture_reset and edge[1] == 'SUPPORTED_BY' and a and b is None:
            continue
        seen[edge] += 1
        if edge not in edges or any(props.get(k) != v for k, v in edges[edge].items()):
            conflicts.append(['unexpected edge or properties', edge])
    for edge in edges:
        if not seen[edge]:
            missing.append(['edge', edge])
        elif seen[edge] > 1:
            conflicts.append(['duplicate edge', edge])

    total = tx.run('MATCH (n) RETURN count(n) AS n').single()['n']
    if fixture_reset:
        rels = tx.run('MATCH ()-[r]->() RETURN count(r) AS n').single()['n']
        if total != len(by_id) or rels != sum(seen.values()):
            conflicts.append(['database contains unrelated nodes or relationships'])
    if conflicts:
        status = 'conflict'
    elif not missing:
        status = 'complete'
    elif observed:
        status = 'partial'
    else:
        status = 'unrecognized_or_unrelated' if total else 'empty'
    return dict(status=status, expected_nodes=len(expected), expected_relationships=len(edges),
                missing=sorted(missing, key=str), conflicts=sorted(conflicts, key=str))


def verify(driver, plan):
    if not plan.records_accepted:
        raise ValueError('Verification requires at least one accepted record.')
    with driver.session(database=database(), default_access_mode='READ') as session:
        return session.execute_read(compare, plan)
