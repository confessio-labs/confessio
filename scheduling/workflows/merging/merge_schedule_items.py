from datetime import date, timedelta
from typing import Callable

from scheduling.public_model import SourcedScheduleItem
from scheduling.workflows.parsing.explain_schedule import get_explanation_from_schedule
from scheduling.workflows.parsing.liturgical import PeriodEnum
from scheduling.workflows.parsing.schedules import CustomPeriod, ScheduleItem, WeeklyRule, \
    sort_periods


def get_periods_or_custom_periods_key(periods: list[PeriodEnum | CustomPeriod]) -> tuple:
    return (
        tuple(p for p in periods if isinstance(p, PeriodEnum)),
        tuple(p for p in periods if isinstance(p, CustomPeriod))
    )


def merge_similar_weekly_rules_of_church(sourced_schedule_items: list[SourcedScheduleItem]
                                         ) -> list[SourcedScheduleItem]:
    results = []
    schedules_by_key = {}
    for sourced_schedule_item in sourced_schedule_items:
        date_rule = sourced_schedule_item.item.date_rule
        if not sourced_schedule_item.item.is_regular_rule() or \
                not date_rule.is_weekly_rule():
            results.append(sourced_schedule_item)
            continue

        key = (
            sourced_schedule_item.item.is_cancellation,
            sourced_schedule_item.item.start_time_iso8601,
            sourced_schedule_item.item.end_time_iso8601,
            get_periods_or_custom_periods_key(date_rule.only_in_periods),
            get_periods_or_custom_periods_key(date_rule.not_in_periods),
            tuple(date_rule.not_on_dates),
        )
        schedules_by_key.setdefault(key, []).append(sourced_schedule_item)

    for schedules_group in schedules_by_key.values():
        first_schedule = schedules_group[0]
        if len(schedules_group) == 1:
            results.append(first_schedule)
            continue

        combined_weekdays_days = set()
        for sourced_schedule_item in schedules_group:
            combined_weekdays_days.update(
                sourced_schedule_item.item.date_rule.rule.by_weekdays)

        first_item = first_schedule.item
        combined_schedule_item = first_item.model_copy(
            update={
                'date_rule': first_item.date_rule.model_copy(
                    update={
                        'rule': WeeklyRule(by_weekdays=list(sorted(combined_weekdays_days)))
                    }
                )
            }
        )

        sources = list(set(sum((cs.sources for cs in schedules_group), [])))

        combined_parsing_schedule_item = SourcedScheduleItem(
            item=combined_schedule_item,
            explanation=get_explanation_from_schedule(combined_schedule_item),
            sources=sources,
        )

        results.append(combined_parsing_schedule_item)

    return results


def apply_on_same_church(
        sourced_schedule_items: list[SourcedScheduleItem],
        function_on_group: Callable[[list[SourcedScheduleItem]], list[SourcedScheduleItem]]
) -> list[SourcedScheduleItem]:
    sourced_schedule_items_by_church = {}
    for sourced_schedule_item in sourced_schedule_items:
        sourced_schedule_items_by_church.setdefault(
            sourced_schedule_item.item.church_id, []).append(sourced_schedule_item)

    sourced_schedule_items = []
    for sourced_schedule_items_group in sourced_schedule_items_by_church.values():
        sourced_schedule_items.extend(
            function_on_group(sourced_schedule_items_group)
        )

    return sourced_schedule_items


def eliminate_similar_with_unknow_church(sourced_schedule_items: list[SourcedScheduleItem]
                                         ) -> list[SourcedScheduleItem]:
    church_explanations = set()
    for sourced_schedule_item in sourced_schedule_items:
        if sourced_schedule_item.item.has_real_church():
            church_explanations.add(sourced_schedule_item.explanation)

    schedules_by_church_id_and_explanation = {}
    for sourced_schedule_item in sourced_schedule_items:
        if sourced_schedule_item.item.has_real_church() or \
                sourced_schedule_item.explanation not in church_explanations:
            # We ignore sourced_schedule_item with no church and with real-church explanation
            schedules_by_church_id_and_explanation.setdefault(
                (
                    sourced_schedule_item.item.church_id,
                    sourced_schedule_item.explanation,
                ), []).append(sourced_schedule_item)

    merged_schedules_items = []
    for schedules_group in schedules_by_church_id_and_explanation.values():
        sources = list(set(sum((cs.sources for cs in schedules_group), [])))
        merged_schedules_items.append(schedules_group[0].model_copy(update={'sources': sources}))

    return merged_schedules_items


def get_base_explanation(item: ScheduleItem) -> str:
    return get_explanation_from_schedule(item.model_copy(
        update={
            'date_rule': item.date_rule.model_copy(
                update={
                    'only_in_periods': [],
                    'not_in_periods': [],
                    'not_on_dates': [],
                }
            )
        }
    ))


def get_mergeable_interval(period: CustomPeriod) -> tuple[bool, date, date] | None:
    start, end = period.start, period.end
    if start.liturgical_day or end.liturgical_day \
            or not start.is_valid_date() or not end.is_valid_date():
        return None

    if start.year is None and end.year is None:
        # get_date guesses the year from the weekday, so the interval is not fixed
        if start.weekday is not None or end.weekday is not None:
            return None
        start_date = date(2000, start.month, start.day)  # 2000 is a leap year
        end_date = date(2000, end.month, end.day)
    elif start.year is not None and end.year is not None:
        start_date = date(start.year, start.month, start.day)
        end_date = date(end.year, end.month, end.day)
    else:
        return None

    # A yearless period spanning new year cannot be compared on a single year
    if start_date > end_date:
        return None

    return start.year is None, start_date, end_date


def merge_consecutive_custom_periods(periods: list[PeriodEnum | CustomPeriod]
                                     ) -> list[PeriodEnum | CustomPeriod]:
    results = []
    intervals_by_is_yearless = {}
    for period in periods:
        interval = get_mergeable_interval(period) if isinstance(period, CustomPeriod) else None
        if interval is None:
            results.append(period)
            continue

        is_yearless, start_date, end_date = interval
        intervals_by_is_yearless.setdefault(is_yearless, []).append((start_date, end_date, period))

    for intervals in intervals_by_is_yearless.values():
        intervals.sort(key=lambda interval: (interval[0], interval[1]))
        _, current_end_date, current_period = intervals[0]
        for start_date, end_date, period in intervals[1:]:
            if start_date > current_end_date + timedelta(days=1):
                results.append(current_period)
                current_end_date, current_period = end_date, period
            elif end_date > current_end_date:
                current_end_date = end_date
                current_period = CustomPeriod(start=current_period.start, end=period.end)
        results.append(current_period)

    return sort_periods(results)


def merge_exceptions(schedules_group: list[SourcedScheduleItem]) -> SourcedScheduleItem:
    if len(schedules_group) == 1:
        return schedules_group[0]

    first_item = schedules_group[0].item
    not_in_periods = {period for sourced_schedule_item in schedules_group
                      for period in sourced_schedule_item.item.date_rule.not_in_periods}
    not_on_dates = {one_off_rule for sourced_schedule_item in schedules_group
                    for one_off_rule in sourced_schedule_item.item.date_rule.not_on_dates}
    merged_item = first_item.model_copy(
        update={
            'date_rule': first_item.date_rule.model_copy(
                update={
                    'not_in_periods': merge_consecutive_custom_periods(list(not_in_periods)),
                    'not_on_dates': list(sorted(not_on_dates)),
                }
            )
        }
    )

    return SourcedScheduleItem(
        item=merged_item,
        explanation=get_explanation_from_schedule(merged_item),
        sources=list(set(sum((cs.sources for cs in schedules_group), []))),
    )


def merge_similar_regular_rules_of_church(sourced_schedule_items: list[SourcedScheduleItem]
                                          ) -> list[SourcedScheduleItem]:
    results = []
    schedules_by_base_explanation = {}
    for sourced_schedule_item in sourced_schedule_items:
        if sourced_schedule_item.item.is_one_off_rule():
            results.append(sourced_schedule_item)
            continue

        schedules_by_base_explanation.setdefault(
            get_base_explanation(sourced_schedule_item.item), []).append(sourced_schedule_item)

    for schedules_group in schedules_by_base_explanation.values():
        # A period-restricted copy of a year-round schedule is a seasonal reminder of it,
        # keeping it alone would hide the schedule outside that period.
        year_round_schedules = [s for s in schedules_group if not s.item.date_rule.only_in_periods]
        if year_round_schedules:
            schedules_group = year_round_schedules

        schedules_by_only_in_periods = {}
        for sourced_schedule_item in schedules_group:
            schedules_by_only_in_periods.setdefault(
                tuple(sort_periods(sourced_schedule_item.item.date_rule.only_in_periods)), []
            ).append(sourced_schedule_item)

        # Exceptions are details that other sources omit, so they all apply.
        results.extend(merge_exceptions(schedules_with_same_periods)
                       for schedules_with_same_periods in schedules_by_only_in_periods.values())

    return results


def get_merged_sourced_schedule_items(sourced_schedule_items: list[SourcedScheduleItem]
                                      ) -> list[SourcedScheduleItem]:
    # First we merge weekly rules when possible
    sourced_schedule_items = apply_on_same_church(sourced_schedule_items,
                                                  merge_similar_weekly_rules_of_church)

    # Then we eliminate similar schedule_items with unknow church
    sourced_schedule_items = eliminate_similar_with_unknow_church(sourced_schedule_items)

    # Finally we merge similar regular rules that differ only by their periods
    sourced_schedule_items = apply_on_same_church(sourced_schedule_items,
                                                  merge_similar_regular_rules_of_church)

    return sourced_schedule_items
