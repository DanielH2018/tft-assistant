"""Write a selection's boards beside the page, for the explorer to filter in the browser.

The explorer asks questions the comp list cannot answer, such as how a unit does with one item,
so it needs every board and not an analysis of them. A selection holds up to 160,000 boards, and
a browser that makes objects of them freezes for a second. So the file holds columns of small
numbers, which the page reads in place as typed arrays, and it holds what the page would
otherwise work out for each board: the active traits, from Riot's own tally, and each radiant
item as its base.

The tables the Explorer tab opens with count every board, so `write` counts them here too and the
page shows them before it has the file.

The file, compressed with gzip, which the page undoes itself:

    header length    four bytes, the lowest first
    header           JSON: how many boards, and the names that the numbers below stand for
    placement        a number a board
    level            a number a board
    unit count       a number a board
    unit             a number a unit, board after board
    stars and items  a number a unit: the stars times four plus how many items it holds
    item             a number an item, unit after unit
    trait count      a number a board
    trait            a number an active trait: its place in the header's list of [trait, breakpoint]

A number is one byte, or two bytes, the lowest first, in a column whose list of names is longer
than 256. The boards are in the order of their units, which takes a third off the file. Nothing
in it is about the player. A unit or an item the page does not name is left out.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from tft_assistant.boards import Board

EXPLORER_DIR = "explorer"

_MOST_ITEMS = 3

_KEPT_SECONDS = 24 * 3600
"""How long a board file outlives the last build that named it, for the pages opened before that build."""


@dataclass(frozen=True, slots=True)
class _Row:
    """A board as the explorer counts it."""

    units: tuple[tuple[str, int, tuple[str, ...]], ...]
    """Each unit with its stars and its items, in the order of the names."""
    placement: int
    level: int
    traits: tuple[tuple[str, int], ...]
    """Each active trait with the breakpoint Riot's count of it reaches."""


def _reader(snapshot: dict[str, Any]) -> Callable[[Board], _Row]:
    """What reads a board as a row of the names `snapshot` holds."""
    units, items, traits = snapshot["units"], snapshot["items"], snapshot["traits"]
    based = {item: entry["radiant_of"] if entry["radiant_of"] in items else item for item, entry in items.items()}

    # Boards repeat each other's builds and traits, so each is made once and shared.
    @cache
    def known(unit: str, stars: int, held: tuple[str, ...]) -> tuple[str, int, tuple[str, ...]]:
        return unit, stars, tuple(sorted([based[item] for item in held if item in based][:_MOST_ITEMS]))

    @cache
    def active(tally: tuple[tuple[str, int], ...]) -> tuple[tuple[str, int], ...]:
        # The step comes from the count and not from Riot's tier, because several tiers can share one count.
        reached = ((trait, [at for at in traits[trait]["breakpoints"] if at <= count]) for trait, count in tally if trait in traits)
        return tuple((trait, points[-1]) for trait, points in reached if points)

    def read(board: Board) -> _Row:
        kept = sorted(known(unit.character_id, unit.stars, unit.items) for unit in board.units if unit.character_id in units)
        tally = tuple(sorted((trait, line.units) for trait, line in board.riot_traits.items() if line.tier))
        return _Row(tuple(kept), board.placement, board.level, active(tally))

    return read


def _column(numbers: Iterable[int], names: Sequence[Any] = ()) -> bytes:
    if len(names) <= 256:
        return bytes(numbers)
    return b"".join(number.to_bytes(2, "little") for number in numbers)


def _encode(rows: Sequence[_Row]) -> bytes:
    rows = sorted(rows, key=lambda row: ([unit for unit, _, _ in row.units], row.placement, row.level, row.units))
    held = [unit for row in rows for unit in row.units]
    units = sorted({unit for unit, _, _ in held})
    items = sorted({item for _, _, worn in held for item in worn})
    traits = sorted({trait for row in rows for trait in row.traits})
    unit_number, item_number, trait_number = ({name: at for at, name in enumerate(names)} for names in (units, items, traits))
    header = json.dumps({"boards": len(rows), "units": units, "items": items, "traits": traits}, separators=(",", ":")).encode()
    return b"".join(
        [
            len(header).to_bytes(4, "little"),
            header,
            _column(row.placement for row in rows),
            _column(row.level for row in rows),
            _column(len(row.units) for row in rows),
            _column((unit_number[unit] for unit, _, _ in held), units),
            _column(stars * 4 + len(worn) for _, stars, worn in held),
            _column((item_number[item] for _, _, worn in held for item in worn), items),
            _column(len(row.traits) for row in rows),
            _column((trait_number[trait] for row in rows for trait in row.traits), traits),
        ]
    )


def _opening(rows: Sequence[_Row]) -> dict[str, Any]:
    """The tallies of every board, which the page makes itself for the boards that pass a filter.

    A tally is a list: boards, placements summed, top 4s, wins, and how far the placements are
    from the average of the boards that ended at the same level, summed.
    """
    levels: dict[int, list[int]] = {}
    for row in rows:
        levels.setdefault(row.level, []).append(row.placement)
    usual = {level: sum(places) / len(places) for level, places in levels.items()}
    every = [0, 0, 0, 0, 0.0]
    units: dict[str, list[float]] = {}
    items: dict[str, list[float]] = {}
    traits: dict[tuple[str, int], list[float]] = {}

    def tally_of(table: dict[Any, list[float]], key: Any) -> list[float]:
        tally = table.get(key)
        if tally is None:
            tally = table[key] = [0, 0, 0, 0, 0.0]
        return tally

    for row in rows:
        apart = row.placement - usual[row.level]
        tallies = [every]
        tallies += [tally_of(units, unit) for unit in {unit for unit, _, _ in row.units}]
        tallies += [tally_of(items, item) for item in {item for _, _, worn in row.units for item in worn}]
        tallies += [tally_of(traits, trait) for trait in row.traits]
        for tally in tallies:
            tally[0] += 1
            tally[1] += row.placement
            tally[2] += row.placement <= 4
            tally[3] += row.placement == 1
            tally[4] += apart

    def told(tally: Sequence[float]) -> list[float]:
        return [*tally[:4], round(tally[4], 2)]

    return {
        "all": told(every),
        "units": {unit: told(tally) for unit, tally in sorted(units.items())},
        "items": {item: told(tally) for item, tally in sorted(items.items())},
        "traits": {f"{at} {trait}": told(tally) for (trait, at), tally in sorted(traits.items())},
    }


def write(boards: Sequence[Board], snapshot: dict[str, Any], site: Path) -> dict[str, Any]:
    """Write the boards under `site`, and return what the snapshot tells the explorer.

    `explorer` is the file's path relative to the page. The file is named by a digest of its
    content, so two selections of the same matches share one file and a browser may keep it for
    good. `explorer_opening` is the tallies of every board.
    """
    rows = list(map(_reader(snapshot), boards))
    # The time of writing stays out of the file, so the same boards make the same file.
    content = gzip.compress(_encode(rows), 9, mtime=0)
    path = f"{EXPLORER_DIR}/{hashlib.sha256(content).hexdigest()[:20]}.gz"
    (site / EXPLORER_DIR).mkdir(parents=True, exist_ok=True)
    (site / path).write_bytes(content)
    return {"explorer": path, "explorer_opening": _opening(rows)}


def prune(site: Path, kept: Iterable[str]) -> None:
    """Remove the board files under `site` that no build has named for a day.

    `kept` is the files this build names. A build writes each file it names again, so a file's
    modification time is the last build that named it.
    """
    folder = site / EXPLORER_DIR
    if folder.is_dir():
        for unnamed in set(folder.iterdir()) - {site / path for path in kept}:
            if time.time() - unnamed.stat().st_mtime > _KEPT_SECONDS:
                unnamed.unlink()
