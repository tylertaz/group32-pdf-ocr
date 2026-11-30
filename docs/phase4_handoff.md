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
