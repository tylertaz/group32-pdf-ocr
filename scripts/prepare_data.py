"""Download the initial public corpus; record sources and hashes. Standard library only."""
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "data/downloads.json"
SOURCES = [
    ("massmutual/proposal.pdf", "https://media.cmsmax.com/0hsykmfvvn2sjlcyoe4tu/optima-whole-life-insurance-plan-info.pdf"),
    ("massmutual/application.pdf", "https://www.plymouth-ma.gov/DocumentCenter/View/926/Mass-Mutual-Application-"),
    ("funsd/dataset.zip", "https://guillaumejaume.github.io/FUNSD/dataset.zip"),
]


def fetch(url):
    with urlopen(Request(url, headers={"User-Agent": "Group32-Course-Research/1.0"}), timeout=60) as response:
        return response.read()


def main():
    LOG.parent.mkdir(exist_ok=True)
    records = json.loads(LOG.read_text()) if LOG.exists() else {}

    def save(relative, url, reference=False):
        target = ROOT / "data" / ("reference" if reference else "raw") / relative
        key = str(target.relative_to(ROOT))
        try:
            if not target.exists():
                payload = fetch(url)
                if target.suffix == ".pdf" and not payload.startswith(b"%PDF-"):
                    raise ValueError("Response is not a PDF")
                if target.suffix == ".zip" and not payload.startswith(b"PK"):
                    raise ValueError("Response is not a ZIP")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(payload)
            payload = target.read_bytes()
            records[key] = {"url": url, "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest(), "status": "downloaded"}
            print(f"OK {key} ({len(payload)} bytes)", flush=True)
        except Exception as error:
            records[key] = {"url": url, "status": "failed", "error": str(error)}
            print(f"FAILED {key}: {error}", flush=True)
        LOG.write_text(json.dumps(records, indent=2) + "\n")

    for relative, url in SOURCES:
        save(relative, url)

    # Pin the revision so the manifest and documents come from the same snapshot.
    repo = "NikolaiSachok/strata-insurance-corpus"
    try:
        info = json.loads(fetch(f"https://huggingface.co/api/datasets/{repo}"))
        revision = info["sha"]
        base = f"https://huggingface.co/datasets/{repo}/resolve/{revision}/"
        for name in ("manifest.json", "golden.jsonl", "model.json", "roster.tsv", "pii-index.jsonl"):
            save("strata/" + name, base + name, reference=True)
        # Native documents and scans only; image-interpretation questions are outside scope.
        for item in info["siblings"]:
            name = item["rfilename"]
            if name == "README.md" or name.startswith("docs/"):
                save("strata/" + name, base + name)
    except Exception as error:
        records["strata_snapshot"] = {"status": "failed", "error": str(error)}
        LOG.write_text(json.dumps(records, indent=2) + "\n")
        print(f"FAILED Strata snapshot: {error}", flush=True)
    failures = sum(record["status"] == "failed" for record in records.values())
    print(f"Download log: {LOG}; failures: {failures}")
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
