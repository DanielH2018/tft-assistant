"""The id and the name each comp keeps from one analysis to the next.

Clustering finds a comp again with a slightly different core: a unit crosses the core threshold,
or a patch moves one. An id made from the core alone would change with it, and everything keyed
by the id, such as the comp a reader has open, would lose its comp. So a file remembers the core
each id last had, and a comp takes the id of the remembered core it shares the most units with.

A comp's name depends on the comps beside it, because two comps of one list never share a name, and
on figures that move with every match. So the file also remembers the name each id was last given
on each patch, and a comp keeps it until another one clearly wins.

The names are in a table of their own beside the sets' tables. Release 0.2.57 and earlier write
back a table they do not know, so they can read the file and lose nothing in it.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tft_assistant.paths import state_path

DEFAULT_PATH = state_path("keep/comp-ids.json", "~/.local/share/tft-assistant/comp-ids.json")

_SAME_COMP = 0.6
"""Two cores are one comp when the units they share are at least this share of the units either has.

A core of five that swaps one unit shares four of six, 0.67, and keeps its id. One that swaps two
shares three of seven, 0.43, and is a different comp.
"""


def _overlap(first: Sequence[str], second: Sequence[str]) -> float:
    return len(set(first) & set(second)) / len(set(first) | set(second))


def _same_comps(cores: Sequence[Sequence[str]], known: Mapping[str, Sequence[str]]) -> dict[int, str]:
    """The id in `known` of each core that is one comp with a core there, by the core's position.

    The closest pairs are taken first, and no core and no id is in two of them.
    """
    pairs = sorted(
        (
            (_overlap(core, remembered), position, comp_id)
            for position, core in enumerate(cores)
            for comp_id, remembered in known.items()
        ),
        key=lambda pair: (-pair[0], pair[1], pair[2]),
    )
    ids: dict[int, str] = {}
    for overlap, position, comp_id in pairs:
        if overlap >= _SAME_COMP and position not in ids and comp_id not in ids.values():
            ids[position] = comp_id
    return ids


def _new_id(core: Sequence[str], taken: set[str]) -> str:
    text = " ".join(sorted(core))
    while True:
        found = hashlib.sha1(text.encode()).hexdigest()[:10]
        if found not in taken:
            return found
        text += " " + found


@dataclass(frozen=True)
class Wish:
    """The names one comp of a list could have."""

    comp_id: str
    boards: int
    names: tuple[str, ...]
    """The names that fit it, the best first."""
    clear: bool
    """These names clearly win over a remembered one that is not among them."""


_NAMES = "names"


class CompIds:
    """The ids and the names of every set's comps, in one JSON file, for the lists of one build."""

    def __init__(self, path: Path | str = DEFAULT_PATH) -> None:
        self._path = Path(path)
        self._settled: dict[tuple[int, str], dict[str, str]] = {}

    def _read(self) -> dict[str, Any]:
        return json.loads(self._path.read_text()) if self._path.exists() else {}

    def _write(self, tables: dict[str, Any]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        scratch = self._path.with_suffix(".tmp")
        scratch.write_text(json.dumps(tables, indent=1, sort_keys=True))
        scratch.replace(self._path)

    def assign(self, set_number: int, cores: Sequence[Sequence[str]]) -> list[str]:
        """An id for each core, in order, and the file updated to hold them.

        A core takes the id of the remembered core of its set that it overlaps most, when the two
        are one comp. The cores of one call are different comps, so no two of them take one id. A
        core that matches nothing gets an id of its own. An id no core took stays in the file,
        because a comp that drops out of one analysis can return in the next.
        """
        every_set = self._read()
        known: dict[str, list[str]] = every_set.setdefault(str(set_number), {})

        ids = _same_comps(cores, known)
        for position, core in enumerate(cores):
            if position not in ids:
                ids[position] = _new_id(core, set(known) | set(ids.values()))
            known[ids[position]] = sorted(core)
        self._write(every_set)
        return [ids[position] for position in range(len(cores))]

    def name(self, set_number: int, patch: str, wishes: Sequence[Wish]) -> dict[str, str]:
        """The name of each comp of a list, by its id, and the file updated to hold them.

        The first list of a patch in a build settles the name of each comp in it, and the patch's
        later lists use that name. A comp not settled yet keeps the name it was last given on the
        patch while that name fits it or its wish is not clear. Otherwise it takes the best name
        that is free. The comp with the most boards chooses first, so of two comps that want
        one name the bigger has it.
        """
        tables = self._read()
        kept: dict[str, str] = tables.setdefault(_NAMES, {}).setdefault(str(set_number), {}).setdefault(patch, {})
        settled = self._settled.setdefault((set_number, patch), {})
        for wish in sorted(wishes, key=lambda wish: -wish.boards):
            if wish.comp_id in settled:
                continue
            last = kept.get(wish.comp_id)
            stays = last is not None and (last in wish.names or not wish.clear)
            free = (name for name in ((last,) if stays else ()) + wish.names if name not in settled.values())
            kept[wish.comp_id] = settled[wish.comp_id] = next(free, wish.names[0])
        self._write(tables)
        return {wish.comp_id: settled[wish.comp_id] for wish in wishes}
