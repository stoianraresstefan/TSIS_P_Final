import json
from types import SimpleNamespace

import pytest
from openai.types.chat import ChatCompletionMessage

from chat import ask


@pytest.fixture
def anyio_backend():
    return "asyncio"


class FakeLLM:
    """Replays tool calls, as an OpenAI-compatible server would return them."""

    def __init__(self, *calls):
        self.calls = list(calls)
        self.chat = SimpleNamespace(completions=self)

    def create(self, model, messages, tools):
        self.tools = [t["function"]["name"] for t in tools]
        message = {"role": "assistant", "content": "done"}
        if self.calls:
            name, arguments = self.calls.pop(0)
            function = {"name": name, "arguments": arguments}
            message = {"role": "assistant", "tool_calls": [{"id": "1", "type": "function", "function": function}]}
        return SimpleNamespace(choices=[SimpleNamespace(message=ChatCompletionMessage.model_validate(message))])


@pytest.mark.anyio
async def test_model_searches_then_calls():
    call = {"name": "searxng__pdf_merger", "arguments": {}}
    llm = FakeLLM(
        ("find_tools", '{"query": "merge multiple pdf files into one"}'),
        ("find_tools", "{broken"),
        ("call_tool", json.dumps(call)),
    )
    messages = await ask(llm, "any", "Merge my PDFs", ["--method", "bm25"])
    found, broken, called = (m["content"] for m in messages if m["role"] == "tool")
    assert llm.tools == ["find_tools", "call_tool"]
    assert json.loads(found)[0]["name"] == "searxng__pdf_merger"
    assert "not valid JSON" in broken
    assert "Invalid arguments for searxng__pdf_merger" in called
    assert messages[-1]["content"] == "done"
