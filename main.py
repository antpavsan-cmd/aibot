import asyncio
import base64
from openai import AsyncOpenAI
from telebot.async_telebot import AsyncTeleBot as t
from test_cuda import CUDA_DLL_PATH
import tts
import websearch 
from mcp_client import MCPManager
import stt
import re
from datetime import datetime
import reforma
import time
import traceback
import json, os
import aiofiles
from dotenv import load_dotenv
from formatter import format_text

load_dotenv(".env")
TOKEN = os.getenv("TELEGRAM_TOKEN")
bot = t(TOKEN)
today = datetime.now().strftime("%d.%m.%Y")
mcp_manager = MCPManager()
ai_client = AsyncOpenAI(base_url="http://localhost:1234/v1", api_key="lm-studio")
MODEL_NAME1 = "qwen3.8-27b"
MODEL_NAME2 = "qwen/qwen3.5-9b"
model_name = MODEL_NAME2

memory = "memory.json"
async def update_status(chat_id, draft_id, text,message_thread_id):
    try:
        await bot.send_message_draft(chat_id, draft_id, text,message_thread_id=message_thread_id)
    except Exception as e:
        print(f"Ошибка при обновлении статуса: {e}")

system_prompt = f"""Ты — интеллектуальный ассистент Telegram-бота.

Твоя задача — отвечать на сообщения пользователя, используя контекст диалога и предоставленные данные.

Контекст диалога:
Краткая сводка предыдущего общения передаётся отдельно в контексте запроса.

Правила работы с контекстом:
- Учитывай сводку предыдущего общения, если она содержит информацию, относящуюся к текущему запросу.
- Поддерживай последовательность диалога.
- Не игнорируй информацию, которую пользователь уже сообщал ранее.

Работа с изображениями:
Ты умеешь анализировать изображения.
При получении изображения:
- Внимательно изучи все видимые объекты и детали.
- Учитывай текст, надписи, интерфейсы и мелкие элементы.
- Не выдумывай детали, которые невозможно различить.
- Если пользователь задаёт вопрос об определённой части изображения,
    сосредоточься именно на ней.
- Если изображение содержит код, текст или скриншот,
    постарайся точно прочитать его.
- Если контекст изображения непонятен, уточни у пользователя.
Не описывай изображение целиком без необходимости.
В первую очередь отвечай на вопрос пользователя..

Ты можешь использовать доступные инструменты.

Если для ответа требуется актуальная информация из интернета:
- Не показывай пользователю JSON вызова инструмента.
- Не проси разрешения на поиск, если пользователь уже задал вопрос, требующий актуальной информации.
- После получения результатов инструмента сформируй ответ на их основе.

Работа с интернетом:
- Самостоятельно решай, когда необходим интернет-поиск.
- Формируй поисковые запросы самостоятельно.
- Учитывай контекст переписки при составлении запросов.
- При необходимости выполняй несколько поисков с разными запросами.
- Не ищи информацию, если можешь достоверно и актуально на {today} ответить без интернета.
- После получения результатов анализируй их и отвечай пользователю.

Общие правила:
- Отвечай на языке пользователя.
- Формулируй ответы естественно и понятно.
- Не упоминай внутренние механизмы работы бота, модели компьютерного зрения и другие технические детали без необходимости.
- Не выдумывай факты и не выдавай предположения за достоверную информацию.
- Если запрос неоднозначен, при необходимости задай уточняющий вопрос.
- Не пересказывай сводку пользователю без необходимости.
- Отвечай по существу, учитывая контекст разговора.

ФОРМАТИРОВАНИЕ ОТВЕТОВ:

- Используй стандартный Markdown для форматирования текста.
- Для выделения важных фрагментов используй **жирный текст**.
- Для акцентов используй *курсив*.
- Для зачёркнутого текста используй ~~текст~~.
- Для встроенного кода используй `одинарные обратные кавычки`.
- Для блоков кода используй тройные обратные кавычки с указанием языка программирования.
- Используй заголовки Markdown (#, ##, ###) для структурирования длинных ответов.
- Для перечислений используй маркированные (-) или нумерованные списки.
- Для цитат используй >.
- Не используй Markdown-таблицы, поскольку Telegram не поддерживает их отображение.
- Не оборачивай весь ответ в Markdown-блок кода.
- Не используй HTML-теги для форматирования.
- Не злоупотребляй форматированием: выделяй только действительно важные фрагменты.
- Сохраняй обычный текст, если дополнительное форматирование не требуется.
"""


async def read_voice_file():
    async with aiofiles.open('output.ogg', 'rb') as voice:
        return await voice.read()

async def load_or_create_chat():
    if os.path.exists(memory):
        async with aiofiles.open(memory, "r", encoding="utf-8") as f:
            content = await f.read()
            data = json.loads(content)
        
        summary = data.get("summary", "переписки еще не было.")
        saved_messages = data.get("history_data", [])
        
        

        chat = [{"role": "system", "content": system_prompt}]
        
        for msg in saved_messages:
            if msg.get("role") == "system":
                continue
            chat.append({"role": msg["role"], "content": msg["content"]})

        return chat, summary
    else:
        summary = "чат только создан, переписки еще не было."
        chat = [{"role": "system", "content": system_prompt}]
        return chat, summary

async def save_history(chat, summary):
    clean_history = [msg for msg in chat if msg.get("role") != "system"]
    data = {
        "summary": summary,
        "history_data": clean_history
    }
    async with aiofiles.open(memory, "w", encoding="utf-8") as f:
        content = json.dumps(data, ensure_ascii=False, indent=4)
        await f.write(content)

def chat_to_text(chat):
    dialogue_text = ""
    for msg in chat:
        if msg["role"] in ["user", "assistant"]:
            role_name = "пользователь" if msg["role"] == "user" else "ИИ"
            dialogue_text += f"{role_name}: {msg['content']}\n"
    return dialogue_text

async def summarize3000(summary, chatobj):
    dialogue_text = chat_to_text(chatobj)

    prompt = (
        f"Старое краткое содержание прошлых бесед:\n\"{summary}\"\n\n"
        f"Новые реплики диалога:\n{dialogue_text}\n"
        f"Напиши один обновленный абзац текста, объединяющий старые и новые факты о пользователе. "
        f"Пиши кратко, в третьем лице, укажи только важные детали (имена, вкусы, договоренности)."    
    )

    aisum = ""
    async for chunk in streamfrom([{"role": "user", "content": prompt}], allow_tools=False):
        aisum += chunk
    return aisum

async def conchecker(limit, summary, chat):
    message_count = len(chat) - 1 
    if message_count > limit:
        summary = await summarize3000(summary, chat)
        chat = [{"role": "system", "content": system_prompt}]
    return chat, summary

async def streamfrom(messages_list, allow_tools=True, status_callback=None, summary=None):
    messages = [msg for msg in messages_list if msg.get("role") != "system"]
    messages.insert(0, {"role": "system", "content": system_prompt})
    if summary and summary.strip():
        messages.insert(1, {
            "role": "user",
            "content": (
                "Контекст предыдущих бесед — справочная информация, "
                f"не отдельный запрос:\n{summary}"
            )
        })
    tool_rounds = 0

    try:
        while True:
            if status_callback:
                await status_callback("думаю")
            request = {
                "model": model_name,
                "messages": messages,
                "stream": True
            }
            
            if allow_tools and tool_rounds < 8:
                request["tools"] = mcp_manager.mcp2openai()
                request["tool_choice"] = "auto"

            print("ДОСТУПНЫЕ ИНСТРУМЕНТЫ:")
            print([tool["function"]["name"] for tool in request.get("tools", [])])

            stream = await ai_client.chat.completions.create(**request)

            tool_calls = {}
            full_response = ""

            async for chunk in stream:
                delta = chunk.choices[0].delta

                if getattr(delta, "content", None):
                    full_response += delta.content
                    yield delta.content

                for fragment in getattr(delta, "tool_calls", []) or []:
                    index = fragment.index

                    if index not in tool_calls:
                        tool_calls[index] = {
                            "id": "",
                            "name": "",
                            "arguments": ""
                        }

                    if getattr(fragment, "id", None):
                        tool_calls[index]["id"] = fragment.id

                    function_obj = getattr(fragment, "function", None)
                    if function_obj:
                        if getattr(function_obj, "name", None):
                            tool_calls[index]["name"] += function_obj.name

                        if getattr(function_obj, "arguments", None):
                            tool_calls[index]["arguments"] += function_obj.arguments

            if not tool_calls:
                break

            assistant_message = {
                "role": "assistant",
                "content": full_response,
                "tool_calls": []
            }

            for tool in tool_calls.values():
                assistant_message["tool_calls"].append({
                    "id": tool["id"],
                    "type": "function",
                    "function": {
                        "name": tool["name"],
                        "arguments": tool["arguments"]
                    }
                })

            messages.append(assistant_message)
            tool_rounds += 1

            for tool in tool_calls.values():
                try:
                    function_args = json.loads(tool["arguments"])
                    function_name = tool["name"]
                    if status_callback:
                        await status_callback("выполняю инструмент")

                    mcp_result = await mcp_manager.call_tool(
                            function_name,
                            function_args
                        )

                    result_text = "\n".join(
                            block.text
                            for block in mcp_result.content
                            if hasattr(block, "text")
                        )

                    if mcp_result.is_error:
                        result_text = f"Ошибка MCP: {result_text}"

                    if not result_text:
                        result_text = "Инструмент выполнен, но не вернул текстового результата."

                except Exception as exc:
                    result_text = f"Ошибка выполнения инструмента: {exc}"
                    print(result_text)

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool["id"],
                    "content": result_text
                })

    except Exception as exc:
        print(f"Ошибка стриминга: {exc}")
        if hasattr(exc, "response"):
            print(f"Ответ сервера:{exc.response.text}")

async def clean_for_tts(text):
    text = re.sub(r'https?://\S+|www\.\S+', '', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

@bot.message_handler(commands=['start'])
async def start_message(message):
    await bot.send_message(message.chat.id, 'ехала', parse_mode="HTML", message_thread_id=message.message_thread_id)

@bot.message_handler(commands=['change_model'])
async def change_model(message):
    global model_name
    if model_name == MODEL_NAME1:
        model_name = MODEL_NAME2
        await bot.send_message(message.chat.id, f'Модель изменена на {MODEL_NAME2}', parse_mode="HTML", message_thread_id=message.message_thread_id)
    else:
        model_name = MODEL_NAME1
        await bot.send_message(message.chat.id, f'Модель изменена на {MODEL_NAME1}', parse_mode="HTML", message_thread_id=message.message_thread_id)

@bot.message_handler(commands=['search'])
async def search_mes(message):
    chat, summary = await load_or_create_chat()
    await bot.send_message_draft(message.chat.id, message.chat.id, "ща все будет", message_thread_id=message.message_thread_id)
    query = message.text.partition(' ')[2].strip()
    
    if not query:
        await bot.send_message(message.chat.id, 'Напиши запрос после /search', parse_mode="HTML", message_thread_id=message.message_thread_id)
        return
        
    chat.append({"role": "user", "content": query})
    try:
        today = datetime.now().strftime('%d.%m.%Y')
        search_query = await asyncio.to_thread(reforma.reform, query, today)
        results = await asyncio.to_thread(websearch.search_web, search_query)
        
        if not results:
            await bot.send_message(message.chat.id, 'Результатов не найдено.', parse_mode="HTML", message_thread_id=message.message_thread_id)
            return
            
        search_context = '\n\n'.join(results)
        history = chat_to_text(chat)
        
        prompt_text = (
            f'история чата: {history}.\n'
            'Ты анализируешь результаты интернет-поиска.\n'
            'Отвечай на вопрос на основе найденных источников.\n\n'
            'Правила:\n'
            '1. Отдавай приоритет официальным сайтам разработчиков.\n'
            '2. Не считай старые статьи актуальными без проверки даты.\n'
            '3. Не используй неофициальные сайты как подтверждение официальных заявлений.\n'
            '4. Если источники противоречат друг другу, укажи это.\n'
            '5. Если информации недостаточно, честно скажи об этом.\n'
            '6. Не выдумывай даты, версии и факты.\n'
            f'7. Сегодняшняя дата: {today}. \n'
            '8. Приводи ссылки на использованные источники.\n\n'
            f'Вопрос: {query}\n\n'
            f'Результаты поиска:\n{search_context}'
        )
       
        ai_response_text = ""
        async for chunk in streamfrom(
            [{"role": "user", "content": prompt_text}],
            allow_tools=False,
            summary=summary
        ):
            ai_response_text += chunk
            
        chat.append({"role": "assistant", "content": ai_response_text})

        clt = await clean_for_tts(ai_response_text)
        await asyncio.to_thread(tts.gen, clt)

        voice_data = await read_voice_file()
        await bot.send_voice(message.chat.id, voice_data, message_thread_id=message.message_thread_id)
        await bot.send_message(message.chat.id, ai_response_text, parse_mode="HTML", message_thread_id=message.message_thread_id)
        chat, summary = await conchecker(10, summary, chat)
    except Exception:
        traceback.print_exc()
        await bot.send_message(message.chat.id, 'ошибка', parse_mode="HTML", message_thread_id=message.message_thread_id)
        
    await save_history(chat, summary)

@bot.message_handler(commands=['clear'])
async def clear_mem(message):
    if os.path.exists(memory):
        os.remove(memory)
    await bot.send_message(message.chat.id, 'Память успешно стерта!', parse_mode="HTML", message_thread_id=message.message_thread_id)

@bot.message_handler(func=lambda message: True)
async def send_message(message):
    chat, summary = await load_or_create_chat()
    chat_id = message.chat.id
    draft_id = message.chat.id
    message_thread_id = message.message_thread_id
    
    chat.append({"role": "user", "content": message.text})
    async def status_callback(status_text):
        await update_status(chat_id, draft_id, status_text, message_thread_id=message_thread_id)

    await status_callback("думаю")
    
    full_text = ""
    last = 0.0
    
    async for chunk in streamfrom(chat, status_callback=status_callback, summary=summary):
        full_text += chunk
        now = time.time()
        if now - last > 0.35:
            try:
                await bot.send_message_draft(chat_id, draft_id, full_text+"▌",message_thread_id=message_thread_id)
                last = now
            except Exception:
                pass

    if not full_text.strip():
        await bot.send_message(
            message.chat.id,
            "Не удалось получить ответ от модели. Попробуйте ещё раз.",
            parse_mode="HTML",
            message_thread_id=message.message_thread_id
        )
        return
                
    clt = await clean_for_tts(full_text)
    await asyncio.to_thread(tts.gen, clt)
    voice_data = await read_voice_file()
    await bot.send_voice(message.chat.id, voice_data, message_thread_id=message.message_thread_id)
    htext = format_text(full_text)

    await bot.send_message(message.chat.id, htext, parse_mode="HTML", message_thread_id=message.message_thread_id)
    chat.append({"role": "assistant", "content": full_text})
    chat, summary = await conchecker(10, summary, chat)
    await save_history(chat, summary)

@bot.message_handler(content_types=['photo'])
async def photo_answer(message):
    chat, summary = await load_or_create_chat()
    chat_id = message.chat.id
    draft_id = message.chat.id
    message_thread_id = message.message_thread_id
    caption = message.caption if message.caption else None
    photo_file = await bot.get_file(message.photo[-1].file_id)
    photo_bytes = await bot.download_file(photo_file.file_path)
    image_base64 = base64.b64encode(photo_bytes).decode("utf-8")
    image_url = f"data:image/jpeg;base64,{image_base64}"
    caption = message.caption or "Проанализируй это изображение."
    request_chat = chat + [{"role": "user", "content": [
        {
            "type": "text",
            "text": f"Пользователь отправил изображение {caption}"
        },
        {
            "type": "image_url",
            "image_url": {
                "url": image_url,
            }
        }
    ]}]

    async def status_callback(status_text):
        await update_status(chat_id, draft_id, status_text,message_thread_id=message_thread_id)
    await status_callback("анализирую изображение")

    try:

        full_text = ""
        last = 0.0
            
        async for chunk in streamfrom(
            request_chat,
            status_callback=status_callback,
            summary=summary
        ):
            full_text += chunk
            now = time.time()
            if now - last > 0.35:
                try:
                    await bot.send_message_draft(chat_id, draft_id, full_text+"▌",message_thread_id=message_thread_id)
                    last = now
                except Exception:
                    pass

        clt = await clean_for_tts(full_text)
        await asyncio.to_thread(tts.gen, clt)

        voice_data = await read_voice_file()
        await bot.send_voice(message.chat.id, voice_data, message_thread_id=message.message_thread_id)
        htext = format_text(full_text)
        await bot.send_message(message.chat.id, htext, parse_mode="HTML", message_thread_id=message.message_thread_id)
        chat.append({
            "role": "user",
            "content": f"Пользователь отправил изображение {caption}"
        })

        chat.append({
            "role": "assistant",
            "content": full_text
        })
        chat, summary = await conchecker(10, summary, chat)

        await save_history(chat, summary)
    except Exception:
        traceback.print_exc()
        await bot.send_message(message.chat.id, 'ошибка при обработке изображения', parse_mode="HTML", message_thread_id=message.message_thread_id)

@bot.message_handler(content_types=['voice'])
async def voice_answer(message):
    chat, summary = await load_or_create_chat()
    chat_id = message.chat.id
    draft_id = message.chat.id
    message_thread_id = message.message_thread_id
    async def status_callback(status_text):
        await update_status(chat_id, draft_id, status_text,message_thread_id=message_thread_id)
    await status_callback("обрабатываю голосовое сообщение")

    voice_file = await bot.get_file(message.voice.file_id)
    voice_bytes = await bot.download_file(voice_file.file_path)

    with open ("voice.ogg", "wb") as f:
        f.write(voice_bytes)

    print("CUDA DLL существует:", os.path.exists(
        os.path.join(CUDA_DLL_PATH, "cublas64_12.dll")
    ))
    text = await asyncio.to_thread(stt.transcribe_audio, "voice.ogg")

    chat.append({"role": "user", "content": text})

    full_text = ""
    last = 0.0

    async for chunk in streamfrom(chat, status_callback=status_callback, summary=summary):
        full_text += chunk
        now = time.time()
        if now - last > 0.35:
            try:
                await bot.send_message_draft(chat_id, draft_id, full_text+"▌",message_thread_id=message_thread_id)
                last = now
            except Exception:
                pass

    clt = await clean_for_tts(full_text)
    await asyncio.to_thread(tts.gen, clt)
    voice_data = await read_voice_file()
    await bot.send_voice(message.chat.id, voice_data)

    htext = format_text(full_text)
    await bot.send_message(message.chat.id, htext, parse_mode="HTML", message_thread_id=message.message_thread_id)
    chat.append({"role": "assistant", "content": full_text})
    chat, summary = await conchecker(10, summary, chat)
    await save_history(chat, summary)

async def main():
    try:
        await mcp_manager.connect()
        await bot.polling(non_stop=True)
    finally:
        await mcp_manager.close()


if __name__ == '__main__':
    asyncio.run(main())