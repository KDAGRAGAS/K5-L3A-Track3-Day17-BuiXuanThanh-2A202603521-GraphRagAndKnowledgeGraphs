# Benchmark results

25 questions · generator = MODEL_STRONG (`gpt-4o-mini`) · judge = same model, judge cost excluded

prices (USD per 1M tokens in / out, as recorded per row): strong 0.15 / 0.6 · fast 0.15 / 0.6

| system | accuracy | gold-page recall | latency (s) | LLM calls | tokens in / out | cost / q (USD) | errors |
|---|---|---|---|---|---|---|---|
| closed_book | 18% | 0% | 2.08 | 1.0 | 52 / 74 | 0.0001 | 0 |
| flat | 88% | 93% | 1.65 | 1.0 | 1000 / 66 | 0.0002 | 0 |
| agentic | 92% | 92% | 3.47 | 2.5 | 2347 / 115 | 0.0004 | 0 |
| wiki | 28% | 79% | 1.41 | 1.0 | 880 / 27 | 0.0001 | 0 |
| graph | 88% | 91% | 1.59 | 1.0 | 2378 / 64 | 0.0004 | 0 |
| hybrid | 82% | 98% | 1.48 | 1.0 | 2500 / 60 | 0.0004 | 0 |

## Accuracy by question type

| type | closed_book | flat | agentic | wiki | graph | hybrid |
|---|---|---|---|---|---|---|
| aggregation (n=2) | 0% | 25% | 100% | 25% | 50% | 25% |
| conflict (n=1) | 0% | 50% | 0% | 50% | 50% | 50% |
| cross_component (n=3) | 17% | 100% | 100% | 0% | 67% | 67% |
| multi_hop (n=4) | 38% | 100% | 100% | 62% | 100% | 100% |
| single_hop (n=13) | 19% | 92% | 92% | 12% | 96% | 88% |
| unanswerable (n=2) | 0% | 100% | 100% | 100% | 100% | 100% |

## One-off indexing cost

| index | LLM calls | tokens in / out | LLM time (s) | cost (USD) |
|---|---|---|---|---|
| wiki | 132 | 187808 / 30431 | 448.5 | 0.0464 |
| graph | 110 | 119736 / 61950 | 814.7 | 0.0551 |

## Per-question scores

| id | type | closed_book | flat | agentic | wiki | graph | hybrid |
|---|---|---|---|---|---|---|---|
| q01 | single_hop | 0.0 | 1.0 | 1.0 | 0.0 | 1.0 | 1.0 |
| q02 | single_hop | 0.5 | 1.0 | 1.0 | 0.0 | 1.0 | 1.0 |
| q03 | single_hop | 0.0 | 1.0 | 1.0 | 0.0 | 1.0 | 0.5 |
| q04 | single_hop | 0.5 | 1.0 | 1.0 | 0.0 | 1.0 | 1.0 |
| q05 | single_hop | 0.5 | 1.0 | 1.0 | 0.0 | 1.0 | 1.0 |
| q06 | multi_hop | 0.0 | 1.0 | 1.0 | 0.0 | 1.0 | 1.0 |
| q07 | aggregation | 0.0 | 0.5 | 1.0 | 0.5 | 0.5 | 0.5 |
| q08 | single_hop | 0.0 | 1.0 | 1.0 | 0.0 | 1.0 | 1.0 |
| q09 | cross_component | 0.5 | 1.0 | 1.0 | 0.0 | 1.0 | 1.0 |
| q10 | cross_component | 0.0 | 1.0 | 1.0 | 0.0 | 1.0 | 1.0 |
| q11 | conflict | 0.0 | 0.5 | 0.0 | 0.5 | 0.5 | 0.5 |
| q12 | single_hop | 0.5 | 1.0 | 1.0 | 0.0 | 1.0 | 1.0 |
| q13 | single_hop | 0.0 | 0.5 | 0.5 | 0.5 | 1.0 | 0.5 |
| q14 | cross_component | 0.0 | 1.0 | 1.0 | 0.0 | 0.0 | 0.0 |
| q15 | single_hop | 0.0 | 1.0 | 1.0 | 0.0 | 1.0 | 1.0 |
| q16 | single_hop | 0.0 | 1.0 | 1.0 | 0.5 | 1.0 | 1.0 |
| q17 | multi_hop | 0.5 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q18 | multi_hop | 0.5 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q19 | single_hop | 0.5 | 0.5 | 0.5 | 0.0 | 0.5 | 0.5 |
| q20 | single_hop | 0.0 | 1.0 | 1.0 | 0.5 | 1.0 | 1.0 |
| q21 | aggregation | 0.0 | 0.0 | 1.0 | 0.0 | 0.5 | 0.0 |
| q22 | single_hop | 0.0 | 1.0 | 1.0 | 0.0 | 1.0 | 1.0 |
| q23 | multi_hop | 0.5 | 1.0 | 1.0 | 0.5 | 1.0 | 1.0 |
| q24 | unanswerable | 0.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q25 | unanswerable | 0.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |

Prices come from PRICE_* in .env at run time (placeholders unless you set them); indexing cost is priced when the index is built. Latency = max(wall time, recorded LLM time): cache hits replay the original call latency.
