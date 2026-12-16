# Team handoff

We rebuilt the method from the [RAG-MCP paper](https://arxiv.org/abs/2505.03275), tested it on Claude Sonnet 5.5 and added two improvements.

| Question | Short answer |
|---|---|
| Does the paper's method work on Sonnet 5.5? | It saves 99% of prompt tokens, but accuracy falls from 98% to 63% |
| Can it be fixed? | Mostly. Showing 5 tools and reranking them brings accuracy back to 96% |
| What is still open? | Other models, more than 525 tools, and questions that give no hint about the tool |

## 1. What the paper does

A model that sees hundreds of tools gets a huge prompt and can pick the wrong one. The paper searches for the best tool first and shows the model only that one.

| Method in the paper | Accuracy | Prompt tokens |
|---|---|---|
| All tools in the prompt | 13.62% | 2,134 |
| Keyword filter | 18.20% | 1,646 |
| **RAG-MCP, 1 tool** | **43.13%** | **1,084** |

The paper also grows the number of tools from 1 to 11,100. Below 30 tools the model is right over 90% of the time. Past about 100 it mostly fails.

## 2. Gaps in the paper

| Gap | Why it matters |
|---|---|
| Shows the model only 1 tool | One wrong search result and the model cannot recover |
| Tests one model, qwen-max-0125 | We cannot tell if newer models have the same problem |
| Tests only web search questions | Other kinds of tools may behave differently |
| Does not say how many tools the main test used | The accuracy numbers are hard to compare |
| Does not name its search model exactly and links no code | Nobody can repeat the test |
| Names two different judges, DeepSeek-v3 and a Llama model | It is unclear who scored the answers |
| Reports no time, cost or margin of error | We cannot tell what the method costs or how sure the result is |

## 3. What we do differently

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
    subgraph paper["Paper"]
        direction TB
        p1["User question"] --> p2["Search all tools"]
        p2 -->|"1 best tool"| p3["Model uses that tool"]
    end
    subgraph ours["Our best version"]
        direction TB
        o1["User question"] --> o2["Search 525 tools"]
        o2 -->|"20 best tools"| o3["<b>New:</b> reranking model reorders them"]
        o3 -->|"<b>New:</b> 5 best tools"| o4["Model picks one of the 5"]
    end
    paper ~~~ ours
    classDef added fill:#257de0,stroke:#1757ac,color:#ffffff
    class o3,o4 added
```

Blue marks what we added. The [README](README.md#how-it-works) has the full diagram of our server.

## 4. What we found

![Sonnet 5.5 accuracy: 98% with all tools, 63% and 76% with 1 tool, 92% and 96% with 5 tools](results/accuracy.png)

With 100 questions, the gaps between 92%, 96% and 98% could be chance.

![With 496 tools: 100% with all tools shown, 40% with 5 tools and reranking, 15% or less with the other methods](results/stress.png)

We also asked 20 questions that need a web search but never say so, like "Who is the NHL's chief legal officer?". Here the search often misses the web tool, so the model never gets the chance to pick it. Even our best version drops to 40% with 496 tools.

Time, cost and errors are in [RESULTS.md](RESULTS.md).

## 5. Which gaps we covered

| Gap | Status | What we did |
|---|---|---|
| Only 1 tool shown | Covered | Tested 1 and 5 tools, with and without reranking |
| Only web search questions | Covered | 100 questions over 525 tools from 69 servers |
| Number of tools not given | Covered | All tools and questions are in `data/` |
| Search model not named, no code | Covered | Both search models are named and the server code is in `rag_mcp/` |
| Unclear judge | Covered | No judge. We compare with a list of correct tools |
| No time, cost or margin of error | Covered | All three are reported |
| Only one model | Partly | Sonnet 5.5 is done, open-source models are not |
| Thousands of tools | **Open** | We stop at 525, the paper goes to 11,100 |
| Keyword filter | **Open** | The server supports keyword search, but we have no results for it |
| Tasks that need several tools | **Open** | 90 tasks are ready in `data/tasks.json` |

One difference to remember: we check which tool the model picks and stop there, while the paper also runs the tool and judges the final answer.

## 6. How to continue

1. Set up the server with [rag_mcp/README.md](rag_mcp/README.md).
2. Run an open-source model on the 100 `test` questions in `data/queries.csv`.
3. Count an answer as correct if the **first** tool called is in the `accepted` column.
4. Compare with our numbers in [RESULTS.md](RESULTS.md).

| Keep in mind | Reason |
|---|---|
| Choose settings on the 25 `dev` questions only | Tuning on `test` makes the results look better than they are |
| Our numbers skip the `find_tools` step | We searched with the user's exact question, while the server lets the model write the search |
| The script that ran our tests is not in the repo | You need a small loop over `queries.csv` |

Test rules and data sources are in [TESTING.md](TESTING.md).
