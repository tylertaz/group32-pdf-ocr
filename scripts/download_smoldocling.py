"""Download the pinned official model; no document content is sent anywhere."""
import json
import os
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
os.environ.setdefault('HF_HOME',str(ROOT/'.cache/huggingface'))
os.environ.setdefault('HF_HUB_DISABLE_XET','1')
from huggingface_hub import snapshot_download


if __name__=='__main__':
    config=json.loads((ROOT/'config/smoldocling.json').read_text())
    path=snapshot_download(repo_id=config['repo_id'],revision=config['revision'],
                           allow_patterns=['*.json','*.safetensors','*.txt','*.model','*.jinja'])
    print(f'Pinned model ready: {path}')
