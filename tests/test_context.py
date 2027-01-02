import pytest
from narrow import present

from tft_assistant.boards import Board
from tft_assistant.context import Context, recent_days

DAY = 86_400_000


def board(placement, level=8, day=0):
    return Board("m", placement, level, 30, (), {}, day * DAY)


def test_a_group_that_places_as_its_level_places_gets_the_average_of_every_board():
    high = [board(2, level=9), board(4, level=9)]
    low = [board(5, level=7), board(7, level=7)]

    context = Context([*high, *low])

    assert sum(b.placement for b in high) / 2 == 3.0
    assert context.adjusted(high) == pytest.approx(4.5)


def test_a_group_that_beats_the_boards_of_its_level_is_adjusted_below_the_average():
    boards = [
        board(2, level=9),
        board(4, level=9),
        board(5, level=7),
        board(7, level=7),
    ]

    assert Context(boards).adjusted([boards[2]]) == pytest.approx(3.5)


def test_a_trend_compares_the_share_of_the_last_three_days_with_the_share_before():
    earlier = [board(4, day=day) for day in (1, 2) for _ in range(1000)]
    recent = [board(3, day=day) for day in (8, 9) for _ in range(1000)]
    members = [*earlier[:100], *recent[:400]]

    trend = present(Context([*earlier, *recent]).trend(members))

    assert (trend.earlier_share, trend.recent_share, trend.direction) == (0.05, 0.2, 1)
    assert (trend.earlier_avg, trend.recent_avg) == (4.0, 3.0)
    assert trend.days == (
        ("1970-01-02", 0.1),
        ("1970-01-03", 0.0),
        ("1970-01-09", 0.4),
        ("1970-01-10", 0.0),
    )


def test_a_change_within_noise_names_no_direction():
    earlier = [board(4, day=1) for _ in range(1000)]
    recent = [board(4, day=9) for _ in range(1000)]

    trend = present(Context([*earlier, *recent]).trend([*earlier[:50], *recent[:55]]))

    assert trend.direction == 0


def test_a_selection_with_too_few_boards_on_one_side_has_no_trend():
    boards = [board(4, day=9) for _ in range(3000)]

    assert Context(boards).trend(boards[:100]) is None


def test_a_selection_shorter_than_twice_the_window_compares_the_two_halves_of_its_span():
    earlier = [board(4, day=1) for _ in range(1000)]
    recent = [board(3, day=2) for _ in range(1000)]

    trend = present(Context([*earlier, *recent]).trend([*earlier[:50], *recent[:200]]))

    assert recent_days([*earlier, *recent]) == 0.5
    assert (trend.earlier_share, trend.recent_share, trend.direction) == (0.05, 0.2, 1)
