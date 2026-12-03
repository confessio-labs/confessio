import re
import warnings

from bs4 import MarkupResemblesLocatorWarning, BeautifulSoup


def split_lines(refined_content: str) -> list[str]:
    return refined_content.split('<br>\n')


def stringify_html(html: str) -> str:
    # https://stackoverflow.com/a/41496131
    warnings.filterwarnings("ignore", category=MarkupResemblesLocatorWarning)

    return remove_spaces(BeautifulSoup(html, 'html.parser').text)


def remove_spaces(text: str):
    text = re.sub(r'^\s*', '', text)
    text = re.sub(r'( )+', r' ', text)
    text = re.sub(r'\n ', r'\n', text)
    text = re.sub(r' \n', r'\n', text)
    text = re.sub(r'(\n)+', r'\n', text)
    text = re.sub(r'\s*$', '', text)
    text = text.strip()

    return text


STRUCTURE_TAGS = {'table', 'thead', 'tbody', 'tfoot', 'tr', 'th', 'td', 'ul', 'ol', 'li', 'a'}


def compact_html_line(line: str) -> str:
    if '<' not in line:
        return line

    warnings.filterwarnings("ignore", category=MarkupResemblesLocatorWarning)
    soup = BeautifulSoup(line, 'html.parser')
    for tag in soup.find_all(True):
        if tag.name not in STRUCTURE_TAGS:
            # same spacing as refine_content, which flattens spans with get_text(' ')
            tag.insert_before(' ')
            tag.insert_after(' ')
            tag.unwrap()

    compacted = re.sub(r'\s+', ' ', str(soup))
    structure_tags = '|'.join(sorted(STRUCTURE_TAGS - {'a'}))
    compacted = re.sub(rf'\s*(</?(?:{structure_tags})(?:\s[^>]*)?>)\s*', r'\1', compacted)

    return compacted.strip()


def replace_link_by_their_content(html: str) -> str:
    soup = BeautifulSoup(html, 'html.parser')
    for a in soup.find_all('a'):
        if a.string:
            a.replace_with(a.string)
        else:
            a.decompose()  # Remove the link if it has no text
    return str(soup)


def get_text_if_not_table(html: str) -> str | None:
    element = BeautifulSoup(html, 'html.parser')
    if element.name in ['table']:
        return None

    return element.text
