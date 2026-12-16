# Results: Sonnet 5.5

| Question | Answer |
|---|---|
| Does the paper's method help Sonnet 5.5? | No. Accuracy drops from 98% to 63% |
| Does showing 5 tools instead of 1 help? | Yes. Accuracy rises to 92% |
| Does reranking help? | Yes with 1 tool. Unclear with 5 |
| Does it hold up with more tools? | Not when the question gives no hint about the tool |
| What does RAG-MCP save? | 98–99% of prompt tokens |

**RAG-MCP** shows the model only the tools a search finds. **Reranking** adds a second model that reorders the search results.

## Against the paper

![RAG-MCP raised accuracy from 14% to 43% in the paper, but lowered it from 98% to 63% for Sonnet 5.5](results/paper.png)

Compare the direction, not the percentages.

## Accuracy

![Sonnet 5.5 accuracy: 98% with all tools, 63% and 76% with 1 tool, 92% and 96% with 5 tools](results/accuracy.png)

- **Clear gains:** 5 tools instead of 1, and reranking with 1 tool.
- **Could be chance:** the gaps between 92%, 96% and 98%.

## Tokens and cost

![RAG-MCP needs 1,349 to 2,630 prompt tokens instead of 159,020, and costs $7 to $11 per 1,000 queries instead of $19](results/tokens_and_cost.png)

Without prompt caching, showing all 525 tools would cost about $320 instead of $19.

## Time

![Average time per query: 1.7 s with all tools, 1.3 to 1.7 s with RAG-MCP, 2.6 to 3.0 s with reranking](results/time.png)

Measured on a GTX 1060, without startup time.

## Errors

![Wrong answers: 37 and 24 with 1 tool, 8 and 4 with 5 tools; all but one RAG-MCP error is a search miss](results/errors.png)

The search often puts a similar tool first, such as `git_checkout` instead of `git_create_branch`.

![The right tool is first in 63% of searches, or 76% with reranking, and in the top 5 in 92% or 97%](results/search.png)

## Stress test

Harder questions, such as "Who is the NHL's chief legal officer?". They need web search but do not say so.

![With 496 tools: 100% with all tools shown, 40% with 5 tools and reranking, 15% or less with the other methods](results/stress.png)

- **5 tools + reranking is the best RAG-MCP version**, but it weakens above 100 tools.
- **Reason:** the reranker only sees the first 20 search results, and the right tool is often not among them.

## Setup

| Item | Value |
|---|---|
| Model | `claude-sonnet-5-5`, effort `medium` |
| Main test | 100 queries, 525 tools, one run per method |
| Stress test | 20 web questions from the paper's benchmark, 10 to 496 tools, web search as the only correct tool |
| Correct | The first tool called is an accepted one |
| Significance | Exact McNemar test, Holm-corrected, p < 0.05 |
| Files | [runs.csv](results/runs.csv), [stress_runs.csv](results/stress_runs.csv), [plots.py](results/plots.py), [TESTING.md](TESTING.md) |

## Limits

- The paper used another model, other tasks and probably far fewer tools.
- We did not test more than 525 tools; the paper goes up to 11,100.
- The stress test is small: each question is worth 5 points.
- In both tests, the 5-tool comparisons were chosen after seeing the 1-tool results.
- An LLM drafted the queries; we checked them by hand.
- We measured only the choice of tool, not the final answer.

Paper: [RAG-MCP, arXiv 2505.03275](https://arxiv.org/abs/2505.03275), Table 1.
