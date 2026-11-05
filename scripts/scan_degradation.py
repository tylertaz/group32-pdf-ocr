"""Run a fixed, development-only scan robustness experiment; never tune on test pages."""
import hashlib
import importlib.metadata
import io
import json
import random
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium
import pytesseract
from jiwer import cer, wer
from PIL import Image, ImageEnhance, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.evaluate_parsing import normalize
from src.parsing import ocr_page
from src.value_metrics import currency_retention


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def degrade(image, condition, seed):
    result = image.convert('RGB')
    if condition in {'skew_3_degrees', 'combined'}:
        rotated = result.rotate(3, Image.Resampling.BICUBIC, expand=True, fillcolor='white')
        result.close(); result = rotated
    if condition in {'blur_low_contrast', 'combined'}:
        filtered = ImageEnhance.Contrast(result).enhance(.55).filter(ImageFilter.GaussianBlur(1.1))
        result.close(); result = filtered
        pixels = np.asarray(result, dtype=np.float32)
        noise = np.random.default_rng(seed).normal(0, 3.5, pixels.shape[:2])[..., None]
        noisy = Image.fromarray(np.clip(pixels + noise, 0, 255).astype(np.uint8))
        result.close(); result = noisy
    if condition in {'low_resolution_jpeg', 'combined'}:
        size = result.size
        small = result.resize((size[0] // 2, size[1] // 2), Image.Resampling.LANCZOS)
        buffer = io.BytesIO(); small.save(buffer, format='JPEG', quality=35, subsampling=0)
        small.close(); buffer.seek(0)
        with Image.open(buffer) as compressed:
            restored = compressed.resize(size, Image.Resampling.BICUBIC)
        result.close(); result = restored
    return result


def main():
    selection_path = ROOT / 'data/selection/scan_degradation.json'
    plan = json.loads(selection_path.read_text())
    if any(p['split'] != 'development' for p in plan['pages']):
        raise ValueError('Scan robustness is development-only')
    for name, sha in plan['fixed_inputs_sha256'].items():
        if digest(ROOT / name) != sha:
            raise ValueError('Frozen scan experiment input changed: ' + name)
    directory = ROOT / 'data/processed/scan_degradation'
    (directory / 'images').mkdir(parents=True, exist_ok=True)
    (directory / 'predictions').mkdir(exist_ok=True)
    engine = str(pytesseract.get_tesseract_version())
    fingerprint = hashlib.sha256(json.dumps(dict(plan=plan, engine=engine,
        script_sha256=digest(__file__)), sort_keys=True).encode()).hexdigest()
    native = {(p['document_id'], p['page']): p for p in map(json.loads,
        (ROOT / 'data/processed/reference_pool/native/pages.jsonl').read_text().splitlines())}
    tasks = []; references = {}; sources = {}
    for selected in plan['pages']:
        key = selected['document_id'], selected['page']
        if digest(ROOT / selected['source_path']) != selected['source_sha256']:
            raise ValueError('Source document changed')
        if digest(ROOT / selected['reference_path']) != selected['reference_sha256']:
            raise ValueError('Source-checked reference changed')
        references[key] = (ROOT / selected['reference_path']).read_text()
        sources[key] = selected
        document = pdfium.PdfDocument(ROOT / selected['source_path'])
        page = document[selected['page'] - 1]
        bitmap = page.render(scale=300 / 72)
        original = bitmap.to_pil().copy()
        bitmap.close(); page.close(); document.close()
        for condition in plan['conditions']:
            seed = 32 + int(hashlib.sha256(f'{key}'.encode()).hexdigest()[:8], 16)
            image = degrade(original, condition, seed)
            image_path = directory / 'images' / f"{selected['case_id']}-{condition}.png"
            image.save(image_path); image.close()
            for preprocessing in plan['preprocessing']:
                tasks.append((selected, condition, preprocessing, image_path))
        original.close()
    random.Random(32).shuffle(tasks)
    records = []
    for index, (selected, condition, preprocessing, image_path) in enumerate(tasks, 1):
        cache = directory / 'predictions' / f"{selected['case_id']}-{condition}-{preprocessing}.json"
        image_sha = digest(image_path)
        if cache.exists():
            result = json.loads(cache.read_text())
            if result['experiment_sha256'] != fingerprint or result['image_sha256'] != image_sha:
                raise ValueError('Stale scan prediction cache: ' + str(cache))
        else:
            print(f"[{index}/{len(tasks)}] {selected['case_id']} {condition} {preprocessing}", flush=True)
            with Image.open(image_path) as image:
                prediction = ocr_page(image, preprocessing=preprocessing)
            result = dict(document_id=selected['document_id'], page=selected['page'],
                group_id=selected['group_id'], dataset=selected['dataset'], split='development',
                condition=condition, preprocessing_variant=preprocessing, image_sha256=image_sha,
                experiment_sha256=fingerprint, **prediction)
            cache.write_text(json.dumps(result, ensure_ascii=False) + '\n')
        records.append(result)
    metrics = {}
    for condition in plan['conditions']:
        metrics[condition] = {}
        for variant in plan['preprocessing']:
            runs = [r for r in records if r['condition'] == condition and r['preprocessing_variant'] == variant]
            pairs = [(references[r['document_id'], r['page']], r['text']) for r in runs]
            datasets = defaultdict(list)
            for r, pair in zip(runs, pairs): datasets[r['dataset']].append(pair)
            metrics[condition][variant] = dict(pages=len(runs),
                corpus_cer=cer([normalize(a) for a,b in pairs], [normalize(b) for a,b in pairs]),
                corpus_wer=wer([normalize(a) for a,b in pairs], [normalize(b) for a,b in pairs]),
                currency=currency_retention(pairs), total_seconds=sum(r['elapsed_seconds'] for r in runs),
                by_dataset={ds:dict(pages=len(v),
                    corpus_cer=cer([normalize(a) for a,b in v], [normalize(b) for a,b in v]),
                    corpus_wer=wer([normalize(a) for a,b in v], [normalize(b) for a,b in v]))
                    for ds,v in datasets.items()},
                per_page=[dict(document_id=r['document_id'], page=r['page'], group_id=r['group_id'],
                    cer=cer(normalize(a),normalize(b)), wer=wer(normalize(a),normalize(b)),
                    image_sha256=r['image_sha256']) for r,(a,b) in zip(runs,pairs)])
    native_pairs = [(references[key], native[key]['text']) for key in references]
    report = dict(scope='Fixed scan-degradation experiment on development pages only',
        generated_at_utc=datetime.now(timezone.utc).isoformat(), experiment_sha256=fingerprint,
        selection_sha256=digest(selection_path), source_pages=len(plan['pages']),
        source_groups=len({p['group_id'] for p in plan['pages']}), rendered_images=len(tasks)//len(plan['preprocessing']),
        ocr_runs=len(records), conditions=plan['conditions'], parameters=plan['parameters'], metrics=metrics,
        native_originals=dict(corpus_cer=cer([normalize(a) for a,b in native_pairs],[normalize(b) for a,b in native_pairs]),
            corpus_wer=wer([normalize(a) for a,b in native_pairs],[normalize(b) for a,b in native_pairs])),
        versions=dict(tesseract=engine, **{n:importlib.metadata.version(n) for n in ['Pillow','numpy','pytesseract','pypdfium2']}),
        inputs_sha256={str(p.relative_to(ROOT)):digest(p) for p in [selection_path,Path(__file__),ROOT/'src/preprocessing.py',ROOT/'src/parsing.py']},
        limitations=['Source-checked references; no independent human annotation or inter-rater agreement is claimed.',
            'Eight selected pages from seven development groups; results describe this small sample.',
            'Synthetic degradation does not represent every scanner, camera, handwriting or real-world defect.',
            'The same reference text applies to all variants; degradation never changes the expected source facts.',
            'No parser/router setting is changed by this experiment; the reserved-test protocol remains unchanged.',
            'Native originals are contextual controls; extraction from raster variants always uses OCR.',
            'Timing is descriptive; no controlled hardware speed or energy benchmark is claimed.',
            'No parameter or per-page method was selected using reserved-test results.'])
    (ROOT/'reports/scan_degradation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({c:{v:round(m['corpus_cer'],4) for v,m in variants.items()} for c,variants in metrics.items()},indent=2),flush=True)


if __name__ == '__main__':
    main()
