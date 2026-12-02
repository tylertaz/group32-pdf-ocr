"""Standard project parsing command: automatic routing with the frozen learned model."""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection',type=Path,default=ROOT/'data/selection/pilot.json')
    parser.add_argument('--output-root',type=Path,default=ROOT/'data/processed/project')
    parser.add_argument('--router-model',type=Path,default=ROOT/'config/page_router.json')
    args=parser.parse_args(argv)
    if not args.router_model.is_file():parser.error('The project router model must exist; automatic fallback is not allowed')
    return subprocess.run([sys.executable,str(ROOT/'scripts/parse_documents.py'),
        '--mode','auto','--selection',str(args.selection),'--output-root',str(args.output_root),
        '--router-model',str(args.router_model),'--dpi','300','--language','eng','--preprocessing','baseline']).returncode


if __name__=='__main__':raise SystemExit(main())
