from crawling.models import WebsiteForbiddenPath
from crawling.utils.url_utils import get_forbiddable_path
from registry.models import Website


def forbid_page(website: Website, url: str) -> bool:
    path = get_forbiddable_path(url, website.home_url)
    if path is None:
        return False

    WebsiteForbiddenPath.objects.get_or_create(website=website, path=path)
    return True
