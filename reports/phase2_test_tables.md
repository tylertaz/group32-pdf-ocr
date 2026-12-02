# Phase 2 tables: test

Scored chunks: 26. Excluded from scoring: 0 (few-shot chunks, development only). Unreferenced chunks (extracted, not scored): 4. Not run: {'hybrid+mistral-ontologyv2': 'not frozen', 'hybrid+qwen-ontologyv2': 'not frozen', 'hybrid+qwen-ontozero': 'not frozen', 'mistral-ontologyv2': 'not frozen', 'qwen-ontologyv2': 'not frozen'}.

## Comparison summary

Pair F1 = (subject value, object value), relaxed, predicate/field ignored; reported for every method. Triplet F1 is reported only for methods using the ontology vocabulary (— for open mode). Open mode is validated with grounding checks only. Unsupported = evidence, subject or object not found in the chunk.

### funsd

| Method | Thr. | Pair F1 [95% CI] | Triplet F1 relaxed [95% CI] | Triplet F1 strict | Entity-value F1 | Unsupported before → after | False-rejection rate (multi-span / single-span rule) | JSON failures (chunks) | Mean latency (s) | Anchor-dependent matches (triplet / pair) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | 0.65 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.000 → — | — / — | 0/6 | — | 0 / 0 |
| hybrid+mistral-ontology | hyb(0.65/0.00) | 0.031 [0.000, 0.088] | 0.000 [0.000, 0.000] | 0.000 | 0.054 | 0.416 → 0.000 | — / — | 0/6 | 48.34 | 0 / 1 |
| hybrid+qwen-ontology | hyb(0.65/0.00) | 0.066 [0.000, 0.151] | 0.000 [0.000, 0.000] | 0.000 | 0.059 | 0.379 → 0.000 | — / — | 0/6 | 38.34 | 0 / 2 |
| mistral-ontology | 0.00 | 0.031 [0.000, 0.088] | 0.000 [0.000, 0.000] | 0.000 | 0.054 | 0.478 → 0.000 | — / — | 0/6 | 48.34 | 0 / 1 |
| mistral-open | 0.00 | 0.000 [0.000, 0.000] | — | — | 0.053 | 0.550 → 0.000 | — / — | 0/6 | 33.85 | — / 0 |
| qwen-ontology | 0.00 | 0.066 [0.000, 0.151] | 0.000 [0.000, 0.000] | 0.000 | 0.059 | 0.458 → 0.000 | — / — | 0/6 | 38.34 | 0 / 2 |
| qwen-ontozero | 0.00 | 0.066 [0.000, 0.151] | 0.000 [0.000, 0.000] | 0.000 | 0.059 | 0.469 → 0.000 | — / — | 0/6 | 35.43 | 0 / 2 |
| qwen-open | 0.00 | 0.000 [0.000, 0.000] | — | — | 0.111 | 0.735 → 0.000 | — / — | 0/6 | 38.69 | — / 0 |

### strata

| Method | Thr. | Pair F1 [95% CI] | Triplet F1 relaxed [95% CI] | Triplet F1 strict | Entity-value F1 | Unsupported before → after | False-rejection rate (multi-span / single-span rule) | JSON failures (chunks) | Mean latency (s) | Anchor-dependent matches (triplet / pair) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | 0.65 | 0.775 [0.600, 0.898] | 0.775 [0.600, 0.898] | 0.770 | 0.773 | 0.000 → 0.000 | 0.000 / 0.000 | 0/20 | — | 0 / 0 |
| hybrid+mistral-ontology | hyb(0.65/0.00) | 0.766 [0.591, 0.894] | 0.766 [0.591, 0.894] | 0.761 | 0.782 | 0.111 → 0.000 | 0.086 / — | 0/20 | 48.34 | 0 / 0 |
| hybrid+qwen-ontology | hyb(0.65/0.00) | 0.783 [0.598, 0.910] | 0.783 [0.598, 0.910] | 0.773 | 0.806 | 0.093 → 0.000 | 0.068 / — | 0/20 | 38.34 | 0 / 0 |
| mistral-ontology | 0.00 | 0.598 [0.440, 0.744] | 0.587 [0.428, 0.739] | 0.587 | 0.651 | 0.139 → 0.000 | 0.118 / 0.118 | 0/20 | 48.34 | 0 / 0 |
| mistral-open | 0.00 | 0.077 [0.000, 0.176] | — | — | 0.627 | 0.088 → 0.000 | — / — | 0/20 | 33.85 | — / 0 |
| qwen-ontology | 0.00 | 0.780 [0.599, 0.912] | 0.744 [0.576, 0.881] | 0.739 | 0.791 | 0.103 → 0.000 | 0.075 / 0.075 | 0/20 | 38.34 | 0 / 0 |
| qwen-ontozero | 0.00 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.412 | 0.250 → 0.000 | 0.833 / 0.833 | 0/20 | 35.43 | 0 / 0 |
| qwen-open | 0.00 | 0.064 [0.000, 0.166] | — | — | 0.504 | 0.201 → 0.000 | — / — | 0/20 | 38.69 | — / 9 |

## funsd (source groups: 6)

| Method | Thr. | Triplet F1 relaxed [95% CI] | Triplet F1 strict [95% CI] | P (rel.) | R (rel.) | Observable-only R | Endpoint F1 | Entity F1 rel. | Entity F1 strict |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | 0.65 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| hybrid+mistral-ontology | hyb(0.65/0.00) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.000 | 0.031 | 0.053 | 0.053 |
| hybrid+qwen-ontology | hyb(0.65/0.00) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.000 | 0.066 | 0.029 | 0.029 |
| mistral-ontology | 0.00 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.000 | 0.031 | 0.053 | 0.053 |
| mistral-open | 0.00 | — | — | — | — | 0.000 (pair) | 0.000 | — | — |
| qwen-ontology | 0.00 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.000 | 0.066 | 0.029 | 0.029 |
| qwen-ontozero | 0.00 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.000 | 0.066 | 0.029 | 0.029 |
| qwen-open | 0.00 | — | — | — | — | 0.000 (pair) | 0.000 | — | — |

Gold triplets: 35; observable in parser output: 6; expressible in the dev vocabulary: 35/35 (1.000).

| Method | Raw triplets | Accepted | Unsupported before | Unsupported after | Accepted, object not in evidence | False-rejection rate | JSON-failed chunks (repaired) | Evidence normalised |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | 10 | 0 | 0.000 | — | — | — | 0 (0) | — |
| hybrid+mistral-ontology | 77 | 29 | 0.416 | 0.000 | 0.138 | — | 0 (0) | 0.035 |
| hybrid+qwen-ontology | 58 | 26 | 0.379 | 0.000 | 0.192 | — | 0 (0) | 0.231 |
| mistral-ontology | 67 | 29 | 0.478 | 0.000 | 0.138 | — | 0 (0) | 0.035 |
| mistral-open | 60 | 27 | 0.550 | 0.000 | 0.444 | — | 0 (0) | 0.111 |
| qwen-ontology | 48 | 26 | 0.458 | 0.000 | 0.192 | — | 0 (0) | 0.231 |
| qwen-ontozero | 49 | 26 | 0.469 | 0.000 | 0.192 | — | 0 (0) | 0.231 |
| qwen-open | 34 | 9 | 0.735 | 0.000 | 0.111 | — | 0 (0) | 0.222 |

| Method | Rejections (primary reason) |
| --- | --- |
| baseline | low_confidence: 10 |
| hybrid+mistral-ontology | evidence_not_found: 20, invalid_json: 11, subject_not_in_chunk: 11, low_confidence: 10, field_not_in_vocabulary: 5, predicate_not_in_ontology: 2 |
| hybrid+qwen-ontology | low_confidence: 10, evidence_not_found: 9, predicate_not_in_ontology: 8, subject_not_in_chunk: 4, object_not_in_chunk: 1 |
| mistral-ontology | evidence_not_found: 20, invalid_json: 11, subject_not_in_chunk: 11, field_not_in_vocabulary: 5, predicate_not_in_ontology: 2 |
| mistral-open | evidence_not_found: 12, object_not_in_chunk: 12, subject_not_in_chunk: 9, invalid_json: 1 |
| qwen-ontology | evidence_not_found: 9, predicate_not_in_ontology: 8, subject_not_in_chunk: 4, object_not_in_chunk: 1 |
| qwen-ontozero | evidence_not_found: 8, predicate_not_in_ontology: 8, subject_not_in_chunk: 6, object_not_in_chunk: 1 |
| qwen-open | subject_not_in_chunk: 11, object_not_in_chunk: 9, evidence_not_found: 5 |

| Comparison (triplet F1 relaxed) | Mean group ΔF1 | Corpus ΔF1 95% CI | Wilcoxon p | Holm p | Groups |
| --- | ---: | ---: | ---: | ---: | ---: |
| qwen-ontology vs baseline | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 6 |
| mistral-ontology vs baseline | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 6 |
| qwen-ontology vs mistral-ontology | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 6 |
| qwen-ontology vs qwen-ontozero | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 6 |
| hybrid+qwen-ontology vs baseline | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 6 |
| hybrid+mistral-ontology vs baseline | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 6 |

| Comparison (pair F1) | Mean group ΔF1 | Corpus ΔF1 95% CI | Wilcoxon p | Holm p | Groups |
| --- | ---: | ---: | ---: | ---: | ---: |
| qwen-ontology vs baseline | +0.065 | [+0.000, +0.151] | 0.5000 | 1.0000 | 6 |
| mistral-ontology vs baseline | +0.022 | [+0.000, +0.088] | 1.0000 | 1.0000 | 6 |
| qwen-ontology vs mistral-ontology | +0.043 | [+0.000, +0.109] | 0.5000 | 1.0000 | 6 |
| qwen-ontozero vs qwen-open | +0.065 | [+0.000, +0.151] | 0.5000 | 1.0000 | 6 |
| qwen-ontology vs qwen-ontozero | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 6 |
| qwen-ontology vs qwen-open | +0.065 | [+0.000, +0.151] | 0.5000 | 1.0000 | 6 |
| mistral-ontology vs mistral-open | +0.022 | [+0.000, +0.088] | 1.0000 | 1.0000 | 6 |

## strata (source groups: 10)

| Method | Thr. | Triplet F1 relaxed [95% CI] | Triplet F1 strict [95% CI] | P (rel.) | R (rel.) | Observable-only R | Endpoint F1 | Entity F1 rel. | Entity F1 strict |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | 0.65 | 0.775 [0.600, 0.898] | 0.770 [0.597, 0.893] | 0.916 | 0.673 | 0.782 | 0.775 | 0.773 | 0.768 |
| hybrid+mistral-ontology | hyb(0.65/0.00) | 0.766 [0.591, 0.894] | 0.761 [0.587, 0.893] | 0.833 | 0.708 | 0.824 | 0.766 | 0.769 | 0.764 |
| hybrid+qwen-ontology | hyb(0.65/0.00) | 0.783 [0.598, 0.910] | 0.773 [0.591, 0.905] | 0.850 | 0.726 | 0.839 | 0.783 | 0.806 | 0.797 |
| mistral-ontology | 0.00 | 0.587 [0.428, 0.739] | 0.587 [0.428, 0.739] | 0.785 | 0.469 | 0.549 | 0.598 | 0.635 | 0.635 |
| mistral-open | 0.00 | — | — | — | — | 0.078 (pair) | 0.077 | — | — |
| qwen-ontology | 0.00 | 0.744 [0.576, 0.881] | 0.739 [0.569, 0.879] | 0.870 | 0.650 | 0.756 | 0.780 | 0.791 | 0.787 |
| qwen-ontozero | 0.00 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.000 | 0.000 | 0.400 | 0.400 |
| qwen-open | 0.00 | — | — | — | — | 0.062 (pair) | 0.064 | — | — |

Gold triplets: 226; observable in parser output: 193; expressible in the dev vocabulary: 188/226 (0.832).

| Method | Raw triplets | Accepted | Unsupported before | Unsupported after | Accepted, object not in evidence | False-rejection rate | JSON-failed chunks (repaired) | Evidence normalised |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | 166 | 166 | 0.000 | 0.000 | 0.000 | 0.000 | 0 (0) | 0.000 |
| hybrid+mistral-ontology | 280 | 192 | 0.111 | 0.000 | 0.047 | 0.086 | 0 (0) | 0.026 |
| hybrid+qwen-ontology | 247 | 193 | 0.093 | 0.000 | 0.005 | 0.068 | 0 (0) | 0.031 |
| mistral-ontology | 223 | 135 | 0.139 | 0.000 | 0.118 | 0.118 | 0 (0) | 0.044 |
| mistral-open | 181 | 165 | 0.088 | 0.000 | 0.176 | — | 0 (0) | 0.164 |
| qwen-ontology | 223 | 169 | 0.103 | 0.000 | 0.006 | 0.075 | 0 (0) | 0.095 |
| qwen-ontozero | 184 | 94 | 0.250 | 0.000 | 0.043 | 0.833 | 0 (0) | 0.074 |
| qwen-open | 184 | 147 | 0.201 | 0.000 | 0.082 | — | 0 (1) | 0.095 |

| Method | Rejections (primary reason) |
| --- | --- |
| baseline | — |
| hybrid+mistral-ontology | field_not_in_vocabulary: 67, evidence_not_found: 21 |
| hybrid+qwen-ontology | field_not_in_vocabulary: 37, evidence_not_found: 14, predicate_not_in_ontology: 2, duplicate: 1 |
| mistral-ontology | field_not_in_vocabulary: 67, evidence_not_found: 21 |
| mistral-open | evidence_not_found: 10, object_not_in_chunk: 5, subject_not_in_chunk: 1 |
| qwen-ontology | field_not_in_vocabulary: 37, evidence_not_found: 14, predicate_not_in_ontology: 2, duplicate: 1 |
| qwen-ontozero | field_not_in_vocabulary: 61, subject_not_in_chunk: 15, evidence_not_found: 9, object_not_in_chunk: 5 |
| qwen-open | evidence_not_found: 23, object_not_in_chunk: 9, subject_not_in_chunk: 5 |

| Comparison (triplet F1 relaxed) | Mean group ΔF1 | Corpus ΔF1 95% CI | Wilcoxon p | Holm p | Groups |
| --- | ---: | ---: | ---: | ---: | ---: |
| qwen-ontology vs baseline | -0.025 | [-0.103, +0.052] | 0.5625 | 1.0000 | 10 |
| mistral-ontology vs baseline | -0.156 | [-0.292, -0.055] | 0.0469 | 0.1875 | 10 |
| qwen-ontology vs mistral-ontology | +0.131 | [+0.095, +0.201] | 0.0078 | 0.0469 | 10 |
| qwen-ontology vs qwen-ontozero | +0.687 | [+0.576, +0.881] | 0.0078 | 0.0469 | 10 |
| hybrid+qwen-ontology vs baseline | +0.012 | [-0.034, +0.062] | 1.0000 | 1.0000 | 10 |
| hybrid+mistral-ontology vs baseline | +0.001 | [-0.048, +0.049] | 0.8750 | 1.0000 | 10 |

| Comparison (pair F1) | Mean group ΔF1 | Corpus ΔF1 95% CI | Wilcoxon p | Holm p | Groups |
| --- | ---: | ---: | ---: | ---: | ---: |
| qwen-ontology vs baseline | +0.009 | [-0.040, +0.067] | 0.8438 | 0.8438 | 10 |
| mistral-ontology vs baseline | -0.150 | [-0.280, -0.050] | 0.0469 | 0.1406 | 10 |
| qwen-ontology vs mistral-ontology | +0.159 | [+0.101, +0.256] | 0.0078 | 0.0547 | 10 |
| qwen-ontozero vs qwen-open | -0.086 | [-0.166, +0.000] | 0.2500 | 0.5000 | 10 |
| qwen-ontology vs qwen-ontozero | +0.721 | [+0.599, +0.912] | 0.0078 | 0.0547 | 10 |
| qwen-ontology vs qwen-open | +0.636 | [+0.467, +0.886] | 0.0098 | 0.0547 | 10 |
| mistral-ontology vs mistral-open | +0.456 | [+0.370, +0.654] | 0.0078 | 0.0547 | 10 |

## Confidence profile and threshold rule (LLM methods)

| Method | Triplets | Most common confidence | Share at that value | Distinct values | Threshold | Rule applied |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| mistral-ontology | 301 | 0.95 | 0.738 | 5 | 0.00 | — |
| mistral-open | 242 | 1.0 | 0.851 | 5 | 0.00 | — |
| qwen-ontology | 271 | 0.95 | 0.823 | 3 | 0.00 | — |
| qwen-ontozero | 233 | 1.0 | 0.927 | 2 | 0.00 | — |
| qwen-open | 218 | 1.0 | 0.826 | 3 | 0.00 | — |

## Vocabulary diagnostic (pair F1 with full validation vs grounding-only validation)

| Method | Dataset | Pair F1 full | Pair F1 grounding-only | Pair TP full | Pair TP grounding-only | Triplet TP | Gold |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| mistral-ontology | funsd | 0.031 | 0.029 | 1 | 1 | 0 | 35 |
| mistral-ontology | strata | 0.598 | 0.589 | 108 | 123 | 106 | 226 |
| qwen-ontology | funsd | 0.066 | 0.066 | 2 | 2 | 0 | 35 |
| qwen-ontology | strata | 0.780 | 0.739 | 154 | 157 | 147 | 226 |
| qwen-ontozero | funsd | 0.066 | 0.066 | 2 | 2 | 0 | 35 |
| qwen-ontozero | strata | 0.000 | 0.071 | 0 | 13 | 0 | 226 |

## Hybrid composition (all chunks of the split)

| Method | From baseline | Added from LLM | LLM skipped (slot filled) |
| --- | ---: | ---: | ---: |
| hybrid+mistral-ontology | 166 | 55 | 109 |
| hybrid+qwen-ontology | 166 | 57 | 142 |

## Calibration (LLM self-reported confidence vs relaxed correctness; grounded, in-ontology triplets at threshold 0)

| Method | n | ECE |
| --- | ---: | ---: |
| mistral-ontology | 164 | 0.309 |
| mistral-open | 192 | 0.989 |
| qwen-ontology | 195 | 0.197 |
| qwen-ontozero | 120 | 0.988 |
| qwen-open | 156 | 0.990 |

Reliability table: mistral-ontology

| Bin | n | Mean confidence | Accuracy |
| --- | ---: | ---: | ---: |
| 0.8–0.9 | 3 | 0.800 | 0.000 |
| 0.9–1.0 | 161 | 0.958 | 0.658 |

Reliability table: mistral-open

| Bin | n | Mean confidence | Accuracy |
| --- | ---: | ---: | ---: |
| 0.8–0.9 | 3 | 0.800 | 0.000 |
| 0.9–1.0 | 189 | 0.992 | 0.000 |

Reliability table: qwen-ontology

| Bin | n | Mean confidence | Accuracy |
| --- | ---: | ---: | ---: |
| 0.9–1.0 | 195 | 0.951 | 0.754 |

Reliability table: qwen-ontozero

| Bin | n | Mean confidence | Accuracy |
| --- | ---: | ---: | ---: |
| 0.9–1.0 | 120 | 0.988 | 0.000 |

Reliability table: qwen-open

| Bin | n | Mean confidence | Accuracy |
| --- | ---: | ---: | ---: |
| 0.9–1.0 | 156 | 0.990 | 0.000 |

## Runtime

| Method | Mean latency (s) | Total (s) | Mean prompt tokens | Mean output tokens |
| --- | ---: | ---: | ---: | ---: |
| hybrid+mistral-ontology | 48.34 | 1256.9 | 4783.7 | 1086.3 |
| hybrid+qwen-ontology | 38.34 | 996.8 | 4238.0 | 885.7 |
| mistral-ontology | 48.34 | 1256.9 | 4783.7 | 1086.3 |
| mistral-open | 33.85 | 880.2 | 579.3 | 876.6 |
| qwen-ontology | 38.34 | 996.8 | 4238.0 | 885.7 |
| qwen-ontozero | 35.43 | 921.1 | 1258.8 | 866.0 |
| qwen-open | 38.69 | 1006.0 | 692.7 | 957.0 |

## Error analysis (counts)

| Bucket | baseline | hybrid+mistral-ontology | hybrid+qwen-ontology | mistral-ontology | mistral-open | qwen-ontology | qwen-ontozero | qwen-open |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fn:missed | 48 | 26 | 26 | 57 | 160 | 33 | 96 | 155 |
| fn:missing_table_row | 0 | 0 | 0 | 4 | 21 | 0 | 30 | 27 |
| fn:ocr_error | 61 | 61 | 60 | 62 | 62 | 61 | 62 | 62 |
| fn:rejected_by_validator | 0 | 11 | 8 | 17 | 2 | 10 | 14 | 3 |
| fn:wrong_field | 0 | 1 | 2 | 5 | 16 | 9 | 2 | 14 |
| fn:wrong_subject | 0 | 2 | 1 | 4 | 0 | 1 | 56 | 0 |
| fp:evidence_does_not_contain_object | 0 | 13 | 6 | 14 | 41 | 6 | 8 | 13 |
| fp:outside_annotation_scope_or_invented | 5 | 31 | 30 | 26 | 53 | 25 | 31 | 53 |
| fp:wrong_field_or_subject | 2 | 7 | 11 | 5 | 98 | 9 | 79 | 90 |
| fp:wrong_value | 7 | 10 | 8 | 7 | 0 | 8 | 1 | 0 |
| rejected:invented_value | 0 | 0 | 1 | 0 | 17 | 1 | 6 | 18 |
