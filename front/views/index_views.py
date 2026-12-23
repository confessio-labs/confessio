import dataclasses
import json
import math
from datetime import date

from django.core.exceptions import ValidationError
from django.http import HttpResponseNotFound, JsonResponse, HttpResponseBadRequest, HttpResponse, \
    HttpResponseForbidden
from django.shortcuts import render, redirect
from django.urls import reverse
from django.utils.translation import gettext
from django.views.decorators.http import require_POST

from attaching.public_model import NoteTtl
from attaching.public_service import attaching_upload_file_note, \
    attaching_recognize_and_extract_file_note, attaching_find_error_in_document_to_upload, \
    attaching_add_text_note, attaching_extract_text_note, \
    attaching_find_error_in_text_note_content
from attaching.models import TextNote
from crawling.public_service import crawling_forbid_page
from fetching.models import OClocherOrganization
from front.models import Issue
from front.services.card.report_service import get_count_and_label, new_report, NewReportError, \
    solve_issue, unsolve_issue, convert_issue_to_text_note, convert_text_note_to_issue, \
    get_censorable_report, censor_report, uncensor_report
from front.services.card.report_thread_service import get_report_threads, \
    get_moderations_by_thread_uuid
from front.services.card.scraping_url_service import get_scraping_parsing_urls
from front.services.card.sources_service import get_website_parsings_and_prunings, get_empty_sources
from front.services.card.website_events_service import get_website_events
from front.services.card.website_moderations_service import get_all_website_moderations
from front.services.card.website_schedules_service import get_website_schedules
from front.services.search.autocomplete_service import get_aggregated_response
from front.services.search.filter_service import get_filter_days
from front.services.search.map_service import prepare_map, get_center, get_cities_label
from front.services.search.search_service import TimeFilter, get_churches_in_box, \
    get_churches_by_website, get_churches_around, get_churches_by_diocese, \
    fetch_events, DEFAULT_SEARCH_BOX, SearchResult, get_box_center
from front.services.search.stat_service import new_search_hit
from front.utils.web_utils import clean_email, find_error_in_email, find_error_in_js_check, \
    redirect_with_url_params, is_staff_user
from registry.models import Website, Diocese, Church, City
from registry.models.base_moderation_models import ModerationStatus
from registry.utils.string_utils import lower_first, city_and_prefix
from scheduling.public_service import scheduling_get_indexed_scheduling, \
    scheduling_get_scheduling_sources, scheduling_get_scheduling_primary_sources
from scheduling.utils.date_utils import get_current_day, get_current_year


def render_map(request, center,
               search_result: SearchResult,
               h1_title: str,
               meta_title: str, display_sub_title: bool,
               bounds, is_around_me: bool, time_filter: TimeFilter,
               page_website: Website | None, success_message: str | None,
               welcome_message: str | None, display_quick_search_cities: bool):
    upload_success = extract_bool('upload_success', request)
    text_note_success = extract_bool('text_note_success', request)
    forbid_page_success = extract_bool('forbid_page_success', request)
    upload_error_message = request.GET.get('upload_error_message', None)
    if success_message is None and upload_success:
        success_message = "L'image a été chargée avec succès ! " \
                          "Elle sera analysée dans les deux minutes."
    if success_message is None and text_note_success:
        success_message = "Le texte a été ajouté avec succès ! " \
                          "Il sera analysé dans les deux minutes."
    if success_message is None and forbid_page_success:
        success_message = "La page a été interdite, un nouveau crawl du site est lancé."

    # We get all websites and their churches
    websites_by_uuid = {}
    website_churches = {}
    for church in search_result.churches:
        websites_by_uuid[church.parish.website.uuid] = church.parish.website
        website_churches.setdefault(church.parish.website.uuid, []).append(church)
    websites = list(websites_by_uuid.values())

    website_city_label = {}
    church_uuids_json_by_website = {}
    for website_uuid, churches_list in website_churches.items():
        website_city_label[website_uuid] = get_cities_label(churches_list)
        church_uuids_json_by_website[website_uuid] = \
            json.dumps([str(church.uuid) for church in churches_list])

    index_events_by_website = {}
    for index_event in search_result.index_events:
        index_events_by_website.setdefault(index_event.church.parish.website.uuid, [])\
            .append(index_event)

    events_by_website = {}
    for website in websites:
        events_by_website[website.uuid] = get_website_events(
            index_events_by_website.get(website.uuid, []),
            search_result.events_truncated_by_website_uuid[website.uuid],
            time_filter.day_filter is not None
        )

    # We prepare the map
    folium_map, church_marker_names_json_by_website = prepare_map(
        center, search_result.churches, bounds, events_by_website, is_around_me)

    # Get HTML Representation of Map Object
    map_html = folium_map._repr_html_()

    # Hack 1: we add an id to iframe of map since we need to get the element in javascript
    # Hack 2: we add the name of the map js object as attribute since we will need to retrieve it
    map_html = map_html.replace(
        '<iframe srcdoc=',
        f'<iframe id="map-iframe" data-map-name="{folium_map.get_name()}" srcdoc='
    )

    # Hack 3: we add a class to force map to be a squared on mobile in CSS
    map_html = map_html.replace(
        '<div style="position:relative;width:100%;height:0;padding-bottom:60%;">',
        '<div class="map-container">'
    )

    # Hack 4: add border radius to map
    text_to_find = ('style="position:absolute;width:100%;height:100%;left:0;top:0;'
                    'border:none !important;')
    map_html = map_html.replace(text_to_find, text_to_find + 'border-radius:1em;')

    # Count reports for each website
    website_reports_count = {}
    for website in websites:
        website_reports_count[website.uuid] = get_count_and_label(website)

    # moderations (for admin)
    scheduling_moderation_by_website = {}
    crawling_moderation_by_website = {}
    validated_schedules_moderation_by_website = {}
    pending_scheduling_by_website = {}
    pending_crawling_by_website = {}
    pending_image_by_website = {}
    if request.user.is_authenticated and request.user.has_perm("scheduling.change_sentence"):
        scheduling_moderation_by_website, crawling_moderation_by_website, \
            validated_schedules_moderation_by_website, pending_scheduling_by_website, \
            pending_crawling_by_website, pending_image_by_website = \
            get_all_website_moderations(websites)

    hidden_inputs = {}
    for key in request.GET:
        if key not in ['dateFilter', 'hourMin', 'hourMax']:
            hidden_inputs[key] = request.GET[key]

    if request.resolver_match.url_name != 'index' and upload_success is None \
            and text_note_success is None:
        new_search_hit(request, len(websites))

    latitude, longitude = center

    report_threads = get_report_threads(page_website, include_censored=is_staff_user(request)) \
        if page_website else None
    # only staff sees the badge, so only staff pays for the query
    head_moderations_by_thread_uuid, comment_moderations_by_thread_uuid = {}, {}
    if report_threads and is_staff_user(request):
        head_moderations_by_thread_uuid, comment_moderations_by_thread_uuid = \
            get_moderations_by_thread_uuid(report_threads)
    pending_moderation_thread_uuids = {
        thread_uuid
        for moderations_by_thread_uuid in (head_moderations_by_thread_uuid,
                                           comment_moderations_by_thread_uuid)
        for thread_uuid, moderations in moderations_by_thread_uuid.items()
        if any(m.status != ModerationStatus.VALIDATED for m in moderations)
    }

    return render(request, 'pages/index.html', {
        'h1_title': h1_title,
        'meta_title': meta_title,
        'display_sub_title': display_sub_title,
        'latitude': latitude,
        'longitude': longitude,
        'map_html': map_html,
        'church_marker_names_json_by_website': church_marker_names_json_by_website,
        'church_uuids_json_by_website': church_uuids_json_by_website,
        'websites': websites,
        'events_by_website': events_by_website,
        'website_city_label': website_city_label,
        'too_many_results': search_result.too_many_results,
        'welcome_message': welcome_message,
        'display_quick_search_cities': display_quick_search_cities,
        'website_reports_count': website_reports_count,
        'current_day': get_current_day(),
        'current_year': str(get_current_year()),
        'filter_days': get_filter_days(time_filter.day_filter),
        'date_filter_value': time_filter.day_filter.isoformat() if time_filter.day_filter else '',
        'hour_min': time_filter.hour_min or '',
        'hour_max': time_filter.hour_max or '',
        'action_path': request.path,
        'noindex': request.resolver_match.url_name == 'index',
        'hidden_inputs': hidden_inputs,
        'page_website': page_website,
        'success_message': success_message,
        'report_threads': report_threads,
        'head_moderations_by_thread_uuid': head_moderations_by_thread_uuid,
        'comment_moderations_by_thread_uuid': comment_moderations_by_thread_uuid,
        'pending_moderation_thread_uuids': pending_moderation_thread_uuids,
        'upload_error_message': upload_error_message,
        'scheduling_moderation_by_website': scheduling_moderation_by_website,
        'crawling_moderation_by_website': crawling_moderation_by_website,
        'validated_schedules_moderation_by_website': validated_schedules_moderation_by_website,
        'pending_scheduling_by_website': pending_scheduling_by_website,
        'pending_crawling_by_website': pending_crawling_by_website,
        'pending_image_by_website': pending_image_by_website,
    })


def extract_float(key: str, request) -> float | None:
    value = request.GET.get(key, '')
    try:
        number = float(value)
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def extract_int(key: str, request, default: int) -> int | None:
    value = request.GET.get(key, '')
    try:
        val = int(value)
        if val == default:
            return None
        return val
    except ValueError:
        return None


def extract_day_filter(request) -> date | None:
    date_filter = request.GET.get('dateFilter', '')
    if date_filter and date_filter != 'any':
        try:
            return date.fromisoformat(date_filter)
        except ValueError:
            pass

    return None


def extract_bool(key: str, request) -> bool | None:
    value = request.GET.get(key, '')
    if value.lower() == 'true':
        return True
    elif value.lower() == 'false':
        return False
    else:
        return None


def extract_temporal_filters(request) -> TimeFilter:
    return TimeFilter(
        day_filter=extract_day_filter(request),
        hour_min=extract_int('hourMin', request, 0),
        hour_max=extract_int('hourMax', request, 24 * 60 - 1),
        legacy_search=True,
    )


def home(request):
    # In production, `/` is served by the Next.js front via the reverse proxy;
    # this redirect is the dev/fallback behaviour.
    return redirect('index')


def index(request, diocese_slug=None, city_slug: str = None, website_uuid: str = None,
          is_around_me: bool = False):
    min_lat = extract_float('minLat', request)
    min_lng = extract_float('minLng', request)
    max_lat = extract_float('maxLat', request)
    max_lng = extract_float('maxLng', request)
    time_filter = extract_temporal_filters(request)

    website = None
    success_message = None

    h1_title = gettext("confessioTitle")
    meta_title = gettext("confessioPageTitle")
    welcome_message = None
    display_quick_search_cities = False

    if min_lat and min_lng and max_lat and max_lng:
        bounds = (min_lat, max_lat, min_lng, max_lng)
        box_center = get_box_center(min_lat, min_lng, max_lat, max_lng)
        center = [box_center.y, box_center.x]
        search_result = get_churches_in_box(min_lat, min_lng, max_lat, max_lng, time_filter)

        display_sub_title = False
    elif website_uuid:
        try:
            website = Website.objects.get(uuid=website_uuid, is_active=True)
        except (ValidationError, Website.DoesNotExist):
            return HttpResponseNotFound("Website does not exist with this uuid")

        if request.method == "POST":
            try:
                success_message = new_report(request, website)
            except NewReportError as e:
                return HttpResponse(e.message, status=e.status)

        search_result = get_churches_by_website(website,
                                                time_filter.model_copy(update={'limit': 80}))

        if len(search_result.churches) == 0:
            website_churches = [church for p in website.parishes.all()
                                for church in p.churches.all()]
            if len(website_churches) == 0:
                return HttpResponseNotFound("No church found for this website")

            center = get_center(website_churches)
        else:
            center = get_center(search_result.churches)
        bounds = None

        h1_title = f'{website.name}'
        meta_title = f"{h1_title} | {gettext('confessioTitle')}"
        display_sub_title = False
    elif city_slug:
        try:
            city = City.objects.get(slug=city_slug)
        except City.DoesNotExist:
            return HttpResponseNotFound("City not found")

        center = [city.location.y, city.location.x]
        search_result = get_churches_around(center, time_filter)
        search_result.too_many_results = False
        bounds = None

        h1_title = f'Se confesser {city_and_prefix(city.name)}'
        meta_title = f"{h1_title} | {gettext('confessioTitle')}"
        display_sub_title = False
    elif diocese_slug:
        try:
            diocese = Diocese.objects.get(slug=diocese_slug)
        except Diocese.DoesNotExist:
            return HttpResponseNotFound("Diocese not found")

        search_result = get_churches_by_diocese(diocese, time_filter)
        if len(search_result.churches) == 0:
            diocese_churches = [church for p in diocese.parishes.all()
                                for church in p.churches.all()]
            if len(diocese_churches) == 0:
                return HttpResponseNotFound("No church found for this diocese")

            center = get_center(diocese_churches)
        else:
            center = get_center(search_result.churches)
        bounds = None

        h1_title = f'Se confesser au {lower_first(diocese.name)}'
        meta_title = f"{h1_title} | {gettext('confessioTitle')}"
        display_sub_title = False
        if time_filter.is_null():
            search_result.too_many_results = False
            welcome_message = f"""👋 Voici quelques horaires de confession au
{lower_first(diocese.name)}. N'hésitez pas à préciser votre recherche grâce aux filtres.
Merci de nous remonter d'éventuelles erreurs. Bonne confession !"""

    else:
        min_lat, max_lat, min_lng, max_lng = DEFAULT_SEARCH_BOX
        # The default box covers the whole country: sorting by distance would cluster all the
        # results around its center.
        search_result = get_churches_in_box(min_lat, min_lng, max_lat, max_lng, time_filter,
                                            order_by_distance=False)
        if search_result.churches:
            center = get_center(search_result.churches)
        else:
            box_center = get_box_center(min_lat, min_lng, max_lat, max_lng)
            center = [box_center.y, box_center.x]
        bounds = None

        display_sub_title = True
        if time_filter.is_null():
            search_result.too_many_results = False
            welcome_message = "welcome_home"
            display_quick_search_cities = True

    return render_map(request, center, search_result,
                      h1_title, meta_title, display_sub_title,
                      bounds, is_around_me,
                      time_filter, website, success_message, welcome_message,
                      display_quick_search_cities)


def partial_website_sources(request, website_uuid: str):
    try:
        website = Website.objects.get(uuid=website_uuid)
    except Website.DoesNotExist:
        return HttpResponseNotFound("Website does not exist with this uuid")

    scheduling = scheduling_get_indexed_scheduling(website)
    if scheduling is None:
        return HttpResponse("Traitement en cours pour cette paroisse, aucune source n'est affichée "
                            "pour le moment. "
                            "Merci de patienter et de revenir dans quelques minutes.")

    primary_sources = scheduling_get_scheduling_primary_sources(scheduling)
    empty_sources = None
    if request.user.is_authenticated and request.user.has_perm("scheduling.change_sentence"):
        empty_sources = get_empty_sources(primary_sources)

    if scheduling.historical_oclocher_schedules.count() > 0:
        try:
            oclocher_organization_id = website.oclocher_organization.organization_id
        except OClocherOrganization.DoesNotExist:
            oclocher_organization_id = None

        scheduling_sources = scheduling_get_scheduling_sources(scheduling)
        oclocher_schedules = scheduling_sources.oclocher_schedules
    else:
        oclocher_organization_id = None
        oclocher_schedules = []

    return render(request, 'partials/website_sources.html', {
        'website': website,
        'parsings_and_prunings': get_website_parsings_and_prunings(primary_sources),
        'oclocher_organization_id': oclocher_organization_id,
        'oclocher_schedules': oclocher_schedules,
        'scraping_parsing_urls': get_scraping_parsing_urls(primary_sources),
        'empty_sources': empty_sources,
    })


def partial_website_churches(request, website_uuid: str):
    try:
        website = Website.objects.get(uuid=website_uuid)
    except Website.DoesNotExist:
        return HttpResponseNotFound("Website does not exist with this uuid")

    scheduling = scheduling_get_indexed_scheduling(website)
    if scheduling is None:
        return HttpResponse("Traitement en cours pour cette paroisse, aucune église n'est affichée "
                            "pour le moment. "
                            "Merci de patienter et de revenir dans quelques minutes.")

    website_schedules = get_website_schedules(scheduling)

    return render(request, 'partials/website_churches.html', {
        'website': website,
        'website_schedules': website_schedules,
    })


def partial_website_events(request, website_uuid: str):
    try:
        website = Website.objects.get(uuid=website_uuid)
    except Website.DoesNotExist:
        return HttpResponseNotFound("Website does not exist with this uuid")

    church_uuids_json = request.GET.get('church_uuids_json', '[]')
    try:
        church_uuids = json.loads(church_uuids_json)
    except json.JSONDecodeError:
        return HttpResponseBadRequest(f"Invalid JSON for church uuids: '{church_uuids_json}'")

    churches = Church.objects.filter(uuid__in=church_uuids).all()
    if len(churches) < len(church_uuids):
        return HttpResponseNotFound(f"Some churches do not exist with these uuids {church_uuids}")

    church_by_uuid = {c.uuid: c for c in churches}
    time_filter = extract_temporal_filters(request)
    index_events = fetch_events(church_by_uuid, time_filter)
    website_events = get_website_events(index_events,
                                        False,
                                        time_filter.day_filter is not None)

    return render(request, 'partials/website_events.html', {
        'website': website,
        'website_events': website_events,
        'current_day': get_current_day(),
        'current_year': str(get_current_year()),
    })


async def autocomplete(request):
    query = request.GET.get('query', '')
    latitude = extract_float('latitude', request)
    longitude = extract_float('longitude', request)
    results = await get_aggregated_response(query, latitude, longitude)
    response = list(map(dataclasses.asdict, results))

    return JsonResponse(response, safe=False)


def dioceses_list(request):
    dioceses = Diocese.objects.all()

    context = {
        'dioceses': dioceses,
        'meta_title': gettext('diocesesPageTitle'),
    }

    return render(request, 'pages/dioceses.html', context)


def cities_list(request):
    cities = City.objects.filter(slug__isnull=False).order_by('-population')[:100]

    context = {
        'cities': cities,
        'meta_title': gettext('citiesPageTitle'),
    }

    return render(request, 'pages/cities.html', context)


def extract_note_ttl(request) -> NoteTtl | None:
    try:
        return NoteTtl(request.POST.get('ttl'))
    except ValueError:
        return None


def find_error_in_note_ttl(ttl: NoteTtl | None) -> str | None:
    return None if ttl else "Durée de validité invalide."


def website_upload_image(request, website_uuid: str):
    try:
        website = Website.objects.get(uuid=website_uuid)
    except Website.DoesNotExist:
        return HttpResponseNotFound("Website does not exist with this uuid")

    if request.method == 'POST':
        document = request.FILES.get('file-input', None)
        email = clean_email(request.POST.get('email'))
        ttl = extract_note_ttl(request)
        upload_error_message = find_error_in_js_check(request) \
            or attaching_find_error_in_document_to_upload(document) \
            or find_error_in_email(email) or find_error_in_note_ttl(ttl)
        if not upload_error_message:
            comment = request.POST.get('comment', None)
            file_note, error_message = attaching_upload_file_note(document, website, request, ttl,
                                                                  caption=comment, email=email)
            if file_note:
                success = True
                attaching_recognize_and_extract_file_note(file_note)
            else:
                success = False

            return redirect_with_url_params(
                "website_view", website_uuid=website_uuid,
                query_params={
                    'upload_success': success,
                    'upload_error_message': error_message if error_message else '',
                })

        return redirect_with_url_params("website_view", website_uuid=website_uuid,
                                        query_params={
                                            'upload_success': False,
                                            'upload_error_message': upload_error_message
                                        })

    return HttpResponseBadRequest("Invalid request method")


@require_POST
def website_add_text_note(request, website_uuid: str):
    try:
        website = Website.objects.get(uuid=website_uuid)
    except Website.DoesNotExist:
        return HttpResponseNotFound("Website does not exist with this uuid")

    content = request.POST.get('content', None)
    email = clean_email(request.POST.get('email'))
    ttl = extract_note_ttl(request)
    error_message = find_error_in_js_check(request) \
        or attaching_find_error_in_text_note_content(content) \
        or find_error_in_email(email) or find_error_in_note_ttl(ttl)
    if not error_message:
        text_note, error_message = attaching_add_text_note(content, website, request, ttl, email)
        if text_note:
            attaching_extract_text_note(text_note)

    return redirect_with_url_params(
        "website_view", website_uuid=website_uuid,
        query_params={
            'text_note_success': not error_message,
            'upload_error_message': error_message or '',
        })


@require_POST
def website_forbid_page(request, website_uuid: str):
    if not is_staff_user(request):
        return HttpResponseForbidden()

    try:
        website = Website.objects.get(uuid=website_uuid)
    except Website.DoesNotExist:
        return HttpResponseNotFound("Website does not exist with this uuid")

    if not crawling_forbid_page(website, request.POST.get('url', '')):
        return HttpResponseBadRequest("This page can not be forbidden")

    return redirect_with_url_params("website_view", website_uuid=website_uuid,
                                    query_params={'forbid_page_success': True})


@require_POST
def website_issue_solved(request, website_uuid: str, issue_uuid: str):
    if not is_staff_user(request):
        return HttpResponseForbidden()

    try:
        issue = Issue.objects.get(uuid=issue_uuid, website_id=website_uuid)
    except Issue.DoesNotExist:
        return HttpResponseNotFound("Issue does not exist for this website")

    if request.POST.get('solved') == '1':
        solve_issue(issue)
    else:
        unsolve_issue(issue)

    return redirect(reverse('website_view', kwargs={'website_uuid': website_uuid})
                    + '#previous-reports')


@require_POST
def website_report_censored(request, website_uuid: str, report_uuid: str):
    if not is_staff_user(request):
        return HttpResponseForbidden()

    try:
        website = Website.objects.get(uuid=website_uuid)
        report = get_censorable_report(website, report_uuid)
    except (Website.DoesNotExist, NewReportError):
        return HttpResponseNotFound("Report does not exist for this website")

    if request.POST.get('censored') == '1':
        censor_report(report)
    else:
        uncensor_report(report)

    return redirect(reverse('website_view', kwargs={'website_uuid': website_uuid})
                    + '#previous-reports')


@require_POST
def website_issue_to_text_note(request, website_uuid: str, issue_uuid: str):
    if not is_staff_user(request):
        return HttpResponseForbidden()

    try:
        issue = Issue.objects.get(uuid=issue_uuid, website_id=website_uuid)
    except Issue.DoesNotExist:
        return HttpResponseNotFound("Issue does not exist for this website")

    error_message = attaching_find_error_in_text_note_content(issue.content)
    if error_message:
        return HttpResponseBadRequest(error_message)

    convert_issue_to_text_note(issue, NoteTtl.ONE_YEAR)

    return redirect(reverse('website_view', kwargs={'website_uuid': website_uuid})
                    + '#previous-reports')


@require_POST
def website_text_note_to_issue(request, website_uuid: str, text_note_uuid: str):
    if not is_staff_user(request):
        return HttpResponseForbidden()

    try:
        text_note = TextNote.objects.get(uuid=text_note_uuid, website_id=website_uuid)
    except TextNote.DoesNotExist:
        return HttpResponseNotFound("Text note does not exist for this website")

    convert_text_note_to_issue(text_note)

    return redirect(reverse('website_view', kwargs={'website_uuid': website_uuid})
                    + '#previous-reports')
