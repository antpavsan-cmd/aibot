"""Интеграционный тест streamfrom(): сырой tool call не должен доходить до пользователя.

Тяжёлые зависимости бота (openai, telebot, faster-whisper, piper) подменяются
заглушками, поэтому тест идёт без GPU, без сети и без Telegram.

Запуск: python3 -m unittest test_streamfrom -v
"""

import asyncio
import sys
import types
import unittest

TOOL_NAME = "web-search__search"


def _install_stubs():
    """Подложить заглушки в sys.modules до импорта main."""
    if "main" in sys.modules:
        return

    def module(name, **attrs):
        mod = types.ModuleType(name)
        for key, value in attrs.items():
            setattr(mod, key, value)
        sys.modules[name] = mod
        return mod

    class Stub:
        """Заглушка любого класса: принимает что угодно, отвечает чем угодно."""

        def __init__(self, *args, **kwargs):
            pass

        def message_handler(self, *args, **kwargs):
            return lambda func: func

        def __getattr__(self, item):
            return Stub()

    # openai
    module("openai", AsyncOpenAI=Stub)

    # telebot
    telebot_mod = module("telebot", async_telebot=module("telebot.async_telebot"))
    telebot_mod.async_telebot.AsyncTeleBot = Stub

    # test_cuda / stt / tts / formatter / aiofiles / dotenv
    module("test_cuda", CUDA_DLL_PATH="")
    module("stt", transcribe_audio=lambda path: "")
    module("tts", gen=lambda text: None)
    module("formatter", format_text=lambda text: text)
    module("dotenv", load_dotenv=lambda *a, **k: None)

    class FakeFile:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def read(self):
            return b""

        async def write(self, data):
            return len(data)

    module("aiofiles", open=FakeFile)

    # mcp_client
    class FakeMCPManager:
        def __init__(self):
            self.calls = []

        async def connect(self):
            pass

        async def close(self):
            pass

        async def call_tool(self, tool_name, arguments):
            self.calls.append((tool_name, arguments))
            result = types.SimpleNamespace(
                content=[types.SimpleNamespace(text=f"результат {tool_name}")],
                is_error=False,
            )
            return result

        def mcp2openai(self):
            return [
                {
                    "type": "function",
                    "function": {
                        "name": TOOL_NAME,
                        "description": "поиск в интернете",
                        "parameters": {"type": "object", "properties": {}},
                    },
                }
            ]

    module("mcp_client", MCPManager=FakeMCPManager)


_install_stubs()
import main  # noqa: E402


def chunk(content=None, tool_calls=None):
    delta = types.SimpleNamespace(content=content, tool_calls=tool_calls)
    return types.SimpleNamespace(
        choices=[types.SimpleNamespace(delta=delta)],
        model_dump_json=lambda indent=None: "<chunk>",
    )


def fragment(index, id=None, name=None, arguments=None):
    function = None
    if name is not None or arguments is not None:
        function = types.SimpleNamespace(name=name, arguments=arguments)
    return types.SimpleNamespace(index=index, id=id, function=function)


class FakeCompletions:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    async def create(self, **kwargs):
        self.requests.append(kwargs)
        chunks = self.responses.pop(0)

        async def stream():
            for item in chunks:
                yield item

        return stream()


class StreamFromTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.manager = main.mcp_manager
        self.manager.calls.clear()

    def _install(self, responses):
        completions = FakeCompletions(responses)
        original = main.ai_client
        main.ai_client = types.SimpleNamespace(
            chat=types.SimpleNamespace(completions=completions)
        )
        self.addCleanup(setattr, main, "ai_client", original)
        return completions

    async def _collect(self, allow_tools=True):
        visible = ""
        async for piece in main.streamfrom(
            [{"role": "user", "content": "погода в Хельсинки?"}],
            allow_tools=allow_tools,
            summary="",
        ):
            visible += piece
        return visible

    async def test_text_tool_call_is_not_shown_and_is_executed(self):
        self._install([
            [
                chunk("Сейчас поищу.\n"),
                chunk("<tool_call>\n"),
                chunk('{"name": "web-search__search",\n'),
                chunk(' "arguments": {"query": "погода Хельсинки"}}\n'),
                chunk("</tool_call>"),
            ],
            [
                chunk("В Хельсинки сейчас "),
                chunk("+2 °C и облачно."),
            ],
        ])

        visible = await self._collect()

        self.assertEqual(self.manager.calls, [(TOOL_NAME, {"query": "погода Хельсинки"})])
        self.assertNotIn("tool_call", visible)
        self.assertNotIn("<tool_call>", visible)
        self.assertNotIn('"arguments"', visible)
        self.assertNotIn("web-search__search", visible)
        self.assertTrue(visible.rstrip().endswith("+2 °C и облачно."))

    async def test_structured_tool_call_still_works(self):
        self._install([
            [chunk(tool_calls=[fragment(
                0,
                id="call_1",
                name=TOOL_NAME,
                arguments='{"query": "погода"}',
            )])],
            [chunk("Ответ после инструмента.")],
        ])

        visible = await self._collect()

        self.assertEqual(self.manager.calls, [(TOOL_NAME, {"query": "погода"})])
        self.assertEqual(visible, "Ответ после инструмента.")

    async def test_text_tool_call_is_dropped_when_tools_disabled(self):
        self._install([
            [
                chunk('<tool_call>{"name": "web-search__search", "arguments": {"query": "x"}}'),
                chunk("</tool_call>"),
            ],
        ])

        visible = await self._collect(allow_tools=False)

        self.assertEqual(self.manager.calls, [])
        self.assertEqual(visible, "")

    async def test_broken_arguments_do_not_crash_and_do_not_leak(self):
        self._install([
            [
                chunk("<tool_call>"),
                chunk('{"name": "web-search__search", "arguments": {битый json}}'),
                chunk("</tool_call>"),
                chunk("Не смог."),
            ],
        ])

        visible = await self._collect()

        self.assertEqual(self.manager.calls, [])
        self.assertNotIn("tool_call", visible)
        self.assertEqual(visible, "Не смог.")

    async def test_plain_answer_is_unchanged(self):
        self._install([
            [
                chunk("Если a < b, то "),
                chunk("**всё хорошо**."),
            ],
        ])

        visible = await self._collect()

        self.assertEqual(visible, "Если a < b, то **всё хорошо**.")
        self.assertEqual(self.manager.calls, [])

    async def test_tool_rounds_are_bounded(self):
        responses = [
            [chunk("<tool_call>"), chunk('{"name": "web-search__search", "arguments": {"query": "x"}}'), chunk("</tool_call>")]
            for _ in range(20)
        ]
        responses.append([chunk("Готово.")])
        completions = self._install(responses)

        visible = await self._collect()

        self.assertLessEqual(len(completions.requests), 9)
        self.assertNotIn("tool_call", visible)


if __name__ == "__main__":
    unittest.main()
