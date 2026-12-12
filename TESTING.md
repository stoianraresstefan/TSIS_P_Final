# Testing

How we test RAG-MCP. Use the same data, methods and metrics on every model, so results can be compared.

## Data (`data/`)

| File | Content | Used in |
|---|---|---|
| `tools.json` | 525 MCP tools (69 servers): `id`, `server`, `name`, `description`, `input_schema` | All tests |
| `queries.csv` | 125 single-tool queries; `split` = `dev` (25) or `test` (100); `accepted` = correct tool ids, space-separated | E0, E2, E3 |
| `tasks.json` | 90 human-written multi-tool tasks; `targets` = one list of accepted ids per needed tool | E0 |
| `web_questions.csv` | 20 web-search questions; correct tool: `duckduckgo-search__duckduckgo_web_search` | E1 |
| `web_pools.json` | Tool ids per pool size (1, 10, 50, 100, 250, full = 496); smaller pools are subsets of larger ones | E1 |

Rules:

- Tune on `dev` only. Run `test` once, after settings are frozen.
- Do not edit `accepted` after a test run.

Sources: [LiveMCPBench](https://github.com/icip-cas/LiveMCPBench) (tools, tasks), [MCPBench](https://github.com/modelscope/MCPBench) (web questions). Both Apache-2.0.

## Methods

| ID | Tools the model sees | Notes |
|---|---|---|
| A | All tools | Baseline ("Blank" in the paper) |
| B | Built-in tool search | Claude Code only |
| C | BM25, top 5 | Keyword baseline ("Actual Match") |
| D1 / D5 | Dense retrieval, top 1 / 5 | RAG-MCP |
| E1 / E5 | Dense top 20, reranked, top 1 / 5 | Our improvement |
| G / GR | `find_tools` + `call_tool` gateway, without / with reranker | The model writes its own search query |

Retrieval always uses the raw user query (except G/GR).

## Frozen settings

| Setting | Value |
|---|---|
| Embedder | `Qwen/Qwen3-Embedding-0.6B` |
| Reranker | `Qwen/Qwen3-Reranker-0.6B`, depth 20 |
| Indexed text | `{server} {name}: {description}` + `Parameters: {names}` |
| BM25 | Lowercase, English stopwords removed |
| Random seed | 2505 |

## Experiments

| ID | What | Size |
|---|---|---|
| E0 | Retrieval only, no LLM; pool sizes 50, 100, 250, 525 | `test` + `tasks.json` |
| E1 | Stress test: A and D1 on each pool in `web_pools.json`; A on the full pool with the target first, natural and last | 20 questions |
| E2 | Main comparison: all methods at 525 tools | 100 `test` queries |
| E3 | Gateway G vs GR | 100 `test` queries |
| E4 | Error labels for every failed run | E2 + E3 |

## Metrics

### Retrieval (E0)

| Metric | Definition |
|---|---|
| recall@k | Share of targets with an accepted tool in the top k (k = 1, 3, 5, 10, 20) |
| MRR | 1 / rank of the first hit |
| nDCG@5 | Hits in the top 5, discounted by rank |
| Latency | Seconds per query |

### Model runs (E1–E3)

One run = one query → the model's **first tool call**. Stop the run there.

| Metric | Definition |
|---|---|
| Accuracy | First tool called is in `accepted` (search tools do not count) |
| Valid arguments | Arguments pass the tool's `input_schema` (JSON Schema 2020-12) |
| No call | Model answered without calling a tool |
| Prompt tokens | Input tokens of the selecting request, and the total over all requests |
| Completion tokens | Output tokens, total |
| Turns | Model requests until the first tool call |
| Latency | Model time and retrieval time, in seconds |

### Error labels (E4)

| Label | Meaning |
|---|---|
| not retrieved | No accepted tool was shown to the model |
| wrong choice | An accepted tool was shown, but a different tool was called |
| invalid arguments | Right tool, arguments fail the schema |
| no call | No tool called |

## Statistics

| Item | Method |
|---|---|
| Accuracy interval | Wilson, 95% |
| Primary tests, per model | D1 vs A, E1 vs D1: exact McNemar on paired queries, Holm-corrected |
| Token differences | Paired bootstrap, 10,000 resamples |

## Result format

One JSON line per run, in `results/<model>/<experiment>.jsonl`:

| Field | Example |
|---|---|
| `experiment` | `E2` |
| `method` | `D1` |
| `model` | `claude-haiku-5-5` |
| `query_id` | `q001` |
| `shown` | Tool ids shown (omit for A and B) |
| `selected` | `yahoo-finance__get_dividends` or `null` |
| `arguments` | `{"symbol": "KO"}` |
| `correct` | `true` |
| `argument_error` | `null` or the error message |
| `prompt_tokens` | `1288` |
| `completion_tokens` | `127` |
| `turns` | `1` |
| `model_s` / `retrieval_s` | `0.93` / `0.33` |
