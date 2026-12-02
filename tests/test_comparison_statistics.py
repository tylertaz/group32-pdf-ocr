import unittest
from src.comparison_statistics import compare_grouped,holm_adjust


class StatisticsTests(unittest.TestCase):
    def references(self):
        return [dict(document_id=str(i),page=1,group_id='g'+str(i//2),split='development',text='one two three') for i in range(6)]

    def predictions(self,records,text):
        return {(r['document_id'],1):dict(text=text,split=r['split'],group_id=r['group_id']) for r in records}

    def test_equal_methods_have_zero_paired_interval(self):
        refs=self.references();pages=self.predictions(refs,'one two three')
        r=compare_grouped(refs,dict(a=pages,b=pages),str.strip,samples=200)
        self.assertEqual(r['source_groups'],3)
        for metric in ['cer','wer']:
            pair=r['paired_comparisons'][0][metric]
            self.assertEqual(pair['paired_cluster_bootstrap_ci95'],[0.,0.])
            self.assertEqual(pair['wilcoxon_p_holm'],1.)

    def test_improvement_has_negative_delta_and_paired_interval(self):
        refs=self.references()
        r=compare_grouped(refs,dict(a=self.predictions(refs,'one two'),b=self.predictions(refs,'one two three')),str.strip,samples=200)
        pair=r['paired_comparisons'][0]['wer']
        self.assertAlmostEqual(pair['corpus_delta'],-1/3)
        self.assertLess(pair['paired_cluster_bootstrap_ci95'][1],0)

    def test_split_or_group_mismatch_is_rejected(self):
        refs=self.references();pages=self.predictions(refs,'one two three')
        pages['0',1]['group_id']='wrong'
        with self.assertRaises(ValueError):compare_grouped(refs,dict(a=pages),str.strip,samples=200)
        refs[0]['split']='test'
        with self.assertRaises(ValueError):compare_grouped(refs,dict(a=pages),str.strip,samples=200)

    def test_holm_preserves_original_order_and_monotonic_bounds(self):
        self.assertEqual(holm_adjust([.01,.04,.03]),[.03,.06,.06])


if __name__=='__main__':unittest.main()
