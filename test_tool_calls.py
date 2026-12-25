"""Тесты разбора текстовых tool call'ов (баг «уходит сырой tool call»).

Запуск: python3 -m unittest test_tool_calls -v
"""

import unittest

from tool_calls import (
    StreamingToolCallFilter,
    coerce_tool_arguments,
    parse_text_tool_calls,
    strip_tool_call_markup,
)

KNOWN_TOOLS = {"web-search__search", "filesystem__read_file", "blender__render"}


class ParseTextToolCallsTest(unittest.TestCase):
    def test_qwen_block_is_extracted_and_removed(self):
        text = (
            "Сейчас поищу.\n"
            "<tool_call>\n"
            '{"name": "web-search__search", "arguments": {"query": "погода Хельсинки"}}\n'
            "</tool_call>\n"
        )
        clean, calls = parse_text_tool_calls(text, KNOWN_TOOLS)

        self.assertEqual(calls, [{"name": "web-search__search", "arguments": {"query": "погода Хельсинки"}}])
        self.assertNotIn("tool_call", clean)
        self.assertNotIn("web-search__search", clean)
        self.assertEqual(clean, "Сейчас поищу.")

    def test_double_encoded_arguments(self):
        text = (
            "<tool_call>"
            '{"name": "web-search__search", "arguments": "{\\"query\\": \\"test\\"}"}'
            "</tool_call>"
        )
        _, calls = parse_text_tool_calls(text, KNOWN_TOOLS)
        self.assertEqual(calls, [{"name": "web-search__search", "arguments": {"query": "test"}}])

    def test_legacy_function_block(self):
        text = (
            "<function=web-search__search>"
            "<parameter=query>погода</parameter>"
            "</function>"
        )
        clean, calls = parse_text_tool_calls(text, KNOWN_TOOLS)
        self.assertEqual(clean, "")
        self.assertEqual(calls, [{"name": "web-search__search", "arguments": {"query": "погода"}}])

    def test_python_tag_block(self):
        text = '<|python_tag|>{"name": "filesystem__read_file", "arguments": {"path": "a.txt"}}'
        clean, calls = parse_text_tool_calls(text, KNOWN_TOOLS)
        self.assertEqual(clean, "")
        self.assertEqual(calls[0]["name"], "filesystem__read_file")
        self.assertEqual(calls[0]["arguments"], {"path": "a.txt"})

    def test_unterminated_block_does_not_leak(self):
        # Стрим оборвался на середине вызова: разметка не должна уйти в ответ.
        text = 'Готово.\n<tool_call>\n{"name": "web-search__search", "arguments": {"query": "тест'
        clean, calls = parse_text_tool_calls(text, KNOWN_TOOLS)
        self.assertNotIn("tool_call", clean)
        self.assertNotIn("web-search__search", clean)
        self.assertEqual(clean, "Готово.")
        self.assertEqual(calls, [])

    def test_plain_json_answer_is_not_a_tool_call(self):
        text = 'Пример запроса:\n{"name": "Иван", "age": 30}'
        clean, calls = parse_text_tool_calls(text, KNOWN_TOOLS)
        self.assertEqual(calls, [])
        self.assertEqual(clean, text)

    def test_bare_json_with_known_tool_name_is_a_call(self):
        text = '{"name": "web-search__search", "arguments": {"query": "x"}}'
        clean, calls = parse_text_tool_calls(text, KNOWN_TOOLS)
        self.assertEqual(clean, "")
        self.assertEqual(calls, [{"name": "web-search__search", "arguments": {"query": "x"}}])

    def test_math_and_code_are_kept(self):
        text = "Если a < b и c <= d, то код `x < y` работает."
        clean, calls = parse_text_tool_calls(text, KNOWN_TOOLS)
        self.assertEqual(calls, [])
        self.assertEqual(clean, text)

    def test_think_block_is_stripped(self):
        clean, calls = parse_text_tool_calls("Ответ: 42.<think>размышления</think>", KNOWN_TOOLS)
        self.assertEqual(calls, [])
        self.assertEqual(clean, "Ответ: 42.")


class CoerceArgumentsTest(unittest.TestCase):
    def test_empty_string(self):
        self.assertEqual(coerce_tool_arguments(""), {})

    def test_dict_passthrough(self):
        self.assertEqual(coerce_tool_arguments({"a": 1}), {"a": 1})

    def test_json_string(self):
        self.assertEqual(coerce_tool_arguments('{"a": 1}'), {"a": 1})

    def test_double_serialized(self):
        self.assertEqual(coerce_tool_arguments('"{\\"a\\": 1}"'), {"a": 1})


class StreamingFilterTest(unittest.TestCase):
    @staticmethod
    def _stream_chars(chunks, known=KNOWN_TOOLS):
        """Прогнать куски через фильтр посимвольно, как это делает стрим."""
        filt = StreamingToolCallFilter(known)
        visible = ""
        for chunk in chunks:
            for char in chunk:
                visible += filt.feed(char)
        visible += filt.flush()
        return visible, filt.calls

    def test_text_tool_call_never_becomes_visible(self):
        chunks = [
            "Сейчас посмотрю. ",
            "<tool_call>\n",
            '{"name": "web-search__search",\n',
            ' "arguments": {"query": "погода"}}\n',
            "</tool_call>",
        ]
        visible, calls = self._stream_chars(chunks)

        self.assertEqual(calls, [{"name": "web-search__search", "arguments": {"query": "погода"}}])
        self.assertNotIn("tool_call", visible)
        self.assertNotIn("web-search__search", visible)
        self.assertNotIn('"arguments"', visible)
        self.assertEqual(visible.strip(), "Сейчас посмотрю.")

    def test_open_marker_partial_chunk_is_held_back(self):
        # Маркер разрезан между чанками: "<tool_" не должно утечь.
        chunks = ["Ответ", "<tool_", 'call>{"name": "blender__render", "arguments": {}}</tool_call>']
        visible, calls = self._stream_chars(chunks)

        self.assertEqual(visible, "Ответ")
        self.assertEqual(calls, [{"name": "blender__render", "arguments": {}}])

    def test_normal_answer_is_streamed_without_loss(self):
        text = "## Заголовок\n\nЕсли a < b, то **всё хорошо**.\n\n- пункт 1\n- пункт 2\n"
        visible, calls = self._stream_chars([text])

        self.assertEqual(calls, [])
        self.assertEqual(visible, text)

    def test_lone_angle_bracket_at_stream_end_is_not_swallowed(self):
        visible, _ = self._stream_chars(["Результат: 1 < 2"])
        self.assertEqual(visible, "Результат: 1 < 2")

    def test_answer_after_tool_call_is_kept(self):
        chunks = [
            "<tool_call>",
            '{"name": "web-search__search", "arguments": {"query": "x"}}',
            "</tool_call>",
            "Вот что нашлось: ...",
        ]
        visible, calls = self._stream_chars(chunks)

        self.assertEqual(visible, "Вот что нашлось: ...")
        self.assertEqual(len(calls), 1)

    def test_unknown_tool_name_in_block_is_dropped_not_shown(self):
        chunks = ["<tool_call>", '{"name": "nope__x", "arguments": {}}', "</tool_call>"]
        visible, calls = self._stream_chars(chunks)

        self.assertEqual(visible, "")
        self.assertEqual(calls, [{"name": "nope__x", "arguments": {}}])

    def test_garbage_inside_block_is_still_removed(self):
        chunks = ["<tool_call>", "не json вообще", "</tool_call>", "ок"]
        visible, calls = self._stream_chars(chunks)

        self.assertEqual(visible, "ок")
        self.assertEqual(calls, [])


class StripMarkupTest(unittest.TestCase):
    def test_leaves_clean_text_untouched(self):
        text = "Обычный **ответ** с `кодом`."
        self.assertEqual(strip_tool_call_markup(text), text)

    def test_removes_all_known_markup(self):
        text = (
            'a<tool_call>{"name": "x", "arguments": {}}</tool_call>'
            "b<function=y><parameter=k>v</parameter></function>"
            "c<|python_tag|>{}"
            "d</tool_call>"
        )
        self.assertEqual(strip_tool_call_markup(text), "abcd")


if __name__ == "__main__":
    unittest.main()
