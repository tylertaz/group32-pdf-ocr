'''
Phase 4 input data checker for CSE 575 Group 32 project.
Checks existence, format, and integrity of all required input files for retrieval and QA.
'''
import argparse
import os
import sys
import json
import hashlib
from collections import Counter

def check_triplets_validated(path):
    expected_lines = 457
    expected_sha256 = '83057825ea345d5200377af78f3e9dc76886810b0bfd794cd081fa97a6c89fe6'
    if not os.path.isfile(path):
        print(f'FAIL: {path} does not exist')
        return False
    with open(path, 'rb') as f:
        data = f.read()
    sha256 = hashlib.sha256(data).hexdigest()
    lines = data.splitlines()
    if len(lines) != expected_lines:
        print(f'FAIL: {path} has {len(lines)} lines, expected {expected_lines}')
        return False
    if sha256 != expected_sha256:
        print(f'FAIL: {path} SHA-256 {sha256} does not match expected')
        return False
    print(f'PASS: {path} exists, {expected_lines} lines, SHA-256 matches')
    return True

def check_chunks_jsonl(path):
    expected_lines = 70
    required_keys = {'chunk_id','document_id','dataset','source_path','page','method','start','end','text','token_count','split','synthetic'}
    chunk_ids = set()
    datasets = Counter()
    splits = Counter()
    methods = Counter()
    if not os.path.isfile(path):
        print(f'FAIL: {path} does not exist')
        return False, None
    with open(path, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    if len(lines) != expected_lines:
        print(f'FAIL: {path} has {len(lines)} lines, expected {expected_lines}')
        return False, None
    for i, line in enumerate(lines, 1):
        try:
            obj = json.loads(line)
        except Exception as e:
            print(f'FAIL: {path} line {i} is not valid JSON: {e}')
            return False, None
        obj_keys = set(obj.keys())
        missing = required_keys - obj_keys
        if missing:
            print(f'FAIL: {path} line {i} is missing keys: {sorted(missing)}')
            return False, None
        chunk_id = obj['chunk_id']
        document_id = obj['document_id']
        page = obj['page']
        if not isinstance(chunk_id, str) or not chunk_id.startswith(document_id+':p') or ':c' not in chunk_id:
            print(f'FAIL: {path} line {i} chunk_id {chunk_id} format invalid')
            return False, None
        chunk_ids.add(chunk_id)
        datasets[obj['dataset']] += 1
        splits[obj['split']] += 1
        methods[obj['method']] += 1
    print(f'PASS: {path} exists, {expected_lines} lines, all JSON and keys/ids valid')
    summary = {
        'chunk_ids': chunk_ids,
        'datasets': datasets,
        'splits': splits,
        'methods': methods
    }
    return True, summary

def check_questions_jsonl(path, expected_lines):
    required_keys = {'question_id','question','split'}
    if not os.path.isfile(path):
        print(f'FAIL: {path} does not exist')
        return False
    with open(path, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    if len(lines) != expected_lines:
        print(f'FAIL: {path} has {len(lines)} lines, expected {expected_lines}')
        return False
    for i, line in enumerate(lines, 1):
        try:
            obj = json.loads(line)
        except Exception as e:
            print(f'FAIL: {path} line {i} is not valid JSON: {e}')
            return False
        if set(obj.keys()) != required_keys:
            print(f'FAIL: {path} line {i} keys {set(obj.keys())} do not match required {required_keys}')
            return False
    print(f'PASS: {path} exists, {expected_lines} lines, all JSON and keys valid')
    return True

def check_answers_jsonl(path, expected_lines):
    allowed_kinds = {'single_page','multi_document','unanswerable'}
    if not os.path.isfile(path):
        print(f'FAIL: {path} does not exist')
        return False, []
    with open(path, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    if len(lines) != expected_lines:
        print(f'FAIL: {path} has {len(lines)} lines, expected {expected_lines}')
        return False, []
    kinds = []
    for i, line in enumerate(lines, 1):
        try:
            obj = json.loads(line)
        except Exception as e:
            print(f'FAIL: {path} line {i} is not valid JSON: {e}')
            return False, []
        kind = obj.get('kind')
        if kind not in allowed_kinds:
            print(f'FAIL: {path} line {i} kind {kind} not in {allowed_kinds}')
            return False, []
        kinds.append(kind)
    print(f'PASS: {path} exists, {expected_lines} lines, all kinds valid')
    return True, lines


def check_gold_chunk_ids(dev_answer_lines, test_answer_lines, chunk_ids):
    # Only check if chunk_ids is not None
    if chunk_ids is None:
        print('SKIP: gold chunk_id check (chunks.jsonl not valid)')
        return True
    def extract_gold_ids(answer_lines):
        gold = set()
        for line in answer_lines:
            try:
                obj = json.loads(line)
            except Exception:
                continue
            for part in obj.get('answer_parts', []):
                cid = part.get('chunk_id')
                if isinstance(cid, str) and cid.startswith('REF-'):
                    gold.add(cid.removeprefix('REF-'))
        return gold
    gold_ids = extract_gold_ids(dev_answer_lines) | extract_gold_ids(test_answer_lines)
    missing = [cid for cid in gold_ids if cid not in chunk_ids]
    # -SCAN twin: insert '-SCAN' before first ':'
    def has_scan_twin(cid):
        idx = cid.find(':')
        if idx == -1:
            return False
        scan_id = cid[:idx] + '-SCAN' + cid[idx:]
        return scan_id in chunk_ids
    scan_twins = sum(1 for cid in gold_ids if has_scan_twin(cid))
    if missing:
        print(f'FAIL: gold chunk_id check: {len(missing)} missing of {len(gold_ids)} gold ids. Example missing: {missing[:10]}')
        return False
    print(f'PASS: gold chunk_id check: {len(gold_ids)} distinct gold ids, {scan_twins} have -SCAN twins')
    return True

def print_chunks_summary(summary):
    print('\nSummary of chunks:')
    print('  By dataset:')
    for k, v in summary['datasets'].items():
        print(f'    {k}: {v}')
    print('  By split:')
    for k, v in summary['splits'].items():
        print(f'    {k}: {v}')
    print('  By extraction method:')
    for k, v in summary['methods'].items():
        print(f'    {k}: {v}')

def main():
    parser = argparse.ArgumentParser(description='Check Phase 4 input files for CSE 575 Group 32')
    parser.add_argument('--data-dir', default='data/processed', help='Base data directory (default: data/processed)')
    args = parser.parse_args()
    base = args.data_dir
    ok = True
    # a. triplets_validated.jsonl
    triplets_path = os.path.join(base, 'phase2', 'triplets_validated.jsonl')
    if not check_triplets_validated(triplets_path):
        ok = False
    # b. chunks.jsonl
    chunks_path = os.path.join(base, 'phase1', 'ingestion', 'chunks.jsonl')
    chunks_ok, chunks_summary = check_chunks_jsonl(chunks_path)
    if not chunks_ok:
        ok = False
    # c. questions_for_inference
    dev_questions_path = os.path.join(base, 'phase1', 'evaluation', 'questions_for_inference', 'development.jsonl')
    test_questions_path = os.path.join(base, 'phase1', 'evaluation', 'questions_for_inference', 'test.jsonl')
    if not check_questions_jsonl(dev_questions_path, 28):
        ok = False
    if not check_questions_jsonl(test_questions_path, 40):
        ok = False
    # d. qa_development.jsonl and qa_test.jsonl
    dev_answers_path = os.path.join(base, 'phase1', 'evaluation', 'qa_development.jsonl')
    test_answers_path = os.path.join(base, 'phase1', 'evaluation', 'qa_test.jsonl')
    dev_answers_ok, dev_answer_lines = check_answers_jsonl(dev_answers_path, 28)
    if not dev_answers_ok:
        ok = False
    test_answers_ok, test_answer_lines = check_answers_jsonl(test_answers_path, 40)
    if not test_answers_ok:
        ok = False
    # e. gold chunk_id references in answer_parts (dev and test)
    if dev_answers_ok and test_answers_ok:
        if not check_gold_chunk_ids(dev_answer_lines, test_answer_lines, chunks_summary['chunk_ids'] if chunks_ok else None):
            ok = False
    # summary
    if chunks_ok:
        print_chunks_summary(chunks_summary)
    if ok:
        print('\nAll checks passed.')
        sys.exit(0)
    else:
        print('\nSome checks failed.')
        sys.exit(1)

if __name__ == '__main__':
    main()
