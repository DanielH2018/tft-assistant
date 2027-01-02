"""Build the page: analyse each standing selection of a set, and write the site around the results."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from tft_assistant import comp_guides, explorer, guide_tables
from tft_assistant.boards import boards
from tft_assistant.comp_ids import CompIds
from tft_assistant.comps import find_comps
from tft_assistant.icons import mirror
from tft_assistant.paths import prune_unnamed
from tft_assistant.sets import GameSet
from tft_assistant.snapshot import build_snapshot
from tft_assistant.store import Selection, Store
from tft_assistant.web_page import build_site

MIN_BOARDS = 1000
"""A selection with fewer boards gets no snapshot: clustering that few finds noise, not comps."""

_MATCH_BOARDS = 8

MAX_MATCHES = 20_000
"""A selection with more matches is analysed from its newest 20,000, about 160,000 boards.

An unattended store grows by tens of thousands of matches a day, and a build holds every board
of a selection in memory: 13,600 matches took 790 MB on 2026-11-26. The cap keeps a build near
1 GB however long the store has run.
"""


def build_page(store: Store, set_number: int, out: Path) -> None:
    """Analyse each standing selection of a set that has enough boards, and write the page."""
    game_set = GameSet.load(set_number)
    static = comp_guides.with_offers(
        game_set.roster(store), comp_guides.offers(set_number)
    )
    guides = comp_guides.guides(set_number)
    tables = guide_tables.tables(set_number)
    print(f"{len(guides)} guides and {len(tables)} tables")
    now, snapshots, built = datetime.now(UTC), [], {}

    def held(selection: Selection) -> int:
        return store.count(selection) * _MATCH_BOARDS

    live = game_set.live_patch(now, lambda selection: held(selection) >= MIN_BOARDS)
    started = game_set.patch_at(now)
    if started and started != live.name:
        print(
            f"Patch {started} waits: it has {held(game_set.selection(patch=started))} boards, and the page moves to it at {MIN_BOARDS}"
        )
    ids = CompIds()
    for label, patch, standing in game_set.standing_selections(now, live):
        selection = store.capped(standing, MAX_MATCHES)
        if selection is not standing:
            label += f", newest {MAX_MATCHES:,} matches"
        if selection in built:
            print(f"skipped {label}: the same matches as {built[selection]}")
            continue
        found = boards(store.matches(selection))
        if len(found) < MIN_BOARDS:
            print(
                f"skipped {label}: {len(found)} boards, and a snapshot needs {MIN_BOARDS}"
            )
            continue
        built[selection] = label
        report = find_comps(found, static)
        snapshots.append(
            build_snapshot(
                label,
                selection,
                found,
                report,
                static,
                built_at=now,
                newest_match=store.newest(selection),
                ids=ids,
                patch=patch,
                floors=store.floors(),
                guides=guides,
            )
        )
        snapshots[-1] |= explorer.write(found, snapshots[-1], out) | {"tables": tables}
        print(
            f"built {label}: {len(found)} boards, {len(snapshots[-1]['comps'])} comps"
        )
    prune_unnamed(
        out / explorer.EXPLORER_DIR,
        [out / snapshot["explorer"] for snapshot in snapshots],
    )
    print(mirror(snapshots, out))
    print(f"wrote {build_site(snapshots, out)}")
