"""Keep draft/provisional references out of human-gold accuracy results."""
import csv
import json
import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class EvaluationTests(unittest.TestCase):
    def human_fixture(self,root,partitions):
        output=root/'auto';output.mkdir()
        source=root/'source.txt';source.write_text('source bytes')
        reference=root/'reference.txt';reference.write_text('Policy number 42')
        source_sha=hashlib.sha256(source.read_bytes()).hexdigest()
        reference_sha=hashlib.sha256(reference.read_bytes()).hexdigest()
        pages=[dict(document_id=f'fixture-{i}',page=1,path=str(source),text='Policy number 42',
                    method='fixture',elapsed_seconds=0.,split=partition,sha256=source_sha)
               for i,partition in enumerate(partitions)]
        (output/'pages.jsonl').write_text(''.join(json.dumps(p)+'\n' for p in pages))
        rows=[dict(document_id=p['document_id'],page=1,dataset='fixture',split=p['split'],
                   reference_path=str(reference),status='verified',reviewer='Human fixture reviewer',
                   review_type='human',reviewed_at_utc='2026-11-05T12:00:00Z',reading_order_checked='yes',
                   source_path=str(source),source_sha256=source_sha,reference_sha256=reference_sha) for p in pages]
        path=root/'references.csv'
        with path.open('w',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
        return [sys.executable,'scripts/evaluate_parsing.py','--references',str(path),'--output-root',str(root)]

    def test_test_scope_is_explicit_and_mixed_partitions_cannot_be_pooled(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);command=self.human_fixture(root,['development','test'])
            result=subprocess.run(command,capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0);self.assertIn('use --split',result.stderr)
            subprocess.run(command+['--split','test'],check=True,capture_output=True)
            report=json.loads((root/'auto/evaluation.json').read_text())
            self.assertEqual(report['evaluation_scope'],'test');self.assertEqual(report['verified_pages'],1)
            self.assertEqual(report['out_of_split_references_skipped'],1)
            self.assertNotIn('All pilot pages',str(report['limitations']))

    def test_changed_human_transcript_hash_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);command=self.human_fixture(root,['development'])
            (root/'reference.txt').write_text('changed transcript')
            result=subprocess.run(command,capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0);self.assertIn('hash mismatch',result.stderr)
            self.assertFalse((root/'auto/evaluation.json').exists())

    def test_prediction_cannot_be_scored_under_a_different_reference_partition(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);command=self.human_fixture(root,['test'])
            path=root/'auto/pages.jsonl';page=json.loads(path.read_text());page['split']='development'
            path.write_text(json.dumps(page)+'\n')
            result=subprocess.run(command,capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0);self.assertIn('partition mismatch',result.stderr)

    def test_source_checked_policy_accepts_provisional_and_strict_human_mode_remains_optional(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = root/'auto'
            output.mkdir()
            (root/'reference.txt').write_text('Policy number 42')
            pages = [dict(document_id=f'fixture-{i}', page=1, path='fixture.pdf', text='Policy number 42',
                          method='fixture', elapsed_seconds=0.) for i in range(2)]
            (output/'pages.jsonl').write_text(''.join(json.dumps(p)+'\n' for p in pages))
            references = root/'references.csv'
            fields = ['document_id','page','dataset','split','reference_path','status','reviewer','reading_order_checked']
            with references.open('w',newline='') as file:
                writer=csv.DictWriter(file,fieldnames=fields)
                writer.writeheader()
                for index,status in enumerate(['provisional_review','needs_adjudication']):
                    writer.writerow(dict(document_id=f'fixture-{index}',page=1,dataset='fixture',split='development',
                        reference_path=str(root/'reference.txt'), status=status,
                        reviewer='Provisional fixture reviewer',reading_order_checked='yes'))
            command = [sys.executable, 'scripts/evaluate_parsing.py', '--references', str(references),
                       '--output-root', str(root)]
            subprocess.run(command+['--require-human-review'],check=True,capture_output=True)
            report=json.loads((output/'evaluation.json').read_text())
            self.assertEqual(report['scored_pages'],0)
            self.assertIsNone(report['mean_page_cer'])
            subprocess.run(command,check=True,capture_output=True)
            report=json.loads((output/'evaluation.json').read_text())
            self.assertEqual(report['scored_pages'],1)
            self.assertEqual(report['reference_policy'],'source_checked')
            subprocess.run(command+['--include-provisional'],check=True,capture_output=True)
            report=json.loads((output/'evaluation_provisional.json').read_text())
            self.assertEqual(report['scored_pages'],1)
            self.assertEqual(report['verified_pages'],0)
            self.assertEqual(report['provisional_review_pages'],1)
            self.assertEqual(report['status'],'preliminary_provisional_review')
            self.assertEqual(report['mean_page_cer'],0.)


if __name__ == '__main__':
    unittest.main()
