# Results: Claude Sonnet 5.5

**RAG-MCP** searches for the best tools and shows the model only those. **Reranking** adds a second model that reorders the search results.

| Question | Answer |
|---|---|
| Does the paper's method (1 tool) help? | No. Accuracy drops from 98% to 63% |
| Does showing 5 tools instead of 1 help? | Yes. Accuracy rises to 92% |
| Does reranking help? | Yes with 1 tool. Unclear with 5 |
| Does it hold up with more tools? | Not when the question gives no hint about the tool |
| What does RAG-MCP save? | 98–99% of prompt tokens |

How we tested: [TESTING.md](TESTING.md)

## Against the paper

![RAG-MCP raised accuracy from 14% to 43% in the paper, but lowered it from 98% to 63% for Sonnet 5.5](results/paper.png)

Compare the direction, not the percentages: the paper used another model, other tasks and probably far fewer tools.

## Accuracy

![Sonnet 5.5 accuracy: 98% with all tools, 63% and 76% with 1 tool, 92% and 96% with 5 tools](results/accuracy.png)

- **Clear gains:** 5 tools instead of 1, and reranking with 1 tool.
- **Could be chance:** the gaps between 92%, 96% and 98%.

## Tokens and cost

![RAG-MCP needs 1,349 to 2,630 prompt tokens instead of 159,020, and costs $7 to $11 per 1,000 queries instead of $19](results/tokens_and_cost.png)

Without prompt caching, showing all 525 tools would cost about $320 per 1,000 queries instead of $19.

## Time

![Average time per query: 1.7 s with all tools, 1.3 to 1.7 s with RAG-MCP, 2.6 to 3.0 s with reranking](results/time.png)

Measured on a GTX 1060, without startup time.

## Errors

![Wrong answers: 37 and 24 with 1 tool, 8 and 4 with 5 tools; all but one RAG-MCP error is a search miss](results/errors.png)

The search often puts a similar tool first, such as `git_checkout` instead of `git_create_branch`.

![The right tool is first in 63% of searches, or 76% with reranking, and in the top 5 in 92% or 97%](results/search.png)

## Stress test

These questions need a web search but do not say so, such as "Who is the NHL's chief legal officer?".

![With 496 tools: 100% with all tools shown, 40% with 5 tools and reranking, 15% or less with the other methods](results/stress.png)

- **5 tools + reranking is the best RAG-MCP version**, but it weakens above 100 tools.
- **Reason:** the reranker only sees the first 20 search results, and the right tool is often not among them.

## Limits

- One model, one run per question.
- We did not test more than 525 tools; the paper goes up to 11,100.
- The stress test has only 20 questions, so each one is worth 5 points.
- In both tests, the 5-tool comparisons were chosen after seeing the 1-tool results.
- An AI model drafted the main test questions; we checked them by hand.
- We measured only the choice of tool, not the final answer.

## Files

| File | Content |
|---|---|
| [runs.csv](results/runs.csv) | Every run of the main test |
| [stress_runs.csv](results/stress_runs.csv) | Every run of the stress test |
| [plots.py](results/plots.py) | Draws the plots |

Paper numbers: Table 1 of [RAG-MCP](https://arxiv.org/abs/2505.03275).
