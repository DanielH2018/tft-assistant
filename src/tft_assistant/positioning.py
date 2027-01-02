"""The row a unit usually stands in, for a board nobody has positioned by hand.

A match payload records no positions, so this is a default from what the static data does say:
a unit's attack range, and its role where the range is missing. Where it gives neither, the
set's own boards say which units are built as tanks. The page places a comp's units
within their rows, because the units on a board depend on the flex units picked there.
"""

from __future__ import annotations

from collections.abc import Sequence

from tft_assistant.boards import Board
from tft_assistant.comp_detail import items_held
from tft_assistant.static_data import StaticData, Unit

ROWS = 4

_FRONT_ROLES = ("Tank", "Fighter")
_JUDGED_BOARDS = 20
# Lower than `comp_detail._TANK_SHARE`, which names a comp's one main tank: a front-line unit
# often carries an offensive item too.
_FRONT_SHARE = 0.5


def built_as_tanks(boards: Sequence[Board], static: StaticData) -> set[str]:
    """The units whose finished items on these boards are half or more defensive.

    A unit that holds a finished item on fewer than `_JUDGED_BOARDS` of them is not judged.
    """
    itemised, held, defensive = items_held(boards, static)
    return {
        unit
        for unit, count in itemised.items()
        if count >= _JUDGED_BOARDS and defensive[unit] >= _FRONT_SHARE * held[unit]
    }


def usual_row(unit: Unit, built_as_tank: bool = False) -> int:
    """The row a unit usually takes: 0 is the front row and `ROWS - 1` the back.

    `built_as_tank` counts only for a unit the static data gives no range and no role.
    """
    if unit.attack_range >= 1:
        return min(int(unit.attack_range), ROWS) - 1
    front = unit.role.endswith(_FRONT_ROLES) if unit.role else built_as_tank
    return 0 if front else ROWS - 1
