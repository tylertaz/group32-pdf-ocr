import copy
import unittest

from scripts.prepare_benchmarks import insurance
from src.benchmark_reference import Annotation,validate_annotation,validate_question


class ReferenceTests(unittest.TestCase):
    def record(self,document='claim-1',split='development',group='g1'):
        text='Claim C-42\nReserve €100.00\n'
        a=Annotation(dict(benchmark_chunk_id=document,document_id=document,split=split,group_id=group),
                     text,'Claim C-42\nReserve £100.00\n',r'C-42','Claim')
        a.field('reserve',r'Reserve (?P<value>€[\d.]+)','Money',required=True)
        return a.record

    def question(self,record):
        entity=record['entities'][1];relation=record['relations'][0]
        part=dict(chunk_id=record['benchmark_chunk_id'],entity_id=entity['entity_id'],field='reserve',
                  value=entity['text'],value_mentions=entity['mentions'],evidence=relation['evidence'])
        return dict(split=record['split'],group_ids=[record['group_id']],context_chunk_ids=[record['benchmark_chunk_id']],
                    kind='single_page',answerable=True,answer='reserve: €100.00',answer_parts=[part])

    def test_source_value_remains_missing_when_parser_misreads_currency(self):
        r=self.record()
        self.assertFalse(r['entities'][1]['observable_exactly_in_parser_output'])
        validate_annotation(r,['Claim','Money'],'Claim C-42\nReserve £100.00\n')
        bad=copy.deepcopy(r);bad['entities'][1]['mentions'][0]['start']+=1
        with self.assertRaises(ValueError):validate_annotation(bad,['Claim','Money'])

    def test_evidence_must_contain_both_relation_endpoints(self):
        r=self.record();r['relations'][0]['evidence']=r['entities'][0]['mentions']
        with self.assertRaises(ValueError):validate_annotation(r,['Claim','Money'])

    def test_question_cannot_cross_partitions(self):
        r=self.record();q=self.question(r);q['split']='test'
        with self.assertRaises(ValueError):validate_question(q,{r['benchmark_chunk_id']:r})

    def test_value_only_evidence_and_unsupported_answer_text_are_rejected(self):
        r=self.record();q=self.question(r);records={r['benchmark_chunk_id']:r}
        validate_question(q,records)
        q['answer_parts'][0]=copy.deepcopy(q['answer_parts'][0])
        q['answer_parts'][0]['evidence']=r['entities'][1]['mentions']
        with self.assertRaises(ValueError):validate_question(q,records)
        q=self.question(r);q['answer']+=' and the claimant is approved'
        with self.assertRaises(ValueError):validate_question(q,records)

    def test_negative_cannot_hide_a_known_value(self):
        r=self.record();q=self.question(r)
        q.update(answerable=False,answer=None,answer_parts=[],kind='unanswerable',
                 requested_missing_field='reserve',absence_reason='Field is absent')
        with self.assertRaises(ValueError):validate_question(q,{r['benchmark_chunk_id']:r})

    def test_clean_scan_twins_are_not_two_reasoning_hops(self):
        r=self.record();twin=self.record('claim-scan');q=self.question(r);second=self.question(twin)
        q.update(kind='multi_document',context_chunk_ids=['claim-1','claim-scan'])
        q['answer_parts']+=second['answer_parts'];q['answer']='reserve: €100.00; reserve: €100.00'
        with self.assertRaises(ValueError):validate_question(q,{'claim-1':r,'claim-scan':twin})

    def test_adjuster_report_heading_is_not_a_person(self):
        text=('Meridian Mutual Insurance SE\nAdjuster Report\nClaim number C-42\n'
              'Policy number COM-0000012\nAdjuster Jordan Example (liability)\n')
        a=Annotation(dict(document_id='DOC-C-42-ADJ'),text,text,r'C-42','Claim')
        insurance(a)
        adjuster=next(e for e in a.record['entities'] if e['role']=='adjuster')
        self.assertEqual(adjuster['text'],'Jordan Example')


if __name__=='__main__':unittest.main()
