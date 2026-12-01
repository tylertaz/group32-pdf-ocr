from pathlib import Path
import os
import json
import hashlib

DATA_DIR = Path(os.environ.get('PHASE4_DATA_DIR', 'data/processed'))
CHUNKS_PATH = DATA_DIR / 'phase1/ingestion/chunks.jsonl'
QUESTIONS_DIR = DATA_DIR / 'phase1/evaluation/questions_for_inference'

REQUIRED_CHUNK_KEYS = {'chunk_id','document_id','group_id','dataset','page','method','text','split','synthetic'}


def load_chunks(path=CHUNKS_PATH, split=None, dataset=None):
    seen = set()
    chunks = []
    with open(path, 'r', encoding='utf-8') as f:
        for i, line in enumerate(f, 1):
            obj = json.loads(line)
            missing = REQUIRED_CHUNK_KEYS - obj.keys()
            if missing:
                raise ValueError(f'Missing keys {sorted(missing)} in chunk at line {i}')
            cid = obj['chunk_id']
            if cid in seen:
                raise ValueError(f'Duplicate chunk_id {cid} at line {i}')
            seen.add(cid)
            if split and obj['split'] != split:
                continue
            if dataset and obj['dataset'] != dataset:
                continue
            chunks.append(obj)
    return sorted(chunks, key=lambda c: c['chunk_id'])


def chunk_index(chunks):
    return {c['chunk_id']: c for c in chunks}


def chunks_sha256(path=CHUNKS_PATH):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def load_questions(split):
    if split not in {'development','test'}:
        raise ValueError(f'Invalid split: {split}')
    path = QUESTIONS_DIR / f'{split}.jsonl'
    if not path.is_file():
        raise FileNotFoundError(f'Questions file not found: {path}')
    questions = []
    with open(path, 'r', encoding='utf-8') as f:
        for i, line in enumerate(f, 1):
            obj = json.loads(line)
            keys = set(obj.keys())
            if keys != {'question_id','question','split'}:
                raise ValueError(f'Unexpected keys in question at line {i}: {sorted(keys)}')
            questions.append(obj)
    return questions
