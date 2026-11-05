"""Convert downloaded Paddle weights locally for the toolkit's ONNX backend."""
import hashlib
import importlib.metadata
import json
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    directory=ROOT/'.cache/pdf-extract-kit-models'
    original=json.loads((directory/'manifest.json').read_text())
    config=json.loads((ROOT/'config/pdf_extract_kit.json').read_text())
    if original['config']!=config:
        raise ValueError('Run the pinned model downloader first')
    for record in original['files']:
        if hashlib.sha256((directory/record['path']).read_bytes()).hexdigest()!=record['sha256']:
            raise ValueError('Original model hash mismatch')
    versions={name:importlib.metadata.version(name) for name in ['paddle2onnx','paddlepaddle']}
    records=[]
    for name,key in [('detection','det_model_dir'),('recognition','rec_model_dir')]:
        target=directory/(name+'.onnx')
        subprocess.run([str(Path(sys.executable).parent/'paddle2onnx'),
            '--model_dir',str(directory/config[key]),'--model_filename','inference.pdmodel',
            '--params_filename','inference.pdiparams','--save_file',str(target),'--opset_version','14'],check=True)
        records.append(dict(path=target.name,sha256=hashlib.sha256(target.read_bytes()).hexdigest(),bytes=target.stat().st_size))
    (directory/'onnx_manifest.json').write_text(json.dumps(dict(original=original,files=records,
        versions=versions,opset=14,quantized=False),indent=2)+'\n')
    print('Converted both OCR models without quantization')


if __name__=='__main__':
    main()
