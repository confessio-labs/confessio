import unittest
from uuid import uuid4

from scheduling.public_model import ParsingSource, SourcedScheduleItem
from scheduling.utils.date_utils import Weekday
from scheduling.workflows.merging.merge_schedule_items import get_merged_sourced_schedule_items
from scheduling.workflows.parsing.explain_schedule import get_explanation_from_schedule
from scheduling.workflows.parsing.liturgical import PeriodEnum
from scheduling.workflows.parsing.schedules import CustomPeriod, OneOffRule, RegularRule, \
    ScheduleItem, WeeklyRule, sort_periods

SUMMER_2026 = CustomPeriod(start=OneOffRule(year=2026, month=7, day=1),
                           end=OneOffRule(year=2026, month=8, day=31))
CHRISTMAS = OneOffRule(month=12, day=25)


def make_item(weekday: Weekday = Weekday.SATURDAY, start: str = '14:00:00',
              end: str = '18:00:00', only_in_periods=(), not_in_periods=(), not_on_dates=(),
              church_id: int = 0) -> SourcedScheduleItem:
    item = ScheduleItem(
        church_id=church_id,
        date_rule=RegularRule(
            rule=WeeklyRule(by_weekdays=[weekday]),
            only_in_periods=sort_periods(list(only_in_periods)),
            not_in_periods=sort_periods(list(not_in_periods)),
            not_on_dates=list(sorted(not_on_dates)),
        ),
        start_time_iso8601=start,
        end_time_iso8601=end,
    )
    return SourcedScheduleItem(
        item=item,
        explanation=get_explanation_from_schedule(item),
        sources=[ParsingSource(schedules_list=None, parsing_uuid=uuid4())],
    )


class MergeSimilarRegularRulesTests(unittest.TestCase):
    def test_year_round_wins_over_only_in_periods(self):
        year_round = make_item(Weekday.WEDNESDAY, '17:00:00', '18:00:00')
        lent = make_item(Weekday.WEDNESDAY, '17:00:00', '18:00:00',
                         only_in_periods=[PeriodEnum.LENT])

        merged = get_merged_sourced_schedule_items([lent, year_round])

        self.assertEqual([s.item for s in merged], [year_round.item])

    def test_exceptions_win_and_accumulate(self):
        year_round = make_item()
        not_in_summer = make_item(not_in_periods=[SUMMER_2026])
        not_in_summer_nor_holidays = make_item(
            not_in_periods=[SUMMER_2026, PeriodEnum.SCHOOL_HOLIDAYS])

        merged = get_merged_sourced_schedule_items(
            [year_round, not_in_summer, not_in_summer_nor_holidays])

        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0].item, not_in_summer_nor_holidays.item)
        self.assertEqual(merged[0].explanation, not_in_summer_nor_holidays.explanation)
        self.assertEqual(len(merged[0].sources), 3)

    def test_disjoint_exceptions_are_merged(self):
        merged = get_merged_sourced_schedule_items([
            make_item(),
            make_item(not_in_periods=[PeriodEnum.SCHOOL_HOLIDAYS]),
            make_item(not_on_dates=[CHRISTMAS]),
        ])

        expected = make_item(not_in_periods=[PeriodEnum.SCHOOL_HOLIDAYS],
                             not_on_dates=[CHRISTMAS])
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0].item, expected.item)
        self.assertEqual(merged[0].explanation, expected.explanation)

    def test_only_in_periods_dropped_when_year_round_has_exceptions(self):
        not_in_holidays = make_item(not_in_periods=[PeriodEnum.SCHOOL_HOLIDAYS])
        lent = make_item(only_in_periods=[PeriodEnum.LENT])

        merged = get_merged_sourced_schedule_items([lent, not_in_holidays])

        self.assertEqual([s.item for s in merged], [not_in_holidays.item])

    def test_different_only_in_periods_are_kept(self):
        lent = make_item(only_in_periods=[PeriodEnum.LENT])
        advent = make_item(only_in_periods=[PeriodEnum.ADVENT])

        merged = get_merged_sourced_schedule_items([lent, advent])

        self.assertEqual({s.item for s in merged}, {lent.item, advent.item})

    def test_different_times_or_churches_are_not_merged(self):
        schedules = [
            make_item(start='14:00:00'),
            make_item(start='15:00:00', only_in_periods=[PeriodEnum.LENT]),
            make_item(church_id=1, only_in_periods=[PeriodEnum.LENT]),
        ]

        merged = get_merged_sourced_schedule_items(schedules)

        self.assertEqual({s.item for s in merged}, {s.item for s in schedules})

    def test_one_off_rules_are_untouched(self):
        one_off_item = ScheduleItem(church_id=0, date_rule=OneOffRule(year=2026, month=12, day=19),
                                    start_time_iso8601='14:00:00', end_time_iso8601='18:00:00')
        one_off = SourcedScheduleItem(item=one_off_item,
                                      explanation=get_explanation_from_schedule(one_off_item),
                                      sources=[])
        lent = make_item(only_in_periods=[PeriodEnum.LENT])

        merged = get_merged_sourced_schedule_items([one_off, lent])

        self.assertEqual({s.item for s in merged}, {one_off_item, lent.item})


if __name__ == '__main__':
    unittest.main()
