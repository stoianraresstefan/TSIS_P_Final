import json
from types import SimpleNamespace

import pytest

import run_tests
from run_tests import METHODS, ask_openai, load_test, parse_claude, read_csv, run

WEB = "duckduckgo-search__duckduckgo_web_search"
USAGE = {"input_tokens": 2, "cache_creation_input_tokens": 10, "cache_read_input_tokens": 5, "output_tokens": 7}


class FakeRetriever:
    def __init__(self, tools):
        self.tools = tools

    def search(self, query, method, k):
        return self.tools[:k]


def transcript(*names, error=False):
    uses = [{"type": "tool_use", "name": n, "input": {}} for n in names]
    events = [
        {"type": "assistant", "message": {"content": uses}},
        {"type": "stream_event", "event": {"type": "message_delta", "usage": USAGE}},
        {"type": "result", "is_error": error, "result": "limit", "duration_api_ms": 1500, "total_cost_usd": 0.1},
    ]
    return ["not json"] + [json.dumps(e) for e in events]


def test_claude_first_call_counts():
    result = parse_claude(transcript("mcp__pool__git__git_log", "mcp__pool__" + WEB))
    assert result["selected"] == "git__git_log"
    assert (result["prompt_tokens"], result["completion_tokens"], result["model_s"]) == (17, 7, 1.5)


def test_claude_failures_are_not_wrong_answers():
    for lines in (transcript(error=True), []):
        with pytest.raises(RuntimeError):
            parse_claude(lines)


def test_openai_sees_the_shown_tools_sorted():
    sent = {}

    def create(**request):
        sent.update(request)
        call = SimpleNamespace(function=SimpleNamespace(name="zz-web"))
        message = SimpleNamespace(tool_calls=[call])
        usage = SimpleNamespace(prompt_tokens=5, completion_tokens=1)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=usage)

    llm = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    result = ask_openai(llm, "any", "question", {"zz-web": WEB, "git__git_log": "git__git_log"})
    assert [t["function"]["name"] for t in sent["tools"]] == ["git__git_log", "zz-web"]
    assert result["selected"] == "zz-web" and result["prompt_tokens"] == 5


def test_sizes_match_the_docs():
    (main, pools), (dev, _), (web, web_pools) = (load_test(t) for t in ("main", "dev", "stress"))
    assert (len(main), len(dev), len(web), len(pools[0])) == (100, 25, 20, 525)
    assert [len(p) for p in web_pools] == [1, 10, 50, 100, 250, 496]


def test_run_scores_resumes_and_moves_the_web_tool(tmp_path):
    questions, pools = load_test("stress")
    out, asked = tmp_path / "out.csv", []

    def ask(question, shown):
        asked.append(shown)
        if len(asked) == 1:
            raise RuntimeError("temporary")
        name = next(n for n, i in shown.items() if i == WEB)
        return {"selected": name, "prompt_tokens": 1, "completion_tokens": 1, "model_s": 1, "cost_usd": ""}

    for _ in range(2):
        run(questions[:1], pools[-1:], list(METHODS), ask, out, 1, True, FakeRetriever)
    rows = read_csv(out)
    assert len(asked) == 8 and len(rows) == 7  # 7 runs, one of them retried
    assert all(r["correct"] == "True" and r["selected"] == WEB for r in rows)
    assert {r["web_tool_position"] for r in rows} == {"natural", "start", "end"}
    assert [len(s) for s in asked[:7]] == [496, 496, 496, 1, 1, 5, 5]


def test_stops_when_everything_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(run_tests, "MAX_FAILURES", 2)
    questions, pools = load_test("stress")

    def ask(question, shown):
        raise RuntimeError("server is down")

    with pytest.raises(SystemExit):
        run(questions, pools[:1], ["all"], ask, tmp_path / "out.csv", 1, True, FakeRetriever)
