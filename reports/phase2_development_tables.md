# Phase 2 tables: development

Scored chunks: 36. Excluded from scoring: 3 (few-shot chunks, development only). Unreferenced chunks (extracted, not scored): 1. Not run: none.

## Comparison summary

Pair F1 = (subject value, object value), relaxed, predicate/field ignored; reported for every method. Triplet F1 is reported only for methods using the ontology vocabulary (— for open mode). Open mode is validated with grounding checks only. Unsupported = evidence, subject or object not found in the chunk.

### funsd

| Method | Thr. | Pair F1 [95% CI] | Triplet F1 relaxed [95% CI] | Triplet F1 strict | Entity-value F1 | Unsupported before → after | False-rejection rate (multi-span / single-span rule) | JSON failures (chunks) | Mean latency (s) | Anchor-dependent matches (triplet / pair) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | 0.65 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.000 → — | — / — | 0/4 | — | 0 / 0 |
| hybrid+mistral-ontology | hyb(0.65/0.00) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.426 → 0.000 | — / — | 0/4 | 53.54 | 0 / 0 |
| hybrid+mistral-ontologyv2 | hyb(0.65/0.00) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.030 | 0.374 → 0.000 | — / — | 0/4 | 58.5 | 0 / 0 |
| hybrid+qwen-ontology | hyb(0.65/0.00) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.783 → — | — / — | 0/4 | 42.25 | 0 / 0 |
| hybrid+qwen-ontologyv2 | hyb(0.65/0.00) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.346 → 0.000 | — / — | 0/4 | 33.96 | 0 / 0 |
| hybrid+qwen-ontozero | hyb(0.65/0.00) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.783 → — | — / — | 0/4 | 29.23 | 0 / 0 |
| mistral-ontology | 0.00 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.464 → 0.000 | — / — | 0/4 | 53.54 | 0 / 0 |
| mistral-ontologyv2 | 0.00 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.030 | 0.390 → 0.000 | — / — | 0/4 | 58.5 | 0 / 0 |
| mistral-open | 0.00 | 0.000 [0.000, 0.000] | — | — | 0.000 | 0.286 → 0.000 | — / — | 0/4 | 36.79 | — / 0 |
| qwen-ontology | 0.00 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 1.000 → — | — / — | 0/4 | 42.25 | 0 / 0 |
| qwen-ontologyv2 | 0.00 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.429 → 0.000 | — / — | 0/4 | 33.96 | 0 / 0 |
| qwen-ontozero | 0.00 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 1.000 → — | — / — | 0/4 | 29.23 | 0 / 0 |
| qwen-open | 0.00 | 0.000 [0.000, 0.000] | — | — | 0.000 | 0.423 → 0.000 | — / — | 0/4 | 30.5 | — / 0 |

### massmutual

| Method | Thr. | Pair F1 [95% CI] | Triplet F1 relaxed [95% CI] | Triplet F1 strict | Entity-value F1 | Unsupported before → after | False-rejection rate (multi-span / single-span rule) | JSON failures (chunks) | Mean latency (s) | Anchor-dependent matches (triplet / pair) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | 0.65 | 0.320 [0.320, 0.320] | 0.320 [0.320, 0.320] | 0.320 | 0.370 | 0.000 → 0.000 | 0.000 / 0.000 | 0/6 | — | 0 / 0 |
| hybrid+mistral-ontology | hyb(0.65/0.00) | 0.254 [0.254, 0.254] | 0.254 [0.254, 0.254] | 0.254 | 0.400 | 0.192 → 0.000 | 0.111 / — | 0/6 | 53.54 | 0 / 0 |
| hybrid+mistral-ontologyv2 | hyb(0.65/0.00) | 0.267 [0.267, 0.267] | 0.267 [0.267, 0.267] | 0.267 | 0.400 | 0.284 → 0.000 | 0.000 / — | 0/6 | 58.5 | 0 / 0 |
| hybrid+qwen-ontology | hyb(0.65/0.00) | 0.286 [0.286, 0.286] | 0.286 [0.286, 0.286] | 0.286 | 0.467 | 0.157 → 0.000 | 0.000 / — | 0/6 | 42.25 | 0 / 0 |
| hybrid+qwen-ontologyv2 | hyb(0.65/0.00) | 0.222 [0.222, 0.222] | 0.222 [0.222, 0.222] | 0.222 | 0.391 | 0.130 → 0.000 | 0.000 / — | 0/6 | 33.96 | 0 / 0 |
| hybrid+qwen-ontozero | hyb(0.65/0.00) | 0.273 [0.273, 0.273] | 0.273 [0.273, 0.273] | 0.242 | 0.333 | 0.406 → 0.000 | 0.182 / — | 0/6 | 29.23 | 1 / 1 |
| mistral-ontology | 0.00 | 0.035 [0.035, 0.035] | 0.035 [0.035, 0.035] | 0.035 | 0.233 | 0.219 → 0.000 | 0.500 / 0.500 | 0/6 | 53.54 | 0 / 0 |
| mistral-ontologyv2 | 0.00 | 0.037 [0.037, 0.037] | 0.037 [0.037, 0.037] | 0.037 | 0.203 | 0.317 → 0.000 | 0.000 / 0.000 | 0/6 | 58.5 | 0 / 0 |
| mistral-open | 0.00 | 0.132 [0.132, 0.132] | — | — | 0.292 | 0.393 → 0.000 | — / — | 0/6 | 36.79 | — / 0 |
| qwen-ontology | 0.00 | 0.130 [0.130, 0.130] | 0.130 [0.130, 0.130] | 0.130 | 0.449 | 0.183 → 0.000 | 0.000 / 0.000 | 0/6 | 42.25 | 0 / 0 |
| qwen-ontologyv2 | 0.00 | 0.080 [0.080, 0.080] | 0.080 [0.080, 0.080] | 0.080 | 0.372 | 0.150 → 0.000 | 0.000 / 0.000 | 0/6 | 33.96 | 0 / 0 |
| qwen-ontozero | 0.00 | 0.068 [0.068, 0.068] | 0.068 [0.068, 0.068] | 0.000 | 0.125 | 0.481 → 0.000 | 0.500 / 0.500 | 0/6 | 29.23 | 2 / 2 |
| qwen-open | 0.00 | 0.028 [0.028, 0.028] | — | — | 0.215 | 0.516 → 0.000 | — / — | 0/6 | 30.5 | — / 0 |

### strata

| Method | Thr. | Pair F1 [95% CI] | Triplet F1 relaxed [95% CI] | Triplet F1 strict | Entity-value F1 | Unsupported before → after | False-rejection rate (multi-span / single-span rule) | JSON failures (chunks) | Mean latency (s) | Anchor-dependent matches (triplet / pair) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | 0.65 | 0.891 [0.802, 0.948] | 0.891 [0.802, 0.948] | 0.852 | 0.912 | 0.000 → 0.000 | 0.000 / 0.000 | 0/26 | — | 0 / 0 |
| hybrid+mistral-ontology | hyb(0.65/0.00) | 0.869 [0.745, 0.946] | 0.869 [0.745, 0.946] | 0.832 | 0.917 | 0.108 → 0.000 | 0.097 / — | 0/26 | 53.54 | 0 / 0 |
| hybrid+mistral-ontologyv2 | hyb(0.65/0.00) | 0.850 [0.728, 0.929] | 0.846 [0.723, 0.927] | 0.809 | 0.908 | 0.090 → 0.000 | 0.100 / — | 0/26 | 58.5 | 0 / 0 |
| hybrid+qwen-ontology | hyb(0.65/0.00) | 0.838 [0.742, 0.896] | 0.838 [0.742, 0.896] | 0.801 | 0.905 | 0.102 → 0.000 | 0.118 / — | 0/26 | 42.25 | 0 / 0 |
| hybrid+qwen-ontologyv2 | hyb(0.65/0.00) | 0.847 [0.744, 0.905] | 0.847 [0.744, 0.905] | 0.810 | 0.911 | 0.110 → 0.000 | 0.121 / — | 0/26 | 33.96 | 0 / 0 |
| hybrid+qwen-ontozero | hyb(0.65/0.00) | 0.710 [0.629, 0.767] | 0.710 [0.629, 0.767] | 0.679 | 0.853 | 0.058 → 0.000 | 0.004 / — | 0/26 | 29.23 | 0 / 0 |
| mistral-ontology | 0.00 | 0.689 [0.520, 0.798] | 0.658 [0.450, 0.782] | 0.658 | 0.756 | 0.142 → 0.000 | 0.138 / 0.138 | 0/26 | 53.54 | 0 / 0 |
| mistral-ontologyv2 | 0.00 | 0.665 [0.514, 0.769] | 0.639 [0.456, 0.756] | 0.639 | 0.750 | 0.122 → 0.000 | 0.150 / 0.150 | 0/26 | 58.5 | 0 / 0 |
| mistral-open | 0.00 | 0.008 [0.000, 0.025] | — | — | 0.581 | 0.084 → 0.000 | — / — | 0/26 | 36.79 | — / 0 |
| qwen-ontology | 0.00 | 0.758 [0.591, 0.857] | 0.734 [0.574, 0.841] | 0.734 | 0.828 | 0.121 → 0.000 | 0.142 / 0.142 | 0/26 | 42.25 | 0 / 0 |
| qwen-ontologyv2 | 0.00 | 0.748 [0.587, 0.842] | 0.712 [0.551, 0.814] | 0.712 | 0.814 | 0.130 → 0.000 | 0.150 / 0.150 | 0/26 | 33.96 | 0 / 0 |
| qwen-ontozero | 0.00 | 0.044 [0.000, 0.158] | 0.035 [0.000, 0.120] | 0.035 | 0.509 | 0.130 → 0.000 | 0.125 / 0.125 | 0/26 | 29.23 | 0 / 0 |
| qwen-open | 0.00 | 0.000 [0.000, 0.000] | — | — | 0.511 | 0.140 → 0.000 | — / — | 0/26 | 30.5 | — / 0 |

## funsd (source groups: 4)

| Method | Thr. | Triplet F1 relaxed [95% CI] | Triplet F1 strict [95% CI] | P (rel.) | R (rel.) | Observable-only R | Endpoint F1 | Entity F1 rel. | Entity F1 strict |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | 0.65 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| hybrid+mistral-ontology | hyb(0.65/0.00) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| hybrid+mistral-ontologyv2 | hyb(0.65/0.00) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.000 | 0.000 | 0.024 | 0.024 |
| hybrid+qwen-ontology | hyb(0.65/0.00) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| hybrid+qwen-ontologyv2 | hyb(0.65/0.00) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| hybrid+qwen-ontozero | hyb(0.65/0.00) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| mistral-ontology | 0.00 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| mistral-ontologyv2 | 0.00 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.000 | 0.000 | 0.024 | 0.024 |
| mistral-open | 0.00 | — | — | — | — | 0.000 (pair) | 0.000 | — | — |
| qwen-ontology | 0.00 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| qwen-ontologyv2 | 0.00 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| qwen-ontozero | 0.00 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| qwen-open | 0.00 | — | — | — | — | 0.000 (pair) | 0.000 | — | — |

Gold triplets: 18; observable in parser output: 1; expressible in the dev vocabulary: 18/18 (1.000).

| Method | Raw triplets | Accepted | Unsupported before | Unsupported after | Accepted, object not in evidence | False-rejection rate | JSON-failed chunks (repaired) | Evidence normalised |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | 5 | 0 | 0.000 | — | — | — | 0 (0) | — |
| hybrid+mistral-ontology | 61 | 30 | 0.426 | 0.000 | 0.033 | — | 0 (0) | 0.067 |
| hybrid+mistral-ontologyv2 | 123 | 43 | 0.374 | 0.000 | 0.000 | — | 0 (0) | 0.000 |
| hybrid+qwen-ontology | 23 | 0 | 0.783 | — | — | — | 0 (0) | — |
| hybrid+qwen-ontologyv2 | 26 | 10 | 0.346 | 0.000 | 0.000 | — | 0 (0) | 0.000 |
| hybrid+qwen-ontozero | 23 | 0 | 0.783 | — | — | — | 0 (0) | — |
| mistral-ontology | 56 | 30 | 0.464 | 0.000 | 0.033 | — | 0 (0) | 0.067 |
| mistral-ontologyv2 | 118 | 43 | 0.390 | 0.000 | 0.000 | — | 0 (0) | 0.000 |
| mistral-open | 49 | 35 | 0.286 | 0.000 | 0.057 | — | 0 (0) | 0.657 |
| qwen-ontology | 18 | 0 | 1.000 | — | — | — | 0 (0) | — |
| qwen-ontologyv2 | 21 | 10 | 0.429 | 0.000 | 0.000 | — | 0 (0) | 0.000 |
| qwen-ontozero | 18 | 0 | 1.000 | — | — | — | 0 (0) | — |
| qwen-open | 26 | 15 | 0.423 | 0.000 | 0.267 | — | 0 (0) | 0.067 |

| Method | Rejections (primary reason) |
| --- | --- |
| baseline | low_confidence: 5 |
| hybrid+mistral-ontology | subject_not_in_chunk: 22, low_confidence: 5, evidence_not_found: 4 |
| hybrid+mistral-ontologyv2 | subject_not_in_chunk: 39, predicate_not_in_ontology: 31, low_confidence: 5, evidence_not_found: 3, invalid_json: 3, type_not_in_ontology: 2 |
| hybrid+qwen-ontology | subject_not_in_chunk: 11, evidence_not_found: 7, low_confidence: 5 |
| hybrid+qwen-ontologyv2 | low_confidence: 5, evidence_not_found: 4, subject_not_in_chunk: 4, predicate_not_in_ontology: 2, object_not_in_chunk: 1 |
| hybrid+qwen-ontozero | subject_not_in_chunk: 11, evidence_not_found: 7, low_confidence: 5 |
| mistral-ontology | subject_not_in_chunk: 22, evidence_not_found: 4 |
| mistral-ontologyv2 | subject_not_in_chunk: 39, predicate_not_in_ontology: 31, evidence_not_found: 3, invalid_json: 3, type_not_in_ontology: 2 |
| mistral-open | evidence_not_found: 8, subject_not_in_chunk: 4, object_not_in_chunk: 2 |
| qwen-ontology | subject_not_in_chunk: 11, evidence_not_found: 7 |
| qwen-ontologyv2 | evidence_not_found: 4, subject_not_in_chunk: 4, predicate_not_in_ontology: 2, object_not_in_chunk: 1 |
| qwen-ontozero | subject_not_in_chunk: 11, evidence_not_found: 7 |
| qwen-open | object_not_in_chunk: 6, evidence_not_found: 5 |

| Comparison (triplet F1 relaxed) | Mean group ΔF1 | Corpus ΔF1 95% CI | Wilcoxon p | Holm p | Groups |
| --- | ---: | ---: | ---: | ---: | ---: |
| qwen-ontology vs baseline | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 4 |
| mistral-ontology vs baseline | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 4 |
| qwen-ontology vs mistral-ontology | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 4 |
| qwen-ontology vs qwen-ontozero | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 4 |
| hybrid+qwen-ontologyv2 vs baseline | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 4 |
| hybrid+qwen-ontology vs baseline | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 4 |
| hybrid+mistral-ontologyv2 vs baseline | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 4 |
| hybrid+mistral-ontology vs baseline | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 4 |
| qwen-ontologyv2 vs qwen-ontology | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 4 |
| mistral-ontologyv2 vs mistral-ontology | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 4 |

| Comparison (pair F1) | Mean group ΔF1 | Corpus ΔF1 95% CI | Wilcoxon p | Holm p | Groups |
| --- | ---: | ---: | ---: | ---: | ---: |
| qwen-ontology vs baseline | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 4 |
| mistral-ontology vs baseline | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 4 |
| qwen-ontology vs mistral-ontology | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 4 |
| qwen-ontozero vs qwen-open | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 4 |
| qwen-ontology vs qwen-ontozero | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 4 |
| qwen-ontology vs qwen-open | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 4 |
| mistral-ontology vs mistral-open | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 4 |
| qwen-ontologyv2 vs qwen-ontology | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 4 |
| mistral-ontologyv2 vs mistral-ontology | +0.000 | [+0.000, +0.000] | 1.0000 | 1.0000 | 4 |

## massmutual (source groups: 1)

| Method | Thr. | Triplet F1 relaxed [95% CI] | Triplet F1 strict [95% CI] | P (rel.) | R (rel.) | Observable-only R | Endpoint F1 | Entity F1 rel. | Entity F1 strict |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | 0.65 | 0.320 [0.320, 0.320] | 0.320 [0.320, 0.320] | 1.000 | 0.191 | 0.195 | 0.320 | 0.364 | 0.364 |
| hybrid+mistral-ontology | hyb(0.65/0.00) | 0.254 [0.254, 0.254] | 0.254 [0.254, 0.254] | 0.381 | 0.191 | 0.195 | 0.254 | 0.371 | 0.371 |
| hybrid+mistral-ontologyv2 | hyb(0.65/0.00) | 0.267 [0.267, 0.267] | 0.267 [0.267, 0.267] | 0.444 | 0.191 | 0.195 | 0.267 | 0.382 | 0.382 |
| hybrid+qwen-ontology | hyb(0.65/0.00) | 0.286 [0.286, 0.286] | 0.286 [0.286, 0.286] | 0.286 | 0.286 | 0.293 | 0.286 | 0.473 | 0.473 |
| hybrid+qwen-ontologyv2 | hyb(0.65/0.00) | 0.222 [0.222, 0.222] | 0.222 [0.222, 0.222] | 0.231 | 0.214 | 0.220 | 0.222 | 0.400 | 0.400 |
| hybrid+qwen-ontozero | hyb(0.65/0.00) | 0.273 [0.273, 0.273] | 0.242 [0.242, 0.242] | 0.375 | 0.214 | 0.220 | 0.273 | 0.324 | 0.324 |
| mistral-ontology | 0.00 | 0.035 [0.035, 0.035] | 0.035 [0.035, 0.035] | 0.067 | 0.024 | 0.024 | 0.035 | 0.188 | 0.188 |
| mistral-ontologyv2 | 0.00 | 0.037 [0.037, 0.037] | 0.037 [0.037, 0.037] | 0.083 | 0.024 | 0.024 | 0.037 | 0.194 | 0.194 |
| mistral-open | 0.00 | — | — | — | — | 0.122 (pair) | 0.132 | — | — |
| qwen-ontology | 0.00 | 0.130 [0.130, 0.130] | 0.130 [0.130, 0.130] | 0.143 | 0.119 | 0.122 | 0.130 | 0.422 | 0.422 |
| qwen-ontologyv2 | 0.00 | 0.080 [0.080, 0.080] | 0.080 [0.080, 0.080] | 0.091 | 0.071 | 0.073 | 0.080 | 0.345 | 0.345 |
| qwen-ontozero | 0.00 | 0.068 [0.068, 0.068] | 0.000 [0.000, 0.000] | 0.118 | 0.048 | 0.049 | 0.068 | 0.092 | 0.092 |
| qwen-open | 0.00 | — | — | — | — | 0.024 (pair) | 0.028 | — | — |

Gold triplets: 42; observable in parser output: 41; expressible in the dev vocabulary: 42/42 (1.000).

| Method | Raw triplets | Accepted | Unsupported before | Unsupported after | Accepted, object not in evidence | False-rejection rate | JSON-failed chunks (repaired) | Evidence normalised |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | 11 | 8 | 0.000 | 0.000 | 0.000 | 0.000 | 0 (0) | 0.000 |
| hybrid+mistral-ontology | 73 | 21 | 0.192 | 0.000 | 0.286 | 0.111 | 0 (0) | 0.429 |
| hybrid+mistral-ontologyv2 | 88 | 18 | 0.284 | 0.000 | 0.222 | 0.000 | 0 (1) | 0.278 |
| hybrid+qwen-ontology | 70 | 42 | 0.157 | 0.000 | 0.024 | 0.000 | 0 (0) | 0.238 |
| hybrid+qwen-ontologyv2 | 69 | 39 | 0.130 | 0.000 | 0.051 | 0.000 | 0 (0) | 0.231 |
| hybrid+qwen-ontozero | 64 | 24 | 0.406 | 0.000 | 0.042 | 0.182 | 0 (0) | 0.292 |
| mistral-ontology | 64 | 15 | 0.219 | 0.000 | 0.400 | 0.500 | 0 (0) | 0.600 |
| mistral-ontologyv2 | 79 | 12 | 0.317 | 0.000 | 0.333 | 0.000 | 0 (1) | 0.417 |
| mistral-open | 56 | 34 | 0.393 | 0.000 | 0.353 | — | 0 (0) | 0.735 |
| qwen-ontology | 60 | 35 | 0.183 | 0.000 | 0.029 | 0.000 | 0 (0) | 0.286 |
| qwen-ontologyv2 | 60 | 33 | 0.150 | 0.000 | 0.061 | 0.000 | 0 (0) | 0.273 |
| qwen-ontozero | 54 | 17 | 0.481 | 0.000 | 0.059 | 0.500 | 0 (0) | 0.412 |
| qwen-open | 62 | 30 | 0.516 | 0.000 | 0.067 | — | 0 (0) | 0.200 |

| Method | Rejections (primary reason) |
| --- | --- |
| baseline | field_not_in_vocabulary: 3 |
| hybrid+mistral-ontology | field_not_in_vocabulary: 36, predicate_not_in_ontology: 5, type_not_in_ontology: 5, evidence_not_found: 3, object_not_in_chunk: 3 |
| hybrid+mistral-ontologyv2 | field_not_in_vocabulary: 45, evidence_not_found: 9, type_not_in_ontology: 6, object_not_in_chunk: 5, predicate_not_in_ontology: 5 |
| hybrid+qwen-ontology | field_not_in_vocabulary: 26, object_not_in_chunk: 2 |
| hybrid+qwen-ontologyv2 | field_not_in_vocabulary: 26, evidence_not_found: 3, object_not_in_chunk: 1 |
| hybrid+qwen-ontozero | field_not_in_vocabulary: 17, object_not_in_chunk: 7, predicate_not_in_ontology: 6, subject_not_in_chunk: 6, evidence_not_found: 4 |
| mistral-ontology | field_not_in_vocabulary: 33, predicate_not_in_ontology: 5, type_not_in_ontology: 5, evidence_not_found: 3, object_not_in_chunk: 3 |
| mistral-ontologyv2 | field_not_in_vocabulary: 42, evidence_not_found: 9, type_not_in_ontology: 6, object_not_in_chunk: 5, predicate_not_in_ontology: 5 |
| mistral-open | evidence_not_found: 14, object_not_in_chunk: 7, invalid_json: 1, subject_not_in_chunk: 1 |
| qwen-ontology | field_not_in_vocabulary: 23, object_not_in_chunk: 2 |
| qwen-ontologyv2 | field_not_in_vocabulary: 23, evidence_not_found: 3, object_not_in_chunk: 1 |
| qwen-ontozero | field_not_in_vocabulary: 14, object_not_in_chunk: 7, predicate_not_in_ontology: 6, subject_not_in_chunk: 6, evidence_not_found: 4 |
| qwen-open | object_not_in_chunk: 23, evidence_not_found: 7, subject_not_in_chunk: 2 |

| Comparison (triplet F1 relaxed) | Mean group ΔF1 | Corpus ΔF1 95% CI | Wilcoxon p | Holm p | Groups |
| --- | ---: | ---: | ---: | ---: | ---: |
| qwen-ontology vs baseline | -0.190 | [-0.190, -0.190] | 1.0000 | 1.0000 | 1 |
| mistral-ontology vs baseline | -0.285 | [-0.285, -0.285] | 1.0000 | 1.0000 | 1 |
| qwen-ontology vs mistral-ontology | +0.095 | [+0.095, +0.095] | 1.0000 | 1.0000 | 1 |
| qwen-ontology vs qwen-ontozero | +0.062 | [+0.062, +0.062] | 1.0000 | 1.0000 | 1 |
| hybrid+qwen-ontologyv2 vs baseline | -0.098 | [-0.098, -0.098] | 1.0000 | 1.0000 | 1 |
| hybrid+qwen-ontology vs baseline | -0.034 | [-0.034, -0.034] | 1.0000 | 1.0000 | 1 |
| hybrid+mistral-ontologyv2 vs baseline | -0.053 | [-0.053, -0.053] | 1.0000 | 1.0000 | 1 |
| hybrid+mistral-ontology vs baseline | -0.066 | [-0.066, -0.066] | 1.0000 | 1.0000 | 1 |
| qwen-ontologyv2 vs qwen-ontology | -0.050 | [-0.050, -0.050] | 1.0000 | 1.0000 | 1 |
| mistral-ontologyv2 vs mistral-ontology | +0.002 | [+0.002, +0.002] | 1.0000 | 1.0000 | 1 |

| Comparison (pair F1) | Mean group ΔF1 | Corpus ΔF1 95% CI | Wilcoxon p | Holm p | Groups |
| --- | ---: | ---: | ---: | ---: | ---: |
| qwen-ontology vs baseline | -0.190 | [-0.190, -0.190] | 1.0000 | 1.0000 | 1 |
| mistral-ontology vs baseline | -0.285 | [-0.285, -0.285] | 1.0000 | 1.0000 | 1 |
| qwen-ontology vs mistral-ontology | +0.095 | [+0.095, +0.095] | 1.0000 | 1.0000 | 1 |
| qwen-ontozero vs qwen-open | +0.040 | [+0.040, +0.040] | 1.0000 | 1.0000 | 1 |
| qwen-ontology vs qwen-ontozero | +0.062 | [+0.062, +0.062] | 1.0000 | 1.0000 | 1 |
| qwen-ontology vs qwen-open | +0.102 | [+0.102, +0.102] | 1.0000 | 1.0000 | 1 |
| mistral-ontology vs mistral-open | -0.097 | [-0.097, -0.097] | 1.0000 | 1.0000 | 1 |
| qwen-ontologyv2 vs qwen-ontology | -0.050 | [-0.050, -0.050] | 1.0000 | 1.0000 | 1 |
| mistral-ontologyv2 vs mistral-ontology | +0.002 | [+0.002, +0.002] | 1.0000 | 1.0000 | 1 |

## strata (source groups: 9)

| Method | Thr. | Triplet F1 relaxed [95% CI] | Triplet F1 strict [95% CI] | P (rel.) | R (rel.) | Observable-only R | Endpoint F1 | Entity F1 rel. | Entity F1 strict |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | 0.65 | 0.891 [0.802, 0.948] | 0.852 [0.733, 0.933] | 0.931 | 0.855 | 0.932 | 0.891 | 0.911 | 0.900 |
| hybrid+mistral-ontology | hyb(0.65/0.00) | 0.869 [0.745, 0.946] | 0.832 [0.689, 0.927] | 0.872 | 0.866 | 0.945 | 0.869 | 0.912 | 0.900 |
| hybrid+mistral-ontologyv2 | hyb(0.65/0.00) | 0.846 [0.723, 0.927] | 0.809 [0.672, 0.907] | 0.831 | 0.862 | 0.940 | 0.850 | 0.902 | 0.892 |
| hybrid+qwen-ontology | hyb(0.65/0.00) | 0.838 [0.742, 0.896] | 0.801 [0.682, 0.883] | 0.811 | 0.866 | 0.945 | 0.838 | 0.901 | 0.891 |
| hybrid+qwen-ontologyv2 | hyb(0.65/0.00) | 0.847 [0.744, 0.905] | 0.810 [0.682, 0.896] | 0.829 | 0.866 | 0.945 | 0.847 | 0.908 | 0.897 |
| hybrid+qwen-ontozero | hyb(0.65/0.00) | 0.710 [0.629, 0.767] | 0.679 [0.570, 0.756] | 0.607 | 0.855 | 0.932 | 0.710 | 0.844 | 0.833 |
| mistral-ontology | 0.00 | 0.658 [0.450, 0.782] | 0.658 [0.450, 0.782] | 0.813 | 0.552 | 0.630 | 0.689 | 0.747 | 0.743 |
| mistral-ontologyv2 | 0.00 | 0.639 [0.456, 0.756] | 0.639 [0.456, 0.756] | 0.780 | 0.541 | 0.617 | 0.665 | 0.743 | 0.739 |
| mistral-open | 0.00 | — | — | — | — | 0.009 (pair) | 0.008 | — | — |
| qwen-ontology | 0.00 | 0.734 [0.574, 0.841] | 0.734 [0.574, 0.841] | 0.784 | 0.690 | 0.787 | 0.758 | 0.826 | 0.826 |
| qwen-ontologyv2 | 0.00 | 0.712 [0.551, 0.814] | 0.712 [0.551, 0.814] | 0.767 | 0.664 | 0.757 | 0.748 | 0.813 | 0.809 |
| qwen-ontozero | 0.00 | 0.035 [0.000, 0.120] | 0.035 [0.000, 0.120] | 0.051 | 0.026 | 0.030 | 0.044 | 0.494 | 0.490 |
| qwen-open | 0.00 | — | — | — | — | 0.000 (pair) | 0.000 | — | — |

Gold triplets: 268; observable in parser output: 235; expressible in the dev vocabulary: 268/268 (1.000).

| Method | Raw triplets | Accepted | Unsupported before | Unsupported after | Accepted, object not in evidence | False-rejection rate | JSON-failed chunks (repaired) | Evidence normalised |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | 246 | 246 | 0.000 | 0.000 | 0.000 | 0.000 | 0 (0) | 0.000 |
| hybrid+mistral-ontology | 351 | 266 | 0.108 | 0.000 | 0.004 | 0.097 | 0 (0) | 0.038 |
| hybrid+mistral-ontologyv2 | 354 | 278 | 0.090 | 0.000 | 0.025 | 0.100 | 0 (0) | 0.022 |
| hybrid+qwen-ontology | 323 | 286 | 0.102 | 0.000 | 0.000 | 0.118 | 0 (0) | 0.049 |
| hybrid+qwen-ontologyv2 | 317 | 280 | 0.110 | 0.000 | 0.000 | 0.121 | 0 (0) | 0.032 |
| hybrid+qwen-ontozero | 432 | 377 | 0.058 | 0.000 | 0.000 | 0.004 | 0 (0) | 0.045 |
| mistral-ontology | 267 | 182 | 0.142 | 0.000 | 0.050 | 0.138 | 0 (0) | 0.099 |
| mistral-ontologyv2 | 262 | 186 | 0.122 | 0.000 | 0.038 | 0.150 | 0 (0) | 0.086 |
| mistral-open | 239 | 219 | 0.084 | 0.000 | 0.192 | — | 0 (0) | 0.146 |
| qwen-ontology | 273 | 236 | 0.121 | 0.000 | 0.009 | 0.142 | 0 (0) | 0.140 |
| qwen-ontologyv2 | 269 | 232 | 0.130 | 0.000 | 0.013 | 0.150 | 0 (0) | 0.108 |
| qwen-ontozero | 193 | 138 | 0.130 | 0.000 | 0.000 | 0.125 | 0 (0) | 0.138 |
| qwen-open | 193 | 166 | 0.140 | 0.000 | 0.066 | — | 0 (0) | 0.145 |

| Method | Rejections (primary reason) |
| --- | --- |
| baseline | — |
| hybrid+mistral-ontology | field_not_in_vocabulary: 49, evidence_not_found: 25, subject_not_in_chunk: 8, object_not_in_chunk: 2, predicate_not_in_ontology: 1 |
| hybrid+mistral-ontologyv2 | field_not_in_vocabulary: 44, evidence_not_found: 22, subject_not_in_chunk: 8, predicate_not_in_ontology: 1, type_not_in_ontology: 1 |
| hybrid+qwen-ontology | evidence_not_found: 23, subject_not_in_chunk: 10, field_not_in_vocabulary: 3, duplicate: 1 |
| hybrid+qwen-ontologyv2 | evidence_not_found: 23, subject_not_in_chunk: 10, duplicate: 1, field_not_in_vocabulary: 1, predicate_not_in_ontology: 1, type_not_in_ontology: 1 |
| hybrid+qwen-ontozero | field_not_in_vocabulary: 36, evidence_not_found: 12, object_not_in_chunk: 4, subject_not_in_chunk: 2, duplicate: 1 |
| mistral-ontology | field_not_in_vocabulary: 49, evidence_not_found: 25, subject_not_in_chunk: 8, object_not_in_chunk: 2, predicate_not_in_ontology: 1 |
| mistral-ontologyv2 | field_not_in_vocabulary: 44, evidence_not_found: 22, subject_not_in_chunk: 8, predicate_not_in_ontology: 1, type_not_in_ontology: 1 |
| mistral-open | evidence_not_found: 10, object_not_in_chunk: 6, subject_not_in_chunk: 4, invalid_json: 1 |
| qwen-ontology | evidence_not_found: 23, subject_not_in_chunk: 10, field_not_in_vocabulary: 3, duplicate: 1 |
| qwen-ontologyv2 | evidence_not_found: 23, subject_not_in_chunk: 10, duplicate: 1, field_not_in_vocabulary: 1, predicate_not_in_ontology: 1, type_not_in_ontology: 1 |
| qwen-ontozero | field_not_in_vocabulary: 36, evidence_not_found: 12, object_not_in_chunk: 4, subject_not_in_chunk: 2, duplicate: 1 |
| qwen-open | evidence_not_found: 22, object_not_in_chunk: 4, subject_not_in_chunk: 1 |

| Comparison (triplet F1 relaxed) | Mean group ΔF1 | Corpus ΔF1 95% CI | Wilcoxon p | Holm p | Groups |
| --- | ---: | ---: | ---: | ---: | ---: |
| qwen-ontology vs baseline | -0.183 | [-0.272, -0.053] | 0.0781 | 0.6250 | 9 |
| mistral-ontology vs baseline | -0.271 | [-0.364, -0.146] | 0.0039 | 0.0391 | 9 |
| qwen-ontology vs mistral-ontology | +0.088 | [+0.009, +0.167] | 0.0977 | 0.6250 | 9 |
| qwen-ontology vs qwen-ontozero | +0.633 | [+0.508, +0.821] | 0.0039 | 0.0391 | 9 |
| hybrid+qwen-ontologyv2 vs baseline | -0.043 | [-0.080, -0.010] | 0.1094 | 0.6250 | 9 |
| hybrid+qwen-ontology vs baseline | -0.045 | [-0.087, -0.010] | 0.0781 | 0.6250 | 9 |
| hybrid+mistral-ontologyv2 vs baseline | -0.036 | [-0.082, -0.011] | 0.0781 | 0.6250 | 9 |
| hybrid+mistral-ontology vs baseline | -0.022 | [-0.063, +0.006] | 0.4688 | 0.9375 | 9 |
| qwen-ontologyv2 vs qwen-ontology | -0.020 | [-0.058, +0.001] | 0.2500 | 0.7500 | 9 |
| mistral-ontologyv2 vs mistral-ontology | -0.009 | [-0.045, +0.013] | 0.5781 | 0.9375 | 9 |

| Comparison (pair F1) | Mean group ΔF1 | Corpus ΔF1 95% CI | Wilcoxon p | Holm p | Groups |
| --- | ---: | ---: | ---: | ---: | ---: |
| qwen-ontology vs baseline | -0.165 | [-0.243, -0.045] | 0.0781 | 0.3906 | 9 |
| mistral-ontology vs baseline | -0.225 | [-0.298, -0.132] | 0.0039 | 0.0352 | 9 |
| qwen-ontology vs mistral-ontology | +0.060 | [+0.018, +0.127] | 0.1094 | 0.4375 | 9 |
| qwen-ontozero vs qwen-open | +0.071 | [+0.000, +0.158] | 0.5000 | 1.0000 | 9 |
| qwen-ontology vs qwen-ontozero | +0.634 | [+0.505, +0.835] | 0.0039 | 0.0352 | 9 |
| qwen-ontology vs qwen-open | +0.705 | [+0.591, +0.857] | 0.0039 | 0.0352 | 9 |
| mistral-ontology vs mistral-open | +0.640 | [+0.512, +0.794] | 0.0039 | 0.0352 | 9 |
| qwen-ontologyv2 vs qwen-ontology | -0.002 | [-0.037, +0.010] | 0.8125 | 1.0000 | 9 |
| mistral-ontologyv2 vs mistral-ontology | -0.015 | [-0.041, +0.005] | 0.3750 | 1.0000 | 9 |

## Confidence profile and threshold rule (LLM methods)

| Method | Triplets | Most common confidence | Share at that value | Distinct values | Threshold | Rule applied |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| mistral-ontology | 387 | 0.95 | 0.855 | 3 | 0.00 | verbalised confidence has no signal: 85.5% of triplets at 0.95 (> 80%); threshold set to 0, grounding only |
| mistral-ontologyv2 | 462 | 1.0 | 0.896 | 4 | 0.00 | verbalised confidence has no signal: 89.6% of triplets at 1.0 (> 80%); threshold set to 0, grounding only |
| mistral-open | 346 | 1.0 | 0.870 | 5 | 0.00 | verbalised confidence has no signal: 87.0% of triplets at 1.0 (> 80%); threshold set to 0, grounding only |
| qwen-ontology | 351 | 0.95 | 0.972 | 3 | 0.00 | verbalised confidence has no signal: 97.2% of triplets at 0.95 (> 80%); threshold set to 0, grounding only |
| qwen-ontologyv2 | 350 | 0.9 | 1.000 | 1 | 0.00 | verbalised confidence has no signal: 100.0% of triplets at 0.9 (> 80%); threshold set to 0, grounding only |
| qwen-ontozero | 265 | 1.0 | 0.936 | 3 | 0.00 | verbalised confidence has no signal: 93.6% of triplets at 1.0 (> 80%); threshold set to 0, grounding only |
| qwen-open | 281 | 1.0 | 0.879 | 4 | 0.00 | verbalised confidence has no signal: 87.9% of triplets at 1.0 (> 80%); threshold set to 0, grounding only |

## Vocabulary diagnostic (pair F1 with full validation vs grounding-only validation)

| Method | Dataset | Pair F1 full | Pair F1 grounding-only | Pair TP full | Pair TP grounding-only | Triplet TP | Gold |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| mistral-ontology | funsd | 0.000 | 0.000 | 0 | 0 | 0 | 18 |
| mistral-ontology | massmutual | 0.035 | 0.087 | 1 | 4 | 1 | 42 |
| mistral-ontology | strata | 0.689 | 0.700 | 155 | 174 | 148 | 268 |
| mistral-ontologyv2 | funsd | 0.000 | 0.000 | 0 | 0 | 0 | 18 |
| mistral-ontologyv2 | massmutual | 0.037 | 0.042 | 1 | 2 | 1 | 42 |
| mistral-ontologyv2 | strata | 0.665 | 0.679 | 151 | 169 | 145 | 268 |
| qwen-ontology | funsd | 0.000 | 0.000 | 0 | 0 | 0 | 18 |
| qwen-ontology | massmutual | 0.130 | 0.132 | 5 | 6 | 5 | 42 |
| qwen-ontology | strata | 0.758 | 0.753 | 191 | 191 | 185 | 268 |
| qwen-ontologyv2 | funsd | 0.000 | 0.000 | 0 | 0 | 0 | 18 |
| qwen-ontologyv2 | massmutual | 0.080 | 0.065 | 3 | 3 | 3 | 42 |
| qwen-ontologyv2 | strata | 0.748 | 0.747 | 187 | 187 | 178 | 268 |
| qwen-ontozero | funsd | 0.000 | 0.000 | 0 | 0 | 0 | 18 |
| qwen-ontozero | massmutual | 0.068 | 0.057 | 2 | 2 | 2 | 42 |
| qwen-ontozero | strata | 0.044 | 0.041 | 9 | 9 | 7 | 268 |

## Hybrid composition (all chunks of the split)

| Method | From baseline | Added from LLM | LLM skipped (slot filled) |
| --- | ---: | ---: | ---: |
| hybrid+mistral-ontology | 291 | 63 | 193 |
| hybrid+mistral-ontologyv2 | 291 | 89 | 182 |
| hybrid+qwen-ontology | 291 | 77 | 233 |
| hybrid+qwen-ontologyv2 | 291 | 76 | 235 |
| hybrid+qwen-ontozero | 291 | 163 | 8 |

## Calibration (LLM self-reported confidence vs relaxed correctness; grounded, in-ontology triplets at threshold 0)

| Method | n | ECE |
| --- | ---: | ---: |
| mistral-ontology | 227 | 0.300 |
| mistral-ontologyv2 | 241 | 0.377 |
| mistral-open | 288 | 0.987 |
| qwen-ontology | 271 | 0.249 |
| qwen-ontologyv2 | 275 | 0.242 |
| qwen-ontozero | 155 | 0.940 |
| qwen-open | 211 | 0.993 |

Reliability table: mistral-ontology

| Bin | n | Mean confidence | Accuracy |
| --- | ---: | ---: | ---: |
| 0.9–1.0 | 227 | 0.956 | 0.656 |

Reliability table: mistral-ontologyv2

| Bin | n | Mean confidence | Accuracy |
| --- | ---: | ---: | ---: |
| 0.6–0.7 | 10 | 0.700 | 0.000 |
| 0.9–1.0 | 231 | 0.995 | 0.632 |

Reliability table: mistral-open

| Bin | n | Mean confidence | Accuracy |
| --- | ---: | ---: | ---: |
| 0.6–0.7 | 2 | 0.700 | 0.000 |
| 0.8–0.9 | 3 | 0.800 | 0.000 |
| 0.9–1.0 | 283 | 0.991 | 0.000 |

Reliability table: qwen-ontology

| Bin | n | Mean confidence | Accuracy |
| --- | ---: | ---: | ---: |
| 0.9–1.0 | 271 | 0.950 | 0.701 |

Reliability table: qwen-ontologyv2

| Bin | n | Mean confidence | Accuracy |
| --- | ---: | ---: | ---: |
| 0.9–1.0 | 275 | 0.900 | 0.658 |

Reliability table: qwen-ontozero

| Bin | n | Mean confidence | Accuracy |
| --- | ---: | ---: | ---: |
| 0.9–1.0 | 155 | 0.998 | 0.058 |

Reliability table: qwen-open

| Bin | n | Mean confidence | Accuracy |
| --- | ---: | ---: | ---: |
| 0.9–1.0 | 211 | 0.993 | 0.000 |

## Runtime

| Method | Mean latency (s) | Total (s) | Mean prompt tokens | Mean output tokens |
| --- | ---: | ---: | ---: | ---: |
| hybrid+mistral-ontology | 53.54 | 1927.3 | 5366.6 | 1017.0 |
| hybrid+mistral-ontologyv2 | 58.5 | 2105.8 | 5489.4 | 1276.0 |
| hybrid+qwen-ontology | 42.25 | 1521.0 | 4759.7 | 806.7 |
| hybrid+qwen-ontologyv2 | 33.96 | 1222.7 | 4628.7 | 800.8 |
| hybrid+qwen-ontozero | 29.23 | 1052.4 | 1317.0 | 746.4 |
| mistral-ontology | 53.54 | 1927.3 | 5366.6 | 1017.0 |
| mistral-ontologyv2 | 58.5 | 2105.8 | 5489.4 | 1276.0 |
| mistral-open | 36.79 | 1324.5 | 560.9 | 915.6 |
| qwen-ontology | 42.25 | 1521.0 | 4759.7 | 806.7 |
| qwen-ontologyv2 | 33.96 | 1222.7 | 4628.7 | 800.8 |
| qwen-ontozero | 29.23 | 1052.4 | 1317.0 | 746.4 |
| qwen-open | 30.5 | 1098.0 | 498.1 | 724.4 |

## Threshold curves (development, relaxed micro-F1 over all scored chunks)

| Threshold | baseline | hybrid+mistral-ontology | hybrid+mistral-ontologyv2 | hybrid+qwen-ontology | hybrid+qwen-ontologyv2 | hybrid+qwen-ontozero | mistral-ontology | mistral-ontologyv2 | mistral-open | qwen-ontology | qwen-ontologyv2 | qwen-ontozero | qwen-open |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.00 | 0.807 | — | — | — | — | — | 0.537 | 0.513 | 0.023 | 0.634 | 0.600 | 0.037 | 0.004 |
| 0.05 | 0.807 | — | — | — | — | — | 0.537 | 0.513 | 0.023 | 0.634 | 0.600 | 0.037 | 0.004 |
| 0.10 | 0.807 | — | — | — | — | — | 0.537 | 0.513 | 0.023 | 0.634 | 0.600 | 0.037 | 0.004 |
| 0.15 | 0.807 | — | — | — | — | — | 0.537 | 0.513 | 0.023 | 0.634 | 0.600 | 0.037 | 0.004 |
| 0.20 | 0.807 | — | — | — | — | — | 0.537 | 0.513 | 0.023 | 0.634 | 0.600 | 0.037 | 0.004 |
| 0.25 | 0.807 | — | — | — | — | — | 0.537 | 0.513 | 0.023 | 0.634 | 0.600 | 0.037 | 0.004 |
| 0.30 | 0.807 | — | — | — | — | — | 0.537 | 0.513 | 0.023 | 0.634 | 0.600 | 0.037 | 0.004 |
| 0.35 | 0.807 | — | — | — | — | — | 0.537 | 0.513 | 0.023 | 0.634 | 0.600 | 0.037 | 0.004 |
| 0.40 | 0.807 | — | — | — | — | — | 0.537 | 0.513 | 0.023 | 0.634 | 0.600 | 0.037 | 0.004 |
| 0.45 | 0.807 | — | — | — | — | — | 0.537 | 0.513 | 0.023 | 0.634 | 0.600 | 0.037 | 0.004 |
| 0.50 | 0.807 | — | — | — | — | — | 0.537 | 0.513 | 0.023 | 0.634 | 0.600 | 0.037 | 0.004 |
| 0.55 | 0.807 | — | — | — | — | — | 0.537 | 0.513 | 0.023 | 0.634 | 0.600 | 0.037 | 0.004 |
| 0.60 | 0.807 | — | — | — | — | — | 0.537 | 0.513 | 0.023 | 0.634 | 0.600 | 0.037 | 0.004 |
| 0.65 | 0.814 | — | — | — | — | — | 0.537 | 0.513 | 0.023 | 0.634 | 0.600 | 0.037 | 0.004 |
| 0.70 | 0.814 | — | — | — | — | — | 0.537 | 0.513 | 0.023 | 0.634 | 0.600 | 0.037 | 0.004 |
| 0.75 | 0.814 | — | — | — | — | — | 0.537 | 0.522 | 0.023 | 0.634 | 0.600 | 0.037 | 0.004 |
| 0.80 | 0.810 | — | — | — | — | — | 0.537 | 0.522 | 0.023 | 0.634 | 0.600 | 0.037 | 0.004 |
| 0.85 | 0.771 | — | — | — | — | — | 0.537 | 0.522 | 0.023 | 0.634 | 0.600 | 0.037 | 0.004 |
| 0.90 | 0.614 | — | — | — | — | — | 0.537 | 0.522 | 0.023 | 0.634 | 0.600 | 0.037 | 0.004 |
| 0.95 | 0.462 | — | — | — | — | — | 0.538 | 0.515 | 0.024 | 0.635 | 0.000 | 0.033 | 0.004 |

## Error analysis (counts)

| Bucket | baseline | hybrid+mistral-ontology | hybrid+mistral-ontologyv2 | hybrid+qwen-ontology | hybrid+qwen-ontologyv2 | hybrid+qwen-ontozero | mistral-ontology | mistral-ontologyv2 | mistral-open | qwen-ontology | qwen-ontologyv2 | qwen-ontozero | qwen-open |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fn:missed | 50 | 33 | 32 | 30 | 31 | 39 | 82 | 90 | 266 | 46 | 51 | 170 | 269 |
| fn:missing_table_row | 0 | 0 | 0 | 0 | 0 | 0 | 2 | 2 | 6 | 0 | 0 | 6 | 6 |
| fn:ocr_error | 41 | 41 | 41 | 41 | 41 | 41 | 50 | 51 | 51 | 51 | 50 | 51 | 51 |
| fn:rejected_by_validator | 0 | 12 | 10 | 11 | 13 | 8 | 22 | 21 | 2 | 22 | 24 | 16 | 1 |
| fn:wrong_field | 0 | 0 | 2 | 0 | 0 | 0 | 7 | 7 | 3 | 6 | 9 | 2 | 1 |
| fn:wrong_subject | 0 | 2 | 2 | 2 | 2 | 2 | 8 | 9 | 0 | 11 | 10 | 74 | 0 |
| fp:evidence_does_not_contain_object | 0 | 8 | 9 | 1 | 2 | 1 | 8 | 9 | 56 | 1 | 2 | 1 | 17 |
| fp:outside_annotation_scope_or_invented | 1 | 35 | 47 | 29 | 34 | 33 | 34 | 46 | 128 | 28 | 33 | 32 | 69 |
| fp:wrong_field_or_subject | 3 | 20 | 28 | 41 | 36 | 116 | 17 | 25 | 104 | 38 | 33 | 113 | 125 |
| fp:wrong_value | 13 | 14 | 14 | 13 | 16 | 13 | 11 | 13 | 0 | 12 | 23 | 0 | 0 |
| rejected:invented_value | 0 | 5 | 5 | 2 | 2 | 11 | 5 | 5 | 15 | 2 | 2 | 11 | 33 |
