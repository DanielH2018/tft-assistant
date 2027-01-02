import pytest

from tft_assistant.downloads import CACHE_DIR
from tft_assistant.static_data import ICON_BASE, Augment, StaticData, document


DOCUMENT = {
    "setData": [
        {
            "mutator": "TFTSet99",
            "traits": [
                {
                    "apiName": "T_Hunter",
                    "name": "Hunter",
                    "effects": [
                        {"minUnits": 4, "maxUnits": 25000, "style": 5},
                        {"minUnits": 2, "maxUnits": 3, "style": 1},
                    ],
                },
                {
                    "apiName": "T_Primal",
                    "name": "Primal",
                    "effects": [{"minUnits": 2, "maxUnits": 25000, "style": 3}],
                },
            ],
            "champions": [
                {
                    "apiName": "U_Sivir",
                    "name": "Sivir",
                    "cost": 4,
                    "traits": ["Primal", "Hunter"],
                    "stats": {"range": 4},
                },
                {
                    "apiName": "U_Ashe",
                    "name": "Ashe",
                    "cost": 2,
                    "traits": ["Hunter"],
                    "stats": {"range": 4},
                },
                {
                    "apiName": "U_Vi",
                    "name": "Vi",
                    "cost": 3,
                    "traits": ["Primal"],
                    "stats": {"range": 1},
                },
                {
                    "apiName": "U_Dummy",
                    "name": "Target Dummy",
                    "cost": 8,
                    "traits": [],
                    "stats": {},
                },
            ],
            "items": ["I_EmblemHunter", "I_Sword", "I_Stone", "I_Blade", "I_Vow"],
        }
    ],
    "items": [
        {"apiName": "I_Vow", "name": "Vow", "composition": ["I_Vest", "I_Tear"]},
        {
            "apiName": "I_Stone",
            "name": "Stoneplate",
            "composition": ["I_Vest", "I_Sword"],
        },
        {"apiName": "I_Blade", "name": "Blade", "composition": ["I_Sword", "I_Sword"]},
        {
            "apiName": "I_EmblemHunter",
            "name": "Hunter Emblem",
            "composition": ["I_Pan", "I_Sword"],
        },
        {"apiName": "I_Sword", "name": "B.F. Sword", "composition": []},
        {"apiName": "I_OtherSet", "name": "Primal Emblem", "composition": []},
    ],
}

SET = DOCUMENT["setData"][0]
STATIC = StaticData.from_document(DOCUMENT, "TFTSet99")


def test_a_unit_takes_its_team_planner_number_and_the_roster_keeps_the_sets_name():
    variant = {
        "apiName": "U_Sivir_Primal",
        "name": "Sivir (Primal)",
        "cost": 4,
        "traits": ["Primal"],
        "stats": {},
    }
    with_variant = {
        **DOCUMENT,
        "setData": [{**SET, "champions": [*SET["champions"], variant]}],
    }

    static = StaticData.from_document(
        with_variant, "TFTSet99", planner={"U_Sivir": 1015}
    )

    assert (
        static.units["U_Sivir"].planner_code,
        static.units["U_Ashe"].planner_code,
    ) == (1015, None)
    assert static.units["U_Sivir_Primal"].planner_code == 1015
    assert static.mutator == "TFTSet99"


def test_an_item_is_an_artifact_when_its_api_name_starts_as_the_set_file_says():
    static = StaticData.from_document(
        DOCUMENT, "TFTSet99", artifact_prefixes=["I_St", "I_Bl"]
    )

    assert static.items["I_Stone"].is_artifact
    assert static.items["I_Blade"].is_artifact
    assert not static.items["I_Sword"].is_artifact
    assert not STATIC.items["I_Stone"].is_artifact


def test_an_item_outside_the_set_is_not_in_the_roster():
    assert "I_OtherSet" not in STATIC.items
    assert STATIC.items["I_EmblemHunter"].emblem_of == "T_Hunter"


def test_an_item_is_defensive_when_its_recipe_has_a_defensive_component_and_no_offensive_one():
    static = StaticData.from_document(
        DOCUMENT,
        "TFTSet99",
        defensive_components=["I_Vest"],
        offensive_components=["I_Sword"],
    )

    assert static.items["I_Vow"].is_defensive
    assert not static.items["I_Stone"].is_defensive
    assert not static.items["I_Blade"].is_defensive
    assert not static.items["I_Sword"].is_defensive
    assert not STATIC.items["I_Vow"].is_defensive


def test_an_unknown_game_mode_names_the_ones_the_document_has():
    with pytest.raises(KeyError, match="TFTSet99"):
        StaticData.from_document(DOCUMENT, "TFTSet100")


@pytest.mark.skipif(
    not (CACHE_DIR / "cdragon-latest.json").exists(),
    reason="needs Community Dragon's document in the cache; any command that loads static data fetches it",
)
def test_every_set_in_the_real_document_loads_with_units_that_have_known_traits():
    source = document()
    main_modes = [
        entry["mutator"]
        for entry in source["setData"]
        if entry["mutator"] == f"TFTSet{entry['number']}"
    ]

    assert len(main_modes) >= 5
    for mutator in main_modes:
        static = StaticData.from_document(source, mutator)
        playable = [unit for unit in static.units.values() if unit.traits]
        assert len(playable) >= 50, mutator
        assert all(
            trait in static.traits for unit in playable for trait in unit.traits
        ), mutator
        assert any(item.emblem_of for item in static.items.values()), mutator


def test_a_radiant_item_finds_its_base_when_riot_spells_the_two_names_in_different_case():
    radiant = {"apiName": "I_BladeRadiant", "name": "Radiant blade", "composition": []}
    with_radiant = {
        "setData": [{**SET, "items": [*SET["items"], "I_BladeRadiant"]}],
        "items": [*DOCUMENT["items"], radiant],
    }

    static = StaticData.from_document(with_radiant, "TFTSet99")

    assert static.items["I_BladeRadiant"].radiant_of == "I_Blade"


def test_an_augment_takes_its_tier_and_picks_from_its_tags_and_is_listed_once_with_what_a_namesake_has():
    document = {
        "setData": [{**SET, "augments": ["A_Hunt", "A_Vault", "A_Quest", "Old_Vault"]}],
        "items": [
            *DOCUMENT["items"],
            {
                "apiName": "A_Hunt",
                "name": "The Hunt",
                "desc": "Gain @Gold@ gold.",
                "effects": {"Gold": 4.0},
                "icon": "ASSETS/Augments/The-Hunt-III.tex",
                "associatedTraits": ["T_Hunter"],
                "tags": ["{d22ae649}", "{ce1fd21c}", "{d02ae323}", "{b72bd3bf}"],
            },
            {
                "apiName": "A_Vault",
                "name": "Vault",
                "desc": "Open a vault.",
                "icon": "ASSETS/Augments/Missing-T2.tex",
            },
            {
                "apiName": "Old_Vault",
                "name": "Vault",
                "icon": "ASSETS/Augments/Vault-II.tex",
                "tags": ["{d12ae4b6}"],
            },
            {
                "apiName": "A_Quest",
                "name": "Quest",
                "desc": "Go.",
                "icon": "ASSETS/Augments/Missing-T1.tex",
            },
            {
                "apiName": "A_OtherSet",
                "name": "Relic",
                "icon": "ASSETS/Augments/Relic-I.tex",
            },
        ],
    }

    augments = StaticData.from_document(document, "TFTSet99").augments

    assert augments == {
        "A_Hunt": Augment(
            "A_Hunt",
            "The Hunt",
            "Gain 4 gold.",
            f"{ICON_BASE}assets/augments/the-hunt-iii.png",
            2,
            ("T_Hunter",),
            (1, 3),
        ),
        "A_Vault": Augment(
            "A_Vault",
            "Vault",
            "Open a vault.",
            f"{ICON_BASE}assets/augments/vault-ii.png",
            2,
            (),
            (2,),
            ("Old_Vault",),
        ),
        "A_Quest": Augment("A_Quest", "Quest", "Go.", None, 1),
    }


def test_an_item_with_no_text_of_its_own_takes_the_text_of_the_record_of_its_name_and_an_emblem_names_its_trait():
    document = {
        "setData": [{**SET, "items": [*SET["items"], "TFT_Item_Vow"]}],
        "items": [
            *DOCUMENT["items"],
            {
                "apiName": "TFT_Item_Vow",
                "name": "Vow",
                "desc": "Gain @Shield@ Shield.",
                "effects": {
                    "Shield": 25.0,
                    "Health": 150.0,
                    "AD": 0.1,
                    "CritChance": 20.0,
                },
            },
        ],
    }

    static = StaticData.from_document(document, "TFTSet99")

    assert static.items["I_Vow"].description == "Gain 25 Shield."
    assert (
        static.items["I_Vow"].stats
        == "+10% Attack Damage · +20% Crit Chance · +150 Health"
    )
    assert (
        static.items["I_EmblemHunter"].description
        == "The holder gains the Hunter trait."
    )
    assert static.items["I_Blade"].description == ""
    unlisted = StaticData.from_document(
        {**document, "setData": [SET]}, "TFTSet99"
    ).items["I_Vow"]
    assert (unlisted.description, unlisted.stats) == ("", "")
