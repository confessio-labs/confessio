import re
import string

from bs4 import BeautifulSoup, NavigableString, Comment, ProcessingInstruction, \
    PageElement, Tag

from crawling.utils.string_utils import is_below_byte_limit, remove_unsafe_chars
from crawling.workflows.refine.detect_calendar import is_calendar_item
from scheduling.utils.html_utils import remove_spaces, stringify_html


###################
# REMOVING THINGS #
###################

def remove_img(soup: BeautifulSoup):
    for s in soup.select('img'):
        s.extract()

    for s in soup.select('svg'):
        s.extract()

    return soup


def remove_script(soup: BeautifulSoup):
    for s in soup.select('script'):
        s.extract()

    for s in soup.select('style'):
        s.extract()

    return soup


##################
# TABLE CLEANING #
##################

def is_table(element):
    if element.name in [
        'table',
    ]:
        if 'mailpoet' in element.prettify():
            # mailpoet is a newsletter framework that uses <table> for its structure
            # https://www.paroissesferreoletozanam.fr/?mailpoet_router=&endpoint=view_in_browser&action=view&data=WzExMSwiMmZkYjYyM2UzZTUwIiwwLDAsMTY3LDFd
            return False

        if not is_below_byte_limit(clean_text(element.text)):
            # Table content is too long, we split it
            return False

        return True

    return False


def clean_tag(tag: Tag):
    # Make a copy of children to avoid modifying list while iterating
    children = list(tag.children)

    for child in children:
        if isinstance(child, Tag):
            clean_tag(child)

    # Rule 1: Remove tags that are empty (no children and no text)
    if tag.name not in ['br', 'tr', 'th', 'td']\
            and all(isinstance(c, str) and not c.strip() for c in tag.contents):
        tag.decompose()
        return

    # Rule 1bis: Remove tables that are empty (no text)
    if tag.name == 'table' and tag.get_text(' ').strip() == '':
        tag.decompose()

    # Rule 2: If a tag has a single child and it's a tag of the same name
    # -> replace the parent with the child
    children_tags = [c for c in tag.contents if isinstance(c, Tag)]
    if len(children_tags) == 1 and all(isinstance(c, Tag) or (isinstance(c, str) and not c.strip())
                                       for c in tag.contents):
        child = children_tags[0]
        if tag.name == child.name:
            tag.replace_with(child)


def clear_formatting(element: PageElement):
    if element.name in ['font', 'strong', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'button']:
        element.name = 'span'

    if hasattr(element, 'attrs'):
        attrs = dict(element.attrs)
        for attr in attrs:
            if attr in [
                'id', 'class', 'style', 'href', 'width', 'border', 'onclick', 'target',
                'role', 'tabindex', 'itemscope', 'itemtype', 'itemprop', 'content'
            ] or attr.startswith('data-') or attr.startswith('aria-'):
                del element.attrs[attr]


def clear_table_formatting(element: BeautifulSoup):
    clear_formatting(element)

    for el in element.descendants:
        clear_formatting(el)


def prettify_html(soup: BeautifulSoup):
    prettified_html = soup.prettify()
    return prettified_html.replace('&amp;amp;', '&amp;')  # Weird bug


def rec_prettify(element: BeautifulSoup):
    last_prettified_html = None
    prettified_html = prettify_html(element)

    max_iterations = 100

    while last_prettified_html is None or prettified_html != last_prettified_html:
        prettified_bs4 = BeautifulSoup(prettified_html, 'html.parser')
        last_prettified_html = prettified_html
        prettified_html = prettify_html(prettified_bs4)

        max_iterations -= 1
        if max_iterations <= 0:
            print('too many prettify')
            print(f'{element.prettify()=}')
            print(f'{last_prettified_html=}')
            print(f'{prettified_html=}')
            raise ValueError('too many prettify')

    return prettified_html


TABLE_TAGS = ['table', 'thead', 'tbody', 'tfoot', 'tr']
TABLE_STRUCTURE_TAGS = TABLE_TAGS + ['th', 'td', 'ul', 'ol', 'li', 'a', 'br']


def compact_table(soup: BeautifulSoup):
    for tag in soup.find_all(True):
        if tag.name not in TABLE_STRUCTURE_TAGS:
            # same spacing as spans flattened with get_text(' ') in build_text
            tag.insert_before(' ')
            tag.insert_after(' ')
            tag.unwrap()
    soup.smooth()

    for text in soup.find_all(string=True):
        if type(text) is NavigableString:
            text.replace_with(re.sub(r'\s+', ' ', text))


def refine_table_or_calendar(soup: BeautifulSoup):
    clear_table_formatting(soup)
    clean_tag(soup)
    # Calendar widgets repeat each event in tooltips: their markup can be several times their
    # text, too long for the parsing LLM while the text alone passes line_is_suitable.
    # Only tables are compacted: a calendar made of divs would lose its structure.
    if soup.name in TABLE_TAGS and not is_below_byte_limit(str(soup)):
        compact_table(soup)
    return rec_prettify(soup)


##################
# TEXT CLEANING #
##################


def clear_link_formatting(element: BeautifulSoup):
    # remove all attributes except "href"
    attrs = dict(element.attrs)
    for attr in attrs:
        if attr not in ['href']:
            del element.attrs[attr]

    # keeping only text as html
    element.string = ' '.join(element.stripped_strings)


def flatten_string(text: str):
    text = re.sub(r'^\s*', '', text)
    text = re.sub(r'\s+', ' ', text)
    text = re.sub(r'\s*$', '', text)

    return text


def clean_text(text: str):
    text = remove_unsafe_chars(text)
    text = text.replace("", "")
    text = text.replace('\u200b', '')
    text = text.replace('\u00A0', ' ')  # replace non-breaking space by space
    text = remove_spaces(text)
    # TODO remove this hack by not adding space between two spans
    text = re.sub('o nfession', 'onfession', text)
    # text = re.sub('’', "'", text)
    text = text.strip()

    return text


def contains_char_or_digits(text):
    # If text contains character NUL, it's a good hint that this line is not proper text
    if '\x00' in text:
        return False

    char_or_digits = set(string.ascii_letters + string.digits)
    for t in stringify_html(text):
        if t in char_or_digits:
            return True
    return False


def line_is_suitable(text: str):
    return contains_char_or_digits(text) and is_below_byte_limit(stringify_html(text))


def clean_paragraph(text: str):
    text = remove_unsafe_chars(text)
    text = re.sub(r'<br> ', r'<br>', text)
    text = re.sub(r' <br>', r'<br>', text)
    text = re.sub(r'<br>\n +', r'<br>\n', text)
    text = re.sub(r'(<br>\n)+', r'<br>\n', text)
    text = re.sub(r'\n<br>', r'<br>', text)
    text = re.sub(r'^<br>(\n)?', '', text)
    text = re.sub(r'<br>(\n)?$', '', text)
    text = re.sub(r'(\n)+$', '', text)

    # Remove non suitable lines
    text = '<br>\n'.join(filter(line_is_suitable, text.split('<br>\n')))

    return text


###################
# CONVERT TO TEXT #
###################

def is_html_element(element) -> bool:
    return element.name is not None


def is_link(element):
    if element.name != 'a':
        return False

    if len(list(filter(is_html_element, element.contents))) > 1:
        return False

    return True


def is_span(element):
    return element.name in [
        'span',
        'em',
        'strong',
        'u',
        'sup',
        'b',
    ]


def is_text(element):
    return isinstance(element, NavigableString) and not is_comment(element)


def is_br(element):
    return element.name == 'br' and not element.get_text(' ')


def is_comment(element):
    return isinstance(element, Comment) or isinstance(element, ProcessingInstruction)


def get_element_and_text(element):
    return element.contents


def build_text(soup: BeautifulSoup) -> tuple[str, int]:
    if is_table(soup):
        return refine_table_or_calendar(soup), 0

    result_line = ''
    current_line = ''
    total_calendar_items = 0
    for element in get_element_and_text(soup):
        if is_span(element):
            cleaned_text = clean_text(element.get_text(' '))
            if not cleaned_text:
                continue

            current_line = current_line + (' ' if current_line else '') + cleaned_text
        elif is_text(element):
            cleaned_text = clean_text(str(element))
            if not cleaned_text:
                continue

            current_line = current_line + (' ' if current_line else '') + cleaned_text
        elif is_br(element):
            if current_line:
                result_line = result_line + ('<br>\n' if result_line else '') + current_line
                total_calendar_items += int(is_calendar_item(current_line))
                current_line = ''
        elif is_comment(element):
            continue
        elif is_link(element):
            clear_link_formatting(element)
            cleaned_text = flatten_string(element.prettify())
            if not cleaned_text:
                continue

            current_line = current_line + (' ' if current_line else '') + cleaned_text
        else:
            text, nb_calendar_items = build_text(element)
            if text:
                if current_line:
                    result_line = result_line + ('<br>\n' if result_line else '') + current_line
                    total_calendar_items += int(is_calendar_item(current_line))
                    current_line = ''
                result_line = result_line + ('<br>\n' if result_line else '') + text
                total_calendar_items += nb_calendar_items

    if current_line:
        result_line = result_line + ('<br>\n' if result_line else '') + current_line
        total_calendar_items += int(is_calendar_item(current_line))

    if total_calendar_items > 1:
        calendar_html = refine_table_or_calendar(soup)
        # We check that keeping calendar html does not make the line too long
        if clean_paragraph(calendar_html):
            return calendar_html, 0

    return result_line, total_calendar_items


##############
# HTML FIXER #
##############

def fix_html(soup: BeautifulSoup) -> BeautifulSoup:
    try:
        # This is hack to handle broken html
        pretty_content = soup.prettify()
        # Remove multiple consecutive spaces
        pretty_content = re.sub(r'\n\s*', ' ', pretty_content)
        return BeautifulSoup(pretty_content, 'html.parser')
    except RecursionError:
        return soup


########
# MAIN #
########

def refine_confession_content(content_html: str) -> str | None:
    if content_html is None:
        return None

    try:
        soup = BeautifulSoup(content_html, 'html.parser')
    except Exception as e:
        print(e)
        return None

    soup = fix_html(soup)

    soup = remove_img(soup)
    soup = remove_script(soup)

    text, _ = build_text(soup)

    text = clean_paragraph(text)

    return text
