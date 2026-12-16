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

## How it works

This is what happens in our [MCP server](rag_mcp/README.md) with its default settings, from question to answer.

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 420, "subGraphTitleMargin": {"top": 4, "bottom": 24}}}}%%
flowchart TD
    user(["User asks a question"]) --> model1["<b>Model</b><br/>sees only 2 tools: find_tools and call_tool"]
    model1 -->|"find_tools(query)<br/>the model writes the query"| valid1

    subgraph group0["Prepared once"]
        pool[("tools.json<br/>525 tools")] --> text["<b>Build one text per tool</b><br/>server, name, description, parameter names"]
        text -->|"on the first search"| embedtools["<b>Embedding model</b><br/>Qwen3-Embedding-0.6B<br/>reads up to 1,024 tokens per tool"]
        embedtools --> vectors[("525 tool vectors<br/>cached on disk")]
    end

    subgraph group1["Step 1: find the tools"]
        valid1{"Query is<br/>valid?"}
        valid1 -->|yes| embedquery["<b>Embedding model</b><br/>turns the query into a vector, with the instruction<br/>'retrieve the tool that can fulfil it'"]
        embedquery --> compare["<b>Compare by meaning</b><br/>cosine similarity with all 525 tool vectors"]
        compare -->|"20 best tools"| rerank["<b>Reranking model</b><br/>Qwen3-Reranker-0.6B<br/>reads the query with each tool's text, up to 512 tokens,<br/>and scores how well they fit"]
        rerank -->|"5 best tools"| log1["<b>Log</b> the query, tools found and time"]
    end

    vectors --> compare
    text --> rerank
    log1 -->|"name, description and input schema<br/>of 5 tools, as JSON"| model2["<b>Model</b><br/>picks a tool and fills in its arguments"]
    valid1 -->|"no: error message"| model1

    model2 -->|"call_tool(name, arguments)"| valid2

    subgraph group2["Step 2: call the tool"]
        valid2{"Name and<br/>arguments given?"} -->|yes| exists{"Tool<br/>exists?"}
        exists -->|yes| schema{"Arguments match<br/>the tool's schema?"}
        schema -->|yes| log2["<b>Log</b> the tool and arguments"]
        log2 --> stub["<b>Placeholder reply</b><br/>'OK, the call was recorded but nothing was executed'"]
        schema -->|no| log3["<b>Log</b> the call and its error"]
        valid2 -->|no| error["<b>Error message</b><br/>says what is wrong"]
        exists -->|no| error
        log3 --> error
    end

    error -->|"the model can try again"| model2
    stub --> model3["<b>Model</b><br/>writes the answer"]
    model3 --> result(["User gets the result"])

    classDef llm fill:#257de0,stroke:#1757ac,color:#ffffff
    classDef search fill:#6a4ce2,stroke:#4a32b0,color:#ffffff
    classDef problem fill:#f47230,stroke:#b84d15,color:#191919
    class model1,model2,model3 llm
    class embedtools,embedquery,compare,rerank search
    class error problem
```

Blue: the model that answers the user. Violet: our search. Orange: errors.

- **Tools are never run.** The server checks each call, then sends a placeholder reply. We only study which tool the model picks.
- **Logging is optional.** Turn it on with `--log`.
- **Our tests skip `find_tools`.** We search with the user's exact question and show the model the 1 or 5 tools found. The run stops at the first tool call.

## Contents

| Path | Content |
|---|---|
| [HANDOFF.md](HANDOFF.md) | Short summary for the team: the paper, its gaps and what we covered |
| [RESULTS.md](RESULTS.md) | Results and plots |
| [TESTING.md](TESTING.md) | How we tested |
| [rag_mcp/](rag_mcp/README.md) | MCP server with tool search, works with any model |
| `data/` | Tools and test questions |
| `results/` | Data of every run and the plot script |
