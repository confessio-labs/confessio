from datetime import time
from uuid import UUID

from django.contrib.gis.geos import Point
from django.template.defaulttags import register
from django.template.loader import render_to_string

from attaching.models import FileNote, TextNote
from attaching.public_service import attaching_get_file_note_public_url, \
    attaching_get_new_file_note_moderation, attaching_get_new_text_note_moderation
from crawling.utils.url_utils import get_forbiddable_path
from front.services.card.church_color_service import get_color_of_nullable_church
from front.services.search.map_service import (get_map_with_single_location,
                                               get_map_with_multiple_locations,
                                               get_map_with_alternative_locations)
from front.utils.web_utils import is_staff_user
from registry.models import Parish, Church, Website, ModerationMixin
from registry.models.base_moderation_models import ModerationStatus
from scheduling.models.pruning_models import Pruning
from scheduling.utils.list_utils import group_consecutive_indices


@register.simple_tag
def display_website(website: Website):
    return render_to_string('displays/website_display.html', {'website': website})


@register.simple_tag
def display_parish(parish: Parish):
    return render_to_string('displays/parish_display.html', {'parish': parish})


@register.simple_tag
def display_church(church: Church, with_map=True):
    return render_to_string('displays/church_display.html', {
        'church': church,
        'with_map': with_map,
    })


@register.simple_tag
def display_hour(t: time):
    m = f'{t.minute:02}' if t.minute else ''
    return f'{t.hour}h{m}'


@register.simple_tag
def display_bool(v: bool):
    return render_to_string('displays/bool_display.html', {'v': v})


@register.simple_tag
def display_location(location: Point):
    folimum_map = get_map_with_single_location(location)
    map_html = folimum_map._repr_html_()

    return render_to_string('displays/location_display.html', {'map_html': map_html})


@register.simple_tag
def display_churches_location(churches: list[Church]):
    folimum_map = get_map_with_multiple_locations(churches)
    if folimum_map:
        map_html = folimum_map._repr_html_()
    else:
        map_html = '<div>No churches to display</div>'

    return render_to_string('displays/location_display.html', {'map_html': map_html})


@register.simple_tag
def display_similar_churches_location(church: Church, sorted_similar_churches: list[Church]):
    folimum_map = get_map_with_alternative_locations(church, sorted_similar_churches)
    map_html = folimum_map._repr_html_()

    return render_to_string('displays/location_display.html', {'map_html': map_html})


@register.simple_tag
def display_expandable_pruning(pruning: Pruning):
    lines = pruning.extracted_html.split('<br>\n')
    consecutive_indices = group_consecutive_indices(len(lines), pruning.get_pruned_indices())

    spans = []
    for is_displayed, indices in consecutive_indices:
        span_lines = lines[min(indices):max(indices) + 1]
        spans.append({
            'html': '<br>'.join(span_lines),
            'is_displayed': is_displayed
        })

    return render_to_string('displays/expandable_pruning_display.html', {
        'spans': spans,
    })


@register.simple_tag
def display_church_color(church: Church, is_church_explicitly_other: bool,
                         church_color_by_uuid: dict[UUID, str]) -> str:
    color = get_color_of_nullable_church(church, church_color_by_uuid, is_church_explicitly_other)

    return (render_to_string('displays/color_display.html', {
        'color': color,
    }))


@register.simple_tag
def display_other_church_icon(is_church_explicitly_other: bool) -> str:
    return '⚠️' if is_church_explicitly_other else '❔'


@register.filter
def file_note_url(file_note: FileNote) -> str:
    return attaching_get_file_note_public_url(file_note)


@register.simple_tag
def display_file_note(file_note: FileNote, request, show_moderation: bool = True) -> str:
    # only staff sees the link, so only staff pays for the query. It is turned off on the
    # moderation card itself, where the link would point back to the page being displayed.
    show_moderation = show_moderation and is_staff_user(request)

    return render_to_string('displays/file_note_display.html', {
        'file_note': file_note,
        'file_note_url': attaching_get_file_note_public_url(file_note),
        'file_note_moderation': attaching_get_new_file_note_moderation(file_note)
        if show_moderation else None,
        'request': request,
    })


@register.simple_tag
def display_text_note(text_note: TextNote, request, show_moderation: bool = True) -> str:
    show_moderation = show_moderation and is_staff_user(request)

    return render_to_string('displays/text_note_display.html', {
        'text_note': text_note,
        'text_note_moderation': attaching_get_new_text_note_moderation(text_note)
        if show_moderation else None,
        'request': request,
    })


@register.simple_tag
def display_forbid_page_button(url: str, website: Website, request) -> str:
    if not is_staff_user(request):
        return ''

    path = get_forbiddable_path(url, website.home_url)
    if path is None:
        return ''

    return render_to_string('displays/forbid_page_button_display.html', {
        'url': url,
        'path': path,
        'website': website,
    }, request=request)


@register.simple_tag
def display_moderation_status_emoji(moderation: ModerationMixin):
    return '✅' if moderation.status == ModerationStatus.VALIDATED else '⚠️'


@register.simple_tag
def display_status_badge(status: str) -> str:
    return render_to_string(
        'displays/status_badge_display.html', {'status': status}
    )
