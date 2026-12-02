import unittest

from src.extraction.hybrid import merge


def acc(subject, field, obj, stype='Claim', predicate='has_field'):
    return {'raw': {'subject': subject, 'subject_type': stype, 'predicate': predicate, 'field': field, 'object': obj,
                    'object_type': 'TextValue'}}


class HybridTest(unittest.TestCase):
    def test_llm_fills_only_empty_slots(self):
        base = {'c': ([acc('C-1', 'loss_date', '01/01/2024')], [])}
        llm = {'c': ([acc('c-1', 'loss_date', '02/01/2024'), acc('C-1', 'loss_cause', 'theft')], [{'reason': 'x'}])}
        merged, stats = merge(base, llm)
        objs = [(a['raw']['field'], a['raw']['object'], a['hybrid_source']) for a in merged['c'][0]]
        self.assertEqual(objs, [('loss_date', '01/01/2024', 'baseline'), ('loss_cause', 'theft', 'llm')])
        self.assertEqual(stats, {'from_baseline': 1, 'from_llm': 1, 'llm_skipped_slot_filled': 1})
        self.assertEqual(len(merged['c'][1]), 1)

    def test_document_anchor_slots_are_shared(self):
        base = {'c': ([acc('Heading A', 'product', 'X', stype='Document')], [])}
        llm = {'c': ([acc('Other heading', 'product', 'Y', stype='Document')], [])}
        merged, _ = merge(base, llm)
        self.assertEqual(len(merged['c'][0]), 1)


if __name__ == '__main__':
    unittest.main()
