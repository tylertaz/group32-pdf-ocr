import unittest
from src.human_review import validate_record


class HumanReviewTests(unittest.TestCase):
    def fixture(self):
        expected=dict(review_id='test-001',source_sha256='source')
        record=dict(**expected,status='verified',review_type='human',human_attestation=True,
            reviewer='Human fixture reviewer',source_checked=True,text='Deductible €25',
            reviewed_at_utc='2026-11-05T12:00:00+00:00',reading_order_checked=True,
            tables_checked='not_applicable',unresolved_text=False,blank_page=False)
        return record,expected

    def test_verified_requires_human_attestation_and_all_checks(self):
        record,expected=self.fixture()
        self.assertEqual(validate_record(record,expected)['status'],'verified')
        for field,value in [('review_type','automated'),('human_attestation',False),('reviewer',''),
                            ('reading_order_checked',False),('tables_checked','pending'),
                            ('unresolved_text',True),('source_checked',False)]:
            with self.subTest(field=field),self.assertRaises(ValueError):
                validate_record(dict(record,**{field:value}),expected)

    def test_pending_is_not_promoted_and_ambiguous_text_stays_excluded(self):
        record,expected=self.fixture()
        self.assertIsNone(validate_record(dict(record,status='needs_human_review',human_attestation=False),expected))
        self.assertEqual(validate_record(dict(record,status='needs_adjudication',unresolved_text=True),expected)['status'],
                         'needs_adjudication')

    def test_identity_and_blank_page_decisions_are_explicit(self):
        record,expected=self.fixture()
        with self.assertRaises(ValueError):validate_record(dict(record,source_sha256='other'),expected)
        with self.assertRaises(ValueError):validate_record(dict(record,text=''),expected)
        self.assertEqual(validate_record(dict(record,text='',blank_page=True),expected)['text'],'')

    def test_provisional_drafts_can_be_saved_but_never_imported_as_human_reviews(self):
        record,expected=self.fixture()
        for status in ['provisional_review','needs_adjudication']:
            self.assertIsNone(validate_record(dict(record,status=status,review_type='provisional',human_attestation=False),expected))
        with self.assertRaisesRegex(ValueError,'cannot claim'):
            validate_record(dict(record,review_type='provisional'),expected)


if __name__=='__main__':
    unittest.main()
