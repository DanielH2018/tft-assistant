import json

from tft_assistant.scout import prefetch as prefetch_module
from tft_assistant.scout import name_search
from tft_assistant.scout.stage import Lobby
from tft_assistant.scout.prefetch import Windows, prefetch
from tft_assistant.riot import Rank
from tft_assistant.scout.report import IdBook, MatchCache, resolve, scout

from narrow import present
from test_scout_report import SET, FakeRiot, gold, meta_with, payload


def caches(tmp_path):
    return {
        "book": IdBook(tmp_path / "ids.json"),
        "cache": MatchCache(tmp_path / "m"),
        "windows": Windows(tmp_path / "w.jsonl"),
    }


def field_riot():
    return FakeRiot(
        [
            ("Self#HOME", "me", "na1", gold(1)),
            ("LOI Rival#XYZ", "rival", "na1", Rank("CHALLENGER", "I", 900, 1, 1)),
            ("Tagged#NA1", "tagged", "na1", gold(5)),
            ("Broken#NA1", "broken", "na1", gold(3)),
        ],
        {
            "me": [payload("M1", "me", 2), payload("M2", "me", 3)],
            "rival": [payload("R1", "rival", 1), payload("R2", "rival", 4)],
            "tagged": [payload("T1", "tagged", 5)],
        },
        broken={"broken"},
    )


def run(riot, tmp_path, players, searched, games=30):
    return prefetch(
        riot,
        players,
        "Self",
        game_set=SET,
        games=games,
        given_ids={"SELF": "Self#HOME"},
        search=lambda platform, name: (
            searched.append(name)
            or {"Rival": "LOI Rival#XYZ", "Broken": "Broken#NA1"}.get(name)
        ),
        log=lambda line: None,
        **caches(tmp_path),
    )


def test_prefetch_reads_every_player_it_finds_never_searches_you_and_lists_who_needs_an_id(
    tmp_path,
):
    riot = field_riot()
    searched = []

    field = run(
        riot,
        tmp_path,
        ["Rival", "self", "Tagged", "Ghost", "Broken", "rival"],
        searched,
    )

    assert sorted(identity.riot_id for identity in field.found) == [
        "LOI Rival#XYZ",
        "Self#HOME",
        "Tagged#NA1",
    ]
    assert field.missing == ("Ghost",)
    assert [name for name, _ in field.failed] == ["Broken"]
    assert searched == ["Rival", "Tagged", "Ghost", "Broken"]
    assert sorted(riot.fetched) == ["M1", "M2", "R1", "R2", "T1"]


def test_prefetch_reads_the_first_games_highest_ranked_first_then_guesses_tags_then_reads_the_rest(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(prefetch_module, "FIRST_GAMES", 1)
    riot = field_riot()

    run(riot, tmp_path, ["Self", "Rival", "Tagged"], [], games=2)

    assert riot.fetched == ["R1", "M1", "R2", "T1", "M2"]


def test_a_name_whose_search_fails_is_searched_again_before_it_counts_as_missing(
    tmp_path,
):
    asked = []

    def search(platform, name):
        asked.append(name)
        if name == "Rival" and asked.count(name) == 1:
            raise name_search.SearchFailed("down")
        return {"Rival": "LOI Rival#XYZ"}.get(name)

    field = prefetch(
        field_riot(),
        ["Self", "Rival", "Ghost"],
        "Self",
        game_set=SET,
        games=1,
        given_ids={"SELF": "Self#HOME"},
        search=search,
        log=lambda line: None,
        **caches(tmp_path),
    )

    assert "LOI Rival#XYZ" in [identity.riot_id for identity in field.found]
    assert field.missing == ("Ghost",)
    assert asked == ["Rival", "Ghost", "Rival"]


def test_a_rerun_and_a_lobby_scout_after_the_prefetch_fetch_no_match_and_guess_no_tag(
    tmp_path,
):
    riot = field_riot()
    run(riot, tmp_path, ["Self", "Rival", "Tagged", "Ghost"], [])
    riot.fetched.clear()
    riot.looked_up.clear()

    run(riot, tmp_path, ["Self", "Rival", "Tagged", "Ghost"], [])
    report = scout(
        riot,
        Lobby("Heat 1", 1, ("Self", "Rival", "Tagged", "Ghost")),
        "Self",
        meta_with(),
        game_set=SET,
        games=30,
        given_ids={},
        book=IdBook(tmp_path / "ids.json"),
        cache=MatchCache(tmp_path / "m"),
        log=lambda line: None,
    )

    assert riot.fetched == []
    assert riot.looked_up == ["Self#HOME"]
    assert [
        seat.profile.games if seat.profile else None for seat in report.opponents
    ] == [2, 1, None]


def test_a_window_read_for_another_set_is_read_again_and_not_kept(tmp_path):
    riot = field_riot()
    identity = present(resolve(riot, "Self", "Self#HOME"))
    path = tmp_path / "w.jsonl"
    path.write_text(
        json.dumps({"puuid": "gone", "set": SET.number - 1, "ids": ["OLD1"]})
        + "\n"
        + json.dumps({"puuid": "me", "set": SET.number - 1, "ids": ["OLD2"]})
        + "\n"
    )

    assert Windows(path).ids(riot, identity, SET, 30) == ["M1", "M2"]
    assert [json.loads(line) for line in path.read_text().splitlines()] == [
        {"puuid": "me", "set": SET.number, "ids": ["M1", "M2"]}
    ]
