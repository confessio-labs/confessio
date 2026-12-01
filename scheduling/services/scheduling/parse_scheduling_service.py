from dataclasses import dataclass

from attaching.models import TextNote
from registry.models import Church
from scheduling.models import Scheduling, PruningParsing
from scheduling.models.pruning_models import Pruning
from scheduling.services.parsing.parse_pruning_service import do_parse_pruning_for_website


@dataclass
class SchedulingParsingObjects:
    pruning_parsing_history_ids: list[tuple[int, int]]


def do_parse_scheduling(scheduling: Scheduling) -> SchedulingParsingObjects:
    churches = []
    for scheduling_historical_church in scheduling.historical_churches.all():
        church_history_id = scheduling_historical_church.church_history_id
        historical_church = Church.history.get(history_id=church_history_id)
        churches.append(historical_church.instance)

    church_by_uuid = {church.uuid: church for church in churches}

    all_pruning_items: list[tuple[int, Church | None]] = []
    for scraping_pruning in scheduling.scraping_prunings.all():
        all_pruning_items.append((scraping_pruning.pruning_history_id, None))

    for file_note_pruning in scheduling.file_note_prunings.all():
        all_pruning_items.append((file_note_pruning.pruning_history_id, None))

    text_note_prunings = list(scheduling.text_note_prunings.all())
    church_uuid_by_text_note_history_id = dict(
        TextNote.history.filter(
            history_id__in={tnp.text_note_history_id for tnp in text_note_prunings}
        ).values_list('history_id', 'church_id')
    )
    for text_note_pruning in text_note_prunings:
        church_uuid = church_uuid_by_text_note_history_id[text_note_pruning.text_note_history_id]
        all_pruning_items.append((text_note_pruning.pruning_history_id,
                                  church_by_uuid.get(church_uuid)))

    pruning_parsing_history_ids = set()
    for pruning_history_id, note_church in all_pruning_items:
        historical_pruning = Pruning.history.get(history_id=pruning_history_id)
        pruning = historical_pruning.instance

        parsing = do_parse_pruning_for_website(pruning, churches, note_church)
        if parsing is None:
            continue

        parsing_history_id = parsing.history.latest().history_id
        pruning_parsing_history_ids.add((pruning_history_id, parsing_history_id))

    return SchedulingParsingObjects(
        pruning_parsing_history_ids=list(pruning_parsing_history_ids),
    )


def bulk_create_scheduling_parsing_objects(
        scheduling: Scheduling,
        scheduling_parsing_objects: SchedulingParsingObjects):
    # PruningParsing
    parsing_objs = [
        PruningParsing(
            scheduling=scheduling,
            pruning_history_id=pruning_history_id,
            parsing_history_id=parsing_history_id,
        ) for pruning_history_id, parsing_history_id
        in scheduling_parsing_objects.pruning_parsing_history_ids
    ]
    PruningParsing.objects.bulk_create(parsing_objs)
