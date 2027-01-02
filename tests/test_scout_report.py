import json
from datetime import UTC, datetime, timedelta

import pytest
from narrow import present

from tft_assistant.scout import name_search
from tft_assistant.boards import Board, BoardUnit, RiotTrait
from tft_assistant.scout.stage import Lobby
from tft_assistant.riot import (
    Account,
    AlwaysFails,
    NotFound,
    Rank,
    RiotClient,
    RiotError,
    Unreachable,
)
from tft_assistant.scout.report import (
    IdBook,
    Identity,
    MatchCache,
    Meta,
    Seat,
    comp_of,
    contests,
    profile,
    ranked_boards,
    resolve,
    scout,
)
from tft_assistant.sets import GameSet, Patch

RANKED = 1100
SET = GameSet(
    19, "TFTSet19", RANKED, (Patch("19.1", datetime(2026, 12, 1, tzinfo=UTC)),)
)

META = Meta(
    "Patch 1.1",
    (),
    {"A1": "Ace", "C1": "Carry"},
    {"T_Big": "Bigtrait", "T_Small": "Smalltrait"},
)


def meta_with(*comps):
    from tft_assistant.scout.report import MetaComp

    return Meta(
        META.label,
        tuple(MetaComp(name, frozenset(core), avg) for name, core, avg in comps),
        META.unit_names,
        META.trait_names,
    )


def board(units, placement=4, traits=None, items=None, level=8):
    items = items or {}
    return Board(
        "M",
        placement,
        level,
        30,
        tuple(BoardUnit(u, 2, tuple(items.get(u, ()))) for u in units),
        traits or {},
    )


class FakeRiot(RiotClient):
    """Accounts by Riot ID, with each account's platform and rank, and matches by player."""

    def __init__(self, accounts=(), matches=None, broken=()):
        self.accounts = {
            riot_id.casefold(): (puuid, riot_id, platform, rank)
            for riot_id, puuid, platform, rank in accounts
        }
        self.matches = matches or {}
        self.broken = set(broken)
        self.offline = False
        self.fetched = []
        self.looked_up = []

    def account(self, game_name, tag):
        self.looked_up.append(f"{game_name}#{tag}")
        found = self.accounts.get(f"{game_name}#{tag}".casefold())
        return Account(found[0], found[1]) if found else None

    def tft_platform(self, puuid):
        if self.offline:
            raise Unreachable(
                "active-region on americas still failed after 6 attempts: ConnectTimeout('')"
            )
        for found_puuid, _, platform, _ in self.accounts.values():
            if found_puuid == puuid:
                if platform is None:
                    raise NotFound("never played TFT")
                if platform == "429":
                    raise RiotError(
                        "active-region on americas still failed after 6 attempts"
                    )
                if platform == "500":
                    raise AlwaysFails(
                        "active-region on americas still failed after 6 attempts"
                    )
                return platform
        raise NotFound(puuid)

    def rank(self, platform, puuid):
        return next(
            rank for found, _, _, rank in self.accounts.values() if found == puuid
        )

    def match_ids(self, platform, puuid, *, since, count=100):
        if puuid in self.broken:
            raise RiotError("match-ids on americas returned 500")
        return [match["metadata"]["match_id"] for match in self.matches.get(puuid, [])][
            :count
        ]

    def match(self, platform, match_id):
        self.fetched.append(match_id)
        return next(
            m
            for found in self.matches.values()
            for m in found
            if m["metadata"]["match_id"] == match_id
        )


def payload(match_id, puuid, placement, queue=RANKED, units=("A1",), set_number=19):
    others = [
        {
            "puuid": f"other{n}",
            "placement": n,
            "level": 8,
            "last_round": 30,
            "units": [],
            "traits": [],
        }
        for n in range(1, 8)
    ]
    me = {
        "puuid": puuid,
        "placement": placement,
        "level": 8,
        "last_round": 30,
        "units": [{"character_id": u, "tier": 2, "itemNames": []} for u in units],
        "traits": [],
    }
    return {
        "metadata": {"match_id": match_id},
        "info": {
            "queue_id": queue,
            "tft_set_number": set_number,
            "participants": [me, *others],
        },
    }


def gold(lp):
    return Rank("GOLD", "I", lp, 10, 10)


SOMEONE = Identity("Someone", "Someone#NA1", "someone", "na1", None, guessed=False)


def test_a_guess_prefers_the_home_region_then_the_higher_rank_and_keeps_the_others():
    riot = FakeRiot(
        [
            ("Quake#KR1", "kr", "kr", Rank("CHALLENGER", "I", 900, 1, 1)),
            ("Quake#NA2", "na2", "na1", gold(10)),
            ("Quake#NA1", "na1", "na1", Rank("DIAMOND", "IV", 5, 1, 1)),
        ]
    )

    found = present(resolve(riot, "Quake", home="americas"))

    assert found.riot_id == "Quake#NA1"
    assert found.guessed
    assert [other.split(" ")[0] for other in found.others] == ["Quake#NA2", "Quake#KR1"]


def test_a_guess_drops_a_leading_team_tag_and_passes_over_accounts_that_never_played_tft():
    riot = FakeRiot(
        [("TM Player#NA1", "lol", None, None), ("Player#NA1", "tft", "na1", gold(1))]
    )

    assert present(resolve(riot, "TM Player")).riot_id == "Player#NA1"


def test_a_guess_passes_over_an_account_whose_platform_riot_cannot_name_but_a_given_id_reports_it():
    riot = FakeRiot(
        [("Send#NA1", "na", "na1", gold(1)), ("Send#001", "broken", "500", None)]
    )

    assert present(resolve(riot, "Send")).riot_id == "Send#NA1"
    with pytest.raises(RiotError):
        resolve(riot, "Send", "Send#001")


def test_a_guess_that_finds_only_unranked_accounts_finds_no_one_but_a_given_id_may_be_unranked():
    riot = FakeRiot(
        [("Idle#NA1", "idle", "na1", None), ("Idle#EUW", "idle2", "euw1", None)]
    )

    assert resolve(riot, "Idle") is None
    assert present(resolve(riot, "Idle", "Idle#NA1")).rank is None


def test_a_name_search_wins_over_a_tag_guess_even_in_placements_and_the_guess_covers_no_answer():
    riot = FakeRiot(
        [
            ("LOI Rival#XYZ", "found", "na1", None),
            ("Rival#NA1", "guess", "na1", gold(90)),
        ]
    )

    found = present(resolve(riot, "Rival", search={"Rival": "LOI Rival#XYZ"}.get))
    fallback = present(resolve(riot, "Rival", search={}.get))

    assert (found.riot_id, found.rank, found.guessed) == ("LOI Rival#XYZ", None, True)
    assert fallback.riot_id == "Rival#NA1"


def test_the_id_book_keeps_a_guess_and_lets_a_given_id_replace_it(tmp_path):
    riot = FakeRiot(
        [
            ("Walker22#NA1", "guess", "na1", gold(50)),
            ("Walk#2222", "real", "na1", gold(1)),
        ]
    )
    path = tmp_path / "ids.json"

    assert (
        present(IdBook(path).resolve(riot, "Walker22", None, None)).riot_id
        == "Walker22#NA1"
    )
    assert present(IdBook(path).resolve(riot, "walker22", None, None)).guessed
    assert (
        present(IdBook(path).resolve(riot, "Walker22", "Walk#2222", None)).riot_id
        == "Walk#2222"
    )
    assert (
        present(IdBook(path).resolve(riot, "Walker22", None, None)).riot_id
        == "Walk#2222"
    )


def test_the_id_book_reads_a_kept_account_again_only_for_its_rank(tmp_path):
    riot = FakeRiot([("Walk#2222", "real", "na1", gold(1))])
    IdBook(tmp_path / "ids.json").resolve(riot, "Walker", "Walk#2222", None)
    riot.accounts["walk#2222"] = ("real", "Walk#2222", "na1", gold(70))
    riot.looked_up.clear()

    kept = present(IdBook(tmp_path / "ids.json").resolve(riot, "Walker", None, None))

    assert (kept.puuid, kept.platform, kept.rank) == ("real", "na1", gold(70))
    assert riot.looked_up == []


def test_the_id_book_keeps_a_name_no_guess_found_until_its_id_is_given(tmp_path):
    riot = FakeRiot([("Walk#2222", "real", "na1", gold(1))])
    path = tmp_path / "ids.json"
    IdBook(path).resolve(riot, "Ghost", None, None, guess=False)
    IdBook(path).resolve(riot, "Ghost", None, None)
    assert riot.looked_up
    riot.looked_up.clear()

    assert IdBook(path).resolve(riot, "Ghost", None, None) is None
    assert riot.looked_up == []
    assert (
        present(IdBook(path).resolve(riot, "Ghost", "Walk#2222", None)).riot_id
        == "Walk#2222"
    )


def test_a_network_failure_during_a_guess_is_not_kept_as_a_name_nothing_found(tmp_path):
    riot = FakeRiot([("Rival#NA1", "rival", "na1", gold(1))])
    path = tmp_path / "ids.json"
    riot.offline = True

    with pytest.raises(Unreachable):
        IdBook(path).resolve(riot, "Rival", None, None)

    riot.offline = False
    assert (
        present(IdBook(path).resolve(riot, "Rival", None, None)).riot_id == "Rival#NA1"
    )


def test_a_miss_an_earlier_release_kept_is_looked_up_again(tmp_path):
    path = tmp_path / "ids.json"
    path.write_text(json.dumps({"rival": {"missing": True}}))

    riot = FakeRiot([("Rival#NA1", "rival", "na1", gold(1))])
    found = present(IdBook(path).resolve(riot, "Rival", None, None))

    assert found.riot_id == "Rival#NA1"


def test_a_name_is_not_kept_as_not_found_when_its_search_failed(tmp_path):
    riot = FakeRiot([("LOI Rival#XYZ", "rival", "na1", gold(1))])
    path = tmp_path / "ids.json"

    def failing(name):
        raise name_search.SearchFailed("the search failed: down")

    with pytest.raises(RiotError, match="the search failed"):
        IdBook(path).resolve(riot, "Rival", None, None, failing)

    found = IdBook(path).resolve(
        riot, "Rival", None, None, {"Rival": "LOI Rival#XYZ"}.get
    )
    assert present(found).riot_id == "LOI Rival#XYZ"


def test_a_name_riot_fails_for_is_guessed_again_after_a_day_and_searched_for_until_then(
    tmp_path,
):
    riot = FakeRiot(
        [("Send#001", "send", "500", None), ("LOI Send#XYZ", "found", "na1", gold(1))]
    )
    path = tmp_path / "ids.json"
    with pytest.raises(RiotError, match="Send#001"):
        IdBook(path).resolve(riot, "Send", None, None)
    unsure = path.read_text()
    riot.looked_up.clear()

    with pytest.raises(RiotError, match="Send#001"):
        IdBook(path).resolve(riot, "Send", None, None)
    assert riot.looked_up == []
    found = IdBook(path).resolve(riot, "Send", None, None, {"Send": "LOI Send#XYZ"}.get)
    assert present(found).riot_id == "LOI Send#XYZ"

    entry = json.loads(unsure)["send"]
    yesterday = datetime.fromisoformat(entry["at"]) - timedelta(days=1)
    path.write_text(json.dumps({"send": {**entry, "at": yesterday.isoformat()}}))
    riot.accounts["send#001"] = ("send", "Send#001", "na1", gold(1))
    assert present(IdBook(path).resolve(riot, "Send", None, None)).riot_id == "Send#001"


def test_a_name_is_guessed_again_at_once_after_a_passing_fault_or_when_its_entry_is_of_the_future(
    tmp_path,
):
    riot = FakeRiot(
        [("Send#001", "send", "429", None), ("Send#NA1", "other", "500", None)]
    )
    path = tmp_path / "ids.json"
    with pytest.raises(RiotError, match="Send#001"):
        IdBook(path).resolve(riot, "Send", None, None)
    riot.accounts["send#001"] = ("send", "Send#001", "na1", gold(1))
    assert present(IdBook(path).resolve(riot, "Send", None, None)).riot_id == "Send#001"

    tomorrow = datetime.now(UTC) + timedelta(days=1)
    path.write_text(
        json.dumps({"send": {"unsure": "Send#001 failed", "at": tomorrow.isoformat()}})
    )
    assert present(IdBook(path).resolve(riot, "Send", None, None)).riot_id == "Send#001"


def test_ranked_boards_skip_other_queues_and_sets_stop_at_the_limit_and_read_a_match_once(
    tmp_path,
):
    games = [
        payload("M1", "p", 1),
        payload("M2", "p", 2, queue=1160),
        payload("M3", "p", 3, set_number=18),
        payload("M4", "p", 4),
        payload("M5", "p", 5),
    ]
    riot = FakeRiot([("P#NA1", "p", "na1", None)], {"p": games})
    identity = present(resolve(riot, "P", "P#NA1"))
    cache = MatchCache(tmp_path)

    first = ranked_boards(riot, identity, cache, SET, 2)
    ranked_boards(riot, identity, cache, SET, 2)

    assert [b.placement for b in first] == [1, 4]
    assert riot.fetched == ["M1", "M2", "M3", "M4"]


def test_a_page_of_another_set_lends_the_scout_no_comps():
    comps = [{"name": "Big Ace", "core": ["A1"], "avg_placement": 4.2}]
    page = {
        "label": "Patch 1",
        "selection": {"set": 18},
        "comps": comps,
        "units": {},
        "traits": {},
    }

    assert [comp.name for comp in Meta.of(page, 18).comps] == ["Big Ace"]
    with pytest.raises(ValueError, match="set 18, not set 19"):
        Meta.of(page, 19)


def test_a_board_is_the_comp_whose_core_it_fields_best_or_an_off_meta_trait_and_carry():
    meta = meta_with(
        ("Big Ace", ["A1", "A2", "A3", "A4", "A5"], 4.2), ("Small", ["A1", "B1"], 4.5)
    )

    assert comp_of(board(["A1", "A2", "A3", "B1"]), meta)[0] == "Big Ace"
    off = board(
        ["C1", "X1", "X2"],
        traits={"T_Big": RiotTrait(6, 3, 4), "T_Small": RiotTrait(2, 1, 3)},
        items={"C1": ["I1", "I2", "I3"]},
    )
    assert comp_of(off, meta) == ("Off-meta: Bigtrait Carry", None)


@pytest.mark.parametrize(
    ("comps", "style"),
    [
        (["Big Ace"] * 3 + ["Small"], "Forces Big Ace"),
        (["Big Ace"] * 3 + ["Small"] * 3 + ["Other"] * 4, "Leans on Other"),
        (["Big Ace", "Small", "Other", "Fourth"], "Flexes: 4 comps in 4 games"),
    ],
)
def test_style_says_whether_a_player_forces_leans_on_or_flexes(comps, style):
    cores = {
        "Big Ace": ["A1", "A2"],
        "Small": ["B1", "B2"],
        "Other": ["C1", "C2"],
        "Fourth": ["D1", "D2"],
    }
    meta = meta_with(*((name, core, 4.5) for name, core in cores.items()))

    played = profile(SOMEONE, [board(cores[name]) for name in comps], meta)

    assert played.style == style


def test_contests_list_the_comps_in_more_than_one_pool_first():
    meta = meta_with(("Big Ace", ["A1", "A2"], 4.2), ("Small", ["B1", "B2"], 4.5))
    ace, small = board(["A1", "A2"]), board(["B1", "B2"])
    seats = [
        Seat("me", profile(SOMEONE, [ace, ace, small, small], meta)),
        Seat("rival", profile(SOMEONE, [ace, ace, ace], meta)),
        Seat("lost", None, "no account"),
    ]

    found = contests(seats)

    assert [(c.comp, [name for name, _ in c.players]) for c in found] == [
        ("Big Ace", ["rival", "me"]),
        ("Small", ["me"]),
    ]


def test_scout_profiles_you_apart_and_keeps_a_seat_for_a_player_it_cannot_find_or_read(
    tmp_path,
):
    riot = FakeRiot(
        [
            ("Self#HOME", "me", "na1", gold(1)),
            ("Rival#NA1", "rival", "na1", gold(2)),
            ("Broken#NA1", "broken", "na1", gold(3)),
        ],
        {"me": [payload("M1", "me", 2)], "rival": [payload("M2", "rival", 6)]},
        broken={"broken"},
    )
    lobby = Lobby("Heat 1", 3, ("Rival", "Ghost", "self", "Broken"))
    searched = []

    report = scout(
        riot,
        lobby,
        "Self",
        meta_with(),
        game_set=SET,
        games=30,
        given_ids={"SELF": "Self#HOME"},
        book=IdBook(tmp_path / "ids.json"),
        cache=MatchCache(tmp_path / "m"),
        search=lambda platform, name: searched.append((platform, name)),
        log=lambda line: None,
    )

    assert present(report.me.profile).identity.riot_id == "Self#HOME"
    assert [(seat.display, seat.profile is not None) for seat in report.opponents] == [
        ("Rival", True),
        ("Ghost", False),
        ("Broken", False),
    ]
    assert "--riot-id" in present(report.opponents[1].problem)
    assert "500" in present(report.opponents[2].problem)
    assert searched == [("na1", "Rival"), ("na1", "Ghost"), ("na1", "Broken")]


def scout_rival(riot, tmp_path, my_id):
    """Scouts a lobby of you and Rival, whom only the name search finds."""
    return scout(
        riot,
        Lobby("Heat 1", 1, ("Rival", "Self")),
        "Self",
        meta_with(),
        game_set=SET,
        games=30,
        given_ids={"Self": my_id},
        book=IdBook(tmp_path / "ids.json"),
        cache=MatchCache(tmp_path / "m"),
        search=lambda platform, name: {("na1", "Rival"): "LOI Rival#XYZ"}.get(
            (platform, name)
        ),
        log=lambda line: None,
    )


def test_a_scout_without_your_account_stops_and_a_rerun_with_the_right_id_searches_for_the_others(
    tmp_path,
):
    riot = FakeRiot(
        [
            ("Self#HOME", "me", "na1", gold(1)),
            ("Self#500", "mine too", "500", None),
            ("LOI Rival#XYZ", "rival", "na1", gold(2)),
        ]
    )

    with pytest.raises(LookupError, match="Self#HOEM"):
        scout_rival(riot, tmp_path, "Self#HOEM")
    with pytest.raises(RiotError, match="active-region"):
        scout_rival(riot, tmp_path, "Self#500")
    report = scout_rival(riot, tmp_path, "Self#HOME")

    assert present(report.opponents[0].profile).identity.riot_id == "LOI Rival#XYZ"


def test_you_keep_a_seat_with_the_reason_when_your_own_matches_cannot_be_read(tmp_path):
    riot = FakeRiot(
        [
            ("Self#HOME", "me", "na1", gold(1)),
            ("LOI Rival#XYZ", "rival", "na1", gold(2)),
        ],
        broken={"me"},
    )

    report = scout_rival(riot, tmp_path, "Self#HOME")

    assert "500" in present(report.me.problem)
    assert report.opponents[0].profile is not None


def test_a_player_off_meta_share_counts_the_boards_that_fit_no_comp_however_they_are_named():
    meta = meta_with(("Big Ace", ["A1", "A2"], 4.2))
    no_trait = board(["C1", "X1"], items={"C1": ["I1", "I2"]})
    strong_trait = board(["X1", "X2"], traits={"T_Big": RiotTrait(6, 3, 4)})

    played = profile(
        SOMEONE, [board(["A1", "A2"]), no_trait, strong_trait, no_trait], meta
    )

    assert comp_of(no_trait, meta)[0] == "Off-meta: Carry"
    assert played.off_meta == 0.75
