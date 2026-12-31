import os
from urllib.parse import urlparse

import requests
from pydantic import BaseModel


class GoogleApiResult(BaseModel):
    title: str
    link: str
    display_link: str
    snippet: str | None


def get_google_search_results(query: str) -> list[GoogleApiResult]:
    response = requests.post(
        'https://google.serper.dev/search',
        headers={'X-API-KEY': os.getenv('SERPER_API_KEY')},
        json={'q': query, 'gl': 'fr', 'hl': 'fr'},
        timeout=30,
    )
    response.raise_for_status()

    items = []
    for item in response.json().get('organic') or []:
        items.append(GoogleApiResult(
            title=item['title'],
            link=item['link'],
            display_link=urlparse(item['link']).netloc,
            snippet=item.get('snippet'),
        ))

    return items


if __name__ == '__main__':
    from dotenv import load_dotenv
    load_dotenv()
    for result in get_google_search_results("paroisse Sommières 30"):
        print(result)
