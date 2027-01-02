import json

from tft_assistant import data_dragon, downloads
from tft_assistant.data_dragon import TRAIT_BOARDS, Observed, roster


def tally(name, units, tier, style=1, total=3):
    return {
        "name": name,
        "num_units": units,
        "tier_current": tier,
        "tier_total": total,
        "style": style,
    }


def match(*players):
    return {
        "info": {
            "participants": [
                {"units": [{"character_id": u} for u in units], "traits": traits}
                for units, traits in players
            ]
        }
    }


def test_a_unit_has_the_traits_nearly_all_its_boards_hold_and_none_before_it_has_enough_boards():
    matches = [
        match((["U_Ahri", "U_Vi"], [tally("T_Mage", 2, 1), tally("T_Brawler", 1, 0)]))
    ] * TRAIT_BOARDS
    matches += [match((["U_Ahri"], [tally("T_Mage", 1, 0)]))] * TRAIT_BOARDS
    matches += [match((["U_Rare"], [tally("T_Mage", 1, 0)]))]

    seen = Observed.of(matches)

    assert seen.traits_of("U_Ahri") == ("T_Mage",)
    assert seen.traits_of("U_Vi") == ("T_Brawler", "T_Mage")
    assert seen.traits_of("U_Rare") == ()


def test_a_trait_on_every_board_of_a_unit_is_not_its_own_when_another_unit_supplies_its_count():
    matches = [match((["U_Lulu", "U_Teemo"], [tally("T_Band", 1, 1)]))] * TRAIT_BOARDS
    matches += [match((["U_Teemo"], [tally("T_Band", 1, 1)]))] * TRAIT_BOARDS
    matches += [match((["U_Vi"], [tally("T_Brawler", 1, 0)]))] * TRAIT_BOARDS

    seen = Observed.of(matches)

    assert seen.traits_of("U_Teemo") == ("T_Band",)
    assert seen.traits_of("U_Lulu") == ()


def test_a_breakpoint_is_the_fewest_units_counted_at_its_tier_and_an_unreached_tier_is_left_out():
    seen = Observed.of(
        [
            match(
                (["U_A"], [tally("T_Mage", 3, 1, style=1)]),
                (["U_B"], [tally("T_Mage", 2, 1, style=1)]),
            ),
            match(
                (["U_C"], [tally("T_Mage", 5, 2, style=3)]),
                (["U_D"], [tally("T_Mage", 1, 0, style=0)]),
            ),
        ]
    )

    assert [
        (b.min_units, b.max_units, b.style) for b in seen.breakpoints("T_Mage")
    ] == [(2, 4, 1), (5, 25, 3)]


def test_tiers_that_start_at_the_same_count_are_one_breakpoint_with_the_lowest_tiers_style():
    tiers = [(1, 3), (2, 5), (4, 3), (5, 5)]
    seen = Observed.of(
        [
            match((["U_A"], [tally("T_Mage", units, tier, style=tier)]))
            for tier, units in tiers
        ]
    )

    assert [
        (b.min_units, b.max_units, b.style) for b in seen.breakpoints("T_Mage")
    ] == [(3, 4, 1), (5, 25, 2)]


FILES = {
    "tft-champion": {
        "data": {
            "U_Ahri": {
                "name": "Ahri",
                "cost": 4,
                "image": {
                    "full": "U_Ahri_Splash.png",
                    "icon": "U_Ahri.png",
                    "group": "tft-champion",
                },
            },
            "U_New": {"name": "Newcomer", "cost": 1},
        }
    },
    "tft-trait": {
        "data": {
            "T_Mage": {
                "name": "Mage",
                "image": {"full": "T_Mage.png", "group": "tft-trait"},
            }
        }
    },
    "tft-item": {
        "data": {
            "I_Stone": {"name": "Stoneplate"},
            "I_Vest": {"name": "Chain Vest"},
            "I_Sword": {"name": "B.F. Sword"},
            "I_MageEmblem": {"name": "MAGE Emblem"},
        }
    },
    "tft-augments": {
        "data": {
            "A_Gold": {
                "name": "Gold",
                "description": "Gain 10 gold.",
                "image": {"full": "A_Gold.png", "group": "tft-augment"},
            }
        }
    },
}
COMMUNITY = {
    "setData": [
        {
            "mutator": "TFTSet17",
            "champions": [
                {
                    "apiName": "U_Ahri",
                    "name": "Ahri",
                    "stats": {"range": 2},
                    "role": "Caster",
                }
            ],
        },
        {
            "mutator": "TFTSet18",
            "champions": [
                {
                    "apiName": "U_Ahri",
                    "name": "Ahri",
                    "stats": {"range": 4},
                    "role": "APCarry",
                }
            ],
        },
        {
            "mutator": "TFTSet18_PAIRS",
            "champions": [
                {
                    "apiName": "U_Ahri",
                    "name": "Ahri",
                    "stats": {"range": 1},
                    "role": "Tank",
                }
            ],
        },
    ],
    "items": [
        {
            "apiName": "I_Stone",
            "name": "Stoneplate",
            "composition": ["I_Vest", "I_Vest"],
            "desc": "Blocks.",
            "effects": {"Armor": 50},
        }
    ],
}
COMMUNITY["setData"][1]["items"] = ["I_Stone"]


def test_a_data_dragon_roster_takes_recipes_from_community_dragon_and_traits_from_the_boards():
    seen = Observed.of([match((["U_Ahri"], [tally("T_Mage", 2, 1)]))] * TRAIT_BOARDS)

    static = roster("16.23.1", FILES, COMMUNITY, seen, "TFTSet19")

    ahri = static.units["U_Ahri"]
    assert (ahri.traits, ahri.cost) == (("T_Mage",), 4)
    assert (
        ahri.icon
        == "https://ddragon.leagueoflegends.com/cdn/16.23.1/img/tft-champion/U_Ahri.png"
    )
    newcomer = static.units["U_New"]
    assert (newcomer.traits, newcomer.attack_range, newcomer.playable) == (
        (),
        0.0,
        True,
    )
    stone = static.items["I_Stone"]
    assert stone.components == ("I_Vest", "I_Vest")
    assert (static.augments["A_Gold"].description, static.mutator) == (
        "Gain 10 gold.",
        "TFTSet19",
    )


def _of_set(document, mutator):
    """What a set's roster says of one item and one unit, the numbers and words a set defines."""
    static = roster("16.23.1", FILES, document, Observed(), mutator)
    stone, ahri = static.items["I_Stone"], static.units["U_Ahri"]
    return stone.description, stone.stats, ahri.attack_range, ahri.role


def test_a_set_change_takes_the_old_sets_numbers_away_and_brings_the_new_sets_in():
    old = ("Blocks.", "+50 Armor", 4, "APCarry")
    assert _of_set(COMMUNITY, "TFTSet18") == old
    assert _of_set(COMMUNITY, "TFTSet19") == ("", "", 0.0, None)

    # The document comes to describe the new set, and its record of the item changes with it.
    described = {
        "setData": [
            *COMMUNITY["setData"],
            {
                "mutator": "TFTSet19",
                "items": ["I_Stone"],
                "champions": [
                    {
                        "apiName": "U_Ahri",
                        "name": "Ahri",
                        "stats": {"range": 3},
                        "role": "APTank",
                    }
                ],
            },
        ],
        "items": [
            {**COMMUNITY["items"][0], "desc": "Blocks more.", "effects": {"Armor": 60}}
        ],
    }

    assert _of_set(described, "TFTSet19") == ("Blocks more.", "+60 Armor", 3, "APTank")


def test_a_described_set_gives_its_abilities_trait_texts_and_the_traits_of_its_augments():
    effects = [
        {"minUnits": count, "style": style, "variables": {"AP": count * 5}}
        for count, style in ((2, 1), (4, 3), (4, 5), (9, 6))
    ]
    entry = {
        "mutator": "TFTSet19",
        "items": [],
        "augments": ["A_Gold"],
        "champions": [
            {
                "apiName": "U_Ahri",
                "ability": {"name": "Orb", "desc": "Throw an orb.", "variables": []},
            }
        ],
        "traits": [
            {
                "apiName": "T_Mage",
                "desc": "Mages gain power."
                + "<row>(@MinUnits@) @AP@ %i:scaleAP%</row>" * 4,
                "effects": effects,
            }
        ],
    }
    document = {
        "setData": [entry],
        "items": [{"apiName": "A_Gold", "associatedTraits": ["T_Mage", "T_Gone"]}],
    }
    seen = Observed.of(
        [
            match(
                (["U_Ahri"], [tally("T_Mage", 2, 1)]),
                (["U_Ahri"], [tally("T_Mage", 4, 2, style=3)]),
            )
        ]
    )

    static = roster("16.23.1", FILES, document, seen, "TFTSet19")

    mage = static.traits["T_Mage"]
    assert static.units["U_Ahri"].ability == "Orb\nThrow an orb."
    assert [(b.min_units, b.max_units, b.style) for b in mage.breakpoints] == [
        (2, 3, 1),
        (4, 8, 3),
        (9, 25, 6),
    ]
    assert (mage.description, mage.rows) == (
        "Mages gain power.",
        ("(2) 10 Ability Power", "(4) 20 Ability Power", "(9) 45 Ability Power"),
    )
    assert static.augments["A_Gold"].traits == ("T_Mage",)


def test_the_boards_breakpoints_stand_where_the_document_lacks_one_of_them():
    stub = {
        "mutator": "TFTSet19",
        "items": [],
        "traits": [
            {
                "apiName": "T_Mage",
                "desc": "Mages gain power.<row>To do</row>",
                "effects": [{"minUnits": 0, "style": 1}],
            }
        ],
    }
    seen = Observed.of([match((["U_Ahri"], [tally("T_Mage", 3, 1)]))])

    mage = roster(
        "16.23.1", FILES, {"setData": [stub], "items": []}, seen, "TFTSet19"
    ).traits["T_Mage"]

    assert ([b.min_units for b in mage.breakpoints], mage.description, mage.rows) == (
        [3],
        "Mages gain power.",
        ("",),
    )


def test_a_record_the_set_does_not_list_lends_an_item_no_numbers():
    records = [
        {
            "apiName": "TFT_Item_FreeStone",
            "name": "Stoneplate",
            "desc": "Free.",
            "effects": {"Armor": 30},
        },
        {
            "apiName": "TFT_Item_Stone",
            "name": "Stoneplate",
            "desc": "Blocks.",
            "effects": {"Armor": 60},
        },
    ]
    document = {
        "setData": [
            {"mutator": "TFTSet19", "items": ["TFT_Item_Stone"], "champions": []}
        ],
        "items": records,
    }

    stone = roster("16.23.1", FILES, document, Observed(), "TFTSet19").items["I_Stone"]

    assert (stone.description, stone.stats) == ("Blocks.", "+60 Armor")


def test_the_files_of_an_older_version_are_deleted_once_the_newest_are_in(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(downloads, "CACHE_DIR", tmp_path)
    (tmp_path / "ddragon-versions.json").write_text(json.dumps(["2.1.1"]))
    for name in data_dragon.FILES:
        (tmp_path / f"ddragon-1.9.1-{name}.json").write_text('{"data": {}}')
        (tmp_path / f"ddragon-2.1.1-{name}.json").write_text('{"data": {}}')

    data_dragon.documents()

    kept = sorted(path.name for path in tmp_path.iterdir())
    assert kept == sorted(
        [
            "ddragon-versions.json",
            *(f"ddragon-2.1.1-{name}.json" for name in data_dragon.FILES),
        ]
    )


def test_an_augments_text_has_no_markup():
    text = 'Gain 3%<img id="Icon.Critchance"/>\u00a0Critical Strike Chance.\r\n\r\n<Rules>Once per game.</>'
    files = {
        **FILES,
        "tft-augments": {"data": {"A_Crit": {"name": "Crit", "description": text}}},
    }

    static = roster("16.23.1", files, COMMUNITY, Observed(), "TFTSet19")

    assert (
        static.augments["A_Crit"].description
        == "Gain 3% Critical Strike Chance.\nOnce per game."
    )


def test_a_picture_named_with_a_plus_has_an_address_data_dragon_answers():
    image = {"full": "A_Gold+.png", "group": "tft-augment"}
    files = {
        **FILES,
        "tft-augments": {
            "data": {"A_Gold": {"name": "Gold+", "description": "", "image": image}}
        },
    }

    static = roster("16.23.1", files, COMMUNITY, Observed(), "TFTSet19")

    assert (
        static.augments["A_Gold"].icon
        == "https://ddragon.leagueoflegends.com/cdn/16.23.1/img/tft-augment/A_Gold%2B.png"
    )


def test_an_emblem_belongs_to_the_trait_of_its_name_whatever_the_capitals():
    static = roster("16.23.1", FILES, COMMUNITY, Observed(), "TFTSet19")

    assert static.items["I_MageEmblem"].emblem_of == "T_Mage"
