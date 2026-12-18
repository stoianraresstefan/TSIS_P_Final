# Results: Qwen3.5-9B and GPT-OSS-20B

**RAG-MCP** searches for the best tools and shows the model only those. **Reranking** adds a second model that reorders the search results.

| Question | Answer |
|---|---|
| Does the paper's method (1 tool) help? | Main accuracy drops from 93% to 63% for Qwen and from 68% to 62% for GPT-OSS |
| Does showing 5 tools and reranking help? | Main accuracy reaches 97% for Qwen and 94% for GPT-OSS: +4 and +26 percentage points versus their all-tools baselines |
| Does it hold up with more tools? | At 496 stress-test tools, all tools scores 65% for Qwen and 80% for GPT-OSS; 5 tools + reranking scores 35% and 40% |
| What does RAG-MCP save? | 5 tools + reranking uses 98.8% fewer recorded main-test prompt tokens on both models. Dollar costs were not measured |

How we tested: [TESTING.md](TESTING.md)

## Run setup and context

| | Qwen3.5-9B | GPT-OSS-20B |
|---|---|---|
| Installed Ollama tag and ID | `qwen3.5:9b`, `56671c2ab938` | `gpt-oss:20b`, `f38aa0c53da5` |
| Quantization | Q4_K_M | MXFP4 |
| Model context limit (`ollama show`) | 262,144 | 131,072 |
| RAG-MCP context setting | 16,384 in the experiment setup | 16,384 in the experiment setup |
| All-tools context | 262,144 requested in the setup; the loaded value is not recorded | 131,072 observed with `ollama ps` during stress; the CSVs do not record the main/dev allocation |
| All-tools main prompt tokens (range) | 94,334-94,387 | 53,874-53,915 |

The local machine inspected after the runs had Windows, Ollama 0.40.8, a Ryzen 7 9800X3D, an RTX 5080 with 16 GB VRAM and about 61 GiB of reported system RAM. GPT-OSS was partly CPU-offloaded during the observed stress run. Record any differences for individual runs, including retrieval device, offloading, parallelism, and warm-up. The runner does not override Ollama's sampling or thinking settings.

Report allocated context separately from model limits and measured prompt tokens. The earlier ~160,000-token estimate came from Sonnet; each model renders and tokenizes tools differently. Token counts alone do not certify that the entire prompt reached the model. Use the original Ollama server logs to check for truncation and confirm the loaded context where possible. The CSVs do not record context, cache settings, or truncation warnings.

## Against the paper

![All-tools and one-tool accuracy for the paper and both local models](results/os_paper.png)

The paper reports 13.62% without RAG-MCP and 43.13% with 1 tool. In our test, using 1 tool instead of all tools lowers accuracy by 30 points for Qwen and 6 points for GPT-OSS.

Do not compare the percentages directly: the paper used another model, other tasks and probably far fewer tools. Its `qwen-max-0125` is not our `qwen3.5-9b`.

## Accuracy

![Main and dev accuracy with Wilson intervals; the GPT-OSS all-tools dev group is incomplete](results/os_accuracy.png)

| Main test (100 questions per method) | Qwen | GPT-OSS |
|---|---:|---:|
| All 525 tools, no retrieval | 93% | 68% |
| 1 tool | 63% | 62% |
| 1 tool + reranking | 76% | 75% |
| 5 tools | 91% | 90% |
| 5 tools + reranking | 97% | 94% |

We score the first tool name against the accepted set. No call counts as incorrect; the experiment neither executes tools nor evaluates final answers or argument quality. The accuracy figure shows Wilson 95% intervals; differences on the same questions are paired and the intervals do not test those differences.

On the separate 25-question **dev** split, the four RAG-MCP variants (in the order above) score 88%, 88%, 96%, 100% for Qwen and 88%, 88%, 88%, 96% for GPT-OSS. The Qwen baseline scores 24/25. The GPT-OSS baseline has only one smoke-test row and is not plotted. These questions are for choosing settings, not extra main-test questions.

## Tokens and cost

![Mean main-test prompt tokens on a log scale, with changes from each baseline](results/os_tokens_and_cost.png)

Main-test mean prompt tokens fall from **94,346 to 1,176** for Qwen and from **53,884 to 663** for GPT-OSS with 5 tools + reranking. That is **98.8% fewer prompt tokens** within each model, using `1 - mean(RAG-MCP) / mean(all tools)`.

Every `cost_usd` field is blank: **not measured**, not zero cost. The reduction is in input tokens only, not total tokens, latency, or dollars. Compare token reductions within the same model; token counts depend on the tokenizer and prompt format.

## Time

![Mean main-test model and search seconds for each method](results/os_time.png)

Main-test means for all tools and the four RAG-MCP variants (in the order above): **Qwen** 3.45 s, 4.30 s, 9.59 s, 2.09 s, 9.68 s; **GPT-OSS** 3.45 s, 3.03 s, 8.23 s, 1.24 s, 8.20 s.

Search alone averages about 0.14 s without reranking, versus 7.83 s for Qwen's reranked runs and 7.19 s for GPT-OSS's. The baseline does not search. In these runs, 5 tools + reranking trades more wall time for higher main accuracy and fewer prompt tokens; 5 tools without reranking is the fastest recorded method.

These are search time plus model request wall time, using every main-test row. The runner warms the search models before each pool. Load time, reuse of long prompt prefixes, and differences in context and CPU/GPU placement can change these results. They are not a controlled speed comparison between models or with Sonnet.

## Errors

![Main-test errors split by whether a correct tool was sent](results/os_errors.png)

The all-tools baselines have no retrieval misses: Qwen makes 7 wrong calls; GPT-OSS has 32 errors, including 9 requests with no call. There are no missing calls for Qwen in this baseline.

Across the four RAG-MCP variants (in the order above), both models have **37, 24, 8, 3 search misses**: no correct tool was sent. When a correct tool was sent, Qwen made **0, 0, 1, 0 wrong or missing calls**; GPT-OSS made **1, 1, 2, 3**.

![Retrieval recall at the top 1, 3, 5, 10 and 20, with and without reranking](results/os_search.png)

Search recall is identical in the two recorded main tests. Without reranking, a correct tool is among the top **1, 3, 5, 10, 20** results in **63%, 89%, 92%, 96%, 98%** of questions. With reranking, the shares are **76%, 96%, 97%, 98%, 98%**. A blank `search_rank` counts as a miss.

Retrieval recall is not model accuracy: the right tool can be shown without being selected.

## Stress test

These questions need a web search but do not say so, such as "Who is the NHL's chief legal officer?".

![Natural-order stress accuracy by pool size and separate 496-tool all-tools position checks](results/os_stress.png)

For pool sizes **1, 10, 50, 100, 250, 496**, respectively:

- **Qwen:** all tools scores 100%, 90%, 100%, 80%, 75%, 65%; 1 tool scores 100%, 70%, 0%, 0%, 0%, 0%; 1 tool + reranking scores 95%, 30%, 20%, 20%, 40%, 15%; 5 tools scores 100%, 90%, 55%, 40%, 20%, 10%; 5 tools + reranking scores 100%, 80%, 85%, 75%, 65%, 35%.
- **GPT-OSS:** all tools scores 100%, 100%, 95%, 80%, 85%, 80%; 1 tool scores 100%, 70%, 0%, 0%, 0%, 0%; 1 tool + reranking scores 100%, 30%, 20%, 20%, 40%, 15%; 5 tools scores 100%, 90%, 60%, 30%, 20%, 10%; 5 tools + reranking scores 100%, 100%, 85%, 85%, 75%, 40%.

- **All tools wins at 496 tools in natural order.** Even the best RAG-MCP version at that pool size trails by 30 points for Qwen and 40 points for GPT-OSS.
- **Reason:** at 496 tools, search misses account for 12 of Qwen's 13 errors and all 12 GPT-OSS errors with 5 tools + reranking. The reranker only reorders the first 20 retrieved results; it cannot recover a tool outside that candidate set.

At 496 tools, the 20 all-tools questions were also run with the web tool moved by renaming its sorted key. These are separate groups, not averaged into the natural-order curves. Because this changes the tool name as well as position, the results are not a pure position effect.

| 496-tool baseline | Natural order | Start | End |
|---|---:|---:|---:|
| Qwen | 13/20 | 20/20 | 12/20 |
| GPT-OSS | 16/20 | 17/20 | 7/20 |

## Limits

- Two models, one recorded observation per question, method and pool.
- Local compute and energy costs were not measured. No statistical significance is claimed.
- We did not test more than 525 tools; the paper goes up to 11,100.
- The stress test has only 20 questions, so each one is worth 5 points.
- Main and dev questions are reported separately. The CSVs do not establish the history of tuning choices.
- An AI model drafted the main test questions; we checked them by hand.
- We measured only the choice of tool, not the final answer.
- Per-run hardware placement, serving configuration and truncation diagnostics are not recorded in these CSVs.

## Files

| File | Content |
|---|---|
| [qwen3.5-9b_main.csv](results/qwen3.5-9b_main.csv) | Every Qwen main-test run: 500 rows |
| [gpt-oss-20b_main.csv](results/gpt-oss-20b_main.csv) | Every GPT-OSS main-test run: 500 rows |
| [qwen3.5-9b_dev.csv](results/qwen3.5-9b_dev.csv) | Every Qwen dev run: 125 rows |
| [gpt-oss-20b_dev.csv](results/gpt-oss-20b_dev.csv) | Every GPT-OSS dev run: 101 rows, including one all-tools smoke test |
| [qwen3.5-9b_stress.csv](results/qwen3.5-9b_stress.csv) | Every Qwen stress-test run: 640 rows |
| [gpt-oss-20b_stress.csv](results/gpt-oss-20b_stress.csv) | Every GPT-OSS stress-test run: 640 rows |
| [plots_os.py](results/plots_os.py) | Regenerates the `os_*.png` plots with pandas, matplotlib and scipy |

Paper numbers: Table 1 of [RAG-MCP](https://arxiv.org/abs/2505.03275).
