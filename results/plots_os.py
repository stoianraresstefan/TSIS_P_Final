"""Draw the plots in RESULTS_OS.MD from all six open-source CSVs.

Needs pandas, matplotlib and scipy, as does plots.py. Run: python results/plots_os.py
Writes only os_*.png; the Sonnet plots are unchanged.
"""

import matplotlib.pyplot as plt
import pandas as pd
from plots import (
    BAR,
    BLUE,
    FOLDER,
    GRAY,
    INK,
    LIGHT,
    MUTED,
    ORANGE,
    PAPER,
    VIOLET,
    save,
)
from plots import METHODS as SONNET_METHODS
from scipy.stats import binomtest

MODELS = {"qwen3.5-9b": "Qwen3.5-9B", "gpt-oss-20b": "GPT-OSS-20B"}
METHODS = {
    name: color for name, color in SONNET_METHODS.items() if name.startswith("RAG-MCP")
}
POSITIONS = [0, 0.9, 2.4, 3.3]
SHORT_NAMES = ["1 tool (paper)", "1 tool + reranking", "5 tools", "5 tools + reranking"]
POOLS = [1, 10, 50, 100, 250, 496]


def load(model: str, test: str) -> pd.DataFrame:
    path = FOLDER / f"{model}_{test}.csv"
    runs = pd.read_csv(path, dtype={"correct": "string", "right_tool_shown": "string"})
    for field in ("correct", "right_tool_shown"):
        if not runs[field].isin(["True", "False"]).all():
            raise ValueError(f"{path.name}: invalid or missing {field}")
        runs[field] = runs[field].eq("True")
    keys = ["query_id", "method", "pool_size", "web_tool_position"]
    if runs.duplicated(keys).any():
        raise ValueError(f"{path.name}: duplicate evaluation keys")
    if not runs.web_tool_position.eq("natural").all():
        raise ValueError(f"{path.name}: unexpected tool positions")
    if not runs.cost_usd.isna().all():
        raise ValueError(
            f"{path.name}: costs are now recorded; update the cost plot and report"
        )
    for field in ("prompt_tokens", "search_s", "model_s"):
        runs[field] = pd.to_numeric(runs[field], errors="raise")
        if runs[field].isna().any() or runs[field].lt(0).any():
            raise ValueError(f"{path.name}: invalid or missing {field}")
    runs["search_rank"] = pd.to_numeric(runs.search_rank, errors="raise")
    pools = POOLS if test == "stress" else [525]
    expected = pd.MultiIndex.from_product(
        [list(METHODS), pools], names=["method", "pool_size"]
    )
    counts = runs.groupby(["method", "pool_size"]).size()
    questions = {"main": 100, "dev": 25, "stress": 20}[test]
    if (
        set(counts.index) != set(expected)
        or not counts.reindex(expected).eq(questions).all()
    ):
        raise ValueError(f"{path.name}: incomplete or unexpected methods/pools")
    query_sets = [
        set(group.query_id) for _, group in runs.groupby(["method", "pool_size"])
    ]
    if any(ids != query_sets[0] for ids in query_sets):
        raise ValueError(f"{path.name}: methods/pools use different questions")
    return runs


def summarize(runs: pd.DataFrame) -> pd.DataFrame:
    summary = runs.groupby("method").agg(
        good=("correct", "sum"),
        total=("correct", "size"),
        prompt_tokens=("prompt_tokens", "mean"),
        search_s=("search_s", "mean"),
        model_s=("model_s", "mean"),
    )
    summary["missed"] = (
        (~runs.correct & ~runs.right_tool_shown).groupby(runs.method).sum()
    )
    summary["confused"] = (
        (~runs.correct & runs.right_tool_shown).groupby(runs.method).sum()
    )
    return summary.reindex(METHODS)


def rows(axis, limit: float):
    axis.set_yticks(POSITIONS, METHODS)
    axis.set_ylim(POSITIONS[-1] + 0.6, -0.6)
    axis.set_xlim(0, limit)
    axis.set_xticks([])
    axis.spines[["top", "right", "bottom"]].set_visible(False)


def plot_paper(data):
    fig, axes = plt.subplots(1, 3, figsize=(12, 5), sharey=True)
    axes[0].bar([0, 1], PAPER, color=GRAY, width=BAR)
    for x, value in enumerate(PAPER):
        axes[0].text(x, value + 0.03, f"{value:.2%}", ha="center", weight="bold")
    axes[0].set_title("qwen-max (paper)", color=MUTED)
    for axis, (model, name), color in zip(
        axes[1:], MODELS.items(), (ORANGE, BLUE), strict=True
    ):
        summary = summarize(data[model]["main"])
        first = summary.iloc[0]
        value = first.good / first.total
        axis.bar(1, value, width=BAR, color=color)
        axis.text(1, value + 0.03, f"{value:.0%}", ha="center", weight="bold")
        axis.text(0, 0.08, "Not\nrecorded", ha="center", color=MUTED)
        axis.set_title(f"{name} (ours)", color=MUTED)
    for axis in axes:
        axis.set_xticks([0, 1], ["All tools", "1 tool"])
        axis.set(
            xlim=(-0.6, 1.6),
            ylim=(0, 1.1),
            yticks=[0, 0.5, 1],
            yticklabels=["0%", "50%", "100%"],
        )
        axis.spines[["top", "right"]].set_visible(False)
    save(
        fig,
        "os_paper",
        "Only the paper has a measured all-tools baseline",
        "Different tasks, tools and scoring: these percentages are not a like-for-like comparison.",
    )


def plot_accuracy(data):
    fig, axes = plt.subplots(2, 2, figsize=(13, 8), sharey=True)
    for column, (model, name) in enumerate(MODELS.items()):
        for row, (test, label) in enumerate(
            (("main", "Main: 100 questions"), ("dev", "Dev: 25 questions"))
        ):
            axis = axes[row, column]
            summary = summarize(data[model][test])
            for y, color, item in zip(
                POSITIONS, METHODS.values(), summary.itertuples(), strict=True
            ):
                interval = binomtest(int(item.good), int(item.total)).proportion_ci(
                    method="wilson"
                )
                value = item.good / item.total
                axis.barh(y, value, BAR, color=color)
                axis.plot(
                    [interval.low, interval.high], [y, y], color=INK, linewidth=1.3
                )
                axis.text(
                    interval.high + 0.02, y, f"{value:.0%}", va="center", weight="bold"
                )
            rows(axis, 1.2)
            axis.set_title(f"{name} / {label}", loc="left", color=MUTED)
    save(
        fig,
        "os_accuracy",
        "Main and dev accuracy are reported separately",
        "First tool called is correct. Thin line: Wilson 95% interval. No all-tools runs were recorded.",
    )


def plot_tokens_and_cost(data):
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    summaries = {model: summarize(data[model]["main"]) for model in MODELS}
    limit = max(summary.prompt_tokens.max() for summary in summaries.values()) * 1.25
    for axis, (model, name) in zip(axes, MODELS.items(), strict=True):
        values = summaries[model].prompt_tokens
        axis.barh(POSITIONS, values, BAR, color=list(METHODS.values()))
        for y, value in zip(POSITIONS, values, strict=True):
            axis.text(
                value + limit * 0.02, y, f"{value:,.0f}", va="center", weight="bold"
            )
        rows(axis, limit)
        axis.set_title(f"{name}: prompt tokens per query", loc="left", color=MUTED)
    save(
        fig,
        "os_tokens_and_cost",
        "Recorded prompt tokens, not estimated dollar costs",
        "Main-test means. Cost: not recorded. Token savings versus all tools: unavailable without a baseline.",
    )


def plot_time(data):
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    summaries = {model: summarize(data[model]["main"]) for model in MODELS}
    limit = (
        max(
            (summary.search_s + summary.model_s).max() for summary in summaries.values()
        )
        * 1.2
    )
    for axis, (model, name) in zip(axes, MODELS.items(), strict=True):
        summary = summaries[model]
        axis.barh(POSITIONS, summary.model_s, BAR, color=LIGHT, label="Model")
        axis.barh(
            POSITIONS,
            summary.search_s,
            BAR,
            left=summary.model_s,
            color=VIOLET,
            label="Search",
        )
        for y, item in zip(POSITIONS, summary.itertuples(), strict=True):
            total = item.model_s + item.search_s
            axis.text(
                total + limit * 0.02, y, f"{total:.1f} s", va="center", weight="bold"
            )
        rows(axis, limit)
        axis.set_title(name, loc="left", color=MUTED)
    axes[0].legend(loc="lower right", frameon=False)
    save(
        fig,
        "os_time",
        "Recorded latency separates search from tool selection",
        "Main-test mean search + model seconds, using every row. Search models were warmed before each pool.",
    )


def plot_errors(data):
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    summaries = {model: summarize(data[model]["main"]) for model in MODELS}
    limit = (
        max((summary.missed + summary.confused).max() for summary in summaries.values())
        + 15
    )
    for axis, (model, name) in zip(axes, MODELS.items(), strict=True):
        summary = summaries[model]
        axis.barh(POSITIONS, summary.missed, BAR, color=VIOLET, label="Search miss")
        axis.barh(
            POSITIONS,
            summary.confused,
            BAR,
            left=summary.missed,
            color=LIGHT,
            label="Wrong pick",
        )
        for y, item in zip(POSITIONS, summary.itertuples(), strict=True):
            axis.text(
                item.missed + item.confused + 0.5,
                y,
                f"{item.missed} + {item.confused}",
                va="center",
                weight="bold",
            )
        rows(axis, limit)
        axis.set_title(name, loc="left", color=MUTED)
    axes[0].legend(loc="lower right", frameon=False)
    save(
        fig,
        "os_errors",
        "Search misses and wrong picks are separate failures",
        "Main-test errors out of 100. Labels: search misses + wrong picks when a correct tool was shown.",
    )


def plot_search(data):
    fig, axes = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
    ks = [1, 3, 5, 10, 20]
    for axis, (model, name) in zip(axes, MODELS.items(), strict=True):
        runs = data[model]["main"]
        axis.axvspan(1.75, 2.25, color="#eef4fc")
        for method, label, color, offset in (
            (SHORT_NAMES[2], "Without reranking", GRAY, -22),
            (SHORT_NAMES[3], "With reranking", VIOLET, 12),
        ):
            rank = runs[runs.method == f"RAG-MCP, {method}"].search_rank
            found = [rank.le(k).mean() for k in ks]
            axis.plot(
                range(len(ks)), found, color=color, linewidth=3, marker="o", label=label
            )
            for x in (0, 2, 4):
                axis.annotate(
                    f"{found[x]:.0%}",
                    (x, found[x]),
                    (0, offset),
                    textcoords="offset points",
                    ha="center",
                    weight="bold",
                )
        axis.set(ylim=(0.5, 1.08), xlim=(-0.4, 4.4), yticks=[])
        axis.set_xticks(range(len(ks)), [f"top {k}" for k in ks])
        axis.spines[["top", "left", "right"]].set_visible(False)
        axis.set_title(name, loc="left", color=MUTED)
    axes[0].legend(loc="lower right", frameon=False, fontsize=10)
    save(
        fig,
        "os_search",
        "Search recall is the same in both recorded main tests",
        "Correct tool among the top results; missing ranks count as misses. Vertical axis starts at 50%.",
    )


def plot_stress(data):
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.5), sharey=True)
    for axis, (model, name) in zip(axes, MODELS.items(), strict=True):
        share = data[model]["stress"].pivot_table(
            index="pool_size", columns="method", values="correct"
        )
        for method, color, label, offset in zip(
            METHODS, METHODS.values(), SHORT_NAMES, (-4, 6, -8, 0), strict=True
        ):
            values = share[method].reindex(POOLS)
            axis.plot(
                range(len(POOLS)),
                values,
                color=color,
                linewidth=2.5,
                marker="o",
                linestyle="--" if "reranking" in method else "-",
                label=label,
            )
            axis.annotate(
                f"{values.iloc[-1]:.0%}",
                (len(POOLS) - 1, values.iloc[-1]),
                (10, offset),
                textcoords="offset points",
                va="center",
                color=color,
                weight="bold",
            )
        axis.set_xticks(range(len(POOLS)), [str(n) for n in POOLS])
        axis.set(
            xlim=(-0.2, len(POOLS)),
            ylim=(-0.06, 1.06),
            yticks=[0, 0.5, 1],
            yticklabels=["0%", "50%", "100%"],
        )
        axis.set_xlabel("Number of tools in the pool", color=MUTED)
        axis.set_title(name, loc="left", color=MUTED)
        axis.spines[["top", "right", "bottom"]].set_visible(False)
    axes[0].legend(loc="upper right", frameon=False, fontsize=9)
    save(
        fig,
        "os_stress",
        "Stress accuracy falls as the tool pool grows",
        "20 questions per pool. All six pool sizes are shown. Dashed lines: reranking. No all-tools baseline.",
    )


def main():
    data = {
        model: {test: load(model, test) for test in ("main", "dev", "stress")}
        for model in MODELS
    }
    plot_paper(data)
    plot_accuracy(data)
    plot_tokens_and_cost(data)
    plot_time(data)
    plot_errors(data)
    plot_search(data)
    plot_stress(data)


if __name__ == "__main__":
    main()
