import unittest
from uuid import uuid4

from scheduling.public_model import ParsingSource, SourcedScheduleItem
from scheduling.utils.date_utils import Weekday
from scheduling.workflows.merging.merge_schedule_items import get_merged_sourced_schedule_items
from scheduling.workflows.parsing.explain_schedule import get_explanation_from_schedule
from scheduling.workflows.parsing.liturgical import PeriodEnum
from scheduling.workflows.parsing.schedules import ScheduleItem, \
    RegularRule, OneOffRule, WeeklyRule, CustomPeriod


class MergeScheduleItemsTests(unittest.TestCase):
    @staticmethod
    def get_fixtures():
        return [
            # Year-round wins over only_in_periods
            (
                [
                    ScheduleItem(
                        church_id=0,
                        date_rule=RegularRule(
                            rule=WeeklyRule(by_weekdays=[Weekday.WEDNESDAY]),
                            only_in_periods=[],
                            not_in_periods=[],
                            not_on_dates=[],
                        ),
                        is_cancellation=False,
                        start_time_iso8601='17:00:00',
                        end_time_iso8601='18:00:00',
                    ),
                    ScheduleItem(
                        church_id=0,
                        date_rule=RegularRule(
                            rule=WeeklyRule(by_weekdays=[Weekday.WEDNESDAY]),
                            only_in_periods=[PeriodEnum.LENT],
                            not_in_periods=[],
                            not_on_dates=[],
                        ),
                        is_cancellation=False,
                        start_time_iso8601='17:00:00',
                        end_time_iso8601='18:00:00',
                    ),
                ],
                [
                    'Toutes les semaines le mercredi de 17:00 à 18:00.',
                ]
            ),
            # Exceptions win and accumulate
            (
                [
                    ScheduleItem(
                        church_id=0,
                        date_rule=RegularRule(
                            rule=WeeklyRule(by_weekdays=[Weekday.SATURDAY]),
                            only_in_periods=[],
                            not_in_periods=[],
                            not_on_dates=[],
                        ),
                        is_cancellation=False,
                        start_time_iso8601='14:00:00',
                        end_time_iso8601='18:00:00',
                    ),
                    ScheduleItem(
                        church_id=0,
                        date_rule=RegularRule(
                            rule=WeeklyRule(by_weekdays=[Weekday.SATURDAY]),
                            only_in_periods=[],
                            not_in_periods=[CustomPeriod(start=OneOffRule(day=1, month=7),
                                                         end=OneOffRule(day=31, month=8))],
                            not_on_dates=[],
                        ),
                        is_cancellation=False,
                        start_time_iso8601='14:00:00',
                        end_time_iso8601='18:00:00',
                    ),
                    ScheduleItem(
                        church_id=0,
                        date_rule=RegularRule(
                            rule=WeeklyRule(by_weekdays=[Weekday.SATURDAY]),
                            only_in_periods=[],
                            not_in_periods=[CustomPeriod(start=OneOffRule(day=1, month=7),
                                                         end=OneOffRule(day=31, month=8)),
                                            PeriodEnum.SCHOOL_HOLIDAYS],
                            not_on_dates=[],
                        ),
                        is_cancellation=False,
                        start_time_iso8601='14:00:00',
                        end_time_iso8601='18:00:00',
                    ),
                ],
                [
                    'Toutes les semaines le samedi de 14:00 à 18:00, '
                    'sauf du 1er juillet au 31 août et pendant les vacances scolaires.',
                ]
            ),
            # Disjoint exceptions are merged
            (
                [
                    ScheduleItem(
                        church_id=0,
                        date_rule=RegularRule(
                            rule=WeeklyRule(by_weekdays=[Weekday.SATURDAY]),
                            only_in_periods=[],
                            not_in_periods=[],
                            not_on_dates=[],
                        ),
                        is_cancellation=False,
                        start_time_iso8601='14:00:00',
                        end_time_iso8601='18:00:00',
                    ),
                    ScheduleItem(
                        church_id=0,
                        date_rule=RegularRule(
                            rule=WeeklyRule(by_weekdays=[Weekday.SATURDAY]),
                            only_in_periods=[],
                            not_in_periods=[PeriodEnum.SCHOOL_HOLIDAYS],
                            not_on_dates=[],
                        ),
                        is_cancellation=False,
                        start_time_iso8601='14:00:00',
                        end_time_iso8601='18:00:00',
                    ),
                    ScheduleItem(
                        church_id=0,
                        date_rule=RegularRule(
                            rule=WeeklyRule(by_weekdays=[Weekday.SATURDAY]),
                            only_in_periods=[],
                            not_in_periods=[],
                            not_on_dates=[OneOffRule(day=25, month=12)],
                        ),
                        is_cancellation=False,
                        start_time_iso8601='14:00:00',
                        end_time_iso8601='18:00:00',
                    ),
                ],
                [
                    'Toutes les semaines le samedi de 14:00 à 18:00, '
                    'sauf pendant les vacances scolaires, sauf le 25 décembre.',
                ]
            ),
            # Consecutive or overlapping exception periods are merged
            (
                [
                    ScheduleItem(
                        church_id=0,
                        date_rule=RegularRule(
                            rule=WeeklyRule(by_weekdays=[Weekday.SATURDAY]),
                            only_in_periods=[],
                            not_in_periods=[],
                            not_on_dates=[],
                        ),
                        is_cancellation=False,
                        start_time_iso8601='10:00:00',
                        end_time_iso8601='12:00:00',
                    ),
                    ScheduleItem(
                        church_id=0,
                        date_rule=RegularRule(
                            rule=WeeklyRule(by_weekdays=[Weekday.SATURDAY]),
                            only_in_periods=[],
                            not_in_periods=[CustomPeriod(start=OneOffRule(day=1, month=7),
                                                         end=OneOffRule(day=31, month=8))],
                            not_on_dates=[],
                        ),
                        is_cancellation=False,
                        start_time_iso8601='10:00:00',
                        end_time_iso8601='12:00:00',
                    ),
                    ScheduleItem(
                        church_id=0,
                        date_rule=RegularRule(
                            rule=WeeklyRule(by_weekdays=[Weekday.SATURDAY]),
                            only_in_periods=[],
                            not_in_periods=[CustomPeriod(start=OneOffRule(day=1, month=7),
                                                         end=OneOffRule(day=31, month=7)),
                                            CustomPeriod(start=OneOffRule(day=1, month=8),
                                                         end=OneOffRule(day=31, month=8))],
                            not_on_dates=[],
                        ),
                        is_cancellation=False,
                        start_time_iso8601='10:00:00',
                        end_time_iso8601='12:00:00',
                    ),
                ],
                [
                    'Toutes les semaines le samedi de 10:00 à 12:00, '
                    'sauf du 1er juillet au 31 août.',
                ]
            ),
            # Consecutive dated exception periods are merged
            (
                [
                    ScheduleItem(
                        church_id=0,
                        date_rule=RegularRule(
                            rule=WeeklyRule(by_weekdays=[Weekday.SATURDAY]),
                            only_in_periods=[],
                            not_in_periods=[CustomPeriod(
                                start=OneOffRule(year=2026, month=6, day=29),
                                end=OneOffRule(year=2026, month=7, day=15))],
                            not_on_dates=[],
                        ),
                        is_cancellation=False,
                        start_time_iso8601='10:00:00',
                        end_time_iso8601='12:00:00',
                    ),
                    ScheduleItem(
                        church_id=0,
                        date_rule=RegularRule(
                            rule=WeeklyRule(by_weekdays=[Weekday.SATURDAY]),
                            only_in_periods=[],
                            not_in_periods=[CustomPeriod(
                                start=OneOffRule(year=2026, month=7, day=16),
                                end=OneOffRule(year=2026, month=8, day=31))],
                            not_on_dates=[],
                        ),
                        is_cancellation=False,
                        start_time_iso8601='10:00:00',
                        end_time_iso8601='12:00:00',
                    ),
                ],
                [
                    'Toutes les semaines le samedi de 10:00 à 12:00, '
                    'sauf du lundi 29 juin 2026 au lundi 31 août 2026.',
                ]
            ),
            # Non-contiguous exception periods are kept apart
            (
                [
                    ScheduleItem(
                        church_id=0,
                        date_rule=RegularRule(
                            rule=WeeklyRule(by_weekdays=[Weekday.SATURDAY]),
                            only_in_periods=[],
                            not_in_periods=[CustomPeriod(start=OneOffRule(day=1, month=7),
                                                         end=OneOffRule(day=15, month=7))],
                            not_on_dates=[],
                        ),
                        is_cancellation=False,
                        start_time_iso8601='10:00:00',
                        end_time_iso8601='12:00:00',
                    ),
                    ScheduleItem(
                        church_id=0,
                        date_rule=RegularRule(
                            rule=WeeklyRule(by_weekdays=[Weekday.SATURDAY]),
                            only_in_periods=[],
                            not_in_periods=[CustomPeriod(start=OneOffRule(day=1, month=8),
                                                         end=OneOffRule(day=31, month=8))],
                            not_on_dates=[],
                        ),
                        is_cancellation=False,
                        start_time_iso8601='10:00:00',
                        end_time_iso8601='12:00:00',
                    ),
                ],
                [
                    'Toutes les semaines le samedi de 10:00 à 12:00, '
                    'sauf du 1er juillet au 15 juillet et du 1er août au 31 août.',
                ]
            ),
            # Year-round with exception still wins over only_in_periods
            (
                [
                    ScheduleItem(
                        church_id=0,
                        date_rule=RegularRule(
                            rule=WeeklyRule(by_weekdays=[Weekday.SATURDAY]),
                            only_in_periods=[],
                            not_in_periods=[PeriodEnum.SCHOOL_HOLIDAYS],
                            not_on_dates=[],
                        ),
                        is_cancellation=False,
                        start_time_iso8601='14:00:00',
                        end_time_iso8601='18:00:00',
                    ),
                    ScheduleItem(
                        church_id=0,
                        date_rule=RegularRule(
                            rule=WeeklyRule(by_weekdays=[Weekday.SATURDAY]),
                            only_in_periods=[PeriodEnum.LENT],
                            not_in_periods=[],
                            not_on_dates=[],
                        ),
                        is_cancellation=False,
                        start_time_iso8601='14:00:00',
                        end_time_iso8601='18:00:00',
                    ),
                ],
                [
                    'Toutes les semaines le samedi de 14:00 à 18:00, '
                    'sauf pendant les vacances scolaires.',
                ]
            ),
            # Different only_in_periods without year-round are kept
            (
                [
                    ScheduleItem(
                        church_id=0,
                        date_rule=RegularRule(
                            rule=WeeklyRule(by_weekdays=[Weekday.SATURDAY]),
                            only_in_periods=[PeriodEnum.LENT],
                            not_in_periods=[],
                            not_on_dates=[],
                        ),
                        is_cancellation=False,
                        start_time_iso8601='14:00:00',
                        end_time_iso8601='18:00:00',
                    ),
                    ScheduleItem(
                        church_id=0,
                        date_rule=RegularRule(
                            rule=WeeklyRule(by_weekdays=[Weekday.SATURDAY]),
                            only_in_periods=[PeriodEnum.ADVENT],
                            not_in_periods=[],
                            not_on_dates=[],
                        ),
                        is_cancellation=False,
                        start_time_iso8601='14:00:00',
                        end_time_iso8601='18:00:00',
                    ),
                ],
                [
                    "Pendant l'avent, toutes les semaines le samedi de 14:00 à 18:00.",
                    'Pendant le carême, toutes les semaines le samedi de 14:00 à 18:00.',
                ]
            ),
            # Different times or churches are not merged
            (
                [
                    ScheduleItem(
                        church_id=0,
                        date_rule=RegularRule(
                            rule=WeeklyRule(by_weekdays=[Weekday.SATURDAY]),
                            only_in_periods=[],
                            not_in_periods=[],
                            not_on_dates=[],
                        ),
                        is_cancellation=False,
                        start_time_iso8601='14:00:00',
                        end_time_iso8601='18:00:00',
                    ),
                    ScheduleItem(
                        church_id=0,
                        date_rule=RegularRule(
                            rule=WeeklyRule(by_weekdays=[Weekday.SATURDAY]),
                            only_in_periods=[PeriodEnum.LENT],
                            not_in_periods=[],
                            not_on_dates=[],
                        ),
                        is_cancellation=False,
                        start_time_iso8601='15:00:00',
                        end_time_iso8601='18:00:00',
                    ),
                    ScheduleItem(
                        church_id=1,
                        date_rule=RegularRule(
                            rule=WeeklyRule(by_weekdays=[Weekday.SATURDAY]),
                            only_in_periods=[PeriodEnum.LENT],
                            not_in_periods=[],
                            not_on_dates=[],
                        ),
                        is_cancellation=False,
                        start_time_iso8601='14:00:00',
                        end_time_iso8601='18:00:00',
                    ),
                ],
                [
                    'Pendant le carême, toutes les semaines le samedi de 14:00 à 18:00.',
                    'Pendant le carême, toutes les semaines le samedi de 15:00 à 18:00.',
                    'Toutes les semaines le samedi de 14:00 à 18:00.',
                ]
            ),
            # One-off rules are untouched
            (
                [
                    ScheduleItem(
                        church_id=0,
                        date_rule=OneOffRule(
                            year=2026,
                            month=12,
                            day=19,
                            weekday=None,
                            liturgical_day=None,
                        ),
                        is_cancellation=False,
                        start_time_iso8601='14:00:00',
                        end_time_iso8601='18:00:00',
                    ),
                    ScheduleItem(
                        church_id=0,
                        date_rule=RegularRule(
                            rule=WeeklyRule(by_weekdays=[Weekday.SATURDAY]),
                            only_in_periods=[PeriodEnum.LENT],
                            not_in_periods=[],
                            not_on_dates=[],
                        ),
                        is_cancellation=False,
                        start_time_iso8601='14:00:00',
                        end_time_iso8601='18:00:00',
                    ),
                ],
                [
                    'Le samedi 19 décembre 2026 de 14:00 à 18:00.',
                    'Pendant le carême, toutes les semaines le samedi de 14:00 à 18:00.',
                ]
            ),
        ]

    def test_merge_schedule_items(self):
        for schedules, expected_explanations in self.get_fixtures():
            with self.subTest():
                sourced_schedule_items = [
                    SourcedScheduleItem(
                        item=schedule,
                        explanation=get_explanation_from_schedule(schedule),
                        sources=[ParsingSource(schedules_list=None, parsing_uuid=uuid4())],
                    )
                    for schedule in schedules
                ]
                merged = get_merged_sourced_schedule_items(sourced_schedule_items)
                # print(sorted(s.explanation for s in merged))
                self.assertListEqual(sorted(s.explanation for s in merged),
                                     sorted(expected_explanations))


if __name__ == '__main__':
    unittest.main()
