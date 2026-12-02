"""Runnable slice against a real Neo4j: load the SYNTHETIC fixture, reload it, cite a fact.

Requires NEO4J_URI and KG_TEST_DISPOSABLE=1 for a dedicated fixture database.
"""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))
from src.kg import contract, loader, queries, verify  # noqa: E402
import kg_cli  # noqa: E402

FIXTURE = ROOT / 'tests/fixtures/phase3_SYNTHETIC_triplets.jsonl'


@unittest.skipUnless(os.environ.get('NEO4J_URI') and os.environ.get('KG_TEST_DISPOSABLE') == '1', 'requires NEO4J_URI and KG_TEST_DISPOSABLE=1')
class FixtureSlice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.driver = loader.connect()
        cls.driver.verify_connectivity()
        kg_cli.reset_fixture(cls.driver)
        cls.plan = contract.build_plan(contract.read_jsonl(FIXTURE))
        loader.load(cls.driver, cls.plan)
        cls.first = queries.counts(cls.driver)

    @classmethod
    def tearDownClass(cls):
        cls.driver.close()

    def test_1_counts_match_the_plan(self):
        self.assertEqual(self.first['node:Document'], 4)
        self.assertEqual(self.first['node:Entity'], 13)
        self.assertEqual(self.first['node:Fact'], 11)
        self.assertEqual(self.first['node:Evidence'], 13)
        self.assertEqual(self.first['nodes'], 41)
        self.assertEqual(self.first['relationships'], 59)

    def test_2_loading_the_same_batch_again_changes_no_count(self):
        loader.load(self.driver, contract.build_plan(contract.read_jsonl(FIXTURE)))
        self.assertEqual(queries.counts(self.driver), self.first)

    def test_3_one_fact_returns_document_page_and_supporting_text(self):
        fact, = queries.facts_about(self.driver, 'SYN-C-9001', predicate='under_policy')
        self.assertEqual((fact['subject']['name'], fact['object']['name']), ('SYN-C-9001', 'SYN-POL-7001'))
        self.assertEqual(fact['document_count'], 2)
        self.assertEqual(
            [(c['document_id'], c['page'], c['supporting_text'], c['extraction_method'], c['confidence'])
             for c in fact['citations']],
            [('FIXTURE-C-9001-FNOL', 1, 'Claim Number: SYN-C-9001    Policy Number: SYN-POL-7001', 'llm', 0.94),
             ('FIXTURE-C-9001-SETTLEMENT', 2, 'Re: Claim No. syn-c-9001, settled under Policy SYN-POL-7001',
              'regex', 1.0)])
        self.assertTrue(all(c['dataset'] == 'synthetic-fixture' and c['synthetic'] for c in fact['citations']))

    def test_4_missing_provenance_never_reaches_the_graph(self):
        self.assertEqual(sorted(f['triplet_id'] for f in self.plan.flagged), ['fx-14', 'fx-15'])
        records, _, _ = self.driver.execute_query(
            'MATCH (ev:Evidence) WHERE ev.triplet_id IN ["fx-14", "fx-15"] RETURN count(ev) AS n',
            database_=loader.database())
        self.assertEqual(records[0]['n'], 0)
        self.assertEqual(queries.untraceable_facts(self.driver), [])
        self.assertEqual(queries.orphan_nodes(self.driver), [])

    def test_5_ambiguous_and_redacted_stay_separate(self):
        records, _, _ = self.driver.execute_query(
            'MATCH (e:Entity) RETURN e.identity_basis AS basis, count(*) AS n', database_=loader.database())
        self.assertEqual({r['basis']: r['n'] for r in records},
                         dict(identifier=3, value=4, document_local=3, redacted=2, ambiguous=1))
        records, _, _ = self.driver.execute_query(
            'MATCH (p:Policy) RETURN p.name AS name, p.identity_basis AS basis ORDER BY name',
            database_=loader.database())
        self.assertEqual([(r['name'], r['basis']) for r in records],
                         [('SYN-POL-7001', 'identifier'), ('SYN-POL-70?1', 'ambiguous')])

    def test_6_optional_method_and_confidence(self):
        records, _, _ = self.driver.execute_query(
            'MATCH (ev:Evidence) WHERE ev.triplet_id IN ["fx-04", "fx-13"] '
            'RETURN ev.triplet_id AS id, ev.method AS method, ev.confidence AS confidence ORDER BY id',
            database_=loader.database())
        self.assertEqual([tuple(r.values()) for r in records], [('fx-04', 'regex', None), ('fx-13', None, None)])

    def test_7_chunk_lookup_bridges_retrieval_to_facts(self):
        facts = queries.facts_for_chunk(self.driver, 'FIXTURE-POL-7001-DEC:p2:c1')
        self.assertEqual(sorted(f['predicate'] for f in facts), ['limit', 'provides_coverage'])

    def test_verify_preserves_data_and_schema(self):
        def snapshot():
            schema = []
            for cmd in ('SHOW CONSTRAINTS', 'SHOW INDEXES'):
                rows, _, _ = self.driver.execute_query(cmd + ' YIELD name RETURN name ORDER BY name',
                                                       database_=loader.database())
                schema.extend(row['name'] for row in rows)
            return queries.counts(self.driver), schema
        before = snapshot()
        self.assertEqual(verify.verify(self.driver, self.plan)['status'], 'complete')
        self.assertEqual(snapshot(), before)

    def test_verify_detects_changed_duplicate_and_missing_paths(self):
        mutations = [
            ("MATCH (e:Evidence {triplet_id:'fx-13'}) SET e.confidence=0.7", 'conflict'),
            ("MATCH ()-[r:UNDER_POLICY]->() REMOVE r.fact_key", 'conflict'),
            ("MATCH (e:Evidence {triplet_id:'fx-01'}) SET e.page=99", 'conflict'),
            ("MATCH (e:Evidence {triplet_id:'fx-01'}) CREATE (:Evidence {triplet_id:e.triplet_id})", 'conflict'),
            ("MATCH (:Evidence {triplet_id:'fx-01'})-[r:FROM_DOCUMENT]->() DELETE r", 'partial'),
            ("MATCH (e:Entity) WITH e LIMIT 1 SET e.name='wrong'", 'conflict'),
        ]
        with self.driver.session(database=loader.database()) as session:
            for statement, status in mutations:
                with self.subTest(statement=statement), session.begin_transaction() as tx:
                    tx.run(statement).consume()
                    self.assertEqual(verify.compare(tx, self.plan)['status'], status)
                    tx.rollback()

    def test_empty_input_cannot_verify_a_graph(self):
        with self.assertRaisesRegex(ValueError, 'accepted'):
            verify.verify(self.driver, contract.build_plan([]))

    def test_reset_refuses_unknown_schema(self):
        self.driver.execute_query('CREATE (:UnknownFixtureGuardProbe)', database_=loader.database())
        try:
            with self.assertRaises(SystemExit):
                kg_cli.reset_fixture(self.driver)
            self.assertEqual(verify.verify(self.driver, self.plan)['status'], 'complete')
        finally:
            self.driver.execute_query('MATCH (p:UnknownFixtureGuardProbe) DELETE p', database_=loader.database())

    def test_split_filters_the_seed_and_expanded_citations(self):
        fact, = queries.facts_about(self.driver, 'SYN-C-9001', predicate='under_policy')
        sample = fact['citations'][0]
        self.driver.execute_query('MATCH (d:Document {document_id:$doc}) SET d.split="test"',
                                  doc=sample['document_id'], database_=loader.database())
        try:
            visible, = queries.facts_about(self.driver, 'SYN-C-9001', predicate='under_policy',
                                          split='development')
            self.assertEqual(visible['document_count'], 1)
            self.assertTrue(all(c['split'] == 'development' for c in visible['citations']))
            self.assertEqual(queries.facts_for_chunk(self.driver, sample['chunk_id'], split='development'), [])
        finally:
            self.driver.execute_query('MATCH (d:Document {document_id:$doc}) SET d.split=$split',
                                      doc=sample['document_id'], split=sample['split'], database_=loader.database())


if __name__ == '__main__':
    unittest.main()
