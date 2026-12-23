import unittest
from datetime import datetime, timedelta, timezone

from crawling.workflows.crawl.download_and_search_urls import select_recent_pdfs

NOW = datetime(2026, 12, 23, tzinfo=timezone.utc)


class TestSelectRecentPdfs(unittest.TestCase):
    @staticmethod
    def get_fixtures():
        return [
            ({}, []),
            ({'undated': None, 'fresh': 1}, ['fresh']),
            ({'limit': 45, 'too_old': 46}, ['limit']),
            ({'c': 21, 'a': 7, 'b': 14}, ['a', 'b', 'c']),
            ({str(age): age for age in range(7, 0, -1)}, ['1', '2', '3', '4', '5']),
        ]

    def test_select_recent_pdfs(self):
        for age_by_url, expected in self.get_fixtures():
            with self.subTest(age_by_url=age_by_url):
                last_modified_by_url = {
                    url: None if age is None else NOW - timedelta(days=age)
                    for url, age in age_by_url.items()}
                self.assertEqual(expected, select_recent_pdfs(last_modified_by_url, NOW))


if __name__ == '__main__':
    unittest.main()
