"""Draws the plots that compare every tested model: Sonnet 5.5 (runs.csv, stress_runs.csv) and the open-source models.

Needs pandas, matplotlib and scipy, as does plots.py. Run: python results/plots_all.py
Writes only all_*.png. The search plot is drawn once: all three models got the same search results.
"""
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.colors import to_rgb
from scipy.stats import binomtest

from plots import BAR, BLUE, FOLDER, GRAY, INK, LIGHT, METHODS, MUTED, ORANGE, PAPER, VIOLET, save
from plots import load as load_sonnet
from plots import plot_search as plot_search_sonnet

# Model = shade of the method color: full for Sonnet, lighter for the open-source models.
MODELS = {"sonnet": ("Sonnet 5.5", 1.0), "qwen3.5-9b": ("Qwen3.5-9B", 0.6), "gpt-oss-20b": ("GPT-OSS-20B", 0.35)}
ALL_TOOLS = next(iter(METHODS))
STEP = BAR * 0.42
# Each method row of plots.py becomes a group of three bars, one per model, with the same color gaps.
GROUPS = [0, 1.35, 2.4, 3.75, 4.8]
POOLS = [10, 50, 100, 250, 496]


def shade(color: str, strength: float):
    return tuple(1 - strength * (1 - c) for c in to_rgb(color))


def load() -> dict[str, pd.DataFrame]:
    data = {"sonnet": load_sonnet()}
    for model in list(MODELS)[1:]:
        runs = pd.read_csv(FOLDER / f"{model}_main.csv")
        runs["method"] = pd.Categorical(runs.method, list(METHODS), ordered=True)
        if runs.method.isna().any():
            raise ValueError(f"{model}_main.csv has a method that is missing from METHODS")
        data[model] = runs
    return data


def summarize(runs: pd.DataFrame) -> pd.DataFrame:
    """One row per method, NaN where the model was not run with it."""
    # The first query also loads the search models, so its time is left out, as in plots.py.
    warm = runs[runs.query_id != runs.query_id.min()]
    wrong = runs[~runs.correct]
    return pd.DataFrame({
        "good": runs.groupby("method", observed=False).correct.sum(),
        "total": runs.groupby("method", observed=False).size(),
        "prompt_tokens": runs.groupby("method", observed=False).prompt_tokens.mean(),
        "cost_usd": runs.groupby("method", observed=False).cost_usd.mean(),
        "model_s": warm.groupby("method", observed=False).model_s.mean(),
        "search_s": warm.groupby("method", observed=False).search_s.mean(),
        "missed": wrong[~wrong.right_tool_shown].groupby("method", observed=False).size(),
        "confused": wrong[wrong.right_tool_shown].groupby("method", observed=False).size(),
    }).reindex(list(METHODS)).assign(total=lambda s: s.total.where(s.total > 0))


def bars(axis, data: dict, limit: float, draw):
    """Calls draw(axis, y, row, model, strength) for every model and method that was run."""
    for center in GROUPS:
        for offset, (model, (name, strength)) in zip((-STEP, 0, STEP), MODELS.items()):
            y = center + offset
            row = summarize(data[model]).iloc[GROUPS.index(center)]
            if pd.isna(row.total):
                axis.text(limit * 0.01, y, f"{name}: not run", va="center", color=MUTED, size=10)
            else:
                draw(axis, y, row, name, strength)
    axis.set_yticks(GROUPS, METHODS)
    axis.set_ylim(GROUPS[-1] + 0.6, -0.6)
    axis.set_xlim(0, limit)
    axis.set_xticks([])
    axis.spines[["top", "right", "bottom"]].set_visible(False)


def name_in_bar(axis, y, name, strength, limit):
    axis.text(limit * 0.01, y, name, va="center", size=10, color="white" if strength == 1 else INK)


def plot_paper(data: dict):
    ours = data["sonnet"].groupby("method", observed=True).correct.mean()
    sonnet = (ours[ALL_TOOLS], ours["RAG-MCP, 1 tool (paper's method)"])
    fig, axis = plt.subplots(figsize=(11, 5))
    for name, (before, after), color in (("Sonnet 5.5 (ours)", sonnet, ORANGE), ("qwen-max (paper)", PAPER, GRAY)):
        axis.plot([0, 1], [before, after], color=color, linewidth=4, marker="o", markersize=11)
        axis.text(-0.05, before, f"{name}  {before:.0%}", ha="right", va="center", weight="bold")
    change = f"{(PAPER[1] - PAPER[0]) * 100:+.0f} points"
    axis.text(1.05, PAPER[1], f"{PAPER[1]:.0%}  ({change})", va="center", weight="bold")
    # The three 1-tool results are within a point of each other, so the open-source dots sit beside Sonnet's,
    # and each dot gets its own label, joined by a thin line.
    change = f"{(sonnet[1] - sonnet[0]) * 100:+.0f} points".replace("-", "−")
    points = [(1, sonnet[1], ORANGE, f"{sonnet[1]:.0%}  Sonnet 5.5 ({change})", "bold", INK)]
    for x, (model, (name, strength)) in zip((1.09, 1.18), list(MODELS.items())[1:]):
        value = data[model].groupby("method", observed=True).correct.mean()["RAG-MCP, 1 tool (paper's method)"]
        points.append((x, value, shade(ORANGE, strength), f"{value:.0%}  {name} (no all-tools run)", "normal", MUTED))
    for (x, value, color, label, weight, text_color), height in zip(points, (0.08, 0, -0.08)):
        axis.plot(x, value, "o", markersize=11, color=color, markeredgecolor=ORANGE, zorder=3)
        axis.annotate(label, (x, value), (1.3, sonnet[1] + height), va="center", weight=weight, color=text_color,
                      arrowprops={"arrowstyle": "-", "color": LIGHT, "shrinkA": 4, "shrinkB": 7,
                                       "relpos": (0, 0.5)})
    axis.set_xticks([0, 1], ["Without RAG-MCP", "With RAG-MCP\n(1 tool shown)"])
    axis.set(xlim=(-0.85, 2.4), ylim=(0, 1.08), yticks=[])
    axis.spines[:].set_visible(False)
    save(fig, "all_paper", "With 1 tool, all three of our models land near 63%",
         "Queries where the model picked the right tool. Tasks, tools and scoring differ from the paper.")


def plot_accuracy(data: dict):
    def draw(axis, y, row, name, strength):
        color = shade(METHODS[row.name], strength)
        interval = binomtest(int(row.good), int(row.total)).proportion_ci(method="wilson")
        axis.barh(y, row.good / row.total, STEP * 0.9, color=color)
        axis.plot([interval.low, interval.high], [y, y], color=INK, linewidth=1.3)
        axis.text(interval.high + 0.015, y, f"{row.good / row.total:.0%}", va="center", weight="bold")
        name_in_bar(axis, y, name, strength, 1.12)

    fig, axis = plt.subplots(figsize=(10, 6.8))
    bars(axis, data, 1.12, draw)
    save(fig, "all_accuracy", "Every model gains from 5 tools and from reranking",
         "Queries where the model picked the right tool, out of 100. Thin line: 95% interval.")


def plot_tokens_and_cost(data: dict):
    fig, axes = plt.subplots(1, 2, figsize=(12, 6.8), sharey=True)
    for axis, field, scale, title, text in ((axes[0], "prompt_tokens", 1, "Prompt tokens per query", "{:,.0f}"),
                                            (axes[1], "cost_usd", 1000, "API cost per 1,000 queries", "${:.0f}")):
        limit = max(summarize(runs)[field].max() * scale for runs in data.values()) * 1.55

        def draw(axis, y, row, name, strength, field=field, scale=scale, text=text, limit=limit):
            value = row[field] * scale
            if pd.isna(value):
                axis.text(limit * 0.01, y, f"{name}: runs locally, no API cost", va="center", color=MUTED, size=10)
                return
            axis.barh(y, value, STEP * 0.9, color=shade(METHODS[row.name], strength))
            axis.text(value + limit * 0.02, y, f"{name}  " + text.format(value), va="center", size=10,
                      weight="bold")

        bars(axis, data, limit, draw)
        axis.set_title(title, loc="left", size=13, color=MUTED)
    save(fig, "all_tokens_and_cost", "RAG-MCP prompts are tiny next to the 159,020-token all-tools prompt",
         "Averages per query. Each model counts tokens with its own tokenizer, so compare within a model.")


def plot_time(data: dict):
    limit = 13.5

    def draw(axis, y, row, name, strength):
        axis.barh(y, row.model_s, STEP * 0.9, color=shade(LIGHT, strength * 0.6 + 0.4))
        axis.barh(y, row.search_s, STEP * 0.9, left=row.model_s, color=shade(VIOLET, strength * 0.6 + 0.4))
        # The search time goes inside its bar only where the bar is wide enough to hold it.
        inside = row.search_s > 3
        note = f"  (search +{row.search_s:.1f} s)" if 1 < row.search_s <= 3 else ""
        axis.text(row.model_s + row.search_s + 0.08, y, f"{name}  {row.model_s + row.search_s:.1f} s{note}",
                  va="center", size=10, weight="bold")
        if inside:
            axis.text(row.model_s + row.search_s / 2, y, f"search +{row.search_s:.1f} s", ha="center", va="center",
                      color="white", weight="bold", size=10)

    fig, axis = plt.subplots(figsize=(10, 6.8))
    bars(axis, data, limit, draw)
    save(fig, "all_time", "Reranking adds 1.4 s for Sonnet and 7–8 s for the local models",
         "Average seconds to pick a tool. Gray: model. Violet: search. Open-source models ran on local hardware.")


def plot_errors(data: dict):
    limit = 80

    def draw(axis, y, row, name, strength):
        missed, confused = int(row.missed), int(row.confused)
        axis.barh(y, missed, STEP * 0.9, color=shade(VIOLET, strength * 0.6 + 0.4))
        axis.barh(y, confused, STEP * 0.9, left=missed, color=LIGHT)
        parts = [f"{missed} search miss{'es' * (missed > 1)}"] * bool(missed) + [
            f"{confused} wrong pick{'s' * (confused > 1)}"] * bool(confused)
        axis.text(missed + confused + 0.6, y, f"{name}: " + (", ".join(parts) or "none"), va="center", size=10,
                  weight="bold")

    fig, axis = plt.subplots(figsize=(11, 6.8))
    bars(axis, data, limit, draw)
    save(fig, "all_errors", "Most RAG-MCP errors are search misses, the same for every model",
         "Wrong answers out of 100 queries. Violet: right tool not shown. Gray: shown, but not picked.")


def spread(values: list[float], gap: float = 0.075) -> list[float]:
    """Label heights near the line ends, pushed apart so no two labels overlap."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    heights = list(values)
    for before, after in zip(order, order[1:]):
        heights[after] = max(heights[after], heights[before] + gap)
    return heights


def plot_stress():
    tables = {"sonnet": pd.read_csv(FOLDER / "stress_runs.csv")}
    tables |= {model: pd.read_csv(FOLDER / f"{model}_stress.csv") for model in list(MODELS)[1:]}
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.6), sharey=True)
    # method, label, color, line width: the same highlights as stress.png
    lines = (("RAG-MCP, 5 tools", "5 tools", LIGHT, 2), ("RAG-MCP, 1 tool + reranking", "1 tool + rerank", LIGHT, 2),
             ("No RAG-MCP (all tools)", "all tools", GRAY, 4), ("RAG-MCP, 1 tool (paper's method)", "1 tool", ORANGE, 4),
             ("RAG-MCP, 5 tools + reranking", "5 tools + rerank", BLUE, 4))
    for axis, (model, runs) in zip(axes, tables.items(), strict=True):
        runs = runs[(runs.web_tool_position == "natural") & runs.pool_size.isin(POOLS)]
        share = runs.pivot_table(index="pool_size", columns="method", values="correct").reindex(POOLS)
        drawn = [line for line in lines if line[0] in share]
        heights = spread([share[method].iloc[-1] for method, *_ in drawn])
        for (method, name, color, width), height in zip(drawn, heights, strict=True):
            values = share[method]
            axis.plot(range(len(POOLS)), values, color=color, linewidth=width, marker="o", markersize=width + 5)
            axis.text(len(POOLS) - 0.85, height, f"{values.iloc[-1]:.0%}  {name}", va="center", size=11,
                      weight="normal" if color == LIGHT else "bold")
        title = MODELS[model][0] + ("" if "No RAG-MCP (all tools)" in share else "  (no all-tools run)")
        axis.set_title(title, loc="left", color=MUTED)
        axis.set_xticks(range(len(POOLS)), [f"{n}" for n in POOLS])
        axis.set(xlim=(-0.2, len(POOLS) + 1.4), ylim=(-0.06, 1.06), yticks=[0, 0.5, 1],
                 yticklabels=["0%", "50%", "100%"])
        axis.set_xlabel("Number of tools in the pool", x=0.36, color=MUTED)
        axis.spines[["top", "right", "bottom"]].set_visible(False)
    save(fig, "all_stress", "Every model loses the right tool as the pool grows",
         "Right tool picked on 20 web questions that do not say which tool they need.")


def plot_search(data: dict):
    ranks = [runs[runs.method != ALL_TOOLS].astype({"method": str}).set_index(["query_id", "method"])
             .search_rank.astype(float).sort_index() for runs in data.values()]
    if not all(rank.equals(ranks[0]) for rank in ranks[1:]):
        raise ValueError("the models got different search results: draw one search curve per model")
    plot_search_sonnet(data["sonnet"], "all_search",
                       "Same search for Sonnet 5.5, Qwen3.5-9B and GPT-OSS-20B. Vertical axis starts at 50%.",
                       "The search runs before the model,\nso every model gets the same tools.\n"
                       "They differ only in what they pick.")


if __name__ == "__main__":
    models = load()
    plot_paper(models)
    plot_accuracy(models)
    plot_tokens_and_cost(models)
    plot_time(models)
    plot_errors(models)
    plot_search(models)
    plot_stress()
