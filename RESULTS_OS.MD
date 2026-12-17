# Results: Qwen3.5-9B and GPT-OSS-20B

**RAG-MCP** searches for the best tools and shows the model only those. **Reranking** adds a second model that reorders the search results.

| Question | Answer |
|---|---|
| Does the paper's method (1 tool) help? | Unknown versus all tools: neither model has that baseline. With 1 tool, accuracy is 63% for Qwen and 62% for GPT-OSS |
| Does showing 5 tools instead of 1 help? | Yes in the recorded main test. Accuracy rises to 91% for Qwen and 90% for GPT-OSS |
| Does reranking help? | Main-test accuracy rises to 76% and 97% for Qwen with 1 and 5 tools, and to 75% and 94% for GPT-OSS |
| Does it hold up with more tools? | Not well when the question gives no hint about the tool. Even 5 tools + reranking falls to 35% for Qwen and 40% for GPT-OSS at 496 tools |
| What does RAG-MCP save? | Unknown versus all tools: no baseline token counts or costs were recorded |

How we tested: [TESTING.md](TESTING.md)

## Against the paper

**Plot pending:** paper comparison, with the missing Qwen/GPT-OSS all-tools baselines marked unavailable.

The paper reports 13.62% without RAG-MCP and 43.13% with 1 tool. Our 1-tool results are 63% for Qwen and 62% for GPT-OSS, but we cannot calculate a before/after change without all-tools runs.

Do not compare the percentages directly: the paper used another model, other tasks and probably far fewer tools. Its `qwen-max-0125` is not our `qwen3.5-9b`.

## Accuracy

**Plot pending:** main and dev accuracy for both models, with Wilson 95% intervals and the all-tools baseline marked unavailable.

In method order **1 tool, 1 tool + reranking, 5 tools, 5 tools + reranking**:

- **Qwen:** 63%, 76%, 91%, 97%, each out of 100 main-test questions.
- **GPT-OSS:** 62%, 75%, 90%, 94%, each out of 100 main-test questions.

- **Observed gains:** showing 5 tools instead of 1, and reranking with either tool count.
- **Uncertainty:** these are single-run observations. We have not tested the statistical significance of the gaps.

On the separate 25-question **dev** split, Qwen scores 88%, 88%, 96%, 100%; GPT-OSS scores 88%, 88%, 88%, 96%, in the same method order. These questions are for choosing settings, not extra main-test questions.

## Tokens and cost

**Plot pending:** recorded prompt-token averages for both models; costs and savings versus all tools marked unavailable.

Main-test mean prompt tokens, in the same method order: **Qwen** 457.85, 458.02, 1,224.63, 1,175.75; **GPT-OSS** 253.39, 258.50, 669.30, 663.09. Showing 5 tools uses more input tokens than showing 1.

Every `cost_usd` field is blank. This means **not recorded**, not zero cost. Neither model has all-tools token counts, so we cannot calculate baseline token savings, dollar costs or prompt-cache savings. Token counts also depend on the model's tokenizer and prompt format.

## Time

**Plot pending:** mean model and search seconds for both models.

Main-test mean search + model time, in the same method order: **Qwen** 4.3 s, 9.6 s, 2.1 s, 9.7 s; **GPT-OSS** 3.0 s, 8.2 s, 1.2 s, 8.2 s.

Search alone averages about 0.14 s without reranking, versus 7.83 s for Qwen's reranked runs and 7.19 s for GPT-OSS's. Reranking therefore adds substantial search time in these recordings.

These means use every main-test row. The runner warms the search models before each pool. Hardware, model quantization and serving settings are not recorded in the CSVs, so do not treat these times as a controlled speed comparison between models or with Sonnet.

## Errors

**Plot pending:** search misses versus wrong selections when a correct tool was shown.

Wrong answers out of 100 main-test questions, in the same method order: **Qwen** 37, 24, 9, 3; **GPT-OSS** 38, 25, 10, 6.

Both models have **37, 24, 8, 3 search misses**: a correct tool was not shown. When a correct tool was shown, Qwen still made **0, 0, 1, 0 wrong picks**; GPT-OSS made **1, 1, 2, 3**. Search misses account for most errors in both models, although wrong selections also matter.

**Plot pending:** retrieval recall at the top 1, 3, 5, 10 and 20 results, with and without reranking.

Search recall is identical in the two recorded main tests. Without reranking, a correct tool is among the top **1, 3, 5, 10, 20** results in **63%, 89%, 92%, 96%, 98%** of questions. With reranking, the shares are **76%, 96%, 97%, 98%, 98%**. A blank `search_rank` counts as a miss.

Retrieval recall is not model accuracy: the right tool can be shown without being selected.

## Stress test

These questions need a web search but do not say so, such as "Who is the NHL's chief legal officer?".

**Plot pending:** both models across all six tool-pool sizes, without an all-tools baseline.

For pool sizes **1, 10, 50, 100, 250, 496**, respectively:

- **Qwen:** 1 tool scores 100%, 70%, 0%, 0%, 0%, 0%; 1 tool + reranking scores 95%, 30%, 20%, 20%, 40%, 15%; 5 tools scores 100%, 90%, 55%, 40%, 20%, 10%; 5 tools + reranking scores 100%, 80%, 85%, 75%, 65%, 35%.
- **GPT-OSS:** 1 tool scores 100%, 70%, 0%, 0%, 0%, 0%; 1 tool + reranking scores 100%, 30%, 20%, 20%, 40%, 15%; 5 tools scores 100%, 90%, 60%, 30%, 20%, 10%; 5 tools + reranking scores 100%, 100%, 85%, 85%, 75%, 40%.

- **5 tools + reranking is the best recorded RAG-MCP version at 496 tools**, reaching 35% for Qwen and 40% for GPT-OSS. It is not best at every smaller pool size.
- **Reason:** at 496 tools, search misses account for 12 of Qwen's 13 errors and all 12 GPT-OSS errors with 5 tools + reranking. The reranker only reorders the first 20 retrieved results; it cannot recover a tool outside that candidate set.

There are no all-tools stress runs or start/end tool-position controls for either model. Each pool and method has 20 questions.

## Limits

- Two models, one recorded observation per question, method and pool.
- Neither model has an all-tools baseline or recorded costs; baseline accuracy changes and token/cost savings are unavailable.
- We did not test more than 525 tools; the paper goes up to 11,100.
- The stress test has only 20 questions, so each one is worth 5 points.
- Main and dev questions are reported separately. The CSVs do not establish the history of tuning choices.
- An AI model drafted the main test questions; we checked them by hand.
- We measured only the choice of tool, not the final answer.
- Hardware, quantization and serving configuration are not recorded in these CSVs.
- Matching plots are pending; their generator has not run successfully in this environment.

## Files

| File | Content |
|---|---|
| [qwen3.5-9b_main.csv](results/qwen3.5-9b_main.csv) | Every Qwen main-test run: 400 rows |
| [gpt-oss-20b_main.csv](results/gpt-oss-20b_main.csv) | Every GPT-OSS main-test run: 400 rows |
| [qwen3.5-9b_dev.csv](results/qwen3.5-9b_dev.csv) | Every Qwen dev run: 100 rows |
| [gpt-oss-20b_dev.csv](results/gpt-oss-20b_dev.csv) | Every GPT-OSS dev run: 100 rows |
| [qwen3.5-9b_stress.csv](results/qwen3.5-9b_stress.csv) | Every Qwen stress-test run: 480 rows |
| [gpt-oss-20b_stress.csv](results/gpt-oss-20b_stress.csv) | Every GPT-OSS stress-test run: 480 rows |
| [plots_os.py](results/plots_os.py) | Pending plot generator; needs pandas, matplotlib and scipy |

Paper numbers: Table 1 of [RAG-MCP](https://arxiv.org/abs/2505.03275).
