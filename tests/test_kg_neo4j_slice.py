"""Runnable slice against a real Neo4j: load the SYNTHETIC fixture, reload it, cite a fact.

Skipped unless NEO4J_URI is set. The test wipes the target database, and
refuses to do so if that database holds any non-fixture document.
"""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))
from src.kg import contract, loader, queries  # noqa: E402
import kg_cli  # noqa: E402

FIXTURE = ROOT / 'tests/fixtures/phase3_SYNTHETIC_triplets.jsonl'


@unittest.skipUnless(os.environ.get('NEO4J_URI'), 'NEO4J_URI not set; no Neo4j to test against')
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


if __name__ == '__main__':
    unittest.main()
