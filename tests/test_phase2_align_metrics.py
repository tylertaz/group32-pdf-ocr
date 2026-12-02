import unittest

import numpy as np

from src.extraction import evaluate as E
from src.extraction.align import gold_by_chunk, match_counts, relaxed_key, strict_key
from src.extraction.common import money_value, norm_relaxed


def ref(chunk_id='X:p1:c1', group='g1', dataset='strata'):
    return {'linked_input_chunk_ids': [chunk_id], 'dataset': dataset, 'split': 'development', 'group_id': group,
            'entities': [
                {'entity_id': 'e0', 'type': 'Claim', 'text': 'C-1047', 'observable_exactly_in_parser_output': True},
                {'entity_id': 'e1', 'type': 'Money', 'text': '€44,700.00', 'observable_exactly_in_parser_output': True},
                {'entity_id': 'e2', 'type': 'Person', 'text': 'Ileana Antón-Andrés', 'observable_exactly_in_parser_output': False},
                {'entity_id': 'e3', 'type': 'Document', 'text': 'SUGGESTION FORM', 'observable_exactly_in_parser_output': False}],
            'relations': [
                {'subject': 'e0', 'predicate': 'has_field', 'object': 'e1', 'field': 'paid_to_date'},
                {'subject': 'e0', 'predicate': 'has_field', 'object': 'e2', 'field': 'adjuster'},
                {'subject': 'e3', 'predicate': 'has_field', 'object': 'e2', 'field': 'supervisor'}]}


def p(subject, field, obj, stype='Claim', otype='Money', predicate='has_field', in_ev=True):
    return {'subject': subject, 'subject_type': stype, 'predicate': predicate, 'field': field, 'object': obj,
            'object_type': otype, 'object_in_evidence': in_ev}


class NormalisationTest(unittest.TestCase):
    def test_money(self):
        self.assertEqual(money_value('€44,700.00'), '44700.00')
        self.assertEqual(money_value('(€2,500.00)'), '2500.00')
        self.assertEqual(money_value('$1,380'), '1380.00')
        self.assertEqual(money_value('2.500,00 €'), '2500.00')
        self.assertIsNone(money_value('24/07/2024'))
        self.assertEqual(norm_relaxed('€44,700.00'), norm_relaxed('$ 44700'))

    def test_relaxed_text(self):
        self.assertEqual(norm_relaxed('Ileana  Antón-Andrés'), norm_relaxed('ileana antón andrés'))
        self.assertNotEqual(norm_relaxed('Heana Antén-Andrés'), norm_relaxed('Ileana Antón-Andrés'))


class AlignmentTest(unittest.TestCase):
    def setUp(self):
        self.gold = gold_by_chunk([ref()])['X:p1:c1']

    def test_gold_links_by_chunk_and_flags_observability(self):
        self.assertEqual(len(self.gold['triplets']), 3)
        self.assertEqual([g['observable'] for g in self.gold['triplets']], [True, False, False])
        r = ref()
        r['entities'][2]['observable_exactly_in_parser_output'] = True
        g = gold_by_chunk([r])['X:p1:c1']['triplets']
        self.assertTrue(g[2]['observable'])  # Document anchor subject not visible, object visible

    def test_strict_vs_relaxed(self):
        preds = [p('C-1047', 'paid_to_date', '€44700.00')]
        self.assertEqual(match_counts(preds, self.gold['triplets'], 'strict')[0], 0)
        self.assertEqual(match_counts(preds, self.gold['triplets'], 'relaxed')[0], 1)
        self.assertNotEqual(strict_key(preds[0]), strict_key({**preds[0], 'object': '€44,700.00 '[:-1] + 'x'}))

    def test_document_anchor_matches_any_document_subject(self):
        preds = [p('SUGGESTI0N/S0LUTION FORM', 'supervisor', 'Ileana Antón-Andrés', stype='Document', otype='Person')]
        self.assertEqual(match_counts(preds, self.gold['triplets'], 'relaxed')[0], 1)
        self.assertEqual(match_counts(preds, self.gold['triplets'], 'strict')[0], 0)

    def test_heading_text_matches_even_with_non_document_type(self):
        preds = [p('SUGGESTION FORM', 'supervisor', 'Ileana Antón-Andrés', stype='Organization', otype='Person')]
        self.assertEqual(match_counts(preds, self.gold['triplets'], 'endpoint')[0], 1)
        self.assertEqual(match_counts(preds, self.gold['triplets'], 'relaxed')[0], 1)
        # no-anchor pass alone also matches, so this match is not anchor-dependent
        self.assertEqual(match_counts(preds, self.gold['triplets'], 'endpoint_noanchor')[0], 1)

    def test_field_must_match(self):
        preds = [p('C-1047', 'reserve_amount', '€44,700.00')]
        self.assertEqual(match_counts(preds, self.gold['triplets'], 'relaxed')[0], 0)
        self.assertEqual(match_counts(preds, self.gold['triplets'], 'endpoint')[0], 1)

    def test_coverage_row_parameter_relaxed(self):
        a = relaxed_key(p('Building', 'limit:Building', '€1', stype='Coverage', predicate='limit'))
        b = relaxed_key(p('building', 'limit:building ', '€1.00', stype='Coverage', predicate='limit'))
        self.assertEqual(a, b)

    def test_multiset_matching(self):
        preds = [p('C-1047', 'paid_to_date', '€44,700.00')] * 2
        tp, fp, fn, _ = match_counts(preds, self.gold['triplets'], 'strict')
        self.assertEqual((tp, fp, fn), (1, 1, 2))


class MetricsTest(unittest.TestCase):
    ONTO = {'insurance': {'predicates': {'has_field': {}}, 'field_vocabulary': 'closed',
                          'fields': {'paid_to_date': {'predicate': 'has_field'}, 'adjuster': {'predicate': 'has_field'}}},
            'form': {'predicates': {'has_field': {}}, 'field_vocabulary': 'open_snake_case_label', 'fields': {}}}

    def test_prf(self):
        self.assertEqual(E.prf(1, 1, 2)['f1'], round(2 / 5, 4))
        self.assertEqual(E.prf(0, 0, 0)['f1'], 0.0)

    def test_unsupported_prediction_cannot_score(self):
        sc = E.score({'X:p1:c1': [p('C-1047', 'paid_to_date', '€44,700.00', in_ev=False)]}, [ref()], self.ONTO)
        m = sc['by_dataset']['strata']
        self.assertEqual(m['relaxed']['tp'], 0)

    def test_ceiling_and_vocabulary(self):
        sc = E.score({'X:p1:c1': [p('C-1047', 'paid_to_date', '€44,700.00')]}, [ref()], self.ONTO)
        m = sc['by_dataset']['strata']
        self.assertEqual(m['relaxed']['recall'], round(1 / 3, 4))
        self.assertEqual(m['observable_only_recall'], 1.0)
        self.assertEqual(m['vocabulary_ceiling']['expressible'], 2)  # 'supervisor' not in closed vocab

    def test_bootstrap_identical_methods_zero_difference(self):
        refs = [ref('A:p1:c1', 'g1'), ref('B:p1:c1', 'g2'), ref('C:p1:c1', 'g3')]
        preds = {c: [p('C-1047', 'paid_to_date', '€44,700.00')] for c in ('A:p1:c1', 'B:p1:c1')}
        s1 = E.score(preds, refs, self.ONTO)
        s2 = E.score(preds, refs, self.ONTO)
        summary, group_f1 = E.bootstrap({'a': s1, 'b': s2}, 'strata', samples=200)
        self.assertEqual(summary['methods']['a'], summary['methods']['b'])
        tests = E.paired_tests(group_f1, [('a', 'b')], samples=200)
        self.assertEqual(tests[0]['wilcoxon_p'], 1.0)
        self.assertEqual(tests[0]['holm_p'], 1.0)

    def test_calibration(self):
        c = E.calibration([0.95, 0.95, 0.15], [1, 0, 0], bins=10)
        self.assertAlmostEqual(c['ece'], round((2 / 3) * 0.45 + (1 / 3) * 0.15, 4), places=4)
        self.assertEqual(sum(b['n'] for b in c['table']), 3)
        self.assertTrue(np.isfinite(c['ece']))


if __name__ == '__main__':
    unittest.main()
