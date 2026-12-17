# How we tested

Each run gives the model one question and records the **first tool it calls**. The tool itself is never run. The model is told to use a tool and not to answer from memory.

Results: [RESULTS.md](RESULTS.md)

Open-source results: [RESULTS_OS.MD](RESULTS_OS.MD) (Qwen3.5-9B and GPT-OSS-20B; plots pending).

## Methods

| Method | Tools the model sees | From the paper? |
|---|---|---|
| No RAG-MCP | All tools | Yes |
| RAG-MCP, 1 tool | Best search result | Yes, the paper's method |
| RAG-MCP, 5 tools | 5 best search results | No |
| RAG-MCP, 1 tool + reranking | Best result after reranking | No |
| RAG-MCP, 5 tools + reranking | 5 best results after reranking | No |

- **Search** compares the meaning of the question with each tool's name, description and parameters.
- **Reranking** uses a second model to reorder the first 20 search results.

## Tests

| Test | Questions | Tools |
|---|---|---|
| Main test | 100 requests, each needing one specific tool | 525 |
| Stress test | 20 web questions that do not say they need a web search | 1, 10, 50, 100, 250 and 496 |

In the stress test, web search is the only correct tool. Similar tools, such as Wikipedia, are left out. With 496 tools shown, we also moved it to the start and end of the list: accuracy stayed at 100%.

## Models

| Role | Ours | Paper |
|---|---|---|
| Picks the tool | `claude-sonnet-5-5`, effort `medium`; `qwen3.5-9b`; `gpt-oss-20b` | qwen-max-0125 |
| Search | `Qwen/Qwen3-Embedding-0.6B` | Not named exactly |
| Reranking | `Qwen/Qwen3-Reranker-0.6B` | None |
| Judges the answer | None, we compare with a list of correct tools | DeepSeek-v3 |

## Measures

| Measure | Meaning |
|---|---|
| Accuracy | Share of questions where the first tool called is correct |
| Prompt tokens | Size of the input sent to the model |
| Time | Search time plus model time |
| Cost | What the run would cost through the Claude API |
| 95% interval | Range that likely holds the true accuracy (Wilson) |
| Significance | Exact McNemar test on the same questions, Holm-corrected |

The open-source CSVs contain the four RAG-MCP methods, but no all-tools baseline or costs. Their report keeps dev and main results separate and makes no statistical-significance claims.

## Data

| File in `data/` | Content | Source |
|---|---|---|
| `tools.json` | 525 tools from 69 MCP servers | [LiveMCPBench](https://github.com/icip-cas/LiveMCPBench) |
| `queries.csv` | 125 requests: 100 for the main test (`test`), 25 for choosing settings (`dev`). `accepted` lists the correct tools | Ours |
| `web_questions.csv` | 20 stress test questions | [MCPBench](https://github.com/modelscope/MCPBench) |
| `web_pools.json` | Tools in each stress test size | Ours |
| `tasks.json` | 90 tasks that need several tools, not used in the results | LiveMCPBench |

LiveMCPBench and MCPBench use the Apache-2.0 license.

## Run the tests

Set up [rag_mcp/](rag_mcp/README.md) first, then run in that folder:

| Command | Runs |
|---|---|
| `python run_tests.py main MODEL` | Main test |
| `python run_tests.py stress MODEL` | Stress test |
| `python run_tests.py dev MODEL` | The 25 `dev` questions |

| Model | What it needs |
|---|---|
| Name starts with `claude`, such as `claude-sonnet-5-5` | Claude Code, installed and signed in. Uses your plan or API credit |
| Any other | An OpenAI-compatible server. Set `OPENAI_BASE_URL` and `OPENAI_API_KEY` |

| Option | Meaning |
|---|---|
| `--methods 1 5+rerank` | Run only some methods: `all`, `1`, `1+rerank`, `5`, `5+rerank` |
| `--limit 5` | Use only the first 5 questions |
| `--workers 3` | Ask the model up to 3 questions at the same time |

- Results go to `results/MODEL_TEST.csv`. If a run stops, use the same command to continue.
- Method `all` needs room for about 160,000 tokens. Some servers, such as Ollama, silently cut longer prompts, so set the context size or skip `all`.

## Rules

- Choose settings on the `dev` questions only.
- Do not change the correct tools after a test run.

## Not done yet

- All-tools baselines and cost measurements for the open-source models.
- Keyword search, as in the paper's third method.
- Letting the model write the search query itself.

