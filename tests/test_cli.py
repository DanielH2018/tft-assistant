import dataclasses
import json
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from itertools import cycle

import pytest

from tft_assistant import cli
from tft_assistant.build import snapshots_of
from tft_assistant.cli import build_page, comp_lines, describe_match
from tft_assistant.comp_ids import CompIds
from tft_assistant.comps import find_comps
from tft_assistant.sets import GameSet, Patch
from tft_assistant.store import Store


def test_the_comps_command_cuts_the_list_to_the_comps_most_boards_play_short_ones_too(planted_boards, planted_static):
    """Comp A has 100 full boards of 110. Comp B has 80 of 120 here, so it is second by full boards and first by all."""
    full = next(board for board in planted_boards if board.units[0].character_id == "B1")
    short = [dataclasses.replace(full, units=full.units[:6])] * 40
    report = find_comps([*planted_boards, *short], planted_static)

    played = [line for line in comp_lines(report, planted_static, top=1) if "core:" in line]

    assert [line.split()[0] for line in played] == ["48.0%"]


OLD = Patch("19.1", datetime(2026, 12, 1, tzinfo=UTC))
NEW = Patch("19.2", datetime(2026, 12, 16, 12, tzinfo=UTC), announced=datetime(2026, 12, 15, 19, tzinfo=UTC))


def _match(number, boards, played):
    """A stored match that eight boards were played in."""
    participants = [
        {
            "placement": board.placement,
            "level": board.level,
            "last_round": board.last_round,
            "units": [{"character_id": unit.character_id, "tier": unit.stars, "itemNames": list(unit.items)} for unit in board.units],
            "traits": [{"name": name, "num_units": trait.units, "tier_current": trait.tier, "tier_total": trait.tiers} for name, trait in board.riot_traits.items()],
        }
        for board in boards
    ]
    info = {"tft_set_number": 19, "queue_id": 1100, "game_datetime": int(played.timestamp() * 1000), "participants": participants}
    return {"metadata": {"match_id": f"NA1_{number}"}, "info": info}


@pytest.mark.parametrize(
    ("new_matches", "shown", "baseline", "waits"),
    [(124, "19.1", {"kind": "none"}, ["Patch 19.2 waits: it has 992 boards, and the page moves to it at 1000"]), (125, "19.2", {"kind": "patch", "label": "Patch 19.1"}, [])],
    ids=["992 boards", "1,000 boards"],
)
def test_the_page_stays_on_the_old_patch_until_the_new_one_has_1000_boards(
    planted_boards, planted_static, tmp_path, monkeypatch, capsys, new_matches, shown, baseline, waits
):
    """Comp A has 110 of each 210 new boards and 50 of each 150 old ones.

    Between the notes and the new patch's start, 200 matches are played that belong to neither.
    """
    store = Store(":memory:")
    old, new = ([one for one, _ in zip(cycle(boards), range(1000))] for boards in (planted_boards[60:], planted_boards))
    played = [(old, OLD.starts, 125), (planted_boards[:8], NEW.announced, 200), (new, NEW.starts, new_matches)]
    for boards, moment, matches in played:
        for at in range(matches):
            eight = [boards[(at * 8 + seat) % len(boards)] for seat in range(8)]
            store.add_match("na1", _match(f"{moment:%d}_{at}", eight, moment + timedelta(seconds=at)))
    monkeypatch.setattr(GameSet, "load", lambda number: GameSet(19, "TFTSet19", 1100, (OLD, NEW)))
    monkeypatch.setattr(GameSet, "roster", lambda self, store: planted_static)
    monkeypatch.setattr(cli.academy, "guides", lambda number: [])
    monkeypatch.setattr(cli, "CompIds", lambda: CompIds(tmp_path / "comp-ids.json"))
    monkeypatch.setattr(cli, "mirror", lambda snapshots, out: "")

    build_page(store, 19, tmp_path / "site")

    first, *others = json.loads(snapshots_of((tmp_path / "site" / "index.html").read_text()))
    assert (first["label"], first["boards"]) == (f"Patch {shown}", 1000)
    assert (first["meta"]["patch"], first["meta"]["baseline"]) == (shown, baseline)
    assert shown == "19.2" or not any("19.2" in snapshot["label"] for snapshot in others)
    assert [line for line in capsys.readouterr().out.splitlines() if "waits" in line] == waits
    if shown == "19.2":
        before, after = (sum(board.units[0].character_id == "A1" for board in boards) / 1000 for boards in (old, new))
        comp_a, riser = first["comps"][0], first["meta"]["risers"][0]
        assert (riser["id"], comp_a["share"], riser["share_change"]) == (comp_a["id"], after, pytest.approx(after - before))


def test_a_patch_with_no_boards_yet_ends_the_comps_command_with_a_message(planted_static, monkeypatch):
    monkeypatch.setattr(GameSet, "load", lambda number: GameSet(19, "TFTSet19", 1100, (OLD, NEW)))
    monkeypatch.setattr(GameSet, "roster", lambda self, store: planted_static)
    monkeypatch.setattr(cli, "Store", lambda: Store(":memory:"))
    monkeypatch.setattr(sys, "argv", ["tft", "comps", "--set", "19", "--patch", "19.2"])

    with pytest.raises(SystemExit, match="holds no ranked match of set 19 from 2026-12-16"):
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
        "info": {"game_version": "Version 1.2", "encounterId": "E1", "participants": [participant]},
    }

    report = "\n".join(describe_match(match))

    assert "info.encounterId" in report and "info.participants[].augments" in report
    assert "secret-puuid" not in report and "SomePlayer" not in report


def test_the_cli_loads_no_analysis_library_until_a_command_analyses():
    """`tft serve` runs in a small container, and numpy and scikit-learn cost it 100 MB."""
    loaded = subprocess.run(
        [sys.executable, "-c", "import sys, tft_assistant.cli; print(sorted({'numpy', 'sklearn'} & set(sys.modules)))"],
        capture_output=True,
        text=True,
        check=True,
    )

    assert loaded.stdout.strip() == "[]"
