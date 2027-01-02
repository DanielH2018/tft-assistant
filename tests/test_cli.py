import dataclasses
import json
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from itertools import cycle

import pytest
from narrow import present

from tft_assistant import cli
from tft_assistant.build import snapshots_of
from tft_assistant.cli import build_page, comp_lines, describe_match
from tft_assistant.comp_ids import CompIds
from tft_assistant.comps import find_comps
from tft_assistant.sets import GameSet, Patch
from tft_assistant.store import Store


def test_the_comps_command_cuts_the_list_to_the_comps_most_boards_play_short_ones_too(
    planted_boards, planted_static
):
    """Comp A has 100 full boards of 110. Comp B has 80 of 120 here, so it is second by full boards and first by all."""
    full = next(
        board for board in planted_boards if board.units[0].character_id == "B1"
    )
    short = [dataclasses.replace(full, units=full.units[:6])] * 40
    report = find_comps([*planted_boards, *short], planted_static)

    played = [
        line for line in comp_lines(report, planted_static, top=1) if "core:" in line
    ]

    assert [line.split()[0] for line in played] == ["48.0%"]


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
    monkeypatch.setattr(cli.academy, "guides", lambda number: [])
    monkeypatch.setattr(cli.academy, "offers", lambda number: {})
    monkeypatch.setattr(cli.academy_tables, "tables", lambda number: [])
    monkeypatch.setattr(cli, "CompIds", lambda: CompIds(tmp_path / "comp-ids.json"))
    monkeypatch.setattr(cli, "mirror", lambda snapshots, out: "")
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
    monkeypatch.setattr(cli, "MIN_BOARDS", 64)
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


def test_a_patch_with_no_boards_yet_ends_the_comps_command_with_a_message(
    planted_static, monkeypatch
):
    monkeypatch.setattr(
        GameSet, "load", lambda number: GameSet(19, "TFTSet19", 1100, (OLD, NEW))
    )
    monkeypatch.setattr(GameSet, "roster", lambda self, store: planted_static)
    monkeypatch.setattr(cli, "Store", lambda: Store(":memory:"))
    monkeypatch.setattr(sys, "argv", ["tft", "comps", "--set", "19", "--patch", "19.2"])

    with pytest.raises(
        SystemExit, match="holds no ranked match of set 19 from 2026-12-16"
    ):
        cli.main()


def test_describe_match_reports_mechanic_fields_and_no_player_identity():
    participant = {
        "puuid": "secret-puuid",
        "riotIdGameName": "SomePlayer",
        "placement": 1,
        "level": 9,
        "last_round": 38,
        "gold_left": 3,
        "augments": ["TFT_Augment_A"],
        "units": [{"character_id": "TFT_Unit", "tier": 2, "itemNames": ["TFT_Item_A"]}],
        "traits": [{"name": "TFT_Trait", "num_units": 4, "tier_current": 2}],
    }
    match = {
        "metadata": {"match_id": "NA1_1", "participants": ["secret-puuid"]},
        "info": {
            "game_version": "Version 1.2",
            "encounterId": "E1",
            "participants": [participant],
        },
    }

    report = "\n".join(describe_match(match))

    assert "info.encounterId" in report and "info.participants[].augments" in report
    assert "secret-puuid" not in report and "SomePlayer" not in report


def test_the_cli_loads_no_analysis_library_until_a_command_analyses():
    """`tft serve` runs in a small container, and numpy and scikit-learn cost it 100 MB."""
    loaded = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys, tft_assistant.cli; print(sorted({'numpy', 'sklearn'} & set(sys.modules)))",
        ],
        capture_output=True,
        text=True,
        check=True,
    )

    assert loaded.stdout.strip() == "[]"
