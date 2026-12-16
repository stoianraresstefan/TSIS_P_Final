# RAG-MCP server

A local MCP server that lets a model search 525 tools instead of seeing them all. Works with any model. It checks and logs tool calls but never runs them.

| File | Content |
|---|---|
| `server.py` | MCP server |
| `retrieval.py` | Tool search |
| `chat.py` | Connects a model with an OpenAI-compatible API (Ollama, vLLM, LM Studio) |
| `run_tests.py` | Runs the [accuracy tests](../TESTING.md#run-the-tests) on any model |
| `tests/` | Checks that the code works |

## Setup

Needs Python 3.10 or newer. Run in `rag_mcp/`:

```
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest
```

On Windows, use `.venv\Scripts\` instead of `.venv/bin/`.

The first search downloads two models from Hugging Face (2.4 GB). `--method bm25` needs neither.

## Use

| Client | How |
|---|---|
| Open-source model | Set `OPENAI_BASE_URL` (Ollama: `http://localhost:11434/v1`) and `OPENAI_API_KEY` (any text), then run `python chat.py MODEL "QUESTION"` |
| Claude Code | `claude mcp add rag-mcp -- <path>/.venv/bin/python <path>/server.py` |
| Other MCP client, stdio | Command: `<path>/.venv/bin/python <path>/server.py` |
| Other MCP client, HTTP | Run `python server.py --port 8765`, then connect to `http://127.0.0.1:8765/mcp` |

## Settings

`chat.py` accepts the same flags and passes them to the server.

| Flag | Default | Meaning |
|---|---|---|
| `--mode` | `gateway` | `gateway`: the model searches for tools. `catalog`: it sees every tool |
| `--method` | `dense+rerank` | `bm25`: search by keywords. `dense`: search by meaning. Add `+rerank` to reorder the results with a second model |
| `--k` | `5` | Number of tools a search returns |
| `--tools` | all | JSON file `{shown name: tool id}` that limits the tools |
| `--log` | none | File that records searches and calls |
| `--port` | none | Use HTTP on this port instead of stdio |

## Speed

| Case | Time |
|---|---|
| First `dense` search on a CPU | About 4 minutes, then cached. Run one search before connecting a client |
| Later searches on a CPU | `dense`: under 1 second. `dense+rerank`: about 20 seconds |

- A GPU is used if PyTorch finds one. On Windows, install the CUDA build from [pytorch.org](https://pytorch.org).
- To keep the GPU free for your model, set `CUDA_VISIBLE_DEVICES=-1`.
