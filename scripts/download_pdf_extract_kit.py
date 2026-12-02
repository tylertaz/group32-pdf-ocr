"""Download official layout/Latin-script OCR weights without document upload."""
import hashlib
import json
import tarfile
import urllib.request
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    config=json.loads((ROOT/'config/pdf_extract_kit.json').read_text())
    directory=ROOT/'.cache/pdf-extract-kit-models'
    names=[config['layout_model']]
    for key in ['det_model_dir','cls_model_dir']:
        names.extend(config[key]+'/'+name for name in ['inference.pdmodel','inference.pdiparams','inference.pdiparams.info'])
    records=[]
    for name in names:
        target=directory/name
        target.parent.mkdir(parents=True,exist_ok=True)
        url=f'https://huggingface.co/{config["model_repo"]}/resolve/{config["model_revision"]}/{name}'
        if not target.exists():
            temporary=target.with_suffix(target.suffix+'.partial')
            print(f'Downloading {name}',flush=True)
            urllib.request.urlretrieve(url,temporary)
            temporary.replace(target)
        records.append(dict(path=name,sha256=hashlib.sha256(target.read_bytes()).hexdigest(),bytes=target.stat().st_size))
    archive=directory/'latin_PP-OCRv3_rec_infer.tar'
    if not archive.exists():
        temporary=archive.with_suffix('.partial')
        print('Downloading official Latin-script recognition model',flush=True)
        urllib.request.urlretrieve(config['rec_model_archive_url'],temporary)
        temporary.replace(archive)
    archive_sha=hashlib.sha256(archive.read_bytes()).hexdigest()
    if config.get('rec_archive_sha256') and archive_sha!=config['rec_archive_sha256']:
        raise ValueError('Recognition model archive hash mismatch')
    # Copy only the expected regular files, never extract arbitrary archive paths.
    with tarfile.open(archive) as source:
        for name in ['inference.pdmodel','inference.pdiparams','inference.pdiparams.info']:
            member=source.getmember('latin_PP-OCRv3_rec_infer/'+name)
            if not member.isfile():
                raise ValueError('Unexpected model archive member')
            target=directory/config['rec_model_dir']/name
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(source.extractfile(member).read())
            records.append(dict(path=str(target.relative_to(directory)),
                sha256=hashlib.sha256(target.read_bytes()).hexdigest(),bytes=target.stat().st_size))
    (directory/'manifest.json').write_text(json.dumps(dict(config=config,files=records),indent=2)+'\n')
    print(f'Ready: {len(records)} model files; recognition archive SHA-256: {archive_sha}')


if __name__=='__main__':
    main()
