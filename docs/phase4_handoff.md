# Phase 4 Handoff: Setup and Smoke Test

## How to run

1. **Create the conda environment and install requirements:**
   ```sh
   conda create -n phase4 python=3.12
   conda activate phase4
   pip install -r requirements-phase4.txt
   ```

2. **Start Neo4j with Docker:**
   ```sh
   docker run --rm -d \
     --name phase4-neo4j \
     -e NEO4J_AUTH=neo4j/<your-password> \
     -p 7474:7474 -p 7687:7687 \
     neo4j:5.26-community
   ```
   - The password must be at least 8 characters. **Never commit your password.**

3. **Export Neo4j environment variables:**
   ```sh
   export NEO4J_URI=bolt://localhost:7687
   export NEO4J_USER=neo4j
   export NEO4J_PASSWORD=<your-password>
   ```

4. **Load and verify the knowledge graph:**
   ```sh
   python scripts/kg_cli.py load data/processed/phase2/triplets_validated.jsonl
   python scripts/kg_cli.py verify data/processed/phase2/triplets_validated.jsonl
   python scripts/kg_cli.py counts data/processed/phase2/triplets_validated.jsonl
   ```

5. **Check Phase 4 input files:**
   ```sh
   python scripts/check_phase4_inputs.py
   ```

6. **Run the Neo4j smoke test:**
   ```sh
   python scripts/phase4_neo4j_smoke.py
   ```

## Final configuration

Frozen at commit b4da32b before the test split was run.

| Part | Setting |
|---|---|
| Keyword search | BM25 (k1 1.5, b 0.75) with a tokenizer that keeps claim ids, policy ids and amounts |
| Semantic search | Sentence-BERT all-MiniLM-L6-v2, word windows of 150 with step 120, best window per chunk |
| Graph search | Neo4j facts for claim and policy ids found in the question; cited chunks scored by fact count |
| Fusion | Reciprocal rank fusion, k 60, pool 50, weights bm25 3, vector 1, graph 2 |
| Passages given to the model | 5 |
| Language model | Ollama qwen2.5:7b-instruct, temperature 0, seed 42, context 8192, up to 400 tokens |
| Answer checks | Quote must appear in the cited chunk; every number in the answer must appear in the quote; otherwise the system declines |

## Retrieval results

Strict scoring counts the exact gold chunk. Twin-aware scoring also accepts the scanned copy (-SCAN) of the same document. Each gold chunk is credited once. Unanswerable questions are excluded.

Development (23 answerable questions)

| System | R@1 | R@5 | MRR | nDCG@10 | Mean ms |
|---|---|---|---|---|---|
| BM25 | 0.478 | 0.957 | 0.717 | 0.781 | 0.2 |
| Vector | 0.196 | 0.457 | 0.309 | 0.338 | 7.5 |
| Graph only | 0.370 | 0.674 | 0.562 | 0.568 | 7.5 |
| Hybrid | 0.304 | 0.957 | 0.605 | 0.713 | 7.8 |
| Hybrid + graph | 0.348 | 0.957 | 0.652 | 0.732 | 17.8 |

Test (33 answerable questions, run once)

| System | R@1 | R@5 | MRR | nDCG@10 | Mean ms |
|---|---|---|---|---|---|
| BM25 | 0.727 | 1.000 | 0.909 | 0.923 | 0.2 |
| Vector | 0.273 | 0.758 | 0.492 | 0.543 | 6.8 |
| Graph only | 0.606 | 0.818 | 0.773 | 0.780 | 25.2 |
| Hybrid | 0.727 | 1.000 | 0.909 | 0.925 | 6.6 |
| Hybrid + graph | 0.758 | 1.000 | 0.924 | 0.938 | 16.0 |

Final system (hybrid + graph) by question type, strict scoring

| Split | Type | n | R@5 | MRR | nDCG@10 |
|---|---|---|---|---|---|
| Development | single page | 17 | 0.941 | 0.667 | 0.738 |
| Development | multi document | 6 | 1.000 | 0.611 | 0.716 |
| Test | single page | 25 | 1.000 | 0.940 | 0.956 |
| Test | multi document | 8 | 1.000 | 0.875 | 0.883 |

Reading the tables: BM25, hybrid and hybrid + graph all place the right passage in the top 5 on the test split. Hybrid + graph is ahead of BM25 on the test split by one question at rank 1 and behind it on the development split, so with this few questions the two are effectively tied. Vector search alone is clearly weaker, and fusion repairs that. The graph alone ranks multi-document questions well but only when the question names a claim or policy id. The weights were chosen on the development split, so the test numbers are the unbiased ones.

## Answer results

| | Development | Test |
|---|---|---|
| Answerable questions fully correct | 15 of 23 | 20 of 33 |
| Single page | 12 of 17 | 20 of 25 |
| Multi document | 3 of 6 | 0 of 8 |
| Wrong or partial answers | 3 | 4 |
| Declined although answerable | 5 | 9 |
| Unanswerable questions correctly declined | 4 of 5 | 6 of 7 |
| Correct when an answer is given | 15 of 18 | 20 of 24 |
| Seconds per answer, median / p95 | 11.4 / 17.7 | 13.8 / 37.1 |

## Failure analysis

| Category | Questions | What happens |
|---|---|---|
| Arithmetic on a copied number | qa-008, qa-020 | The model subtracts a deductible that is already subtracted; the number check catches it and the system declines |
| Quote exists but does not answer the question | qa-042, qa-068 | The system answers an unanswerable question with a real line from a document (for example a document number given for a passport number); the quote check cannot catch this |
| Only part of a multi-part question answered | qa-033, qa-036, qa-037, qa-038, qa-064, qa-065 | The right passages are retrieved but the model answers one part only |
| Model declines although the answer is present | qa-011, qa-012, qa-023, qa-029, qa-030, qa-040, qa-052, qa-063, qa-066 | The 7B model is conservative |
| Phase 1 text extraction | qa-016, qa-017 | The gold value is not in the parsed text |

## Limitations

- The development set has 23 answerable questions (6 multi-hop) and the test set 33 (8 multi-hop), so small differences between systems are not statistically meaningful.
- The quote check proves that the quoted text exists in the cited chunk, not that it answers the question.
- Multi-document answering is the weak point: 3 of 14 fully correct across both splits, although retrieval finds the right documents.
- Answers take about 12 to 14 seconds each on a local 7B model; retrieval takes under 33 ms.
- Uploading new PDFs is not supported. The index is built from the Phase 1 chunks and the Phase 3 graph only.

## Future work

Answer each part of a multi-part question separately, require every number to be copied from its quote, check that the quoted field matches what the question asks about, and try a larger model.

## Reproducing the numbers

    python scripts/run_retrieval_eval.py --split development --graph --bm25-weight 3 --graph-weight 2 --k 5
    python scripts/run_retrieval_eval.py --split test --final --graph --bm25-weight 3 --graph-weight 2 --k 5
    python scripts/run_answer_eval.py --split development
    python scripts/run_answer_eval.py --split test --final

The test split was run once, after the settings above were frozen.
