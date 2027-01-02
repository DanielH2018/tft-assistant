"""The build command: which selections get a page, and the names their comps keep."""

import dataclasses
import json
from datetime import UTC, datetime, timedelta
from itertools import cycle

import pytest
from narrow import present

from tft_assistant import build
from tft_assistant.build import build_page
from tft_assistant.comp_ids import CompIds
from tft_assistant.sets import GameSet, Patch
from tft_assistant.store import Store
from tft_assistant.web_page import snapshots_of


OLD = Patch("19.1", datetime(2026, 12, 1, tzinfo=UTC))
NEW = Patch(
    "19.2",
    datetime(2026, 12, 16, 12, tzinfo=UTC),
    announced=datetime(2026, 12, 15, 19, tzinfo=UTC),
)


def _match(number, boards, played):
    """A stored match that eight boards were played in."""
    participants = [
        {
            "placement": board.placement,
            "level": board.level,
            "last_round": board.last_round,
            "units": [
                {
                    "character_id": unit.character_id,
                    "tier": unit.stars,
                    "itemNames": list(unit.items),
                }
                for unit in board.units
            ],
            "traits": [
                {
                    "name": name,
                    "num_units": trait.units,
                    "tier_current": trait.tier,
                    "tier_total": trait.tiers,
                }
                for name, trait in board.riot_traits.items()
            ],
        }
        for board in boards
    ]
    info = {
        "tft_set_number": 19,
        "queue_id": 1100,
        "game_datetime": int(played.timestamp() * 1000),
        "participants": participants,
    }
    return {"metadata": {"match_id": f"NA1_{number}"}, "info": info}


def _page(store, static, tmp_path, monkeypatch):
    """The lists of the page a build writes, with the ids and names of the builds before it in `tmp_path`."""
    monkeypatch.setattr(
        GameSet, "load", lambda number: GameSet(19, "TFTSet19", 1100, (OLD, NEW))
    )
    monkeypatch.setattr(GameSet, "roster", lambda self, store: static)
    monkeypatch.setattr(build.comp_guides, "guides", lambda number: [])
    monkeypatch.setattr(build.comp_guides, "offers", lambda number: {})
    monkeypatch.setattr(build.guide_tables, "tables", lambda number: [])
    monkeypatch.setattr(build, "CompIds", lambda: CompIds(tmp_path / "comp-ids.json"))
    monkeypatch.setattr(build, "mirror", lambda snapshots, out: "")
    build_page(store, 19, tmp_path / "site")
    return json.loads(snapshots_of((tmp_path / "site" / "index.html").read_text()))


@pytest.mark.parametrize(
    ("new_matches", "shown", "waits"),
    [
        (
            124,
            "19.1",
            ["Patch 19.2 waits: it has 992 boards, and the page moves to it at 1000"],
        ),
        (125, "19.2", []),
    ],
    ids=["992 boards", "1,000 boards"],
)
def test_the_page_stays_on_the_old_patch_until_the_new_one_has_1000_boards(
    planted_boards,
    planted_static,
    tmp_path,
    monkeypatch,
    capsys,
    new_matches,
    shown,
    waits,
):
    """Comp A has 110 of each 210 new boards and 50 of each 150 old ones.

    Between the notes and the new patch's start, 200 matches are played that belong to neither.
    """
    store = Store(":memory:")
    old, new = (
        [one for one, _ in zip(cycle(boards), range(1000))]
        for boards in (planted_boards[60:], planted_boards)
    )
    played = [
        (old, OLD.starts, 125),
        (planted_boards[:8], NEW.announced, 200),
        (new, NEW.starts, new_matches),
    ]
    for boards, moment, matches in played:
        for at in range(matches):
            eight = [boards[(at * 8 + seat) % len(boards)] for seat in range(8)]
            store.add_match(
                "na1",
                _match(f"{moment:%d}_{at}", eight, moment + timedelta(seconds=at)),
            )

    first, *others = _page(store, planted_static, tmp_path, monkeypatch)

    assert (first["label"], first["boards"]) == (f"Patch {shown}", 1000)
    assert shown == "19.2" or not any(
        "19.2" in snapshot["label"] for snapshot in others
    )
    assert [
        line for line in capsys.readouterr().out.splitlines() if "waits" in line
    ] == waits


def test_a_comp_has_one_name_in_the_lists_of_a_patch_and_from_build_to_build_until_it_stops_fitting(
    planted_boards, planted_static, tmp_path, monkeypatch
):
    """Both comps read Alpha A1, and only comp B was played on the patch's last day, where that name is free.

    B's second name stands on its second carry, B3. With 21 of 80 B3s bare it holds too few items over
    all of B's boards and enough in one fifth of them. With 25 it holds too few in every fifth.
    """
    static = dataclasses.replace(
        planted_static,
        traits=planted_static.traits
        | {"T_B": dataclasses.replace(planted_static.traits["T_B"], name="Alpha")},
        units=planted_static.units
        | {"B1": dataclasses.replace(planted_static.units["B1"], name="A1")},
    )
    monkeypatch.setattr(build, "MIN_BOARDS", 64)
    comp_a, comp_b, noise = (
        planted_boards[:96],
        planted_boards[100:180],
        planted_boards[180:196],
    )

    def names_of_b(bare):
        store = Store(":memory:")
        stripped = [
            dataclasses.replace(
                board,
                units=tuple(
                    dataclasses.replace(unit, items=())
                    if unit.character_id == "B3"
                    else unit
                    for unit in board.units
                ),
            )
            for board in comp_b[:bare]
        ]
        for boards, moment in (
            (comp_a, OLD.starts),
            (
                [*stripped, *comp_b[bare:], *noise],
                present(NEW.announced) - timedelta(hours=2),
            ),
        ):
            for at in range(0, len(boards), 8):
                store.add_match(
                    "na1",
                    _match(
                        f"{moment:%d}_{at:03}",
                        boards[at : at + 8],
                        moment + timedelta(seconds=at),
                    ),
                )
        lists = [
            snapshot
            for snapshot in _page(store, static, tmp_path, monkeypatch)
            if snapshot["label"].startswith("Patch 19.1")
        ]
        assert len(lists) > 1
        return {
            comp["name"]
            for snapshot in lists
            for comp in snapshot["comps"]
            if "B1" in comp["core"]
        }

    assert names_of_b(bare=0) == {"Alpha Hunters"}
    assert names_of_b(bare=21) == {"Alpha Hunters"}
    assert names_of_b(bare=25) == {"Alpha A1 · B2"}
