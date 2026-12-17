"""Draws the plots in RESULTS.md from runs.csv and stress_runs.csv.

Needs pandas, matplotlib and scipy. Run: python results/plots.py

Each plot makes one point, stated in its headline. The headlines are written for this data: check them if it changes.
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from scipy.stats import binomtest

FOLDER = Path(__file__).parent
INK, MUTED, LIGHT = "#191919", "#666666", "#c4c4c4"
GRAY, ORANGE, BLUE, VIOLET = "#8a8a8a", "#f47230", "#257de0", "#6a4ce2"
# Color = number of tools shown: gray all, orange 1, blue 5. The gaps in POSITIONS group the same way.
# Violet marks what the search does, in the plots about time, errors and search.
METHODS = {"No RAG-MCP (all 525 tools)": GRAY, "RAG-MCP, 1 tool (paper's method)": ORANGE,
           "RAG-MCP, 1 tool + reranking": ORANGE, "RAG-MCP, 5 tools": BLUE, "RAG-MCP, 5 tools + reranking": BLUE}
POSITIONS = [0, 1.5, 2.4, 3.9, 4.8]
BAR = 0.66
# Table 1 of arXiv 2505.03275: accuracy without and with RAG-MCP
PAPER = (0.1362, 0.4313)

plt.rcParams.update({"font.family": "sans-serif", "font.size": 13, "text.color": INK, "axes.edgecolor": LIGHT,
                     "xtick.color": INK, "ytick.color": INK, "xtick.major.size": 0, "ytick.major.size": 0})


def load() -> pd.DataFrame:
    runs = pd.read_csv(FOLDER / "runs.csv")
    runs["method"] = pd.Categorical(runs.method, list(METHODS), ordered=True)
    if runs.method.isna().any():
        raise ValueError("runs.csv has a method that is missing from METHODS")
    return runs


def save(fig, name: str, headline: str, subtitle: str):
    height = fig.get_figheight()
    fig.text(0.015, 1 - 0.18 / height, headline, size=18, weight="bold", va="top")
    fig.text(0.015, 1 - 0.58 / height, subtitle, color=MUTED, va="top")
    fig.tight_layout(rect=(0, 0, 1, 1 - 0.95 / height))
    fig.savefig(FOLDER / f"{name}.png", dpi=160)
    plt.close(fig)


def rows(axis, limit: float):
    """Every bar carries its value, so the value axis is left out."""
    axis.set_yticks(POSITIONS, METHODS)
    axis.set_ylim(POSITIONS[-1] + 0.6, -0.6)
    axis.set_xlim(0, limit)
    axis.set_xticks([])
    axis.spines[["top", "right", "bottom"]].set_visible(False)


def plot_paper(runs: pd.DataFrame):
    ours = runs.groupby("method", observed=True).correct.mean()
    sonnet = (ours["No RAG-MCP (all 525 tools)"], ours["RAG-MCP, 1 tool (paper's method)"])
    fig, axis = plt.subplots(figsize=(9, 5))
    for name, (before, after), color in (("Sonnet 5.5 (ours)", sonnet, ORANGE), ("qwen-max (paper)", PAPER, GRAY)):
        axis.plot([0, 1], [before, after], color=color, linewidth=4, marker="o", markersize=11)
        axis.text(-0.05, before, f"{name}  {before:.0%}", ha="right", va="center", weight="bold")
        change = f"{(after - before) * 100:+.0f} points".replace("-", "\u2212")
        axis.text(1.05, after, f"{after:.0%}  ({change})", va="center", weight="bold")
    axis.set_xticks([0, 1], ["Without RAG-MCP", "With RAG-MCP\n(1 tool shown)"])
    axis.set(xlim=(-0.85, 1.6), ylim=(0, 1.08), yticks=[])
    axis.spines[:].set_visible(False)
    save(fig, "paper", "RAG-MCP helped the paper's model but hurt Sonnet 5.5",
         "Queries where the model picked the right tool. Tasks, tools and scoring differ from the paper.")


def plot_accuracy(runs: pd.DataFrame):
    correct = runs.groupby("method", observed=True).correct.agg(["sum", "size"])
    fig, axis = plt.subplots(figsize=(9, 4.4))
    for y, color, (good, total) in zip(POSITIONS, METHODS.values(), correct.itertuples(index=False), strict=True):
        interval = binomtest(int(good), int(total)).proportion_ci(method="wilson")
        axis.barh(y, good / total, BAR, color=color)
        axis.plot([interval.low, interval.high], [y, y], color=INK, linewidth=1.3)
        axis.text(interval.high + 0.015, y, f"{good / total:.0%}", va="center", weight="bold", size=15)
    rows(axis, 1.12)
    save(fig, "accuracy", "Showing 5 tools instead of 1 wins back most of the accuracy",
         "Queries where Sonnet 5.5 picked the right tool. Thin line: 95% interval.")


def plot_tokens_and_cost(runs: pd.DataFrame):
    means = runs.groupby("method", observed=True)[["prompt_tokens", "cost_usd"]].mean()
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), sharey=True)
    for axis, values, title, text in ((axes[0], means.prompt_tokens, "Prompt tokens per query", "{:,.0f}"),
                                      (axes[1], means.cost_usd * 1000, "API cost per 1,000 queries", "${:.0f}")):
        axis.barh(POSITIONS, values, BAR, color=list(METHODS.values()))
        for y, value in zip(POSITIONS, values, strict=True):
            axis.text(value + values.max() * 0.02, y, text.format(value), va="center", weight="bold")
        rows(axis, values.max() * 1.3)
        axis.set_title(title, loc="left", size=13, color=MUTED)
    save(fig, "tokens_and_cost", "RAG-MCP uses 98\u201399% fewer prompt tokens and costs less",
         "Averages for Sonnet 5.5. The cost already includes the discount for cached prompts.")


def plot_time(runs: pd.DataFrame):
    # The first query also loads the search models (about 19 s), so it is left out for every method.
    warm = runs[runs.query_id != runs.query_id.min()]
    seconds = warm.groupby("method", observed=True)[["model_s", "search_s"]].mean()
    fig, axis = plt.subplots(figsize=(9, 4.4))
    axis.barh(POSITIONS, seconds.model_s, BAR, color=LIGHT)
    axis.barh(POSITIONS, seconds.search_s, BAR, left=seconds.model_s, color=VIOLET)
    for y, (model, search) in zip(POSITIONS, seconds.itertuples(index=False), strict=True):
        axis.text(model + search + 0.04, y, f"{model + search:.1f} s", va="center", weight="bold", size=15)
        axis.text(0.05, y, "Sonnet 5.5", va="center")
        if search > 1:
            axis.text(model + search / 2, y, f"search +{search:.1f} s", ha="center", va="center", color="white",
                      weight="bold")
    rows(axis, 3.5)
    save(fig, "time", "Reranking makes queries over a second slower",
         "Average seconds to pick a tool. Search without reranking (thin violet strip) takes only 0.06 s.")


def plot_errors(runs: pd.DataFrame):
    wrong = runs[~runs.correct]
    missed = wrong[~wrong.right_tool_shown].groupby("method", observed=False).size()
    confused = wrong[wrong.right_tool_shown].groupby("method", observed=False).size()
    fig, axis = plt.subplots(figsize=(9, 4.4))
    axis.barh(POSITIONS, missed, BAR, color=VIOLET)
    axis.barh(POSITIONS, confused, BAR, left=missed, color=LIGHT)
    for y, a, b in zip(POSITIONS, missed, confused, strict=True):
        parts = [f"{a} missed by the search"] * bool(a) + [f"{b} wrong pick{'s' * (b > 1)}"] * bool(b)
        if a > 20:
            axis.text(0.6, y, parts[0], va="center", color="white", weight="bold")
        else:
            axis.text(a + b + 0.6, y, ", ".join(parts), va="center", weight="bold")
    rows(axis, 39)
    save(fig, "errors", "When RAG-MCP fails, it is the search that missed the tool",
         "Wrong answers out of 100 queries. Violet: right tool not shown. Gray: shown, but not picked.")


def plot_search(runs: pd.DataFrame, file: str = "search",
                subtitle: str = "Queries where the right tool is among the top search results. Vertical axis starts at 50%.",
                note: str = ""):
    ks = [1, 3, 5, 10, 20]
    fig, axis = plt.subplots(figsize=(9, 4.8))
    axis.axvspan(1.75, 2.25, color="#eef4fc")
    for method, name, color, offset in (("RAG-MCP, 5 tools + reranking", "with reranking", VIOLET, 13),
                                        ("RAG-MCP, 5 tools", "without reranking", GRAY, -24)):
        rank = runs[runs.method == method].search_rank
        found = [(rank <= k).mean() for k in ks]
        axis.plot(range(len(ks)), found, color=color, linewidth=3, marker="o", markersize=9)
        for x in (0, 2, 4):
            if x == 4 and offset > 0:
                continue  # both lines end on the same value
            axis.annotate(f"{found[x]:.0%}", (x, found[x]), (0, offset), textcoords="offset points", ha="center",
                          weight="bold")
        axis.annotate(name, (0.5, (found[0] + found[1]) / 2), (-18 if offset > 0 else 14, 0),
                      textcoords="offset points", ha="right" if offset > 0 else "left", va="center")
    axis.set(ylim=(0.5, 1.06), yticks=[], xlim=(-0.5, 4.3))
    axis.set_xticks(range(len(ks)), [f"top {k}" for k in ks])
    axis.spines[["top", "left", "right"]].set_visible(False)
    axis.text(4.3, 0.56, note, ha="right", va="bottom", color=MUTED)
    save(fig, file, "Five results are enough: the right tool is nearly always there", subtitle)


def plot_stress():
    runs = pd.read_csv(FOLDER / "stress_runs.csv")
    runs = runs[(runs.web_tool_position == "natural") & (runs.pool_size > 1)]
    share = runs.pivot_table(index="pool_size", columns="method", values="correct")
    fig, axis = plt.subplots(figsize=(9, 5.4))
    # method, label, color, line width, label height (moved where two lines end close together)
    for method, name, color, width, height in (
            ("RAG-MCP, 5 tools", "5 tools", LIGHT, 2, 0.09),
            ("RAG-MCP, 1 tool + reranking", "1 tool + reranking", LIGHT, 2, 0.17),
            ("No RAG-MCP (all tools)", "all tools shown", GRAY, 4, 1),
            ("RAG-MCP, 1 tool (paper's method)", "1 tool (paper)", ORANGE, 4, 0),
            ("RAG-MCP, 5 tools + reranking", "5 tools + reranking", BLUE, 4, 0.4)):
        values = share[method]
        axis.plot(range(len(values)), values, color=color, linewidth=width, marker="o", markersize=width + 5)
        axis.text(len(values) - 0.88, height, f"{values.iloc[-1]:.0%}  {name}", va="center",
                  weight="normal" if color == LIGHT else "bold")
    axis.set_xticks(range(len(share)), [f"{n}" for n in share.index])
    axis.set(xlim=(-0.2, len(share) + 1.1), ylim=(-0.06, 1.06), yticks=[0, 0.5, 1], yticklabels=["0%", "50%", "100%"])
    axis.set_xlabel("Number of tools in the pool", x=0.36, color=MUTED)
    axis.spines[["top", "right", "bottom"]].set_visible(False)
    save(fig, "stress", "The more tools, the more often RAG-MCP misses the right one",
         "Right tool picked on 20 web questions that do not say which tool they need.")


if __name__ == "__main__":
    data = load()
    plot_paper(data)
    plot_accuracy(data)
    plot_tokens_and_cost(data)
    plot_time(data)
    plot_errors(data)
    plot_search(data)
    plot_stress()
