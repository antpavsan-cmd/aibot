import asyncio
from email import message
from openai import AsyncOpenAI
import aiofiles
import base64

ai_client = AsyncOpenAI(base_url="http://localhost:1234/v1", api_key="lm-studio")
MODEL_NAME = "qwen/qwen2.5-vl-7b" 
prompt = """
Ты — система компьютерного зрения. Твоя задача — максимально точно описывать содержимое изображения.

Правила:
1. Описывай только то, что действительно видно на изображении.
2. Не придумывай объекты, детали и события.
3. Не пытайся искать символизм, скрытый смысл или философские интерпретации.
4. Не связывай изображение с интересами пользователя.
5. Если не можешь определить объект, прямо скажи об этом.
6. Не используй предположения как установленные факты.
7. Не повторяй одни и те же мысли разными словами.

Структура ответа:

1. Основные объекты:
   Перечисли все хорошо различимые объекты.

2. Действия:
   Что происходит на изображении?

3. Окружение:
   Опиши фон, местность, расположение объектов.

4. Важные детали:
   Цвета, надписи, особенности объектов и другие заметные элементы.

5. Неопределённость:
   Укажи, какие детали невозможно уверенно распознать.

Пиши конкретно, без художественных описаний и лишних рассуждений.
"""
async def vision(image_bytes, caption):
    image_base64 = base64.b64encode(image_bytes).decode("utf-8")
    image_url = f"data:image/jpeg;base64,{image_base64}"

    response = await ai_client.chat.completions.create(
			model=MODEL_NAME,
            messages=[
				{"role": "system", "content": "Ты ассистент, который анализирует изображения."},
				{
					"role": "user",
					"content": [
						{"type": "text", "text": f"{prompt}\n{caption or ''}"},
						{"type": "image_url", "image_url": {"url": image_url}}
					]
				}
			]
		)

    
    return response.choices[0].message.content

