import dataclasses
import subprocess
import sys

from tft_assistant.cli import comp_lines, describe_match
from tft_assistant.comps import find_comps


def test_the_comps_command_cuts_the_list_to_the_comps_most_boards_play_short_ones_too(planted_boards, planted_static):
    """Comp A has 100 full boards of 110. Comp B has 80 of 120 here, so it is second by full boards and first by all."""
    full = next(board for board in planted_boards if board.units[0].character_id == "B1")
    short = [dataclasses.replace(full, units=full.units[:6])] * 40
    report = find_comps([*planted_boards, *short], planted_static)

    played = [line for line in comp_lines(report, planted_static, top=1) if "core:" in line]

    assert [line.split()[0] for line in played] == ["48.0%"]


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
