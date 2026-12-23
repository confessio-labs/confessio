import json
import os
import unittest
from unittest.mock import patch

from crawling.workflows.crawl.extract_links import might_be_confession_link, \
    parse_content_links
from crawling.workflows.download.download_content import get_domain


class TestExtractLinks(unittest.TestCase):
    @staticmethod
    def parse_content_links_fixtures():
        return [
            ('https://www.eglise-saintgermaindespres.fr/', 'st-germain-des-pres', []),
            ('https://paroissesaintbruno.pagesperso-orange.fr/', 'st-bruno-des-chartreux', []),
            ('https://saintleusaintgilles.fr/', 'st-leu-st-gilles', []),
            ('http://paroisse.ndchoisille.free.fr/', 'ndchoisille', []),
            ('https://paroisses-pays-auray.fr', 'auray', ['/pluvigner', '/accueil-plougoumelen']),
            ('https://paroisses-pays-auray.fr/pluvigner', 'pluvigner',
             ['', '/accueil-plougoumelen']),
            ('https://paroissestgilles-dunkerque.fr', 'st-gilles-dunkerque', []),
        ]

    # Links with a past year in their name are ignored: the fixtures would break next year
    @patch('crawling.workflows.crawl.extract_links.get_current_year', return_value=2026)
    def test_parse_content_links(self, _):
        tests_dir = os.path.dirname(os.path.realpath(__file__))
        for home_url, file_name, forbidden_outer_paths in self.parse_content_links_fixtures():
            with self.subTest():
                with open(f'{tests_dir}/fixtures/urls/{file_name}.html') as f:
                    lines = f.readlines()
                with open(f'{tests_dir}/fixtures/urls/{file_name}.json') as f:
                    expected_links = json.load(f)
                content = ''.join(lines)
                links = parse_content_links(content, home_url, {get_domain(home_url)},
                                            set(forbidden_outer_paths), {}, set())
                # print(json.dumps(list(links), indent=2))
                self.assertSetEqual(set(links), set(expected_links), f'Failed for {file_name}')

    @staticmethod
    def get_confession_link_fixtures():
        return [
            (('/actualites/publications/', 'Publications'), True),
            (('/ete-partage-et-generosite/', 'Publication suivante : L’été'), False),
            (('/page-12/', 'Horaires'), True),
        ]

    def test_might_be_confession_link(self):
        for (path, text), expected in self.get_confession_link_fixtures():
            with self.subTest(path=path, text=text):
                self.assertEqual(expected, might_be_confession_link(path, text))


if __name__ == '__main__':
    unittest.main()
