"""What a selection's boards say about a group of them: its placement at equal levels, and its trend.

A group's average placement carries how the group came to be. A board holds a five-cost unit
because its player reached level 8 or 9, and a board that ends at level 9 places 3.8 on average
whatever it holds. The adjusted average compares each board with the boards that ended at its
level, so it says how the group does among boards that got as far. It corrects for the level
alone, and a level is in part a choice: a reroll comp that stays at level 7 by design is
compared with the boards that were stuck there.

A group's trend compares its share of the boards of the selection's last days with its share
of the boards before them. The last days are `RECENT_DAYS`, or half the span of the boards when
that is shorter, as it is when a selection is capped to its newest matches.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from math import sqrt

from tft_assistant.boards import Board

RECENT_DAYS = 3
_TREND_BOARDS = 1000
"""A side of the comparison with fewer boards gives no trend: the selection is too short or too small."""
_DAY_BOARDS = 200
"""A day with fewer boards has no point on a trend's line."""
_CLEAR = 2.0
"""How many standard errors apart the two shares are before the trend names a direction."""

_DAY_MS = 86_400_000


@dataclass(frozen=True)
class Trend:
    """A group's share and placement in the selection's last days, `recent_days`, and before them."""

    recent_share: float
    earlier_share: float
    recent_avg: float | None
    earlier_avg: float | None
    direction: int
    """1 when the share clearly rose, -1 when it clearly fell, 0 when the change is within noise."""
    days: tuple[tuple[str, float], ...]
    """The share on each day that has enough boards, oldest first."""


def recent_days(boards: Sequence[Board]) -> float:
    """How many of the boards' last days a trend compares with the days before: `RECENT_DAYS`, or half their span when that is shorter."""
    played = [board.played for board in boards]
    span = (max(played) - min(played)) / _DAY_MS if played else 0.0
    return min(RECENT_DAYS, span / 2)


def direction(
    share: float, boards: int, baseline_share: float, baseline_boards: int
) -> int:
    """1 when a share of `boards` clearly rose from a share of `baseline_boards`, -1 when it clearly fell, 0 within noise.

    Clearly means the two proportions are `_CLEAR` standard errors of their difference apart.
    """
    if not boards or not baseline_boards:
        return 0
    pooled = (share * boards + baseline_share * baseline_boards) / (
        boards + baseline_boards
    )
    error = sqrt(pooled * (1 - pooled) * (1 / boards + 1 / baseline_boards))
    apart = (share - baseline_share) / error if error else 0.0
    return (apart >= _CLEAR) - (apart <= -_CLEAR)


class Context:
    """The boards a group is measured against: every board of the selection."""

    def __init__(self, boards: Sequence[Board]) -> None:
        self._overall = (
            sum(board.placement for board in boards) / len(boards) if boards else 0.0
        )
        placed: dict[int, list[int]] = {}
        for board in boards:
            placed.setdefault(board.level, []).append(board.placement)
        self._by_level = {
            level: sum(places) / len(places) for level, places in placed.items()
        }
        self._cut = (
            max((board.played for board in boards), default=0)
            - recent_days(boards) * _DAY_MS
        )
        self._recent = sum(1 for board in boards if board.played > self._cut)
        self._earlier = len(boards) - self._recent
        self._by_day = Counter(board.played // _DAY_MS for board in boards)

    def adjusted(self, members: Sequence[Board]) -> float:
        """The members' average placement, each compared with the boards that ended at its level."""
        apart = sum(
            board.placement - self._by_level.get(board.level, self._overall)
            for board in members
        )
        return self._overall + apart / len(members)

    def trend(self, members: Sequence[Board]) -> Trend | None:
        """The members' trend, or None when either side of the comparison has too few boards."""
        if min(self._recent, self._earlier) < _TREND_BOARDS:
            return None
        recent = [board.placement for board in members if board.played > self._cut]
        earlier = [board.placement for board in members if board.played <= self._cut]
        recent_share, earlier_share = (
            len(recent) / self._recent,
            len(earlier) / self._earlier,
        )
        by_day = Counter(board.played // _DAY_MS for board in members)
        return Trend(
            recent_share,
            earlier_share,
            sum(recent) / len(recent) if recent else None,
            sum(earlier) / len(earlier) if earlier else None,
            direction(recent_share, self._recent, earlier_share, self._earlier),
            tuple(
                (
                    datetime.fromtimestamp(day * _DAY_MS / 1000, UTC)
                    .date()
                    .isoformat(),
                    by_day[day] / total,
                )
                for day, total in sorted(self._by_day.items())
                if total >= _DAY_BOARDS
            ),
        )
