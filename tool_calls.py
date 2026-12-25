"""Разбор tool call'ов, которые модель возвращает текстом, а не в
структурированном поле ``delta.tool_calls``.

Зачем это нужно
----------------
Модели Qwen (``qwen3.5-9b`` / ``qwen4-35b``), работающие через LM Studio,
часто присылают вызов инструмента обычным текстом в ``delta.content``::

    <tool_call>
    {"name": "web-search__search", "arguments": {"query": "..."}}
    </tool_call>

Если такой текст не разобрать и не вырезать, он уходит пользователю как
«сырой tool call»: попадает в черновик Telegram, в финальное сообщение,
в TTS и в ``memory.json`` как ответ ассистента.

Этот модуль — чистые функции без тяжёлых зависимостей, поэтому их можно
тестировать отдельно от ``main.py``.
"""

import json
import re

# Префиксы, с которых начинается текстовая разметка вызова инструмента.
_START_MARKERS = ("<tool_call", "<function", "<|python_tag|>")

# <tool_call>...</tool_call> (Qwen / Hermes-формат)
_TOOL_CALL_BLOCK_RE = re.compile(
    r"<tool_call>\s*(.*?)\s*</tool_call>", re.DOTALL | re.IGNORECASE
)
# Незакрытый <tool_call> в конце (стрим оборвался) — тоже не должен утекать.
_TOOL_CALL_OPEN_RE = re.compile(
    r"<tool_call>\s*(.*)$", re.DOTALL | re.IGNORECASE
)
# Старый Qwen-формат: <function=name><parameter=k>v</parameter></function>
_FUNCTION_BLOCK_RE = re.compile(
    r"<function=([^>\s]+)>\s*(.*?)\s*</function>", re.DOTALL | re.IGNORECASE
)
_PARAMETER_RE = re.compile(
    r"<parameter=([^>\s]+)>\s*(.*?)\s*</parameter>", re.DOTALL | re.IGNORECASE
)
# Llama-формат: <|python_tag|>{...}
_PYTHON_TAG_RE = re.compile(r"<\|python_tag\|>\s*(.*)", re.DOTALL)
# Служебные теги, которые никогда не должны попадать пользователю.
_STRAY_TAG_RE = re.compile(
    r"</?tool_call>|</?function(?:=[^>]*)?>|<\|[^|]*\|>", re.IGNORECASE
)
# <think>...</think> — рассуждения модели, тоже не для пользователя.
_THINK_BLOCK_RE = re.compile(
    r"<think>.*?</think>", re.DOTALL | re.IGNORECASE
)

_NAME_KEYS = ("name", "tool", "function", "tool_name")
_ARGUMENT_KEYS = ("arguments", "parameters", "args", "input", "params")


def coerce_tool_arguments(raw):
    """Привести аргументы tool call'а к ``dict``.

    Поддерживает dict, JSON-строку и JSON-строку внутри JSON-строки
    (``"arguments": "{\\"query\\": \\"...\\"}"``). Пустая строка -> ``{}``.
    """
    if raw is None:
        return {}
    if isinstance(raw, dict):
        return raw
    if not isinstance(raw, str):
        raise ValueError(f"Аргументы инструмента должны быть объектом, получено: {type(raw).__name__}")

    text = raw.strip()
    if not text:
        return {}

    parsed = json.loads(text)
    if isinstance(parsed, dict):
        return parsed
    if isinstance(parsed, str):
        # Двойная сериализация: arguments пришла строкой с JSON внутри.
        inner = json.loads(parsed)
        if isinstance(inner, dict):
            return inner
    raise ValueError(f"Аргументы инструмента должны быть JSON-объектом, получено: {parsed!r}")


def _extract_call_from_obj(obj):
    """Достать ``{"name": ..., "arguments": ...}`` из JSON-объекта, или None."""
    if not isinstance(obj, dict):
        return None

    name = None
    for key in _NAME_KEYS:
        value = obj.get(key)
        if isinstance(value, str) and value.strip():
            name = value.strip()
            break
    if not name:
        return None

    raw_arguments = {}
    for key in _ARGUMENT_KEYS:
        if key in obj:
            raw_arguments = obj[key]
            break

    try:
        arguments = coerce_tool_arguments(raw_arguments)
    except (ValueError, json.JSONDecodeError):
        return None

    return {"name": name, "arguments": arguments}


def _parse_json_call(text):
    """Попытаться разобрать текст как JSON tool call. Вернуть dict или None."""
    try:
        return _extract_call_from_obj(json.loads(text.strip()))
    except (ValueError, json.JSONDecodeError):
        return None


def _cut_json_object(text):
    """Если текст начинается с JSON-объекта, вернуть остаток после него.

    Нужно, чтобы вырезать ``<|python_tag|>{...}`` и не съесть при этом
    текст, который идёт следом.
    """
    stripped = text.lstrip()
    if not stripped.startswith("{"):
        return text

    depth = 0
    in_string = False
    escaped = False

    for index, char in enumerate(stripped):
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue

        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return stripped[index + 1:]

    # Объект не закрыт: оставляем всё, что есть, — теги снимет чистка ниже.
    return stripped


def _strip_python_tags(text):
    """Убрать ``<|python_tag|>`` вместе с JSON-объектом сразу после него."""
    while True:
        match = _PYTHON_TAG_RE.search(text)
        if not match:
            return text
        text = text[: match.start()] + _cut_json_object(match.group(1))


def _parse_function_block(name, body):
    """Разобрать тело ``<function=name><parameter=k>v</parameter></function>``."""
    name = (name or "").strip()
    if not name:
        return None

    arguments = {}
    for param_name, param_value in _PARAMETER_RE.findall(body or ""):
        value = param_value.strip()
        try:
            arguments[param_name.strip()] = json.loads(value)
        except (ValueError, json.JSONDecodeError):
            arguments[param_name.strip()] = value

    return {"name": name, "arguments": arguments}


def parse_text_tool_calls(text, known_tools=None):
    """Вырезать текстовые tool call'ы из ответа модели.

    Возвращает ``(clean_text, calls)``:
    - ``clean_text`` — текст без разметки tool call'ов;
    - ``calls`` — список ``{"name": str, "arguments": dict}``.

    ``known_tools`` — имена известных инструментов. Нужно только для
    «голого» JSON без обёртки ``<tool_call>``: такой JSON считаем вызовом
    инструмента, только если имя совпадает с известным инструментом,
    иначе это может быть обычный ответ пользователя (например, пример JSON).
    Обёрнутые в ``<tool_call>`` вызовы разбираются всегда.
    """
    if not text:
        return "", []

    calls = []
    clean = text

    def _handle_block(match):
        call = _parse_json_call(match.group(1))
        if call is not None:
            calls.append(call)
        else:
            print(f"Не удалось разобрать текстовый tool call, вырезаю как есть: {match.group(1)[:200]!r}")
        return ""

    clean = _TOOL_CALL_BLOCK_RE.sub(_handle_block, clean)

    # Незакрытый <tool_call> в конце стрима.
    def _handle_open(match):
        inner = match.group(1).strip()
        if inner:
            call = _parse_json_call(inner)
            if call is not None:
                calls.append(call)
            else:
                print(f"Не удалось разобрать текстовый tool call, вырезаю как есть: {inner[:200]!r}")
        return ""

    clean = _TOOL_CALL_OPEN_RE.sub(_handle_open, clean)

    def _handle_function(match):
        call = _parse_function_block(match.group(1), match.group(2))
        if call is not None:
            calls.append(call)
        return ""

    clean = _FUNCTION_BLOCK_RE.sub(_handle_function, clean)

    python_tag = _PYTHON_TAG_RE.search(clean)
    if python_tag:
        call = _parse_json_call(python_tag.group(1))
        if call is not None:
            calls.append(call)
        clean = _strip_python_tags(clean)

    # Голый JSON на весь ответ: {"name": ..., "arguments": {...}}
    stripped = clean.strip()
    if stripped.startswith("{") and stripped.endswith("}"):
        call = _parse_json_call(stripped)
        if call is not None and (not known_tools or call["name"] in known_tools):
            calls.append(call)
            clean = ""

    clean = strip_tool_call_markup(clean)
    return clean, calls


def strip_tool_call_markup(text):
    """Убрать из текста любую разметку tool call'ов и служебные теги.

    Используется как защита в глубину: даже если вызов не удалось
    разобрать и выполнить, сырой tool call не уйдёт пользователю.
    """
    if not text:
        return ""

    clean = _THINK_BLOCK_RE.sub("", text)
    clean = _TOOL_CALL_BLOCK_RE.sub("", clean)
    clean = _TOOL_CALL_OPEN_RE.sub("", clean)
    clean = _FUNCTION_BLOCK_RE.sub("", clean)
    clean = _strip_python_tags(clean)
    clean = _STRAY_TAG_RE.sub("", clean)
    clean = re.sub(r"\n{3,}", "\n\n", clean)
    return clean.strip()


class StreamingToolCallFilter:
    """Фильтр потокового ответа модели.

    Кормим его кусками ``delta.content`` через :meth:`feed`, получаем обратно
    текст, который безопасно отдавать пользователю. Текстовые tool call'ы
    накапливаются в :attr:`calls`, разметка в поток не попадает.

    После окончания стрима обязательно вызвать :meth:`flush` — он разбирает
    «хвост» (в том числе оборванный вызов и голый JSON), иначе последние
    символы ответа потеряются.
    """

    def __init__(self, known_tools=None):
        self.known_tools = set(known_tools or ())
        self.buffer = ""
        self.calls = []

    def feed(self, text):
        """Добавить кусок текста, вернуть безопасную для показа часть."""
        if not text:
            return ""
        self.buffer += text
        self._drain()
        return self._release()

    def flush(self):
        """Завершить стрим: разобрать остаток буфера и вернуть его текст."""
        clean, calls = parse_text_tool_calls(self.buffer, self.known_tools or None)
        self.buffer = ""
        self.calls.extend(calls)
        return strip_tool_call_markup(clean)

    def _drain(self):
        """Вырезать из буфера уже полностью пришедшие вызовы инструментов."""
        while True:
            match = _TOOL_CALL_BLOCK_RE.search(self.buffer)
            if match:
                call = _parse_json_call(match.group(1))
                if call is None:
                    print(
                        "Не удалось разобрать текстовый tool call, вырезаю как есть: "
                        f"{match.group(1)[:200]!r}"
                    )
                else:
                    self.calls.append(call)
                self.buffer = self.buffer[: match.start()] + self.buffer[match.end():]
                continue

            match = _FUNCTION_BLOCK_RE.search(self.buffer)
            if match:
                call = _parse_function_block(match.group(1), match.group(2))
                if call is not None:
                    self.calls.append(call)
                self.buffer = self.buffer[: match.start()] + self.buffer[match.end():]
                continue

            match = _PYTHON_TAG_RE.search(self.buffer)
            if match:
                call = _parse_json_call(match.group(1))
                if call is not None:
                    self.calls.append(call)
                    self.buffer = self.buffer[: match.start()]
                else:
                    # JSON ещё не дописан — ждём следующих кусков.
                    break
                continue

            break

    def _release(self):
        """Отдать безопасный префикс буфера, придержав начало разметки."""
        text = self.buffer
        cut = len(text)

        for index, char in enumerate(text):
            if char != "<":
                continue
            tail = text[index:].lower()
            for marker in _START_MARKERS:
                # tail — начало маркера (ждём продолжения) или сам маркер
                # (вызов ещё не закрыт), в обоих случаях придерживаем.
                if marker.startswith(tail) or tail.startswith(marker):
                    cut = index
                    break
            if cut != len(text):
                break

        safe = text[:cut]
        self.buffer = text[cut:]
        return safe
