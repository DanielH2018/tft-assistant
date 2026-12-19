"""A set's own facts: its static-data source, its ranked queue and its patch calendar.

A match payload carries no patch number, so the calendar here is what turns a patch name into
the time window a Selection filters on. The set file's calendar opens the set, and Riot's
published patch notes add each patch after its first entry (`patch_notes`).
"""

from __future__ import annotations

import tomllib
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from pathlib import Path

from tft_assistant import data_dragon, patch_notes
from tft_assistant.static_data import StaticData, document, planner_codes
from tft_assistant.store import Selection, Store

SETS_DIR = Path(__file__).parent / "data" / "sets"
ROSTER_MATCHES = 20_000
"""The newest matches whose boards give a Data Dragon set its traits and breakpoints."""


def latest_set_number(sets_dir: Path = SETS_DIR) -> int:
    return max(int(entry.name) for entry in sets_dir.iterdir() if entry.is_dir())


@dataclass(frozen=True)
class Patch:
    name: str
    starts: datetime
    notes: str | None = None
    """The address of Riot's notes for the patch, when the calendar names one."""


@dataclass(frozen=True)
class GameSet:
    number: int
    static_data: str
    ranked_queue: int
    patches: tuple[Patch, ...]
    defensive_components: tuple[str, ...] = ()
    offensive_components: tuple[str, ...] = ()
    artifact_prefixes: tuple[str, ...] = ()
    source: str = "community-dragon"
    """Where the roster comes from: "community-dragon", or "data-dragon" for a set it lacks."""
    origins: frozenset[str] = frozenset()
    """The traits that are origins. No source marks one, so the set file names them."""

    @classmethod
    def load(
        cls,
        number: int,
        sets_dir: Path = SETS_DIR,
        published: Callable[[int], Sequence[tuple[str, datetime, str]]] = patch_notes.published,
    ) -> GameSet:
        """A set's facts, its calendar extended by the patches Riot published notes for since it opens.

        An entry of the set file wins over a published patch of the same name, and a published
        patch that starts before the file's first entry is not this set's.
        """
        with (sets_dir / str(number) / "set.toml").open("rb") as file:
            facts = tomllib.load(file)
        written = {p["name"]: Patch(p["name"], p["starts"], p.get("notes")) for p in facts["patches"]}
        opens = min(patch.starts for patch in written.values())
        derived = {name: Patch(name, starts, notes) for name, starts, notes in published(number) if starts > opens}
        patches = sorted((derived | written).values(), key=lambda p: p.starts)
        return cls(
            number,
            facts["static_data"],
            facts["ranked_queue"],
            tuple(patches),
            tuple(facts.get("defensive_components", ())),
            tuple(facts.get("offensive_components", ())),
            tuple(facts.get("artifact_prefixes", ())),
            facts.get("source", "community-dragon"),
            frozenset(facts.get("origins", ())),
        )

    def roster(self, store: Store) -> StaticData:
        """This set's units, traits and items, with the facts the set file adds to them.

        A set Community Dragon does not describe reads its roster from Data Dragon, and the
        traits of its units and the breakpoints of its traits from the boards `store` holds.
        """
        if self.source == "data-dragon":
            version, files = data_dragon.documents()
            static = data_dragon.roster(
                version,
                files,
                document(),
                data_dragon.Observed.of(store.matches(store.capped(self.selection(), ROSTER_MATCHES))),
                self.static_data,
                self.defensive_components,
                self.offensive_components,
                self.artifact_prefixes,
            )
        else:
            static = StaticData.from_document(
                document(),
                self.static_data,
                self.defensive_components,
                self.offensive_components,
                planner_codes(self.static_data),
                self.artifact_prefixes,
            )
        return self.mark_origins(static)

    def mark_origins(self, static: StaticData) -> StaticData:
        """`static` with each trait the set file names as an origin marked as one."""
        return replace(static, traits={name: replace(trait, origin=name in self.origins) for name, trait in static.traits.items()})

    def window(self, patch: str) -> tuple[datetime, datetime | None]:
        """When a patch was live: from its start to the next patch's start, or open-ended."""
        for index, candidate in enumerate(self.patches):
            if candidate.name == patch:
                following = self.patches[index + 1 :]
                return candidate.starts, following[0].starts if following else None
        raise KeyError(f"set {self.number} has no patch {patch!r}; it has {[p.name for p in self.patches]}")

    def patch_at(self, moment: datetime) -> str | None:
        """The patch live at a moment, or None before the calendar's first entry."""
        live = [patch.name for patch in self.patches if patch.starts <= moment]
        return live[-1] if live else None

    def standing_selections(self, now: datetime) -> list[tuple[str, Selection]]:
        """The selections a build always produces, each with the label the page shows for it."""
        live = self.patches[-1].name
        standing = [
            (f"Patch {live}", self.selection(patch=live)),
            (f"Patch {live}, last 3 days", self.selection(patch=live, since=now - timedelta(days=3))),
            (f"Patch {live}, last 24 hours", self.selection(patch=live, since=now - timedelta(days=1))),
        ]
        if len(self.patches) > 1:
            previous = self.patches[-2].name
            standing.append((f"Patch {previous}", self.selection(patch=previous)))
        standing.append((f"Set {self.number}, every stored match", self.selection()))
        return standing

    def selection(
        self,
        *,
        patch: str | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
        platforms: tuple[str, ...] = (),
    ) -> Selection:
        """Ranked matches of this set, narrowed to a patch, a time window, or both."""
        if patch:
            starts, ends = self.window(patch)
            since = max(since, starts) if since else starts
            until = min(until, ends) if until and ends else until or ends
        return Selection(self.number, self.ranked_queue, since, until, platforms)
