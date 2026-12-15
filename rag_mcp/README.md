# RAG-MCP server

Local MCP server over the 525 tools in `../data/tools.json`. Calls are checked against the tool's schema and logged, never run. Works with any model.

| File | Does |
|---|---|
| `server.py` | The MCP server |
| `retrieval.py` | Tool search: BM25, dense, reranker |
| `chat.py` | Connects an OpenAI-compatible model (Ollama, vLLM, LM Studio) to the server |
| `tests/` | Tests |

## Setup

Python 3.10 or newer. Run from `rag_mcp/`, in its own virtual environment:

```
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest
```

On Windows, use `.venv\Scripts\` instead of `.venv/bin/`.

`Qwen/Qwen3-Embedding-0.6B` and `Qwen/Qwen3-Reranker-0.6B` (2.4 GB) download from Hugging Face on the first search. `--method bm25` needs neither.

## Use

| Client | How |
|---|---|
| Open-source model | Set `OPENAI_BASE_URL` (Ollama: `http://localhost:11434/v1`) and `OPENAI_API_KEY` (any text), then `python chat.py MODEL "QUESTION"` |
| Any MCP client, stdio | Command: `<path>/.venv/bin/python <path>/server.py` |
| Any MCP client, HTTP | `python server.py --port 8765`, then connect to `http://127.0.0.1:8765/mcp` |
| Claude Code | `claude mcp add rag-mcp -- <path>/.venv/bin/python <path>/server.py` |
| Python, search only | `Retriever(load_tools()).search(query, "dense", 1)` |

## Settings

`chat.py` passes these on to the server.

| Flag | Default | Values |
|---|---|---|
| `--mode` | `gateway` | `gateway`: the model sees only `find_tools` and `call_tool` (RAG-MCP). `catalog`: it sees every tool (baseline) |
| `--tools` | all | JSON file `{exposed name: tool id}` that limits the tools |
| `--method` | `dense+rerank` | `bm25`, `dense`, `bm25+rerank`, `dense+rerank` |
| `--k` | `5` | Tools returned by `find_tools` |
| `--log` | none | JSONL file of searches and calls |
| `--port` | none | Serve over HTTP instead of stdio |

## Speed

| Case | Note |
|---|---|
| First dense search | Embeds all tools once: about 4 minutes on CPU, then cached in `.cache/`. Run one search before connecting a client with a short timeout |
| Later searches, CPU | `dense` under 1 second, `dense+rerank` about 20 seconds |
| GPU | Used if torch sees one. On Windows, `pip` installs CPU-only torch; get the CUDA build from pytorch.org |
| GPU needed for the LLM | Set `CUDA_VISIBLE_DEVICES=-1` to keep the search models off it |
