"""Local MCP server over the tool pool. Tool calls are checked and logged, never run.

catalog: lists every tool, or the subset given with --tools ({exposed name: tool id}).
gateway: lists only find_tools and call_tool, which search the pool.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import time
from pathlib import Path
from typing import Any

import jsonschema
from mcp import types
from mcp.server import Server, ServerRequestContext
from mcp.server.stdio import stdio_server

from retrieval import METHODS, PoolTool, Retriever

TOOLS = Path(__file__).parent.parent / "data" / "tools.json"
STUB_REPLY = "OK. This is a local stub: the call was recorded but nothing was executed."

GATEWAY = [
    types.Tool(
        name="find_tools",
        description="Search the tool catalogue. Describe the capability you need; returns the best "
        "matching tools with their input schemas. Always call this before call_tool.",
        input_schema={"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
        annotations=types.ToolAnnotations(read_only_hint=True, idempotent_hint=True, open_world_hint=False),
    ),
    types.Tool(
        name="call_tool",
        description="Call a tool returned by find_tools, with arguments that match its input schema.",
        input_schema={
            "type": "object",
            "properties": {"name": {"type": "string"}, "arguments": {"type": "object"}},
            "required": ["name", "arguments"],
        },
    ),
]
GATEWAY_SCHEMAS = {t.name: t.input_schema for t in GATEWAY}


def load_tools(subset: dict[str, str] | None = None) -> list[PoolTool]:
    tools: list[PoolTool] = json.loads(TOOLS.read_text("utf-8"))
    if subset is None:
        return tools
    by_id = {t["id"]: t for t in tools}
    if unknown := sorted(set(subset.values()) - by_id.keys()):
        raise ValueError(f"Unknown tool ids in --tools: {', '.join(unknown)}")
    return [{**by_id[tool_id], "id": name} for name, tool_id in subset.items()]


def check(schemas: dict[str, dict[str, Any]], name: str, arguments: dict[str, Any], hint: str) -> str | None:
    """Why the call is rejected, or None."""
    if name not in schemas:
        return f"Unknown tool: {name}. {hint}"
    error = jsonschema.exceptions.best_match(jsonschema.Draft202012Validator(schemas[name]).iter_errors(arguments))
    return f"Invalid arguments for {name}: {error.message}. Match the tool's input schema." if error else None


def reply(text: str, is_error: bool = False) -> types.CallToolResult:
    return types.CallToolResult(content=[types.TextContent(type="text", text=text)], is_error=is_error)


def build_server(
    mode: str,
    tools: list[PoolTool],
    retriever: Retriever | None = None,
    method: str = "dense+rerank",
    k: int = 5,
    log: Path | None = None,
) -> Server:
    if mode == "gateway" and retriever is None:
        raise ValueError("gateway mode needs a retriever")
    schemas = {t["id"]: t["input_schema"] for t in tools}
    hint = "Call find_tools and use a name it returns." if mode == "gateway" else "Use one of the listed tools."

    def record(**event: Any) -> None:
        if log:
            with log.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"time": time.time(), **event}, ensure_ascii=False) + "\n")

    def run(name: str, arguments: dict[str, Any]) -> types.CallToolResult:
        error = check(schemas, name, arguments, hint)
        if name in schemas:
            record(tool=name, arguments=arguments, error=error)
        return reply(error or STUB_REPLY, is_error=bool(error))

    def find(query: str) -> types.CallToolResult:
        started = time.perf_counter()
        found = retriever.search(query, method, k)
        record(search=query, found=[t["id"] for t in found], seconds=time.perf_counter() - started)
        return reply(
            json.dumps(
                [{"name": t["id"], "description": t["description"], "input_schema": t["input_schema"]} for t in found],
                ensure_ascii=False,
            )
        )

    async def list_tools(
        ctx: ServerRequestContext, params: types.PaginatedRequestParams | None
    ) -> types.ListToolsResult:
        if mode == "gateway":
            return types.ListToolsResult(tools=GATEWAY)
        return types.ListToolsResult(
            tools=[
                types.Tool(name=t["id"], description=t["description"], input_schema=t["input_schema"]) for t in tools
            ]
        )

    async def call_tool(ctx: ServerRequestContext, params: types.CallToolRequestParams) -> types.CallToolResult:
        name, arguments = params.name, params.arguments or {}
        if mode == "catalog":
            return run(name, arguments)
        if error := check(GATEWAY_SCHEMAS, name, arguments, "Use find_tools or call_tool."):
            return reply(error, is_error=True)
        if name == "call_tool":
            return run(arguments["name"], arguments["arguments"])
        return await asyncio.to_thread(find, arguments["query"])

    return Server("rag_mcp", version="1.0", on_list_tools=list_tools, on_call_tool=call_tool)


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=["catalog", "gateway"], default="gateway")
    parser.add_argument("--tools", type=Path, help="JSON file {exposed name: tool id}; default: every tool")
    parser.add_argument("--method", choices=METHODS, default="dense+rerank")
    parser.add_argument("--k", type=int, default=5, help="tools returned by find_tools")
    parser.add_argument("--log", type=Path, help="JSONL file of searches and calls")
    parser.add_argument("--port", type=int, help="serve over HTTP on 127.0.0.1 instead of stdio")
    args = parser.parse_args()
    if args.k < 1:
        parser.error("--k must be at least 1")

    tools = load_tools(json.loads(args.tools.read_text("utf-8")) if args.tools else None)
    retriever = Retriever(tools) if args.mode == "gateway" else None
    server = build_server(args.mode, tools, retriever, args.method, args.k, args.log)

    if args.port:
        import uvicorn

        if retriever:
            retriever.search("warm up", args.method, args.k)
        config = uvicorn.Config(server.streamable_http_app(), host="127.0.0.1", port=args.port, log_level="warning")
        await uvicorn.Server(config).serve()
    else:
        async with stdio_server() as (read, write):
            await server.run(read, write, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
