"""Draw the plots in RESULTS_OS.MD from all six open-source CSVs.

Needs pandas, matplotlib and scipy, as does plots.py. Run: python results/plots_os.py
Writes only os_*.png; the Sonnet plots are unchanged.
Incomplete all-tools groups are reported and omitted.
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
    POSITIONS,
    VIOLET,
    save,
)
from plots import METHODS as SONNET_METHODS
from scipy.stats import binomtest

MODELS = {"qwen3.5-9b": "Qwen3.5-9B", "gpt-oss-20b": "GPT-OSS-20B"}
ALL_TOOLS = "No RAG-MCP (all tools)"
ONE_TOOL = "RAG-MCP, 1 tool (paper's method)"
METHODS = {ALL_TOOLS: GRAY} | {
    name: color for name, color in SONNET_METHODS.items() if name.startswith("RAG-MCP")
}
SHORT_NAMES = ["All tools", "1 tool (paper)", "1 tool + reranking", "5 tools", "5 tools + reranking"]
POOLS = [1, 10, 50, 100, 250, 496]
STRESS_POSITIONS = ("natural", "start", "end")


def load(model: str, test: str) -> pd.DataFrame:
    path = FOLDER / f"{model}_{test}.csv"
    runs = pd.read_csv(path, dtype={"correct": "string", "right_tool_shown": "string"})
    for field in ("correct", "right_tool_shown"):
        if not runs[field].isin(["True", "False"]).all():
            raise ValueError(f"{path.name}: invalid or missing {field}")
        runs[field] = runs[field].eq("True")
    keys = ["query_id", "method", "pool_size", "web_tool_position"]
    if runs[keys].isna().any().any():
        raise ValueError(f"{path.name}: missing evaluation key")
    if runs.duplicated(keys).any():
        raise ValueError(f"{path.name}: duplicate evaluation keys")
    if not runs.cost_usd.isna().all():
        raise ValueError(
            f"{path.name}: costs are now recorded; update the cost plot and report"
        )
    baseline = runs.method.eq(ALL_TOOLS)
    for field in ("prompt_tokens", "search_s", "model_s"):
        runs[field] = pd.to_numeric(runs[field], errors="raise")
        required = runs.loc[~baseline, field] if field == "search_s" else runs[field]
        if required.isna().any() or runs[field].lt(0).any():
            raise ValueError(f"{path.name}: invalid or missing {field}")
    if runs.prompt_tokens.eq(0).any():
        raise ValueError(f"{path.name}: prompt_tokens must be positive")
    runs["search_rank"] = pd.to_numeric(runs.search_rank, errors="raise")
    if runs.loc[baseline, "search_s"].dropna().ne(0).any() or runs.loc[baseline, "search_rank"].notna().any():
        raise ValueError(f"{path.name}: all-tools baseline must not perform search")
    if not runs.loc[baseline, "right_tool_shown"].all():
        raise ValueError(f"{path.name}: all-tools baseline must include a correct tool")
    runs.loc[baseline, "search_s"] = 0

    pools = POOLS if test == "stress" else [525]
    required_groups = {(method, pool, "natural") for method in METHODS if method != ALL_TOOLS for pool in pools}
    baseline_groups = {(ALL_TOOLS, pool, "natural") for pool in pools}
    if test == "stress":
        baseline_groups.update((ALL_TOOLS, 496, position) for position in STRESS_POSITIONS[1:])
    groups = runs.groupby(keys[1:])
    query_sets = {group: set(rows.query_id) for group, rows in groups}
    questions = {"main": 100, "dev": 25, "stress": 20}[test]
    if query_sets.keys() - (required_groups | baseline_groups):
        raise ValueError(f"{path.name}: unexpected method, pool size or tool position")
    if any(len(query_sets.get(group, ())) != questions for group in required_groups):
        raise ValueError(f"{path.name}: incomplete RAG-MCP methods/pools")
    expected_ids = query_sets[next(iter(required_groups))]
    if any(query_sets[group] != expected_ids for group in required_groups):
        raise ValueError(f"{path.name}: RAG-MCP methods/pools use different questions")
    for group in sorted(baseline_groups & query_sets.keys()):
        ids = query_sets[group]
        if ids - expected_ids:
            raise ValueError(f"{path.name}: all-tools baseline uses different questions")
        if len(ids) != questions:
            _, pool, position = group
            print(f"{path.name}: omitting incomplete all-tools group ({pool}, {position}): {len(ids)}/{questions} rows")
    return groups.filter(lambda group: len(group) == questions)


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


def incomplete(axis, x: float, y: float, **alignment):
    axis.text(x, y, "No complete run", color=MUTED, **alignment)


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
        for x, method, bar_color in ((0, ALL_TOOLS, GRAY), (1, ONE_TOOL, color)):
            item = summary.loc[method]
            if pd.isna(item.total):
                incomplete(axis, x, 0.08, ha="center")
                continue
            value = item.good / item.total
            axis.bar(x, value, width=BAR, color=bar_color)
            axis.text(x, value + 0.03, f"{value:.0%}", ha="center", weight="bold")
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
        "All tools versus showing only the top search result",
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
                if pd.isna(item.total):
                    incomplete(axis, 0.02, y, va="center")
                    continue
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
        "First tool called is correct. Thin line: Wilson 95% interval. Incomplete all-tools groups are excluded.",
    )


def plot_tokens_and_cost(data):
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    summaries = {model: summarize(data[model]["main"]) for model in MODELS}
    tokens = pd.concat([summary.prompt_tokens for summary in summaries.values()])
    lower, upper = tokens.min() * 0.6, tokens.max() * 2
    for axis, (model, name) in zip(axes, MODELS.items(), strict=True):
        values = summaries[model].prompt_tokens
        baseline = values[ALL_TOOLS]
        rows(axis, upper)
        axis.set_xlim(lower, upper)
        axis.set_xscale("log")
        axis.spines["bottom"].set_visible(True)
        for y, (method, value) in zip(POSITIONS, values.items(), strict=True):
            if pd.isna(value):
                incomplete(axis, lower * 1.1, y, va="center")
                continue
            label = f"{value:,.0f}"
            if method != ALL_TOOLS and pd.notna(baseline):
                label += f" ({value / baseline - 1:+.1%})"
            axis.scatter(value, y, color=METHODS[method], s=95)
            axis.annotate(label, (value, y), (9, 0), textcoords="offset points", va="center", weight="bold")
        axis.set_title(f"{name}: prompt tokens per query", loc="left", color=MUTED)
    save(
        fig,
        "os_tokens_and_cost",
        "Recorded prompt tokens, not estimated dollar costs",
        "Main-test means (log scale); percentages are changes from all tools within each model. Cost not recorded.",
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
            if pd.isna(item.total):
                incomplete(axis, limit * 0.02, y, va="center")
                continue
            total = item.model_s + item.search_s
            axis.text(
                total + limit * 0.02, y, f"{total:.2f} s", va="center", weight="bold"
            )
        rows(axis, limit)
        axis.set_title(name, loc="left", color=MUTED)
    axes[0].legend(loc="upper right", frameon=False)
    save(
        fig,
        "os_time",
        "Recorded latency separates search from tool selection",
        "Main-test mean search + model seconds, as recorded. All tools bypasses search.",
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
            label="Wrong or missing call",
        )
        for y, item in zip(POSITIONS, summary.itertuples(), strict=True):
            if pd.isna(item.total):
                incomplete(axis, 0.5, y, va="center")
                continue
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
        "Search misses and tool-selection failures are separate",
        "Main-test errors out of 100. Labels: search misses + wrong or missing calls when a correct tool was sent.",
    )


def plot_search(data):
    fig, axes = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
    ks = [1, 3, 5, 10, 20]
    for axis, (model, name) in zip(axes, MODELS.items(), strict=True):
        runs = data[model]["main"]
        axis.axvspan(1.75, 2.25, color="#eef4fc")
        for method, label, color, offset in (
            ("RAG-MCP, 5 tools", "Without reranking", GRAY, -22),
            ("RAG-MCP, 5 tools + reranking", "With reranking", VIOLET, 12),
        ):
            rank = runs.loc[runs.method.eq(method), "search_rank"]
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
    fig, axes = plt.subplots(
        2, 2, figsize=(13, 8), sharey=True, gridspec_kw={"height_ratios": [2, 1]}
    )
    for (axis, control), (model, name) in zip(axes.T, MODELS.items(), strict=True):
        stress = data[model]["stress"]
        natural = stress[stress.web_tool_position.eq("natural")]
        share = natural.pivot_table(
            index="pool_size", columns="method", values="correct"
        ).reindex(index=POOLS, columns=list(METHODS))
        for (method, color), label, offset in zip(
            METHODS.items(), SHORT_NAMES, (0, -4, 6, -8, 0), strict=True
        ):
            values = share[method]
            axis.plot(
                range(len(POOLS)),
                values,
                color=color,
                linewidth=2.5,
                marker="s" if method == ALL_TOOLS else "o",
                linestyle="--" if "reranking" in method else "-",
                label=label,
            )
            if pd.notna(values.iloc[-1]):
                axis.annotate(
                    f"{values.iloc[-1]:.0%}",
                    (len(POOLS) - 1, values.iloc[-1]),
                    (10, offset),
                    textcoords="offset points",
                    va="center",
                    color=color,
                    weight="bold",
                )
        positions = stress[stress.method.eq(ALL_TOOLS) & stress.pool_size.eq(496)]
        rates = positions.groupby("web_tool_position").correct.mean().reindex(STRESS_POSITIONS)
        control.bar(range(len(rates)), rates, width=BAR, color=GRAY)
        for x, value in enumerate(rates):
            if pd.isna(value):
                incomplete(control, x, 0.06, ha="center")
            else:
                control.text(x, value + 0.03, f"{value:.0%}", ha="center", weight="bold")
        control.set_xticks(range(len(rates)), ["Natural order", "Start", "End"])
        control.set_title("All tools: web tool position at 496 tools", loc="left", color=MUTED)
        axis.set_xticks(range(len(POOLS)), [str(n) for n in POOLS])
        axis.set_xlim(-0.2, len(POOLS))
        axis.set_xlabel("Number of tools in the pool", color=MUTED)
        axis.set_title(name, loc="left", color=MUTED)
        for panel in (axis, control):
            panel.set(ylim=(-0.06, 1.16), yticks=[0, 0.5, 1], yticklabels=["0%", "50%", "100%"])
            panel.spines[["top", "right", "bottom"]].set_visible(False)
    axes[0, 0].legend(loc="upper right", frameon=False, fontsize=9)
    save(
        fig,
        "os_stress",
        "Stress test: tool-pool size and baseline tool position",
        "20 questions per point or bar. Top: natural order. Bottom: 496-tool position checks. Dashed: reranking.",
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
