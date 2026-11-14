from ddgs import DDGS

def search_web(query, max_res=10):
    results = DDGS().text(query, max_results=max_res)
    return [
        f'Заголовок: {item.get('title', '')}\n'
        f'Ссылка: {item.get('href', '')}\n'
        f'Описание: {item.get('body', '')}'
        for item in results
    ]
