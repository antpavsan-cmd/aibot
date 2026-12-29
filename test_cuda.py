import os
import asyncio

CUDA_DLL_PATH = r"C:\Users\Anton\aibot\cuda-libs"
CUDA_DLL_HANDLE = os.add_dll_directory(CUDA_DLL_PATH)
os.environ["PATH"] = CUDA_DLL_PATH + os.pathsep + os.environ["PATH"]

from openai import AsyncOpenAI
from telebot.async_telebot import AsyncTeleBot
import tts
import stt

async def main():
	print("Модель загружена")
	print("Запускаю распознавание в отдельном потоке...")

	text = await asyncio.to_thread(stt.transcribe_audio, "voice.ogg")

	print("Результат:", text)
	print("Успешно!")
if __name__ == "__main__":
	asyncio.run(main())
