"""The final boards of match payloads, eight to a match, as the fields an analysis reads."""

from __future__ import annotations

import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from functools import cache
from typing import Any


@dataclass(frozen=True)
class BoardUnit:
    character_id: str
    stars: int
    items: tuple[str, ...]


@dataclass(frozen=True)
class RiotTrait:
    """One line of Riot's own trait tally for a board, which is exact where static data is not."""

    units: int
    tier: int
    tiers: int


@dataclass(frozen=True)
class Board:
    match_id: str
    placement: int
    level: int
    last_round: int
    units: tuple[BoardUnit, ...]
    riot_traits: dict[str, RiotTrait]
    played: int = 0
    """When its match was played, in milliseconds since 1970."""


def boards(matches: Iterable[dict[str, Any]]) -> list[Board]:
    """Every final board of some matches.

    Boards repeat each other's units, and a selection holds 160,000 boards, so the boards of one
    call share one object for each unit, star level and set of items.
    """
    unit_of, trait_of = cache(BoardUnit), cache(RiotTrait)
    return [
        Board(
            match["metadata"]["match_id"],
            participant["placement"],
            participant["level"],
            participant["last_round"],
            tuple(
                unit_of(
                    unit["character_id"],
                    unit["tier"],
                    tuple(unit.get("itemNames") or ()),
                )
                for unit in participant["units"]
            ),
            {
                sys.intern(trait["name"]): trait_of(
                    trait["num_units"], trait["tier_current"], trait["tier_total"]
                )
                for trait in participant["traits"]
            },
            match["info"].get("game_datetime", 0),
        )
        for match in matches
        for participant in match["info"]["participants"]
    ]


def results(placements: Sequence[int]) -> tuple[float, float, float]:
    """The average of some boards' placements, the share in the top four and the share that won; zeros for no board."""
    if not placements:
        return 0.0, 0.0, 0.0
    return (
        sum(placements) / len(placements),
        sum(placement <= 4 for placement in placements) / len(placements),
        sum(placement == 1 for placement in placements) / len(placements),
    )
