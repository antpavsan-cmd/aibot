from ddgs import DDGS

query = "версия Minecraft 1.21.1 дата выхода"

try:
	results = DDGS(timeout=20).text(
		query,
		max_results=10,
		backend="yandex"
	)

	print(results)

except Exception as e:
	print(type(e).__name__, e)
