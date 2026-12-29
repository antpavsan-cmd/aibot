
import json
from pathlib import Path
from contextlib import AsyncExitStack

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

import shutil
import os
print("Путь к npx:", shutil.which("npx"))
print("PATH:", os.environ.get("PATH"))

class MCPManager:
	def __init__(self):
		self.config_path = Path(__file__).with_name("mcp_config.json")
		self.exit_stack = AsyncExitStack()
		self.sessions = {}
		self.tools = {}

	async def connect(self):    
		with open(self.config_path, "r", encoding="utf-8") as file:
			config = json.load(file)

		await self.exit_stack.__aenter__()

		try:
			for server_name, server_config in config["mcpServers"].items():
				print(f"Подключение к MCP-серверу: {server_name}")
				npx_path = shutil.which("npx.cmd")
				if not npx_path:
					raise RuntimeError("npx.cmd не найден. Проверьте окружение Node.js")

				# Перекрываем переменные окружения из конфига поверх текущих,
				# чтобы параметры сервера (например DDG_REGION) реально применялись.
				server_env = os.environ.copy()
				server_env.update(server_config.get("env") or {})
				server_params = StdioServerParameters(
					command=server_config["command"],
					args=server_config["args"],
					env=server_env
				)

				read, write = await self.exit_stack.enter_async_context(
					stdio_client(server_params)
				)

				session = await self.exit_stack.enter_async_context(
					ClientSession(read, write)
				)

				await session.initialize()

				self.sessions[server_name] = session

				result = await session.list_tools()

				for tool in result.tools:
					tool_name = f"{server_name}__{tool.name}"
					self.tools[tool_name] = {
						"session": session,
						"original_name": tool.name,
						"schema": tool.input_schema,
						"description": tool.description or ""
					}

					print(f"Найден инструмент: {tool_name}")

		except Exception:
			await self.close()
			raise

		print("Все MCP-серверы подключены!")

	async def close(self):
		await self.exit_stack.aclose()
		self.sessions.clear()
		self.tools.clear()
	async def call_tool(self, tool_name: str, arguments: dict):
		if tool_name not in self.tools:
			raise ValueError(f"Инструмент {tool_name} не найден")
		tool = self.tools[tool_name]
		session = tool["session"]
		orig_name = tool["original_name"]
		result = await session.call_tool(orig_name, arguments)
		print("MCP RESULT TYPE:", type(result))
		print("MCP RESULT:", repr(result))
		print("MCP RESULT ATTRS:", dir(result))
		return result
	def mcp2openai(self):
		openai_tools = []
		for tool_name, tool in self.tools.items():
			openai_tools.append(
				{
					"type": "function",
					"function": {
						"name": tool_name,
						"description": tool["description"],
						"parameters": tool["schema"]
                    }
                }
            )
		return openai_tools