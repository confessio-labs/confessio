from core.services.background_task_service import TaskStatus
from crawling.services.crawling_progress_service import get_crawling_status_by_website_uuid
from crawling.services.forbidden_path_service import forbid_page
from crawling.tasks import worker_crawl_website
from registry.models import Website


def crawling_crawl_website(website: Website):
    worker_crawl_website(str(website.uuid), None)


def crawling_forbid_page(website: Website, url: str) -> bool:
    return forbid_page(website, url)


def crawling_get_crawling_status_by_website_uuid(website_uuids: set[str]
                                                 ) -> dict[str, TaskStatus]:
    return get_crawling_status_by_website_uuid(website_uuids)


def crawling_get_content_from_url(url: str) -> tuple[str, bytes | None] | None:
    """Fetch a page's text (and optional PDF bytes). Returns None on timeout / 4xx / 5xx."""
    from crawling.workflows.download.download_content import get_content_from_url
    return get_content_from_url(url)
