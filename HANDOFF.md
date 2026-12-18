# Team handoff

We rebuilt the method from the [RAG-MCP paper](https://arxiv.org/abs/2505.03275), tested it on Claude Sonnet 5.5, Qwen3.5-9B and GPT-OSS-20B, and added two improvements.

| Question | Short answer |
|---|---|
| Does the paper's method work on Sonnet 5.5? | It saves 99% of prompt tokens, but accuracy falls from 98% to 63% |
| Can it be fixed? | Mostly. Showing 5 tools and reranking them brings accuracy back to 96% |
| What is still open? | More than 525 tools and improving accuracy on questions that give no hint about the tool |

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

![The paper shows the model the 1 best tool. We rerank the 20 best and show the model 5](diagrams/paper_vs_ours.svg)

### Our server, step by step

![Full flow of our server, from preparing the 525 tools to the answer for the user](diagrams/full_flow.svg)

Our published tests skip step 1: they search with the user's exact question and stop at the first tool call.

The [README](README.md#how-it-works) has a shorter version. All diagrams are SVG files in [diagrams/](diagrams/), so you can reuse them in slides.

## 4. What we found

![Sonnet 5.5 accuracy: 98% with all tools, 63% and 76% with 1 tool, 92% and 96% with 5 tools](results/accuracy.png)

With 100 questions, the gaps between 92%, 96% and 98% could be chance.

![With 496 tools: 100% with all tools shown, 40% with 5 tools and reranking, 15% or less with the other methods](results/stress.png)

We also asked 20 questions that need a web search but never say so, like "Who is the NHL's chief legal officer?". Here the search often misses the web tool, so the model never gets the chance to pick it. Even our best version drops to 40% with 496 tools.

Time, cost and errors are in [RESULTS.md](RESULTS.md).

Qwen and GPT-OSS results and plots are in [RESULTS_OS.MD](RESULTS_OS.MD). With 5 tools + reranking, main-test accuracy is 97% versus 93% with all tools for Qwen and 94% versus 68% for GPT-OSS. At 496 stress-test tools in natural order, those comparisons reverse: 35% versus 65% and 40% versus 80%. Local costs were not measured.

## 5. Which gaps we covered

| Gap | Status | What we did |
|---|---|---|
| Only 1 tool shown | Covered | Tested 1 and 5 tools, with and without reranking |
| Only web search questions | Covered | 100 questions over 525 tools from 69 servers |
| Number of tools not given | Covered | All tools and questions are in `data/` |
| Search model not named, no code | Covered | Both search models are named and the server code is in `rag_mcp/` |
| Unclear judge | Covered | No judge. We compare with a list of correct tools |
| No time, cost or margin of error | Covered | All three are reported |
| Only one model | Extended | Three models have main and stress results with all-tools baselines |
| Thousands of tools | **Open** | We stop at 525, the paper goes to 11,100 |
| Keyword filter | **Open** | The server supports keyword search, but we have no results for it |
| Tasks that need several tools | **Open** | 90 tasks are ready in `data/tasks.json` |

One difference to remember: we check which tool the model picks and stop there, while the paper also runs the tool and judges the final answer.

## 6. How to continue

1. Set up `rag_mcp/` with its [README](rag_mcp/README.md).
2. Start your model in Ollama, vLLM or LM Studio.
3. Run the main test with [run_tests.py](rag_mcp/run_tests.py). The commands are in [TESTING.md](TESTING.md#run-the-tests).
4. Compare the accuracy it prints with [RESULTS.md](RESULTS.md) and [RESULTS_OS.MD](RESULTS_OS.MD).

| Keep in mind | Reason |
|---|---|
| Choose settings on the 25 `dev` questions only | Tuning on `test` makes the results look better than they are |
| Our numbers skip the `find_tools` step | We searched with the user's exact question, while the server lets the model write the search |
| Showing all 525 tools takes about 54,000 to 159,000 prompt tokens in our runs | The count depends on the model and tool template. Check the allocated context and truncation logs |

Test rules and data sources are in [TESTING.md](TESTING.md).
