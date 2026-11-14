import time
from ddgs import DDGS

def search_web(query):
	for attempt in range(3):
		try:
			results = DDGS(timeout=20).text(
				query,
				max_results=10,
				backend="yandex"
			)

			if results:
				return [
					f"Заголовок: {item.get('title', '')}\n"
					f"Ссылка: {item.get('href', '')}\n"
					f"Описание: {item.get('body', '')}"
					for item in results
				]

		except Exception as e:
			print(f"Попытка {attempt + 1}/3: {e}")

		if attempt < 2:
			time.sleep(2)

	return []