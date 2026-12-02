import unittest
from src.value_metrics import currency_retention


class ValueMetricTests(unittest.TestCase):
    def test_counts_are_matched_within_pages_and_duplicates_do_not_inflate_recall(self):
        result=currency_retention([('Premium €2,500.00; deductible €25.00','€2500 €2500 €99'),
                                   ('Benefit $100','$100.00')])
        self.assertEqual(result['expected_occurrences'],3)
        self.assertEqual(result['predicted_occurrences'],4)
        self.assertEqual(result['matched_occurrences'],2)
        self.assertAlmostEqual(result['recall'],2/3)
        self.assertEqual(result['precision'],.5)

    def test_a_value_on_the_wrong_page_gets_no_credit(self):
        result=currency_retention([('€10','€20'),('€20','€10')])
        self.assertEqual(result['matched_occurrences'],0)

    def test_latex_footnote_delimiters_are_not_currency_symbols(self):
        result=currency_retention([('2021 CASH DIVIDENDS PAID8\n2021 $182',
                                   '2021 CASH DIVIDENDS PAID$^{8}$\n2021 $182')])
        self.assertEqual(result['expected_occurrences'],1)
        self.assertEqual(result['predicted_occurrences'],1)
        self.assertEqual(result['matched_occurrences'],1)

    def test_currency_substitution_is_a_missing_value_and_an_extra_prediction(self):
        result=currency_retention([('Deductible €25.00','Deductible £25.00')])
        self.assertEqual(result['expected_occurrences'],1)
        self.assertEqual(result['predicted_occurrences'],1)
        self.assertEqual(result['matched_occurrences'],0)


if __name__=='__main__':
    unittest.main()
