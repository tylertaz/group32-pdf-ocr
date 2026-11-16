"""Phase 3 knowledge-graph commands.

    python scripts/kg_cli.py plan  <triplets.jsonl>           validate only, no database
    python scripts/kg_cli.py load  <triplets.jsonl> [--report out.json]
    python scripts/kg_cli.py cite  <subject identifier> [--predicate P] [--field F]
    python scripts/kg_cli.py chunk <chunk_id>                 facts citing a Phase 1 chunk
    python scripts/kg_cli.py counts
    python scripts/kg_cli.py reset-fixture                    wipe a fixture-only database

Database commands read NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD and NEO4J_DATABASE.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.kg import contract, loader, queries  # noqa: E402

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
    """Delete everything, but only when no non-fixture document is present."""
    records, _, _ = driver.execute_query(
        'MATCH (d:Document) WHERE coalesce(d.dataset, "") <> $fixture RETURN count(d) AS n',
        fixture=FIXTURE_DATASET, database_=loader.database())
    if records[0]['n']:
        raise SystemExit(f"Refusing to wipe: {records[0]['n']} non-fixture document(s) in this database.")
    driver.execute_query('MATCH (n) DETACH DELETE n', database_=loader.database())


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('plan', 'load'):
        sub = commands.add_parser(name)
        sub.add_argument('path')
        sub.add_argument('--report', help='write the summary and flagged records to this JSON file')
    cite = commands.add_parser('cite')
    cite.add_argument('subject')
    cite.add_argument('--predicate')
    cite.add_argument('--field')
    commands.add_parser('chunk').add_argument('chunk_id')
    commands.add_parser('counts')
    commands.add_parser('reset-fixture')
    args = parser.parse_args()

    if args.command in ('plan', 'load'):
        plan = contract.build_plan(contract.read_jsonl(args.path))
        report = dict(data=data_label(plan), input=args.path, contract_version=contract.CONTRACT_VERSION,
                      summary=plan.summary(), flagged=plan.flagged)
        if args.command == 'load':
            with loader.connect() as driver:
                loader.load(driver, plan)
                report['graph_counts_after_load'] = queries.counts(driver)
                report['untraceable_facts'] = queries.untraceable_facts(driver)
        show(report)
        if args.report:
            Path(args.report).parent.mkdir(parents=True, exist_ok=True)
            Path(args.report).write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        return

    with loader.connect() as driver:
        if args.command == 'cite':
            show(queries.facts_about(driver, args.subject, args.predicate, args.field))
        elif args.command == 'chunk':
            show(queries.facts_for_chunk(driver, args.chunk_id))
        elif args.command == 'counts':
            show(queries.counts(driver))
        elif args.command == 'reset-fixture':
            reset_fixture(driver)
            print('Fixture database cleared.')


if __name__ == '__main__':
    main()
