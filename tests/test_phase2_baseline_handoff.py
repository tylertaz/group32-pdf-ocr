import unittest

from src.extraction import baseline_regex as B, handoff as H
from src.extraction.validator import validate_chunk

FNOL = ('Meridian Mutual Insurance SE\nFirst Notice of Loss (FNOL)\nClaim number C-2000\nPolicy number MOT-1234567\n'
        'Date of loss 01/02/2023\nCurrent reserve €1,250.00\nAssigned adjuster Ana Ruiz (liability)\n')
SCHEDULE = ('Coverage Schedule — Policy COM-7654321\nSchedule of Coverages\nCoverage Limit of insurance Deductible\n'
            'Building €2,000,000.00 €2,500.00\nThis document is synthetic.\n')
CHUNK = dict(chunk_id='D:p1:c1', document_id='D', page=1, dataset='strata', split='development', group_id='g',
             synthetic=True, method='pdfplumber', source_sha256='0' * 64, source_path='x.pdf')


class BaselineTest(unittest.TestCase):
    def test_claim_page(self):
        raw = B.extract({**CHUNK, 'text': FNOL})
        got = {(r['predicate'], r['field'], r['object']) for r in raw}
        self.assertIn(('under_policy', 'policy_number', 'MOT-1234567'), got)
        self.assertIn(('has_field', 'loss_date', '01/02/2023'), got)
        self.assertIn(('has_field', 'reserve_amount', '€1,250.00'), got)
        self.assertIn(('has_field', 'adjuster', 'Ana Ruiz'), got)
        self.assertIn(('has_field', 'insurer', 'Meridian Mutual Insurance SE'), got)
        self.assertTrue(all(r['subject'] == 'C-2000' for r in raw))

    def test_schedule_rows(self):
        raw = B.extract({**CHUNK, 'text': SCHEDULE})
        got = {(r['subject'], r['predicate'], r['field'], r['object']) for r in raw}
        self.assertIn(('COM-7654321', 'provides_coverage', 'coverage:Building', 'Building'), got)
        self.assertIn(('Building', 'limit', 'limit:Building', '€2,000,000.00'), got)
        self.assertIn(('Building', 'deductible', 'coverage_deductible:Building', '€2,500.00'), got)


class HandoffTest(unittest.TestCase):
    def test_record_carries_provenance_and_identifiers(self):
        chunk = {**CHUNK, 'text': SCHEDULE}
        onto = {'insurance': {'types': {t: '' for t in ('Policy', 'Coverage', 'Money')},
                              'predicates': __import__('src.extraction.ontology', fromlist=['x']).INSURANCE_PREDICATES,
                              'field_vocabulary': 'closed', 'fields': {}}}
        acc, rej = validate_chunk(B.extract(chunk), chunk, onto, 0.5)
        self.assertEqual(rej, [])
        cov = H.coverage_policies(acc)
        recs = [H.build_record(a, chunk, 'baseline', 'regex', policy_for_coverage=cov) for a in acc]
        limit = next(r for r in recs if r['predicate'] == 'limit')
        self.assertEqual(limit['subject']['scope_identifier'], {'scheme': 'policy_number', 'value': 'COM-7654321'})
        self.assertEqual(limit['object']['normalized'], '€ 2000000.00')
        prov = limit['provenance']
        self.assertEqual(SCHEDULE[prov['start']:prov['end']], prov['supporting_text'])
        for key in ('dataset', 'split', 'group_id', 'synthetic'):
            self.assertEqual(limit[key], chunk[key])
            self.assertEqual(prov[key], chunk[key])
        pc = next(r for r in recs if r['predicate'] == 'provides_coverage')
        self.assertEqual(pc['subject']['identifier'], {'scheme': 'policy_number', 'value': 'COM-7654321'})

    def test_numeric_dates_are_not_normalised(self):
        self.assertNotIn('normalized', H.endpoint('05/11/95', 'Date'))
        self.assertEqual(H.endpoint('May 1, 1985', 'Date')['normalized'], '1985-05-01')


class AuditToolsTest(unittest.TestCase):
    def test_kappa(self):
        import importlib.util, pathlib
        spec = importlib.util.spec_from_file_location('ck', pathlib.Path(__file__).parents[1] / 'scripts' / 'cohen_kappa.py')
        ck = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ck)
        k, po = ck.kappa(['supported', 'supported', 'unsupported', 'inferable'], ['supported', 'unsupported', 'unsupported', 'inferable'])
        self.assertAlmostEqual(po, 0.75)
        # pe = (2*1 + 1*2 + 1*1)/16 = 5/16
        self.assertAlmostEqual(k, (0.75 - 5 / 16) / (1 - 5 / 16))


if __name__ == "__main__":
    unittest.main()
