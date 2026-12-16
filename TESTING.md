# Testing

How we test RAG-MCP on Claude.

Source: **Paper** = taken from RAG-MCP, **Adapted** = paper idea, changed here, **New** = ours.

## Data (`data/`)

| File | Content | Source |
|---|---|---|
| `tools.json` | 525 MCP tools (69 servers): `id`, `server`, `name`, `description`, `input_schema` | Adapted (paper: mcp.so registry) |
| `queries.csv` | 125 single-tool queries; `split` = `dev` (25) or `test` (100); `accepted` = correct tool ids, space-separated | New |
| `tasks.json` | 90 human-written multi-tool tasks; `targets` = one list of accepted ids per needed tool | New |
| `web_questions.csv` | 20 web-search questions; correct tool: `duckduckgo-search__duckduckgo_web_search` | Paper (same task family) |
| `web_pools.json` | Tool ids per pool size (1, 10, 50, 100, 250, full = 496); smaller pools are subsets of larger ones | Adapted (paper: up to 11,100) |

Rules:

- Tune on `dev` only. Run `test` once, after settings are frozen.
- Do not edit `accepted` after a test run.

Sources: [LiveMCPBench](https://github.com/icip-cas/LiveMCPBench) (tools, tasks), [MCPBench](https://github.com/modelscope/MCPBench) (web questions). Both Apache-2.0.

## Methods

| ID | Tools the model sees | Source |
|---|---|---|
| A | All tools | Paper ("Blank") |
| B | Claude Code's built-in tool search | New |
| C | BM25, top 5 | Adapted ("Actual Match"; paper does not specify the method) |
| D1 | Dense retrieval, top 1 | Paper (RAG-MCP) |
| D5 | Dense retrieval, top 5 | New |
| E1 / E5 | Dense top 20, reranked, top 1 / 5 | New (our improvement) |
| G / GR | `find_tools` + `call_tool` gateway, without / with reranker | Adapted (paper Figure 1) |

Retrieval uses the raw user query, except in G/GR, where Claude writes the search query.

## Frozen settings

Chosen on `dev`. All new: the paper uses qwen-max-0125 as the main model and DeepSeek-v3 as the evaluator, and does not name its exact retriever.

| Setting | Value |
|---|---|
| Models tested | `claude-haiku-5-5`, `claude-sonnet-5-5`, `claude-opus-5-5`, effort `medium` |
| Embedder | `Qwen/Qwen3-Embedding-0.6B` |
| Reranker | `Qwen/Qwen3-Reranker-0.6B`, depth 20 |
| Indexed text | `{server} {name}: {description}` + `Parameters: {names}` |
| BM25 | `bm25s` library; lowercase words of 2+ characters, also split on `_`; English stopwords removed. Chosen over `rank_bm25` with a custom tokenizer (dev R@5 0.48 vs 0.44) |
| Random seed | 2505 |

## Experiments

| ID | What | Size | Source |
|---|---|---|---|
| E0 | Retrieval only, no LLM; pool sizes 50, 100, 250, 525 | `test` + `tasks.json` | New |
| E1 | Stress test: A, D1, D5, E1 and E5 on each pool in `web_pools.json`; A on the full pool with the target first, natural and last | 20 questions | Paper (section 4.1) |
| E2 | Main comparison: all methods at 525 tools | 100 `test` queries | Adapted (paper Table 1) |
| E3 | Gateway G vs GR | 100 `test` queries | New |
| E4 | Error labels for every failed run | E2 + E3 | New |

## Metrics

### Retrieval (E0) — all new

| Metric | Definition |
|---|---|
| recall@k | Share of targets with an accepted tool in the top k (k = 1, 3, 5, 10, 20) |
| MRR | 1 / rank of the first hit |
| nDCG@5 | Hits in the top 5, discounted by rank |
| Latency | Seconds per query |

### Model runs (E1–E3)

One run = one query → Claude's **first tool call**. The run stops there.

| Metric | Definition | Source |
|---|---|---|
| Accuracy | First tool called is in `accepted` (search tools do not count) | Adapted (paper: LLM judge) |
| Prompt tokens | Input tokens of the selecting request, and the total over all requests | Paper |
| Completion tokens | Output tokens, total | Paper |
| Valid arguments | Arguments pass the tool's `input_schema` (JSON Schema 2020-12) | New |
| No call | Claude answered without calling a tool | New |
| Turns | Requests until the first tool call | New |
| Latency | Model time and retrieval time, in seconds | New |

### Error labels (E4) — all new

| Label | Meaning |
|---|---|
| not retrieved | No accepted tool was shown to Claude |
| wrong choice | An accepted tool was shown, but a different tool was called |
| invalid arguments | Right tool, arguments fail the schema |
| no call | No tool called |

## Statistics — all new

The paper reports no uncertainty.

| Item | Method |
|---|---|
| Accuracy interval | Wilson, 95% |
| Primary tests, per model | D1 vs A, E1 vs D1: exact McNemar on paired queries, Holm-corrected |
| Token differences | Paired bootstrap, 10,000 resamples |
