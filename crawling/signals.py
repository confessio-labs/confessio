from django.db import transaction
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver

from crawling.models import WebsiteForbiddenPath
from crawling.tasks import worker_crawl_website
from registry.models import Website


@receiver(post_save, sender=WebsiteForbiddenPath)
def website_forbidden_path_post_save(sender, instance, **kwargs):
    recrawl_on_commit(instance)


@receiver(post_delete, sender=WebsiteForbiddenPath)
def website_forbidden_path_post_delete(sender, instance, origin, **kwargs):
    if isinstance(origin, Website):
        return

    recrawl_on_commit(instance)


def recrawl_on_commit(forbidden_path: WebsiteForbiddenPath):
    website_uuid = str(forbidden_path.website_id)
    transaction.on_commit(lambda: worker_crawl_website(website_uuid, None))
