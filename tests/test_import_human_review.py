import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from scripts.import_human_review import apply_submission
from scripts.prepare_human_review import FIELDS


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ReviewImportTests(unittest.TestCase):
    def fixture(self,root):
        split=root/'data/selection/splits.json';split.parent.mkdir(parents=True);split.write_text('{}')
        directory=root/'packet';directory.mkdir()
        for name in ['development','test']:(directory/name).mkdir()
        pages=[];rows=[];records=[]
        for index,partition in enumerate(['development','test']):
            source=root/f'source-{index}.bin';source.write_text('original source '+str(index))
            target=directory/partition/f'reference-{index}.txt';target.write_text('')
            p=dict(review_id=f'fixture-{index}',document_id=f'doc-{index}',page=1,split=partition,
                   source_path=source.name,source_sha256=sha(source),reference_path=str(target.relative_to(root)))
            pages.append(p)
            rows.append(dict(p,dataset='fixture',group_id=f'g{index}',reference_sha256=sha(target),
                prediction_draft='',status='needs_human_review',reference_kind='human_original_source_required',
                reviewer='',review_type='',reviewed_at_utc='',reading_order_checked='',tables_checked='',notes=''))
            records.append(dict(review_id=p['review_id'],source_sha256=p['source_sha256'],status='verified',
                review_type='human',human_attestation=True,reviewer='Human test fixture',source_checked=True,
                text='Test fixture transcript '+str(index),reviewed_at_utc='2026-11-05T12:00:00Z',
                reading_order_checked=True,tables_checked='not_applicable',unresolved_text=False))
        (directory/'packet.json').write_text(json.dumps(dict(packet_id='fixture',split_manifest_sha256=sha(split),pages=pages)))
        with (directory/'references.csv').open('w',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=FIELDS);writer.writeheader();writer.writerows(rows)
        return directory,dict(packet_id='fixture',records=records)

    def test_valid_human_submissions_write_hashes_and_keep_partitions_separate(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);directory,submission=self.fixture(root)
            submission['records'][1].update(status='needs_adjudication',unresolved_text=True)
            result=apply_submission(root,directory,submission,'input-hash')
            self.assertEqual(result['verified_records'],1)
            self.assertEqual(result['adjudication_records'],1)
            for split,status in [('development','verified'),('test','needs_adjudication')]:
                with (directory/split/'references.csv').open() as stream:
                    rows=list(csv.DictReader(stream))
                self.assertEqual(len(rows),1);self.assertEqual(rows[0]['status'],status)
                self.assertEqual(rows[0]['reference_sha256'],sha(root/rows[0]['reference_path']))
            self.assertEqual(len(json.loads((directory/'review_log.json').read_text())['events']),2)

    def test_later_invalid_record_prevents_partial_verification(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);directory,submission=self.fixture(root)
            submission['records'][1]['human_attestation']=False
            before=(directory/'references.csv').read_bytes()
            with self.assertRaises(ValueError):apply_submission(root,directory,submission,'input-hash')
            self.assertEqual((directory/'references.csv').read_bytes(),before)
            self.assertEqual((directory/'development/reference-0.txt').read_text(),'')

    def test_validate_only_does_not_change_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);directory,submission=self.fixture(root)
            before=(directory/'references.csv').read_bytes()
            result=apply_submission(root,directory,submission,'input-hash',validate_only=True)
            self.assertEqual(result['verified_records'],2)
            self.assertEqual((directory/'references.csv').read_bytes(),before)
            self.assertFalse((directory/'review_log.json').exists())

    def test_source_changes_are_rejected_before_any_reference_write(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);directory,submission=self.fixture(root)
            (root/'source-0.bin').write_text('changed source')
            with self.assertRaisesRegex(ValueError,'Source changed'):
                apply_submission(root,directory,submission,'input-hash')
            self.assertEqual((directory/'development/reference-0.txt').read_text(),'')


if __name__=='__main__':
    unittest.main()
