from django.apps import AppConfig


class CrawlingConfig(AppConfig):
    name = "crawling"

    def ready(self):
        import crawling.signals  # noqa
