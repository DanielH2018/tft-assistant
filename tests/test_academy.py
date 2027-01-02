import json
import os

import httpx

from tft_assistant import academy
from tft_assistant.academy import Guide, guide_for, guides, offers, parse, with_offers
from tft_assistant.static_data import Augment, StaticData


def record(
    title,
    carry,
    units,
    *,
    tier="A",
    public=True,
    game_set=18,
    augments=("Hunt",),
    disabled=(),
):
    return {
        "title": title,
        "compSlug": title.lower(),
        "tier": tier,
        "isPublic": public,
        "set": game_set,
        "mainChampion": {"apiName": carry},
        "finalComp": [{"apiName": unit} for unit in units],
        "augments": [
            {"apiName": name, "disabled": name in disabled} for name in augments
        ],
        "augmentTypes": ["ECON", "ITEMS"],
        "augmentsTip": " Cap the board late. ",
        "tips": [
            {"stage": "Stage 2", "tip": "Win streak. "},
            {"stage": "Stage 3", "tip": ""},
        ],
    }


def page(*records):
    """A tier list page as the site serves it: its data as JSON inside a JavaScript string."""
    return f"<script>start({{data: {json.dumps(json.dumps({'guides': list(records)}))}}})</script>".encode()


def test_a_page_gives_its_published_guides_of_the_set_with_their_advice_and_without_their_disabled_augments():
    html = page(
        record(
            "Hunters",
            "A1",
            ["A1", "A2"],
            augments=("Hunt", "Vault"),
            disabled=("Vault",),
        ),
        record("Draft", "A1", ["A1"], public=False),
        record("Joke", "A1", ["A1"], tier="X"),
        record("Last set", "A1", ["A1"], game_set=17),
    )

    assert parse(html.decode(), 18) == (
        Guide(
            "Hunters",
            "hunters",
            "A",
            "A1",
            frozenset({"A1", "A2"}),
            ("Hunt",),
            ("ECON", "ITEMS"),
            "Cap the board late.",
            (("Stage 2", "Win streak."),),
        ),
    )


def test_a_page_this_cannot_read_has_no_guides():
    assert parse("<html>a changed page</html>", 18) == ()
    assert parse('<script>start({data: "{\\"compSlug\\": broken"})</script>', 18) == ()


def test_a_guide_that_cannot_be_read_is_left_out_and_named_and_the_others_are_kept(
    capsys,
):
    untitled = record("Untitled", "A1", ["A1"])
    del untitled["title"]
    empty_unit = record("Gap", "A1", ["A1"]) | {"finalComp": [None]}
    no_tier = record("Tierless", "A1", ["A1"]) | {"tier": None}
    html = page(untitled, empty_unit, no_tier, None, record("Hunters", "A1", ["A1"]))

    assert [guide.title for guide in parse(html.decode(), 18)] == ["Hunters"]
    said = capsys.readouterr().out.splitlines()
    assert [line.split(", ", 1)[1].split(":")[0] for line in said] == [
        "'untitled'",
        "'gap'",
        "'tierless'",
        "'number 4'",
    ]


def test_the_page_is_fetched_when_the_copy_is_old_and_a_failed_fetch_keeps_the_copy(
    tmp_path,
):
    def down(url):
        raise httpx.ConnectError("no route")

    first = guides(
        18, cache=tmp_path, fetch=lambda url: page(record("Hunters", "A1", ["A1"]))
    )
    fresh = guides(18, cache=tmp_path, fetch=down)
    old = (
        tmp_path / academy._CACHE_NAME
    ).stat().st_mtime - 2 * academy._MAX_AGE_SECONDS
    os.utime(tmp_path / academy._CACHE_NAME, (old, old))
    kept = guides(18, cache=tmp_path, fetch=down)
    emptied = guides(
        18, cache=tmp_path, fetch=lambda url: b"<html>a changed page</html>"
    )
    renewed = guides(
        18, cache=tmp_path, fetch=lambda url: page(record("Vaults", "A1", ["A1"]))
    )

    assert [guide.title for guide in (*first, *fresh, *kept, *emptied)] == [
        "Hunters"
    ] * 4
    assert [guide.title for guide in renewed] == ["Vaults"]
    assert guides(18, cache=tmp_path / "none", fetch=down) == ()


def test_a_comp_takes_the_guide_built_around_its_carry_whose_board_holds_its_core():
    core = ["A1", "A2", "A3", "A4"]
    around_tank = Guide("Tank", "tank", "S", "A2", frozenset(core), (), ())
    around_carry = Guide("Carry", "carry", "B", "A1", frozenset(core[:3]), (), ())
    another_board = Guide(
        "Other", "other", "S", "A1", frozenset(["A1", "A2", "Z1", "Z2"]), (), ()
    )
    another_unit = Guide("Stranger", "stranger", "S", "Z1", frozenset(core), (), ())

    assert (
        guide_for(
            core, ["A1"], [around_tank, around_carry, another_board, another_unit]
        )
        is around_carry
    )
    assert (
        guide_for(core, ["A1"], [around_tank, another_board, another_unit])
        is around_tank
    )
    assert guide_for(core, ["A1"], [another_board, another_unit]) is None


def test_an_augment_takes_its_tier_and_picks_from_the_sites_list_where_the_data_states_none(
    tmp_path,
):
    def listed(name, title, tier, stages, game_set=19):
        return {
            "apiName": name,
            "name": title,
            "tier": tier,
            "stages": stages,
            "set": game_set,
        }

    records = [
        listed("Hunt", "Hunt", 2, ["3-2", "2-1"]),
        listed("Known", "Known", 1, ["2-1"]),
        listed("Box_New", "Box", 3, ["4-2"]),
        listed("Twin_A", "Twin", 1, None),
        listed("Twin_B", "Twin", 2, None),
        listed("Old", "Old", 1, [], game_set=18),
    ]
    found = offers(
        19, cache=tmp_path, fetch=lambda url: json.dumps({"augments": records}).encode()
    )
    names = {
        "Hunt": "Hunt",
        "Known": "Known",
        "Box": "Box",
        "Twin": "Twin",
        "Old": "Old",
    }
    static = StaticData(
        {},
        {},
        {},
        augments={
            name: Augment(name, title, "", None, 3 if name == "Known" else None)
            for name, title in names.items()
        },
    )

    augments = with_offers(static, found).augments

    assert {
        name: (augment.tier, augment.stages) for name, augment in augments.items()
    } == {
        "Hunt": (2, (1, 2)),
        "Known": (3, ()),
        "Box": (3, (3,)),
        "Twin": (None, ()),
        "Old": (None, ()),
    }
