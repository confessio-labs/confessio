import os
import unittest

from bs4 import BeautifulSoup

from scheduling.utils.html_utils import compact_html_line


def get_spaced_text(html: str) -> str:
    return ' '.join(BeautifulSoup(html, 'html.parser').get_text(' ').split())


class CompactHtmlLineTests(unittest.TestCase):
    def test_compact_html_line(self):
        line = ('<tr><td><div><span>3</span><ul><li><span>Adoration &amp; Confessions</span>'
                '<div><div><span>Adoration &amp; Confessions</span></div>'
                '<div>Début :<span>8 h 00 min</span></div></div></li></ul>'
                '<span><b>•</b></span></div></td><td title="Vue Jour">4</td></tr>')
        expected = ('<tr><td>3<ul><li>Adoration &amp; Confessions Adoration &amp; Confessions '
                    'Début : 8 h 00 min</li></ul>•</td><td title="Vue Jour">4</td></tr>')

        self.assertEqual(expected, compact_html_line(line))

    def test_line_without_tag_is_unchanged(self):
        line = '[Chers paroissiens, voici les annonces pour cette semaine : lundi 16...]'

        self.assertEqual(line, compact_html_line(line))

    def test_link_is_kept(self):
        line = '<span><a href="https://example.org/agenda">Agenda</a></span> de la paroisse'

        self.assertEqual('<a href="https://example.org/agenda">Agenda</a> de la paroisse',
                         compact_html_line(line))

    def test_calendar_row_keeps_its_text(self):
        tests_dir = os.path.dirname(os.path.realpath(__file__))
        with open(f'{tests_dir}/fixtures/compact_html/saint_charles_calendar_row.html') as f:
            line = f.read().strip()

        compacted = compact_html_line(line)

        self.assertEqual(get_spaced_text(line), get_spaced_text(compacted))
        self.assertEqual(line.count('<td>'), compacted.count('<td>'))
        self.assertEqual(line.count('<li>'), compacted.count('<li>'))
        self.assertNotIn('<div>', compacted)
        self.assertNotIn('<span>', compacted)
        self.assertLess(len(compacted), len(line) / 2)


if __name__ == '__main__':
    unittest.main()
