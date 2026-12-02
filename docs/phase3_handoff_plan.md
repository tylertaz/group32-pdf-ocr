# Phase 3 validated handoff

Implement on tyler/phase3-kg from 17ac05b. Pin the validated input to afb9f28218200248063eff3037f8f41998fead4c. Preserve baseline keys for comparison with existing imports.

1. Make offline planning driver-independent. Require KG_TEST_DISPOSABLE=1 for fixture setup and reset. Restrict deletion to the known fixture graph, including its relationships.
2. Compare expected properties, labels, evidence identity and topology against the selected database in a read transaction. Check existing keys even when evidence is absent. Treat missing keys, conflicting keys and unknown schemas separately. Skip complete imports. Inspect partial imports before replay. Neo4j read routing expresses intent. Use read-only credentials for a server-enforced permission boundary.
3. Run the integration suite in an isolated database. Exercise conflicting, missing, duplicate and complete cases and compare graph and schema before and after verification.
4. Publish reports/phase3_corpus.json with checksum, split totals, identity breakdown, source groups, parse method and two development retrieval examples. Preserve evidence matching metadata when present and apply split restrictions to both chunk selection and citations. Calculate aggregates from visible citations.
5. Keep shared-target status unknown until someone identifies the intended URI, database and owner. Record loader provenance if known. Run the read-only verification command in docs/phase3_handoff.md before considering any writes.
6. Defer policy-scoped Coverage keys and source-label migration. Measure existing development paths first. Use Phase 1 chunk artifacts for the subsequent document-centric RQ3 comparison.

Acceptance for the pinned input: 457 accepted, 0 flagged, 50 source documents, 395 entities (37 identifier, 182 document-local, 176 value), 371 facts and 457 evidence. A complete verification also requires the expected links and properties. Historical baseline evidence may lack the newly optional evidence_match property.
