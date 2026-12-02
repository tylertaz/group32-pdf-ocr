"""Identity and validation rules for Phase 3 loading. No database needed.

All data here is the SYNTHETIC fixture, not the team corpus.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.kg import contract  # noqa: E402

FIXTURE = ROOT / 'tests/fixtures/phase3_SYNTHETIC_triplets.jsonl'


def plan_of(records=None):
    return contract.build_plan(list(contract.read_jsonl(FIXTURE)) if records is None else records)


def record(**changes):
    base = dict(
        subject=dict(type='Claim', text='SYN-C-1', identifier=dict(scheme='claim_number', value='SYN-C-1')),
        predicate='under_policy',
        object=dict(type='Policy', text='SYN-P-1', identifier=dict(scheme='policy_number', value='SYN-P-1')),
        provenance=dict(document_id='FIXTURE-A', page=1, supporting_text='Claim SYN-C-1 Policy SYN-P-1'))
    base.update(changes)
    return base


class FixturePlan(unittest.TestCase):
    def setUp(self):
        self.plan = plan_of()

    def entities(self, **match):
        return [e for e in self.plan.entities.values() if all(e[k] == v for k, v in match.items())]

    def test_fixture_shape(self):
        self.assertEqual(self.plan.summary(), dict(
            records_seen=15, records_accepted=13, records_flagged=2,
            flagged_by_reason={'missing_provenance': 2},
            documents=4, entities=13,
            entities_by_identity_basis=dict(identifier=3, value=4, document_local=3, redacted=2, ambiguous=1),
            facts=11, evidence=13))

    def test_every_fixture_document_is_labelled_synthetic(self):
        for document in self.plan.documents.values():
            self.assertEqual(document['dataset'], 'synthetic-fixture')
            self.assertTrue(document['synthetic'])
            self.assertTrue(document['document_id'].startswith('FIXTURE-'))

    def test_identifier_merges_across_documents_and_keeps_both_citations(self):
        claim, = self.entities(type='Claim', identifier_value='SYN-C-9001')
        self.assertEqual(claim['surface_forms'], ['Claim No. syn-c-9001', 'SYN-C-9001'])
        fact, = [f for f in self.plan.facts.values()
                 if f['predicate'] == 'under_policy' and f['subject_key'] == claim['key']]
        cited = sorted((e['document_id'], e['page']) for e in self.plan.evidence.values()
                       if e['fact_key'] == fact['key'])
        self.assertEqual(cited, [('FIXTURE-C-9001-FNOL', 1), ('FIXTURE-C-9001-SETTLEMENT', 2)])

    def test_same_name_without_identifier_stays_per_document(self):
        people = self.entities(type='Person', name='Avery Example')
        self.assertEqual(len(people), 2)
        self.assertEqual({p['identity_basis'] for p in people}, {'document_local'})

    def test_redacted_values_never_merge(self):
        masked = self.entities(name='XXX-XX-4321')
        self.assertEqual(len(masked), 2)
        self.assertEqual({m['identity_basis'] for m in masked}, {'redacted'})

    def test_ambiguous_identifier_is_not_merged_into_the_clean_one(self):
        ambiguous, = self.entities(identity_basis='ambiguous')
        self.assertEqual(ambiguous['name'], 'SYN-POL-70?1')
        self.assertIsNone(ambiguous['identifier_value'])
        self.assertEqual(len(self.entities(type='Policy')), 2)

    def test_method_and_confidence_are_kept_or_left_absent(self):
        by_id = {e['triplet_id']: e for e in self.plan.evidence.values()}
        self.assertEqual((by_id['fx-01']['method'], by_id['fx-01']['confidence']), ('llm', 0.94))
        self.assertEqual((by_id['fx-04']['method'], by_id['fx-04']['confidence']), ('regex', None))
        self.assertEqual((by_id['fx-13']['method'], by_id['fx-13']['confidence']), (None, None))
        # Same span, two extraction methods: one fact, two evidence rows.
        self.assertEqual(by_id['fx-03']['fact_key'], by_id['fx-04']['fact_key'])

    def test_missing_provenance_is_flagged_and_not_planned(self):
        flagged = {f['triplet_id']: f['reasons'] for f in self.plan.flagged}
        self.assertEqual(flagged, {
            'fx-14': ['missing_provenance:document_id,page,supporting_text'],
            'fx-15': ['missing_provenance:page,supporting_text']})
        self.assertFalse([e for e in self.plan.evidence.values() if e['triplet_id'] in flagged])

    def test_planning_twice_gives_identical_keys(self):
        again = plan_of()
        for name in ('documents', 'entities', 'facts', 'evidence'):
            self.assertEqual(getattr(self.plan, name), getattr(again, name))


class Validation(unittest.TestCase):
    def reasons(self, **changes):
        return contract.validate(record(**changes))

    def test_valid_record(self):
        self.assertEqual(self.reasons(), [])

    def test_bad_values(self):
        self.assertEqual(self.reasons(extraction=dict(confidence=1.5)), ['invalid_confidence'])
        self.assertEqual(self.reasons(extraction=dict(confidence=True)), ['invalid_confidence'])
        self.assertEqual(self.reasons(predicate='under policy'), ['invalid_predicate'])
        self.assertEqual(self.reasons(provenance=dict(document_id='D', page=0, supporting_text='x')),
                         ['invalid_page'])
        self.assertEqual(self.reasons(provenance=dict(document_id='D', page='3', supporting_text='x')),
                         ['invalid_page'])
        self.assertEqual(self.reasons(subject=dict(type='Money', text='$5')), ['subject_is_value'])
        self.assertEqual(self.reasons(object=dict(type='Bad Type', text='x')), ['invalid_object_type'])

    def test_unparsable_line_is_flagged(self):
        plan = plan_of([None, record()])
        self.assertEqual(plan.flagged, [dict(record_index=0, triplet_id=None, reasons=['not_an_object'])])
        self.assertEqual(plan.records_accepted, 1)

    def test_conflicting_values_are_distinct_facts_about_one_subject(self):
        dates = [record(predicate='has_field', field='loss_date', object=dict(type='Date', text=text),
                        provenance=dict(document_id=doc, page=1, supporting_text=text))
                 for doc, text in (('FIXTURE-A', '01/15/2026'), ('FIXTURE-B', '01/17/2026'))]
        plan = plan_of(dates)
        self.assertEqual(len(plan.facts), 2)
        self.assertEqual(len({f['subject_key'] for f in plan.facts.values()}), 1)

    def test_values_are_not_shared_between_subjects(self):
        def limit(claim):
            return record(subject=dict(type='Claim', text=claim, identifier=dict(scheme='claim_number', value=claim)),
                          predicate='has_field', field='reserve', object=dict(type='Money', text='$25,000'))
        plan = plan_of([limit('SYN-C-1'), limit('SYN-C-2')])
        self.assertEqual(len([e for e in plan.entities.values() if e['type'] == 'Money']), 2)

    def test_mask_detection(self):
        for text in ('XXX-XX-1234', '***-**-1234', '[REDACTED]', '###-##-0000'):
            self.assertTrue(contract.is_masked(text), text)
        for text in ('SYN-POL-7001', 'Avery Example', 'MAX-10', '$25,000'):
            self.assertFalse(contract.is_masked(text), text)


if __name__ == '__main__':
    unittest.main()
