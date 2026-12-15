"""Ask any OpenAI-compatible model (Ollama, vLLM, LM Studio) a question, with the MCP server's tools.

python chat.py MODEL QUESTION [server.py flags]   (set OPENAI_BASE_URL and OPENAI_API_KEY)
"""

import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import StdioServerParameters
from mcp.client import Client
from openai import OpenAI

SERVER = Path(__file__).parent / "server.py"
MAX_TURNS = 5


async def ask(llm: OpenAI, model: str, question: str, server_flags: list[str]) -> list:
    """The whole conversation, tool calls included."""
    # By default the server would not inherit variables such as HF_HOME or CUDA_VISIBLE_DEVICES.
    server = StdioServerParameters(command=sys.executable, args=[str(SERVER), *server_flags], env=dict(os.environ))
    messages = [{"role": "user", "content": question}]
    async with Client(server) as mcp:
        tools = [
            {
                "type": "function",
                "function": {"name": t.name, "description": t.description, "parameters": t.input_schema},
            }
            for t in (await mcp.list_tools()).tools
        ]
        for _ in range(MAX_TURNS):
            message = llm.chat.completions.create(model=model, messages=messages, tools=tools).choices[0].message
            messages.append(message.model_dump(exclude_none=True))
            if not message.tool_calls:
                break
            for call in message.tool_calls:
                try:
                    result = await mcp.call_tool(call.function.name, json.loads(call.function.arguments))
                    content = result.content[0].text
                except json.JSONDecodeError as error:
                    content = f"Arguments are not valid JSON: {error}"
                messages.append({"role": "tool", "tool_call_id": call.id, "content": content})
    return messages


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    print(json.dumps(asyncio.run(ask(OpenAI(), sys.argv[1], sys.argv[2], sys.argv[3:])), indent=2, ensure_ascii=False))
