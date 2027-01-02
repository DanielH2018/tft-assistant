"""A set's own facts: its static-data source, its ranked queue and its patch calendar.

A match payload carries no patch number, so the calendar here is what turns a patch name into
the time window a Selection filters on. The set file's calendar opens the set, and Riot's
published patch notes add each patch after its first entry (`patch_notes`).

The regions get a patch hours apart, and no match says which patch it was played on. So the
notes end the patch before, and the new patch starts once every region has it. The matches
between the two moments belong to neither patch.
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

ROLLOUT = timedelta(hours=17.5)
"""How long after its notes come out a patch starts: by then every region has it."""


def latest_set_number(sets_dir: Path = SETS_DIR) -> int:
    return max(int(entry.name) for entry in sets_dir.iterdir() if entry.is_dir())


@dataclass(frozen=True)
class Patch:
    name: str
    starts: datetime
    announced: datetime | None = None
    """When the notes came out, which ends the patch before. Without it, this patch's start does."""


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
    star_traits: frozenset[str] = frozenset()
    """The traits that count each unit's star level. No source marks one, so the set file names them."""

    @classmethod
    def load(
        cls,
        number: int,
        sets_dir: Path = SETS_DIR,
        published: Callable[
            [int], Sequence[tuple[str, datetime]]
        ] = patch_notes.published,
    ) -> GameSet:
        """A set's facts, its calendar extended by the patches Riot published notes for since it opens.

        An entry of the set file wins over a published patch of the same name, and a published
        patch announced before the file's first entry is not this set's.
        """
        with (sets_dir / str(number) / "set.toml").open("rb") as file:
            facts = tomllib.load(file)
        written = {p["name"]: Patch(p["name"], p["starts"]) for p in facts["patches"]}
        opens = min(patch.starts for patch in written.values())
        derived = {
            name: Patch(name, out + ROLLOUT, out)
            for name, out in published(number)
            if out > opens
        }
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
            frozenset(facts.get("star_traits", ())),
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
                data_dragon.Observed.of(
                    store.matches(store.capped(self.selection(), ROSTER_MATCHES))
                ),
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
        return self.mark_traits(static)

    def mark_traits(self, static: StaticData) -> StaticData:
        """`static` with each trait marked as the set file names it: an origin, or one that counts stars."""
        traits = {
            name: replace(
                trait,
                origin=name in self.origins,
                counts_stars=name in self.star_traits,
            )
            for name, trait in static.traits.items()
        }
        return replace(static, traits=traits)

    def window(self, patch: str) -> tuple[datetime, datetime | None]:
        """The matches that are a patch's: from its start until the next patch's notes come out, or open-ended."""
        for index, candidate in enumerate(self.patches):
            if candidate.name == patch:
                following = self.patches[index + 1 :]
                return candidate.starts, following[0].announced or following[
                    0
                ].starts if following else None
        raise KeyError(
            f"set {self.number} has no patch {patch!r}; it has {[p.name for p in self.patches]}"
        )

    def patch_at(self, moment: datetime) -> str | None:
        """The latest patch that has started at a moment, or None before the calendar's first entry."""
        live = [patch.name for patch in self.patches if patch.starts <= moment]
        return live[-1] if live else None

    def live_patch(self, now: datetime, enough: Callable[[Selection], bool]) -> Patch:
        """The patch a page built at `now` is about: the latest one that has started and has `enough` matches.

        A patch that has just started has few matches, and the page stays on the one before it
        until it has enough. When no patch has, it is the latest that has started.
        """
        begun = [patch.name for patch in self.patches].index(
            self.patch_at(now) or self.patches[0].name
        )
        candidates = self.patches[begun::-1]
        return next(
            (patch for patch in candidates if enough(self.selection(patch=patch.name))),
            candidates[0],
        )

    def patch_before(self, patch: Patch) -> Patch | None:
        at = self.patches.index(patch)
        return self.patches[at - 1] if at else None

    def standing_selections(
        self, now: datetime, live: Patch
    ) -> list[tuple[str, str, Selection]]:
        """The selections a build always produces, each with the label the page shows for it and the patch it covers.

        The selection of every match of the set covers no one patch, and has the set's name there.

        The last days of a `live` patch that has ended are the days before its end.
        """
        _, ends = self.window(live.name)
        latest = min(now, ends) if ends else now
        standing = [
            (f"Patch {live.name}", live.name, self.selection(patch=live.name)),
            (
                f"Patch {live.name}, last 3 days",
                live.name,
                self.selection(patch=live.name, since=latest - timedelta(days=3)),
            ),
            (
                f"Patch {live.name}, last 24 hours",
                live.name,
                self.selection(patch=live.name, since=latest - timedelta(days=1)),
            ),
        ]
        if previous := self.patch_before(live):
            standing.append(
                (
                    f"Patch {previous.name}",
                    previous.name,
                    self.selection(patch=previous.name),
                )
            )
        standing.append(
            (
                f"Set {self.number}, every stored match",
                f"Set {self.number}",
                self.selection(),
            )
        )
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
