import json
import sys
from pathlib import Path

import pytest
from mcp import StdioServerParameters
from mcp.client import Client

from server import build_server, load_tools

pytestmark = pytest.mark.anyio
SERVER = Path(__file__).parent.parent / "server.py"


@pytest.fixture
def anyio_backend():
    return "asyncio"


def text(result):
    return result.content[0].text


class FakeRetriever:
    def search(self, query, method, k):
        return load_tools()[:k]


async def test_catalog_lists_and_validates(tmp_path):
    log = tmp_path / "log.jsonl"
    tools = [t for t in load_tools() if t["server"] == "yahoo-finance"]
    async with Client(build_server("catalog", tools, log=log)) as client:
        listed = (await client.list_tools()).tools
        assert [t.name for t in listed] == [t["id"] for t in tools]
        name = "yahoo-finance__get_current_stock_price"
        ok = await client.call_tool(name, {"symbol": "AAPL"})
        assert not ok.is_error and "nothing was executed" in text(ok)
        assert (await client.call_tool(name, {})).is_error
        assert (await client.call_tool("nope", {})).is_error
    events = [json.loads(line) for line in log.read_text("utf-8").splitlines()]
    assert [e["error"] is None for e in events] == [True, False]


async def test_gateway_finds_and_calls():
    async with Client(build_server("gateway", load_tools(), FakeRetriever(), k=3)) as client:
        assert {t.name for t in (await client.list_tools()).tools} == {"find_tools", "call_tool"}
        found = json.loads(text(await client.call_tool("find_tools", {"query": "stock price"})))
        assert len(found) == 3 and found[0]["input_schema"]
        ok = await client.call_tool("call_tool", {"name": found[0]["name"], "arguments": {"symbol": "AAPL"}})
        assert not ok.is_error
        assert (await client.call_tool("call_tool", {"name": "nope", "arguments": {}})).is_error
        assert (await client.call_tool("find_tools", {})).is_error


async def test_errors_say_what_to_do():
    async with Client(build_server("gateway", load_tools(), FakeRetriever())) as client:
        unknown = await client.call_tool("call_tool", {"name": "nope", "arguments": {}})
        assert "Call find_tools" in text(unknown)


def test_bad_setup_fails_early():
    with pytest.raises(ValueError, match="nope"):
        load_tools({"x": "nope"})
    with pytest.raises(ValueError, match="retriever"):
        build_server("gateway", load_tools())


async def test_stdio_catalog_subset(tmp_path):
    subset = tmp_path / "tools.json"
    subset.write_text(json.dumps({"renamed": "calculator__calculate"}), "utf-8")
    params = StdioServerParameters(
        command=sys.executable, args=[str(SERVER), "--mode", "catalog", "--tools", str(subset)]
    )
    async with Client(params) as client:
        assert [t.name for t in (await client.list_tools()).tools] == ["renamed"]
