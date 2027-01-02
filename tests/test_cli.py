import dataclasses
import subprocess
import sys
from datetime import UTC, datetime

import pytest

from tft_assistant import cli
from tft_assistant.cli import comp_lines, describe_match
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


PATCH = Patch("19.2", datetime(2026, 12, 16, 12, tzinfo=UTC))


def test_a_patch_with_no_boards_yet_ends_the_comps_command_with_a_message(
    planted_static, monkeypatch
):
    monkeypatch.setattr(
        GameSet, "load", lambda number: GameSet(19, "TFTSet19", 1100, (PATCH,))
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
