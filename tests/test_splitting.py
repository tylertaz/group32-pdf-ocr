import unittest
from src.splitting import partition,audit_partition


def doc(name,entities=(),kind='fnol',dataset='strata',original='',sha=None,scanned_of=None):
    return dict(document_id=name,dataset=dataset,path=name+'.pdf',sha256=sha or name,
        document_type=kind,entity_ids=list(entities),original_split=original,scanned_of=scanned_of)


def exposure(*names):
    return dict(sha256=set(),paths=set(),document_ids=set(names))


class SplitTests(unittest.TestCase):
    def documents(self):
        return [doc('seen',['C-1','COM-1','PH-1']),doc('other-policy',['HH-2','PH-1']),
                doc('scan',['C-1'],scanned_of='seen')]+[
                    doc('independent-'+str(i),['PH-'+str(i)]) for i in range(2,7)]

    def test_exposed_claim_forces_related_policyholder_and_scan_to_development(self):
        docs=self.documents();seen=exposure('seen')
        rows=partition(docs,seen,'seed')
        lookup={d['document_id']:d for d in rows}
        for name in ['seen','other-policy','scan']:
            self.assertEqual(lookup[name]['split'],'development')
        self.assertEqual(len({lookup[n]['group_id'] for n in ['seen','other-policy','scan']}),1)
        self.assertEqual(audit_partition(docs,rows,seen)['previously_exposed_test_documents'],0)

    def test_aggregate_register_is_excluded_and_shared_staff_does_not_merge_cohorts(self):
        docs=[doc('a',['PH-1','COM-1','AG-1']),doc('b',['PH-2','COM-2','AG-1']),
              doc('register',['COM-1','COM-2'],kind='premium_register')]
        rows={d['document_id']:d for d in partition(docs,exposure(),'seed',.5)}
        self.assertEqual(rows['register']['split'],'excluded')
        self.assertNotEqual(rows['a']['group_id'],rows['b']['group_id'])
        self.assertNotEqual(rows['a']['split'],rows['b']['split'])

    def test_official_funsd_test_is_reserved_but_exact_training_duplicate_stays_development(self):
        docs=[doc('train',dataset='funsd',original='training_data',sha='same'),
              doc('duplicate-test',dataset='funsd',original='testing_data',sha='same'),
              doc('unseen-test',dataset='funsd',original='testing_data')]
        rows={d['document_id']:d for d in partition(docs,exposure(),'seed')}
        self.assertEqual(rows['duplicate-test']['split'],'development')
        self.assertEqual(rows['unseen-test']['split'],'test')

    def test_assignment_is_deterministic_and_audit_rejects_related_record_crossing(self):
        docs=self.documents();seen=exposure('seen')
        rows=partition(docs,seen,'seed')
        self.assertEqual(rows,partition(list(reversed(docs)),seen,'seed'))
        next(d for d in rows if d['document_id']=='other-policy')['split']='test'
        with self.assertRaisesRegex(ValueError,'crosses'):
            audit_partition(docs,rows,seen)

    def test_both_massmutual_examples_remain_one_development_case_study(self):
        rows=partition([doc('proposal',dataset='massmutual'),doc('application',dataset='massmutual')],exposure(),'seed')
        self.assertEqual({d['split'] for d in rows},{'development'})
        self.assertEqual(len({d['group_id'] for d in rows}),1)


if __name__=='__main__':
    unittest.main()
