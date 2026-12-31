import os
from urllib.parse import urlencode, urlparse

import requests
from pydantic import BaseModel


class GoogleApiResult(BaseModel):
    title: str
    link: str
    display_link: str
    snippet: str | None


def get_google_search_results(query: str) -> list[GoogleApiResult]:
    # Bright Data asks for q to be the first query parameter
    search_url = 'https://www.google.com/search?' + urlencode(
        {'q': query, 'hl': 'fr', 'gl': 'fr'})

    response = requests.post(
        'https://api.brightdata.com/request',
        headers={'Authorization': f'Bearer {os.getenv("BRIGHTDATA_API_KEY")}'},
        json={
            'zone': os.getenv('BRIGHTDATA_SERP_ZONE'),
            'url': search_url,
            'format': 'raw',
            'data_format': 'parsed_light',
        },
        timeout=60,
    )
    response.raise_for_status()

    items = []
    for item in response.json().get('organic') or []:
        if not item.get('link') or not item.get('title'):
            continue
        items.append(GoogleApiResult(
            title=item['title'],
            link=item['link'],
            display_link=urlparse(item['link']).netloc,
            snippet=item.get('description'),
        ))

    return items


if __name__ == '__main__':
    from dotenv import load_dotenv
    load_dotenv()
    print(get_google_search_results("paroisse Sommières 30"))
