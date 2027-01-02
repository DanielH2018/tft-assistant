import json

import pytest

from tft_assistant.scout.stage import Lobby, lobbies, lobby_of


def heat(name, *lobby_players):
    return {
        "__typename": "CompeteHeatStandings",
        "name": name,
        "sectionStandings": {
            "participants": [
                {"displayName": p} for players in lobby_players for p in players
            ]
        },
        "lobbies": [
            {
                "__typename": "CompeteLobbyStandings",
                "standings": {
                    "participants": [{"displayName": p, "rank": None} for p in players]
                },
                "games": [],
            }
            for players in lobby_players
        ],
    }


def page_of(*heats):
    """A page as Next.js ships it: the rendered data split across several pushed text chunks."""
    stream = "5f:" + json.dumps([{"heats": list(heats)}], separators=(",", ":")) + "\n"
    middle = len(stream) // 2
    pushes = [[0], [1, stream[:middle]], [1, stream[middle:]]]
    scripts = "".join(
        f"<script>self.__next_f.push({json.dumps(push)})</script>" for push in pushes
    )
    return f'<html><body><table><tr><td>decoy "__typename"</td></tr></table>{scripts}</body></html>'


PAGE = page_of(
    heat("Heat 1", ["TEAM Alpha", "Bravo"], ["Zed", 'Quote "Q" Name']),
    heat("Heat 2", ["Self", "Quake"]),
)


def test_lobbies_are_read_heat_by_heat_with_their_station_numbers():
    assert lobbies(PAGE) == [
        Lobby("Heat 1", 1, ("TEAM Alpha", "Bravo")),
        Lobby("Heat 1", 2, ("Zed", 'Quote "Q" Name')),
        Lobby("Heat 2", 1, ("Self", "Quake")),
    ]


def test_lobby_of_finds_a_player_without_regard_to_case_and_refuses_one_not_seated():
    assert lobby_of(PAGE, "self") == Lobby("Heat 2", 1, ("Self", "Quake"))
    with pytest.raises(LookupError, match="Nobody"):
        lobby_of(PAGE, "Nobody")


def test_a_stage_whose_lobbies_are_not_drawn_yet_says_so_rather_than_that_you_are_not_seated():
    with pytest.raises(LookupError, match="seats no one yet"):
        lobby_of(page_of(heat("Heat 1")), "Self")
