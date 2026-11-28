"""Phase 3 knowledge-graph commands.

    python scripts/kg_cli.py plan  <triplets.jsonl>           validate only, no database
    python scripts/kg_cli.py verify <triplets.jsonl> [--report out.json]
    python scripts/kg_cli.py load  <triplets.jsonl> [--report out.json]
    python scripts/kg_cli.py cite  <subject identifier> [--predicate P] [--field F]
    python scripts/kg_cli.py chunk <chunk_id>                 facts citing a Phase 1 chunk
    python scripts/kg_cli.py counts
    python scripts/kg_cli.py reset-fixture                    wipe a fixture-only database

Database commands read NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD and NEO4J_DATABASE.
"""
import argparse
import hashlib
from datetime import datetime, timezone
from urllib.parse import urlsplit
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.kg import contract  # noqa: E402

FIXTURE_DATASET = 'synthetic-fixture'


def show(value):
    print(json.dumps(value, indent=2, ensure_ascii=False))


def data_label(plan):
    """Say plainly whether a result comes from fixture data or project data."""
    datasets = sorted({str(d.get('dataset')) for d in plan.documents.values()})
    if datasets == [FIXTURE_DATASET]:
        return 'SYNTHETIC FIXTURE - not a result on the team corpus'
    if FIXTURE_DATASET in datasets:
        return 'MIXED fixture and project data: ' + ', '.join(datasets)
    return 'project data: ' + ', '.join(datasets)


def reset_fixture(driver):
    """Remove known fixture nodes only in an explicitly disposable database."""
    from src.kg import loader, verify

    if os.environ.get('KG_TEST_DISPOSABLE') != '1':
        raise SystemExit('Fixture reset requires KG_TEST_DISPOSABLE=1.')
    path = ROOT / 'tests/fixtures/phase3_SYNTHETIC_triplets.jsonl'
    plan = contract.build_plan(contract.read_jsonl(path))

    def clear(tx):
        report = verify.compare(tx, plan, fixture_reset=True)
        if report['conflicts']:
            raise SystemExit('Refusing reset: database contains data outside the known fixture.')
        tx.run('MATCH (n) WHERE (n:Document AND n.document_id IN $documents) '
               'OR (n:Entity AND n.key IN $entities) OR (n:Evidence AND n.key IN $evidence) '
               'OR (n:Fact AND n.key IN $facts) DETACH DELETE n',
               documents=list(plan.documents), entities=list(plan.entities),
               evidence=list(plan.evidence), facts=list(plan.facts)).consume()

    with driver.session(database=loader.database()) as session:
        session.execute_write(clear)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('plan', 'load', 'verify'):
        sub = commands.add_parser(name)
        sub.add_argument('path')
        if name == 'load':
            sub.add_argument('--reviewed-target', action='store_true',
                             help='allow additive loading after reviewing partial or unrelated data')
        sub.add_argument('--report', help='write the summary and flagged records to this JSON file')
    cite = commands.add_parser('cite')
    cite.add_argument('subject')
    cite.add_argument('--predicate')
    cite.add_argument('--field')
    cite.add_argument('--split')
    chunk = commands.add_parser('chunk')
    chunk.add_argument('chunk_id')
    chunk.add_argument('--split')
    commands.add_parser('counts')
    commands.add_parser('reset-fixture')
    args = parser.parse_args()

    if args.command in ('plan', 'load', 'verify'):
        plan = contract.build_plan(contract.read_jsonl(args.path))
        report = dict(data=data_label(plan), input=args.path, contract_version=contract.CONTRACT_VERSION,
                      summary=plan.summary(), flagged=plan.flagged)
        if args.command in ('load', 'verify'):
            from src.kg import loader, queries, verify
            with loader.connect() as driver:
                check = verify.verify(driver, plan)
                uri = urlsplit(os.environ['NEO4J_URI'])
                report['target'] = dict(host=uri.hostname, port=uri.port, database=loader.database())
                report['checked_at'] = datetime.now(timezone.utc).isoformat()
                report['input_sha256'] = hashlib.sha256(Path(args.path).read_bytes()).hexdigest()
                report['verification'] = check
                if args.command == 'load' and check['status'] != 'complete':
                    if check['conflicts']:
                        report['load_refused'] = 'Resolve conflicting data before migration.'
                    elif check['status'] != 'empty' and not args.reviewed_target:
                        report['load_refused'] = 'Inspect this report before using --reviewed-target.'
                    else:
                        loader.load(driver, plan)
                        report['verification'] = verify.verify(driver, plan)
                if args.command == 'load' and 'load_refused' not in report:
                    report['graph_counts_after_load'] = queries.counts(driver)
                    report['untraceable_facts'] = queries.untraceable_facts(driver)
        show(report)
        if args.report:
            Path(args.report).parent.mkdir(parents=True, exist_ok=True)
            Path(args.report).write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        if 'verification' in report and report['verification']['status'] != 'complete':
            raise SystemExit(1)
        return

    from src.kg import loader, queries
    with loader.connect() as driver:
        if args.command == 'cite':
            show(queries.facts_about(driver, args.subject, args.predicate, args.field, args.split))
        elif args.command == 'chunk':
            show(queries.facts_for_chunk(driver, args.chunk_id, args.split))
        elif args.command == 'counts':
            show(queries.counts(driver))
        elif args.command == 'reset-fixture':
            reset_fixture(driver)
            print('Fixture database cleared.')


if __name__ == '__main__':
    main()
