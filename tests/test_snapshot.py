import dataclasses
import importlib.metadata
import json
from datetime import UTC, datetime

import pytest
from conftest import A_CORE

from tft_assistant.academy import Guide
from tft_assistant.boards import Board, BoardUnit
from tft_assistant.build import build_site
from tft_assistant.comp_ids import CompIds
from tft_assistant.comps import find_comps
from tft_assistant.snapshot import (
    SCHEMA,
    below_master,
    build_snapshot,
    components_in_order,
)
from tft_assistant.snapshot import roster as buyable
from tft_assistant.static_data import Augment, Item, StaticData, Unit
from tft_assistant.store import Selection

NOW = datetime(2026, 12, 3, 12, tzinfo=UTC)


def built(boards, static, ids):
    return build_snapshot(
        "Patch 19.1",
        Selection(19, 1100, since=NOW),
        boards,
        find_comps(boards, static),
        static,
        built_at=NOW,
        newest_match=NOW,
        ids=ids if isinstance(ids, CompIds) else CompIds(ids),
        patch="19.1",
        floors={},
    )


@pytest.fixture(scope="module")
def snapshot(planted_boards, planted_static, tmp_path_factory):
    return built(
        planted_boards, planted_static, tmp_path_factory.mktemp("ids") / "comp-ids.json"
    )


def test_a_snapshot_states_its_selection_and_its_sample(snapshot):
    assert (snapshot["schema"], snapshot["label"], snapshot["boards"]) == (
        SCHEMA,
        "Patch 19.1",
        210,
    )
    assert snapshot["version"] == importlib.metadata.version("tft-assistant")
    assert snapshot["selection"] == {
        "set": 19,
        "since": NOW.isoformat(),
        "until": None,
        "platforms": [],
    }
    assert snapshot["unclassified"] == pytest.approx(20 / 210)
    assert snapshot == json.loads(json.dumps(snapshot))


def test_a_comp_is_named_by_trait_and_carry_tiered_by_placement_and_carries_its_style(
    snapshot,
):
    named = [(comp["name"], comp["tier"], comp["style"]) for comp in snapshot["comps"]]

    assert named == [("Alpha A1", "S", "2-cost reroll"), ("Beta B1", "S", "Fast 9")]
    assert snapshot["comps"][0]["id"] != snapshot["comps"][1]["id"]


@pytest.mark.parametrize(
    ("placed_5th", "average", "tier"),
    [
        (12, 4.15, "S"),
        (13, 4.1625, "A"),
        (28, 4.35, "A"),
        (29, 4.3625, "B"),
        (48, 4.6, "B"),
        (49, 4.6125, "C"),
    ],
)
def test_a_comp_at_a_tiers_limit_is_in_it_and_one_just_past_it_is_in_the_next(
    planted_boards, planted_static, tmp_path, placed_5th, average, tier
):
    """Comp B's 80 boards place 4th, and some of them 5th here."""
    comp_b = [board for board in planted_boards if board.units[0].character_id == "B1"]
    others = [board for board in planted_boards if board.units[0].character_id != "B1"]
    worse = [dataclasses.replace(board, placement=5) for board in comp_b[:placed_5th]]

    found = built(
        [*others, *worse, *comp_b[placed_5th:]], planted_static, tmp_path / "ids.json"
    )["comps"][1]

    assert (found["name"], found["avg_placement"], found["tier"]) == (
        "Beta B1",
        pytest.approx(average),
        tier,
    )


def test_a_comps_tier_reads_the_average_of_every_board_and_not_of_the_full_ones(
    planted_boards, planted_static, tmp_path
):
    """Comp B's 80 full boards place 4th, and ten short ones place 8th here."""
    full = next(
        board for board in planted_boards if board.units[0].character_id == "B1"
    )
    short = [dataclasses.replace(full, units=full.units[:6], placement=8)] * 10

    comp_b = built([*planted_boards, *short], planted_static, tmp_path / "ids.json")[
        "comps"
    ][1]

    assert (comp_b["full_avg"], comp_b["avg_placement"], comp_b["tier"]) == (
        4.0,
        pytest.approx(400 / 90),
        "B",
    )


def test_units_with_no_trait_show_in_the_core_and_leave_the_comps_ids_as_they_were(
    planted_boards, planted_static, tmp_path
):
    """Five join comp A's six: a core of eleven is too far from one of six to keep its id."""
    lone = [f"L{n}" for n in range(5)]
    static = dataclasses.replace(
        planted_static,
        units=planted_static.units
        | {unit: Unit(unit, unit, 1, (), 1.0, None, in_shop=True) for unit in lone},
    )
    joined = [
        dataclasses.replace(
            board, units=(*board.units, *(BoardUnit(unit, 1, ()) for unit in lone))
        )
        if board.units[0].character_id == "A1"
        else board
        for board in planted_boards
    ]

    without = built(planted_boards, static, tmp_path / "ids.json")["comps"]
    comps = built(joined, static, tmp_path / "ids.json")["comps"]

    assert [comp["id"] for comp in comps] == [comp["id"] for comp in without]
    assert set(comps[0]["core"]) == {*A_CORE, *lone}


def test_a_comp_and_an_item_carry_a_level_adjusted_average_and_a_short_selection_has_no_trend(
    snapshot,
):
    comp_a = snapshot["comps"][0]

    assert (
        comp_a["avg_placement"] == pytest.approx(4.0)
        and comp_a["avg_adjusted"] != comp_a["avg_placement"]
    )
    assert comp_a["trend"] is None and snapshot["recent_days"] == 0
    assert all("avg_adjusted" in stat for stat in snapshot["item_stats"])


def test_a_comp_carries_its_guide_with_the_augments_the_set_lists_under_the_ids_it_lists_them_by(
    planted_boards, planted_static, tmp_path
):
    static = dataclasses.replace(
        planted_static,
        augments={
            "Hunt": Augment(
                "Hunt", "The Hunt", "Gain 4 gold.", None, 1, aliases=("Old_Hunt",)
            )
        },
    )
    guide = Guide(
        "Alpha reroll",
        "alpha-reroll",
        "S",
        "A1",
        frozenset(A_CORE),
        ("Old_Hunt", "Hunt", "Unlisted"),
        ("ECON", "ITEMS"),
        "Cap late.",
        (("Stage 2", "Win streak."),),
    )

    comp_a, comp_b = build_snapshot(
        "Patch 19.1",
        Selection(19, 1100, since=NOW),
        planted_boards,
        find_comps(planted_boards, static),
        static,
        built_at=NOW,
        newest_match=None,
        ids=CompIds(tmp_path / "comp-ids.json"),
        patch="19.1",
        floors={},
        guides=[guide],
    )["comps"]

    assert comp_a["guide"] == {
        "title": "Alpha reroll",
        "tier": "S",
        "url": "https://tftacademy.com/tierlist/comps/alpha-reroll",
        "augments": ["Hunt"],
        "priority": ["Econ", "Items"],
        "tip": "Cap late.",
        "stages": [["Stage 2", "Win streak."]],
    }
    assert comp_b["guide"] is None


def test_every_unit_item_and_trait_a_comp_names_is_in_the_lookup_tables(snapshot):
    for comp in snapshot["comps"]:
        units = [*comp["core"], *comp["three_stars"], *comp["fielded"]]
        units += [
            unit
            for slot in comp["flex"]
            for package in slot
            for unit in package["units"]
        ]
        units += [pick["holder"] for pick in comp["items"]]
        units += [
            shift["unit"]
            for up in comp["level_ups"]
            for shift in [*up["adds"], *up["drops"]]
        ]
        assert set(units) <= set(snapshot["units"])
        assert {pick["item"] for pick in comp["items"]} <= set(snapshot["items"])
    assert snapshot["units"]["A1"] == {
        "name": "A1",
        "cost": 2,
        "traits": ["T"],
        "playable": True,
        "icon": "https://icons.test/A1.png",
        "planner_code": None,
        "row": 0,
        "ability": "",
    }
    assert snapshot["traits"]["T"] == {
        "name": "Trait",
        "icon": None,
        "breakpoints": [2, 4],
        "desc": "",
        "rows": [],
        "origin": False,
        "counts_stars": False,
    }
    assert snapshot["items"]["Edge"] == {
        "name": "Edge",
        "icon": None,
        "recipe": ["Sword", "Glove"],
        "emblem_of": None,
        "radiant_of": None,
        "desc": "",
        "stats": "",
        "defensive": False,
    }
    assert snapshot["items"]["Stone"]["defensive"]
    assert snapshot["augments"] == {
        "Hunt": {
            "name": "The Hunt",
            "desc": "Gain 4 gold.",
            "icon": None,
            "tier": 1,
            "traits": ["T"],
            "stages": [2, 3],
        }
    }


def test_the_recipes_are_every_item_of_the_components_in_play_built_or_not(
    planted_boards, planted_static, tmp_path
):
    more_items = dataclasses.replace(
        planted_static,
        items=planted_static.items
        | {
            "Unbuilt": Item("Unbuilt", "Unbuilt", ("Sword", "Bow"), None, None, False),
            "Earlier set": Item(
                "Earlier set",
                "Earlier set",
                ("Old sword", "Old bow"),
                None,
                None,
                False,
            ),
        },
    )

    recipes = built(planted_boards, more_items, tmp_path / "ids.json")["recipes"]

    assert recipes["Edge"] == ["Sword", "Glove"]
    assert recipes["Unbuilt"] == ["Sword", "Bow"]
    assert "Earlier set" not in recipes


def test_components_keep_the_owners_order_whatever_prefix_a_set_gives_them(
    planted_static,
):
    recipes = {
        "Emblem": ["S19_Spatula", "S19_GiantsBelt"],
        "Edge": ["S19_SparringGloves", "S19_BFSword"],
        "Odd": ["Zed part", "Alpha part"],
        "Guard": ["S19_ChainVest", "S19_RecurveBow"],
    }

    assert components_in_order(recipes, planted_static) == [
        "S19_BFSword",
        "S19_RecurveBow",
        "S19_ChainVest",
        "S19_GiantsBelt",
        "S19_SparringGloves",
        "S19_Spatula",
        "Alpha part",
        "Zed part",
    ]


def test_a_comp_is_fielded_as_its_core_and_commonest_flex_units_up_to_its_usual_level(
    snapshot,
):
    assert sorted(snapshot["comps"][0]["fielded"]) == sorted([*A_CORE, "X1", "X2"])


def both_comps_reading_alpha_a1(static, **b3):
    return dataclasses.replace(
        static,
        traits=static.traits
        | {"T_B": dataclasses.replace(static.traits["T_B"], name="Alpha")},
        units=static.units
        | {
            "B1": dataclasses.replace(static.units["B1"], name="A1"),
            "B3": dataclasses.replace(static.units["B3"], **b3),
        },
    )


def names_when_both_comps_read_alpha_a1(boards, static, ids_file, **b3):
    return [
        comp["name"]
        for comp in built(boards, both_comps_reading_alpha_a1(static, **b3), ids_file)[
            "comps"
        ]
    ]


def test_comps_that_would_share_a_name_are_told_apart_by_the_trait_their_carries_share(
    planted_boards, planted_static, tmp_path
):
    names = names_when_both_comps_read_alpha_a1(
        planted_boards, planted_static, tmp_path / "ids.json"
    )

    assert names == ["Alpha A1", "Alpha Hunters"]


def test_comps_whose_carries_share_no_active_trait_are_told_apart_by_a_core_unit_the_bigger_one_lacks(
    planted_boards, planted_static, tmp_path
):
    both_have_a2 = [
        dataclasses.replace(board, units=(*board.units, BoardUnit("A2", 2, ())))
        if board.units[0].character_id == "B1"
        else board
        for board in planted_boards
    ]

    names = names_when_both_comps_read_alpha_a1(
        both_have_a2, planted_static, tmp_path / "ids.json", traits=("T",)
    )

    assert names == ["Alpha A1", "Alpha A1 · B2"]


@pytest.mark.parametrize(
    ("traits", "unit", "held", "wavers", "leaves", "name", "next_name"),
    [
        (("T",), "B2", None, 13, 15, "Alpha A1 · B2", "Alpha A1 · B3"),
        (("T", "T_C"), "B3", (), 21, 25, "Alpha Hunters", "Alpha A1 · B2"),
        (("T",), "B1", (), 29, 30, "Alpha A1 · B2", "Alpha B3"),
    ],
    ids=["named unit", "second carry", "carry"],
)
def test_a_name_lasts_until_a_unit_it_stands_on_has_left_every_fifth_of_the_boards(
    planted_boards,
    planted_static,
    tmp_path,
    traits,
    unit,
    held,
    wavers,
    leaves,
    name,
    next_name,
):
    """On the first boards of comp B's 80 the unit is missing, or holds no items.

    `wavers` is just past the limit for them all, and one fifth of them is not past it. At `leaves`
    each fifth is. One fifth has another main trait there, which must not keep the name.
    """

    def build(without, waning_trait=False):
        def changed(number, board):
            units = tuple(
                dataclasses.replace(one, items=held)
                if one.character_id == unit
                else one
                for one in board.units
                if one.character_id != unit or held is not None
            )
            shown = {
                trait: tally
                for trait, tally in board.riot_traits.items()
                if trait != "T_B" or not waning_trait or number % 5 or number >= 45
            }
            return dataclasses.replace(
                board,
                units=units if number < without else board.units,
                riot_traits=shown,
            )

        comp_b = [
            board for board in planted_boards if board.units[0].character_id == "B1"
        ]
        rest = [
            board for board in planted_boards if board.units[0].character_id != "B1"
        ]
        return names_when_both_comps_read_alpha_a1(
            [*rest, *(changed(*at) for at in enumerate(comp_b))],
            planted_static,
            tmp_path / "ids.json",
            traits=traits,
        )

    assert build(0) == ["Alpha A1", name]
    assert build(wavers) == ["Alpha A1", name]
    assert build(leaves, waning_trait=True) == ["Alpha A1", next_name]


def test_a_comp_has_one_name_in_every_list_of_a_patch_and_in_the_next_build(
    planted_boards, planted_static, tmp_path
):
    """Comp B's carries share a trait and comp A has one carry, so B alone has a second name to go to."""
    static, file = both_comps_reading_alpha_a1(planted_static), tmp_path / "ids.json"
    comp_a, comp_b = (
        [board for board in planted_boards if board.units[0].character_id == first]
        for first in ("A1", "B1")
    )
    noise = planted_boards[180:200]

    def names(boards, ids):
        return {
            comp["core"][0]: comp["name"]
            for comp in built(boards, static, ids)["comps"]
        }

    build, an_hour_later = CompIds(file), CompIds(file)

    assert names([*comp_b, *noise], build) == {"B1": "Alpha A1"}
    assert names([*comp_b, *comp_a[:40], *noise], build) == {
        "B1": "Alpha A1",
        "A1": "Alpha A1 · A2",
    }
    assert names([*comp_b, *comp_a, *noise], an_hour_later) == {
        "B1": "Alpha A1",
        "A1": "Alpha A1 · A2",
    }


def test_the_page_embeds_its_snapshots_as_json_that_reads_back_unchanged(
    snapshot, tmp_path
):
    awkward = {**snapshot, "label": "a </script> in a label"}

    page = build_site([snapshot, awkward], tmp_path).read_text()

    embedded = page.split('<script id="snapshots" type="application/json">')[1].split(
        "</script>"
    )[0]
    assert json.loads(embedded) == [snapshot, awkward]
    assert (
        "/*STYLE*/" not in page
        and "/*SCRIPT*/" not in page
        and "/*SNAPSHOTS*/" not in page
    )


def test_a_snapshot_names_the_platforms_of_its_selection_that_were_crawled_below_master():
    floors = {"euw1": "emerald I", "kr": "diamond II", "na1": "master"}

    assert below_master(floors, Selection(19, 1100)) == [
        ["euw1", "emerald I"],
        ["kr", "diamond II"],
    ]
    assert below_master(floors, Selection(19, 1100, platforms=("kr", "na1"))) == [
        ["kr", "diamond II"]
    ]


def test_the_planner_offers_the_listed_playable_units_or_every_playable_unit_of_an_unlisted_set():
    def static(codes):
        units = {
            name: Unit(name, name, 1, traits, 1.0, None, planner_code=codes.get(name))
            for name, traits in [("Ahri", ("T",)), ("Vi", ("T",)), ("Dummy", ())]
        }
        units["Solo"] = Unit("Solo", "Solo", 1, (), 1.0, None, in_shop=True)
        return StaticData(units, {}, {})

    assert buyable(static({"Ahri": 7, "Dummy": 9})) == ["Ahri"]
    assert buyable(static({})) == ["Ahri", "Solo", "Vi"]


def test_without_range_or_role_the_units_the_boards_build_as_tanks_stand_in_front(
    tmp_path,
):
    ranges = {
        "Wall": 0.0,
        "Half": 0.0,
        "Carry": 0.0,
        "Rare": 0.0,
        "Archer": 4.0,
        "Caster": 0.0,
    }
    static = StaticData(
        units={
            name: Unit(
                name, name, 2, ("T",), reach, "APCaster" if name == "Caster" else None
            )
            for name, reach in ranges.items()
        },
        traits={},
        items={
            "Vest": Item("Vest", "Vest", (), None, None, False, is_defensive=True),
            "Blade": Item("Blade", "Blade", (), None, None, False),
        },
        mutator="TFTSet19",
    )
    worn = {
        "Wall": ("Vest",),
        "Half": ("Vest", "Blade"),
        "Carry": ("Blade",),
        "Archer": ("Vest",),
        "Caster": ("Vest",),
    }
    held = tuple(BoardUnit(name, 2, items) for name, items in worn.items())
    rare = BoardUnit("Rare", 2, ("Vest",))
    boards = [
        Board("m", 1, 8, 30, (*held, rare) if game < 19 else held, {})
        for game in range(20)
    ]

    units = built(boards, static, tmp_path / "comp-ids.json")["units"]

    assert {name: unit["row"] for name, unit in units.items()} == {
        "Wall": 0,
        "Half": 0,
        "Carry": 3,
        "Rare": 3,
        "Archer": 3,
        "Caster": 3,
    }
