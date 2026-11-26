import unittest

from src.extraction import ontology as O
from src.extraction.validator import contains, locate, validate_chunk

ONTO = {
    'insurance': {'types': {t: '' for t in ('Claim', 'Policy', 'Person', 'Money', 'Date', 'Coverage', 'Document', 'TextValue')},
                  'predicates': O.INSURANCE_PREDICATES, 'field_vocabulary': 'closed',
                  'fields': {'loss_date': {'predicate': 'has_field', 'range': ['Date']},
                             'insured_person': {'predicate': 'has_field', 'range': ['Person']},
                             'policy_number': {'predicate': 'under_policy', 'range': ['Policy']},
                             'rating:<agency>': {'predicate': 'has_field', 'range': ['TextValue']}}},
    'form': {'types': {t: '' for t in ('Document', 'Date', 'TextValue')}, 'predicates': O.FORM_PREDICATES,
             'field_vocabulary': 'open_snake_case_label', 'fields': {}},
}
TEXT = 'Claim number C-1047\nPolicy number COM-0000012\nDate of loss 24/07/2024\nInsured Tonino  Impastato\n'
CHUNK = {'text': TEXT, 'dataset': 'strata'}


def t(**kw):
    base = {'subject': 'C-1047', 'subject_type': 'Claim', 'predicate': 'has_field', 'field': 'loss_date',
            'object': '24/07/2024', 'object_type': 'Date', 'evidence': 'Date of loss 24/07/2024', 'confidence': 0.9}
    return base | kw


class ValidatorTest(unittest.TestCase):
    def check(self, raw, threshold=0.5, **kw):
        acc, rej = validate_chunk([raw], CHUNK, ONTO, threshold, **kw)
        return acc, rej

    def test_accepts_grounded_triplet_and_recomputes_offsets(self):
        acc, rej = self.check(t(start=0, end=3))
        self.assertEqual(rej, [])
        a = acc[0]
        self.assertEqual(TEXT[a['start']:a['end']], 'Date of loss 24/07/2024')
        self.assertEqual(a['evidence_match'], 'exact')
        self.assertTrue(a['object_in_evidence'])

    def test_normalised_evidence_maps_back_to_original_offsets(self):
        acc, _ = self.check(t(field='insured_person', object='Tonino Impastato', object_type='Person',
                              evidence='Insured Tonino Impastato'))
        a = acc[0]
        self.assertEqual(a['evidence_match'], 'normalized')
        self.assertEqual(TEXT[a['start']:a['end']], 'Insured Tonino  Impastato')

    def test_rejection_reasons_in_order(self):
        cases = {
            'type_not_in_ontology': t(object_type='Galaxy'),
            'predicate_not_in_ontology': t(predicate='owns'),
            'field_not_in_vocabulary': t(field='favourite_colour'),
            'low_confidence': t(confidence=0.1),
            'evidence_not_found': t(evidence='Date of loss 25/07/2024'),
            'subject_not_in_chunk': t(subject='C-9999'),
            'object_not_in_chunk': t(object='01/01/2020'),
            'placeholder_or_masked': t(object='XXXX', evidence='Date of loss 24/07/2024'),
        }
        for reason, raw in cases.items():
            with self.subTest(reason=reason):
                acc, rej = self.check(raw)
                self.assertEqual(acc, [])
                self.assertIn(reason, rej[0]['reasons'])
        _, rej = self.check(t(object='01/01/2020', evidence='nope', confidence=0.1))
        self.assertEqual(rej[0]['reasons'], ['low_confidence', 'evidence_not_found', 'object_not_in_chunk'])
        self.assertEqual(rej[0]['reason'], 'low_confidence')

    def test_invalid_json_and_missing_fields(self):
        _, rej = validate_chunk([], CHUNK, ONTO, 0.5, json_failed=True)
        self.assertEqual(rej[0]['reason'], 'invalid_json')
        _, rej = self.check({'subject': 'C-1047'})
        self.assertEqual(rej[0]['reason'], 'invalid_json')
        _, rej = self.check(t(confidence='high'))
        self.assertEqual(rej[0]['reason'], 'low_confidence')

    def test_duplicate(self):
        acc, rej = validate_chunk([t(), t(object=' 24/07/2024 ')], CHUNK, ONTO, 0.5)
        self.assertEqual(len(acc), 1)
        self.assertEqual(rej[0]['reason'], 'duplicate')

    def test_under_policy_field_and_families(self):
        acc, _ = self.check(t(predicate='under_policy', field='policy_number', object='COM-0000012', object_type='Policy',
                              evidence='Policy number COM-0000012'))
        self.assertEqual(len(acc), 1)
        _, rej = self.check(t(predicate='under_policy', field='policy', object='COM-0000012', object_type='Policy',
                              evidence='Policy number COM-0000012'))
        self.assertEqual(rej[0]['reason'], 'field_not_in_vocabulary')
        self.assertTrue(O.field_allowed(ONTO['insurance'], 'limit', 'limit:Building'))
        self.assertFalse(O.field_allowed(ONTO['insurance'], 'limit', 'coverage:Building'))
        self.assertTrue(O.field_allowed(ONTO['insurance'], 'has_field', 'rating:Fitch Ratings'))
        self.assertTrue(O.field_allowed(ONTO['form'], 'has_field', 'prepared_by'))
        self.assertFalse(O.field_allowed(ONTO['form'], 'has_field', 'Prepared By'))

    def test_grounding_only_skips_ontology_checks(self):
        acc, _ = self.check(t(predicate='occurred_on', subject_type='Event', field=''), grounding_only=True)
        self.assertEqual(len(acc), 1)

    def test_multi_span_evidence(self):
        raw = t(evidence=['Claim number C-1047', 'Date of loss 24/07/2024'])
        acc, rej = self.check(raw)
        self.assertEqual(rej, [])
        a = acc[0]
        self.assertEqual(len(a['spans']), 2)
        self.assertEqual(a['evidence_text'], 'Date of loss 24/07/2024')  # primary span = the one containing the object
        for sp in a['spans']:
            self.assertEqual(TEXT[sp['start']:sp['end']], sp['text'])
        _, rej = self.check(t(evidence=['Claim number C-1047', 'Date of loss 25/07/2024']))
        self.assertEqual(rej[0]['reason'], 'evidence_not_found')  # every span must be verbatim
        _, rej = self.check(t(evidence=['Claim number C-1047'] * 4))
        self.assertEqual(rej[0]['reason'], 'invalid_json')  # at most 3 spans
        _, rej = self.check(raw, multi_span=False)  # original single-span rule
        self.assertEqual(rej[0]['reason'], 'evidence_not_found')
        acc, _ = self.check(t(evidence=['Date of loss 24/07/2024']), multi_span=False)
        self.assertEqual(len(acc), 1)

    def test_locate_and_contains(self):
        self.assertIsNone(locate('', TEXT))
        self.assertEqual(locate('C-1047', TEXT)[:2], (13, 19))
        self.assertTrue(contains('Current reserve €0.00', '€0.00'))
        self.assertFalse(contains('Current reserve €10.00', '€0.00'))


if __name__ == '__main__':
    unittest.main()
