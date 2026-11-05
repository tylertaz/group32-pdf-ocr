import unittest
from src.layout_metrics import reading_order,numeric_table_cells


class LayoutMetricTests(unittest.TestCase):
    def test_missing_anchors_are_not_reported_as_correct_order(self):
        missing=reading_order('Nothing recognizable',['Header','Body','Footer'])
        self.assertEqual(missing['matched_anchors'],0)
        self.assertIsNone(missing['inversion_rate']);self.assertTrue(missing['order_indeterminate'])
        swapped=reading_order('Footer Header Body',['Header','Body','Footer'])
        self.assertEqual(swapped['inverted_pairs'],2);self.assertEqual(swapped['compared_pairs'],3)

    def test_correct_numbers_in_the_wrong_row_or_column_get_no_credit(self):
        gold=[['Coverage','Limit','Deductible'],['Building','€100','€10'],['Contents','€200','€20']]
        wrong=[dict(cells=[['Coverage','Limit','Deductible'],['Building','€200','€20'],['Contents','€100','€10']])]
        self.assertEqual(numeric_table_cells(wrong,gold)['correct_numeric_cells'],0)
        correct=[dict(cells=[['Coverage','Deductible','Limit'],['Building','€10.00','€100'],['Contents','€20','€200.00']])]
        result=numeric_table_cells(correct,gold)
        self.assertEqual(result['correct_numeric_cells'],4)
        self.assertEqual(numeric_table_cells([],gold)['expected_numeric_cells'],4)


if __name__=='__main__':
    unittest.main()
