# RAG-MCP with Claude

Final project for the TSIS course. We test and extend the [RAG-MCP paper](https://arxiv.org/abs/2505.03275).

**Problem:** AI models use external tools through MCP (Model Context Protocol) servers. Listing hundreds of tools in every prompt is expensive and can confuse the model.

**The paper's idea:** search for the best tool first, and show the model only that one.

## Our contribution

| What | Result |
|---|---|
| Tested the paper's method on Claude Sonnet 5.5 with 525 tools | Accuracy drops from 98% to 63% |
| Showed 5 tools instead of 1 and reranked the search results | Accuracy rises to 96%, with 98% fewer prompt tokens than showing all tools |
| Tested questions that do not hint at a tool | Every version of RAG-MCP gets worse as the number of tools grows |

Full results: [RESULTS.md](RESULTS.md)

Open-source results and plots: [RESULTS_OS.MD](RESULTS_OS.MD) for Qwen3.5-9B and GPT-OSS-20B, including all-tools baselines.

## How it works

This is what happens in our [MCP server](rag_mcp/README.md) with its default settings, from question to answer.

![The model searches 525 tools through our server, gets the 5 best, calls one and answers the user](diagrams/how_it_works.svg)

| Step | Details |
|---|---|
| Prepared once | Each tool becomes one text: server, name, description and parameter names. `Qwen3-Embedding-0.6B` turns it into a vector, reading up to 1,024 tokens |
| 1. LLM | Sees only two tools, `find_tools` and `call_tool`. It calls `find_tools` with its own query. A query that is not text returns an error |
| 2. Search by meaning | The same embedding model turns the query into a vector. Cosine similarity compares it with all 525 tools |
| 3. Rerank | `Qwen3-Reranker-0.6B` reads the query next to each tool's text, up to 512 tokens, and scores the match |
| 4. LLM | Gets the name, description and input schema of the 5 tools. It calls `call_tool` with a name and arguments |
| 5. Check the call | Are the name and arguments given? Does the tool exist? Do the arguments match its schema? If not, the LLM gets an error and can try again |
| 6. Reply | A placeholder that says the call was recorded |
| 7. LLM | Writes the answer for the user |

- **Tools are never run.** The server checks each call, then sends a placeholder reply. We only study which tool the model picks.
- **Logging is optional.** Turn it on with `--log`.
- **Our tests skip `find_tools`.** We search with the user's exact question and show the model the 1 or 5 tools found. The run stops at the first tool call.

## Contents

| Path | Content |
|---|---|
| [HANDOFF.md](HANDOFF.md) | Short summary for the team: the paper, its gaps and what we covered |
| [RESULTS.md](RESULTS.md) | Results and plots |
| [RESULTS_OS.MD](RESULTS_OS.MD) | Qwen and GPT-OSS results and plots |
| [TESTING.md](TESTING.md) | How we tested |
| [rag_mcp/](rag_mcp/README.md) | MCP server with tool search, works with any model |
| [diagrams/](diagrams/) | Diagrams as SVG files, free to reuse and edit |
| `data/` | Tools and test questions |
| `results/` | Data of every run and the plot script |
