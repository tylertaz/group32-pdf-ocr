
'''
Phase 4 Neo4j smoke test for CSE 575 Group 32.
Checks connection, counts, and retrieval queries for the loaded knowledge graph.
'''
import os
import sys
import pathlib
# Add repo root to sys.path (same as scripts/kg_cli.py)
repo_root = pathlib.Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))
from src.kg import loader, queries

def get_env(var):
    val = os.environ.get(var)
    if not val:
        print(f'FAIL: missing environment variable {var}')
        sys.exit(2)
    return val

def main():
    uri = get_env('NEO4J_URI')
    user = get_env('NEO4J_USER')
    password = get_env('NEO4J_PASSWORD')
    try:
        driver = loader.connect(uri=uri, user=user, password=password)
    except Exception as e:
        print(f'FAIL: could not connect to Neo4j: {e}')
        sys.exit(1)
    all_pass = True
    # Check 1: counts
    try:
        counts = queries.counts(driver)
        nodes = counts.get('nodes')
        rels = counts.get('relationships')
        fact = counts.get('node:Fact')
        evidence = counts.get('node:Evidence')
        if nodes == 1273 and rels == 2027 and fact == 371 and evidence == 457:
            print('PASS: counts match expected values')
        else:
            print(f'FAIL: counts mismatch (nodes={nodes}, rels={rels}, Fact={fact}, Evidence={evidence})')
            all_pass = False
    except Exception as e:
        print(f'FAIL: error in counts: {e}')
        all_pass = False
    # Check 2: facts_for_chunk
    try:
        facts = queries.facts_for_chunk(driver, 'DOC-C-1047-ADJ:p1:c1')
        if len(facts) == 10:
            found = any(f.get('field') == 'paid_to_date' and '44,700.00' in str(f.get('object',{}).get('name','')) for f in facts)
            if found:
                print('PASS: facts_for_chunk returns 10 facts and paid_to_date value found')
            else:
                print('FAIL: facts_for_chunk: paid_to_date value not found')
                all_pass = False
        else:
            print(f'FAIL: facts_for_chunk returned {len(facts)} facts (expected 10)')
            all_pass = False
    except Exception as e:
        print(f'FAIL: error in facts_for_chunk: {e}')
        all_pass = False
    # Check 3: facts_about
    try:
        facts = queries.facts_about(driver, 'C-1047')
        if len(facts) >= 1:
            print(f'PASS: facts_about returns {len(facts)} facts (>=1)')
        else:
            print('FAIL: facts_about returned no facts')
            all_pass = False
    except Exception as e:
        print(f'FAIL: error in facts_about: {e}')
        all_pass = False
    # Check 4: missing chunk_id
    try:
        facts = queries.facts_for_chunk(driver, 'DOC-NOPE:p9:c9')
        if facts == []:
            print('PASS: facts_for_chunk with missing chunk_id returns empty list')
        else:
            print(f'FAIL: facts_for_chunk with missing chunk_id returned {len(facts)} facts (expected 0)')
            all_pass = False
    except Exception as e:
        print(f'FAIL: error in missing chunk_id check: {e}')
        all_pass = False
    driver.close()
    if all_pass:
        print('All checks passed.')
        sys.exit(0)
    else:
        print('Some checks failed.')
        sys.exit(1)

if __name__ == '__main__':
    main()
