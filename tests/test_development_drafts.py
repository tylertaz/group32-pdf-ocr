import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from scripts.populate_development_drafts import populate
from tests import test_import_human_review as import_fixtures


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_rows(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


class DevelopmentDraftTests(unittest.TestCase):
    def fixture(self,root):
        directory,_=import_fixtures.ReviewImportTests().fixture(root)
        target=root/'data/reference/human_review';target.parent.mkdir(parents=True)
        directory.rename(target)
        packet=json.loads((target/'packet.json').read_text())
        rows=read_rows(target/'references.csv')
        for page,row in zip(packet['pages'],rows):
            old=root/page['reference_path'];new=target/row['split']/old.name
            page['reference_path']=str(new.relative_to(root));row['reference_path']=page['reference_path']
            page['notes']=''
        (target/'packet.json').write_text(json.dumps(packet))
        self.write_rows(target,rows)
        canonical=root/'data/reference/parsing';canonical.mkdir()
        reference=canonical/'candidate.txt';reference.write_text('Source-checked draft €25')
        page=packet['pages'][0]
        candidate=dict(document_id=page['document_id'],page=1,status='provisional_review',
            reference_path=str(reference.relative_to(root)),reading_order_checked='yes',tables_checked='not_applicable')
        with (canonical/'references.csv').open('w',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=list(candidate));writer.writeheader();writer.writerow(candidate)
        (canonical/'review_log.json').write_text(json.dumps(dict(pages=[dict(document_id=page['document_id'],page=1,
            source_sha256=page['source_sha256'],reference_sha256=sha(reference))])))
        return target,reference

    def write_rows(self,target,rows):
        with (target/'references.csv').open('w',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)

    def test_development_is_prefilled_without_human_flags_and_test_stays_blank(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);target,reference=self.fixture(root)
            result=populate(root)
            self.assertEqual(result['development_drafts'],1);self.assertEqual(result['human_verified_pages'],0)
            rows=read_rows(target/'references.csv')
            self.assertEqual(rows[0]['status'],'provisional_review')
            self.assertEqual((root/rows[0]['reference_path']).read_text(),reference.read_text())
            self.assertEqual((root/rows[1]['reference_path']).read_text(),'')
            records=json.loads((target/'development-drafts.json').read_text())['records']
            self.assertFalse(records[0]['human_attestation']);self.assertEqual(records[0]['review_type'],'provisional')
            before=(target/'references.csv').read_bytes()
            self.assertEqual(populate(root)['development_drafts'],1)
            self.assertEqual((target/'references.csv').read_bytes(),before)

    def test_changed_candidate_hash_is_rejected_before_writing(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);target,reference=self.fixture(root);reference.write_text('changed')
            with self.assertRaisesRegex(ValueError,'checks do not match'):populate(root)
            rows=read_rows(target/'references.csv')
            self.assertEqual((root/rows[0]['reference_path']).read_text(),'')

    def test_test_corrections_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);self.fixture(root)
            with self.assertRaisesRegex(ValueError,'development pages only'):
                populate(root,{'fixture-1':dict(text='test answer')})

    def test_independent_existing_work_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);target,_=self.fixture(root)
            rows=read_rows(target/'references.csv')
            path=root/rows[0]['reference_path'];path.write_text('Independent draft')
            rows[0]['reference_sha256']=sha(path);self.write_rows(target,rows)
            with self.assertRaisesRegex(ValueError,'would be overwritten'):populate(root)
            self.assertEqual(path.read_text(),'Independent draft')


if __name__=='__main__':
    unittest.main()
