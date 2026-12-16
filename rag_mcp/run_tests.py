"""Runs the tests described in TESTING.md and saves one CSV row per question and method.

python run_tests.py main MODEL     100 questions, 525 tools
python run_tests.py dev MODEL      25 questions for choosing settings
python run_tests.py stress MODEL   20 web questions, 1 to 496 tools

A model whose name starts with "claude" runs through Claude Code, which must be installed and signed in.
Any other model runs through an OpenAI-compatible server: set OPENAI_BASE_URL and OPENAI_API_KEY.
Finished rows are skipped, so run the same command again to continue.
"""

import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from openai import OpenAI

from retrieval import DEPTH, Retriever
from server import TOOLS, load_tools

SERVER = Path(__file__).parent / "server.py"
DATA = TOOLS.parent
RESULTS = DATA.parent / "results"
PREFIX = "mcp__pool__"
SYSTEM_PROMPT = (
    "You have access to tools. Fulfil the user's request by calling the single most suitable tool. "
    "Do not answer from memory and do not ask questions. If no tool fits, say so."
)
# Ends a Claude Code run at the first tool call, before the tool is used.
STOP_HOOK = """echo '{"continue":false,"stopReason":"tool choice recorded"}'"""
# option: (name in the results, search method, tools shown)
METHODS = {
    "all": ("No RAG-MCP (all tools)", None, 0),
    "1": ("RAG-MCP, 1 tool (paper's method)", "dense", 1),
    "1+rerank": ("RAG-MCP, 1 tool + reranking", "dense+rerank", 1),
    "5": ("RAG-MCP, 5 tools", "dense", 5),
    "5+rerank": ("RAG-MCP, 5 tools + reranking", "dense+rerank", 5),
}
KEY = ["query_id", "method", "pool_size", "web_tool_position"]
FIELDS = KEY + ["correct", "selected", "right_tool_shown", "search_rank"]
FIELDS += ["prompt_tokens", "completion_tokens", "search_s", "model_s", "cost_usd"]
MAX_FAILURES = 5


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def parse_claude(lines: list[str]) -> dict:
    """First tool call, token counts, time and cost from Claude Code's stream-json output."""
    run = {"selected": "", "prompt_tokens": 0, "completion_tokens": 0}
    finished = False
    for line in lines:
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "assistant":
            for block in event["message"]["content"]:
                if block["type"] == "tool_use" and not run["selected"]:
                    run["selected"] = block["name"].removeprefix(PREFIX)
        elif event.get("type") == "stream_event" and event["event"]["type"] == "message_delta":
            usage = event["event"]["usage"]
            run["prompt_tokens"] += (
                usage["input_tokens"] + usage["cache_creation_input_tokens"] + usage["cache_read_input_tokens"]
            )
            run["completion_tokens"] += usage["output_tokens"]
        elif event.get("type") == "result":
            if event.get("is_error"):
                raise RuntimeError(event.get("result"))
            run |= {"model_s": event["duration_api_ms"] / 1000, "cost_usd": event["total_cost_usd"]}
            finished = True
    if not finished or not run["prompt_tokens"]:
        raise RuntimeError("Claude Code returned no result")
    return run


def ask_claude(model: str, question: str, shown: dict[str, str], effort: str) -> dict:
    # Settings from a parent session would make runs differ.
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC"))}
    env |= {"DISABLE_AUTOUPDATER": "1", "MCP_TIMEOUT": "60000", "PYTHONUTF8": "1", "ENABLE_TOOL_SEARCH": "false"}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        cwd = Path(folder)
        (cwd / "tools.json").write_text(json.dumps(shown), "utf-8")
        server = [str(SERVER), "--mode", "catalog", "--tools", str(cwd / "tools.json")]
        config = {"mcpServers": {"pool": {"command": sys.executable, "args": server}}}
        hook = {"matcher": PREFIX + ".*", "hooks": [{"type": "command", "command": STOP_HOOK}]}
        (cwd / "mcp.json").write_text(json.dumps(config), "utf-8")
        (cwd / "settings.json").write_text(json.dumps({"hooks": {"PreToolUse": [hook]}}), "utf-8")
        command = [shutil.which("claude") or "claude", "-p", "--model", model, "--effort", effort]
        command += ["--strict-mcp-config", "--mcp-config", "mcp.json", "--setting-sources", ""]
        command += ["--settings", "settings.json", "--tools", "", "--allowedTools", "mcp__pool"]
        command += ["--system-prompt", SYSTEM_PROMPT, "--no-session-persistence"]
        command += ["--output-format", "stream-json", "--verbose", "--include-partial-messages"]
        done = subprocess.run(
            command, input=question, capture_output=True, text=True, encoding="utf-8", cwd=cwd, env=env, timeout=300
        )
    try:
        return parse_claude(done.stdout.splitlines())
    except RuntimeError as error:
        raise RuntimeError(f"{error} {done.stderr.strip()[:500]}") from None


def ask_openai(llm: OpenAI, model: str, question: str, shown: dict[str, str]) -> dict:
    # Sorted by name, as Claude Code does, so the tool order is the same for every model.
    functions = [
        {"name": t["id"], "description": t["description"], "parameters": t["input_schema"]}
        for t in sorted(load_tools(shown), key=lambda t: t["id"])
    ]
    started = time.perf_counter()
    answer = llm.chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": question}],
        tools=[{"type": "function", "function": f} for f in functions],
    )
    calls = answer.choices[0].message.tool_calls
    return {
        "selected": calls[0].function.name if calls else "",
        "prompt_tokens": answer.usage.prompt_tokens if answer.usage else "",
        "completion_tokens": answer.usage.completion_tokens if answer.usage else "",
        "model_s": round(time.perf_counter() - started, 3),
        "cost_usd": "",
    }


def load_test(test: str) -> tuple[list[dict], list[list[str]]]:
    """The questions, and the tool ids of each pool."""
    if test == "stress":
        pools = json.loads((DATA / "web_pools.json").read_text("utf-8"))
        return read_csv(DATA / "web_questions.csv"), list(pools.values())
    split = "test" if test == "main" else "dev"
    return [q for q in read_csv(DATA / "queries.csv") if q["split"] == split], [[t["id"] for t in load_tools()]]


def jobs_for(question: dict, ids: list[str], methods: list[str], retriever: Retriever | None, stress: bool) -> list:
    """(row, {shown name: tool id}) for each method."""
    accepted = question["accepted"].split()
    jobs, searches = [], {}
    for option in methods:
        name, search, k = METHODS[option]
        row = {"query_id": question["id"], "method": name, "pool_size": len(ids), "web_tool_position": "natural"}
        if search is None:
            jobs.append((row, {i: i for i in ids}))
            if stress and len(ids) == 496:
                # Tools are listed by name, so a new name moves the web tool to the start or the end.
                for position, prefix in (("start", "0-"), ("end", "zz-")):
                    renamed = {(prefix + i if i in accepted else i): i for i in ids}
                    jobs.append((row | {"web_tool_position": position}, renamed))
            continue
        if search not in searches:
            started = time.perf_counter()
            found = [t["id"] for t in retriever.search(question["query"], search, DEPTH)]
            searches[search] = found, round(time.perf_counter() - started, 3)
        found, seconds = searches[search]
        rank = next((n for n, i in enumerate(found, 1) if i in accepted), "")
        jobs.append((row | {"search_rank": rank, "search_s": seconds}, {i: i for i in found[:k]}))
    return jobs


def key(row: dict) -> tuple:
    return tuple(str(row[field]) for field in KEY)


def run(questions, pools, methods, ask, out: Path, workers: int, stress: bool, retriever_class=Retriever) -> None:
    done = {key(row) for row in read_csv(out)} if out.exists() else set()
    tools = {t["id"]: t for t in load_tools()}
    failures = 0
    with out.open("a", encoding="utf-8", newline="") as f, ThreadPoolExecutor(workers) as executor:
        writer = csv.DictWriter(f, FIELDS)
        if not done:
            writer.writeheader()
        for ids in pools:
            retriever = None
            if any(METHODS[m][1] for m in methods):
                retriever = retriever_class([tools[i] for i in ids])
                for search in {METHODS[m][1] for m in methods} - {None}:
                    retriever.search("warm up", search, 1)  # loading the models must not count as search time
            for number, question in enumerate(questions, 1):
                jobs = [j for j in jobs_for(question, ids, methods, retriever, stress) if key(j[0]) not in done]
                futures = [(row, shown, executor.submit(ask, question["query"], shown)) for row, shown in jobs]
                for row, shown, future in futures:
                    try:
                        answer = future.result()
                    except Exception as error:  # one bad run must not lose the others; the next start retries it
                        failures += 1
                        print(f"FAILED {row['query_id']}, {row['method']}: {error}", flush=True)
                        continue
                    failures = 0
                    selected = shown.get(answer["selected"], answer["selected"])
                    accepted = question["accepted"].split()
                    right = {"correct": selected in accepted, "selected": selected}
                    right["right_tool_shown"] = any(i in accepted for i in shown.values())
                    writer.writerow(row | answer | right)
                    f.flush()
                print(f"{len(ids)} tools, question {number}/{len(questions)}", flush=True)
                if failures >= MAX_FAILURES:
                    sys.exit(f"{failures} runs failed in a row. Fix the problem, then run the same command again.")


def summary(out: Path) -> None:
    groups = defaultdict(list)
    for row in read_csv(out):
        groups[int(row["pool_size"]), row["method"], row["web_tool_position"]].append(row["correct"] == "True")
    for (size, method, position), correct in groups.items():
        where = "" if position == "natural" else f", web tool at the {position}"
        print(f"{size} tools, {method}{where}: {sum(correct)}/{len(correct)} correct")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("test", choices=["main", "dev", "stress"])
    parser.add_argument("model")
    parser.add_argument("--methods", nargs="+", choices=METHODS, default=list(METHODS))
    parser.add_argument("--limit", type=int, help="use only the first LIMIT questions")
    parser.add_argument("--workers", type=int, default=1, help="model runs at the same time")
    parser.add_argument("--effort", default="medium", help="Claude models only")
    args = parser.parse_args()

    if args.model.startswith("claude"):
        if not shutil.which("claude"):
            parser.error("Claude Code is not installed")

        def ask(question, shown):
            return ask_claude(args.model, question, shown, args.effort)
    else:
        llm = OpenAI(timeout=600)

        def ask(question, shown):
            return ask_openai(llm, args.model, question, shown)

    questions, pools = load_test(args.test)
    out = RESULTS / f"{re.sub(r'[^A-Za-z0-9.-]+', '-', args.model)}_{args.test}.csv"
    run(questions[: args.limit], pools, args.methods, ask, out, args.workers, args.test == "stress")
    print(f"\nSaved in {out}")
    summary(out)


if __name__ == "__main__":
    main()
