from tft_assistant.data_dragon import TRAIT_BOARDS, Observed, roster


def tally(name, units, tier, style=1, total=3):
    return {"name": name, "num_units": units, "tier_current": tier, "tier_total": total, "style": style}


def match(*players):
    return {"info": {"participants": [{"units": [{"character_id": u} for u in units], "traits": traits} for units, traits in players]}}


def test_a_unit_has_the_traits_nearly_all_its_boards_hold_and_none_before_it_has_enough_boards():
    matches = [match((["U_Ahri", "U_Vi"], [tally("T_Mage", 2, 1), tally("T_Brawler", 1, 0)]))] * TRAIT_BOARDS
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
            match((["U_A"], [tally("T_Mage", 3, 1, style=1)]), (["U_B"], [tally("T_Mage", 2, 1, style=1)])),
            match((["U_C"], [tally("T_Mage", 5, 2, style=3)]), (["U_D"], [tally("T_Mage", 1, 0, style=0)])),
        ]
    )

    assert [(b.min_units, b.max_units, b.style) for b in seen.breakpoints("T_Mage")] == [(2, 4, 1), (5, 25, 3)]


def test_tiers_that_start_at_the_same_count_are_one_breakpoint_with_the_lowest_tiers_style():
    tiers = [(1, 3), (2, 5), (4, 3), (5, 5)]
    seen = Observed.of([match((["U_A"], [tally("T_Mage", units, tier, style=tier)])) for tier, units in tiers])

    assert [(b.min_units, b.max_units, b.style) for b in seen.breakpoints("T_Mage")] == [(3, 4, 1), (5, 25, 2)]


FILES = {
    "tft-champion": {"data": {"U_Ahri": {"name": "Ahri", "cost": 4, "image": {"full": "U_Ahri_Splash.png", "icon": "U_Ahri.png", "group": "tft-champion"}}, "U_New": {"name": "Newcomer", "cost": 1}}},
    "tft-trait": {"data": {"T_Mage": {"name": "Mage", "image": {"full": "T_Mage.png", "group": "tft-trait"}}}},
    "tft-item": {
        "data": {
            "I_Stone": {"name": "Stoneplate"},
            "I_Vest": {"name": "Chain Vest"},
            "I_Sword": {"name": "B.F. Sword"},
            "I_MageEmblem": {"name": "MAGE Emblem"},
        }
    },
    "tft-augments": {"data": {"A_Gold": {"name": "Gold", "description": "Gain 10 gold.", "image": {"full": "A_Gold.png", "group": "tft-augment"}}}},
}
COMMUNITY = {
    "setData": [
        {"mutator": "TFTSet17", "champions": [{"name": "Ahri", "stats": {"range": 2}, "role": "Caster"}]},
        {"mutator": "TFTSet18", "champions": [{"name": "Ahri", "stats": {"range": 4}, "role": "APCarry"}]},
        {"mutator": "TFTSet18_PAIRS", "champions": [{"name": "Ahri", "stats": {"range": 1}, "role": "Tank"}]},
    ],
    "items": [{"apiName": "I_Stone", "name": "Stoneplate", "composition": ["I_Vest", "I_Vest"], "desc": "Blocks.", "effects": {"Armor": 50}}],
}


def test_a_data_dragon_roster_takes_recipes_from_community_dragon_and_traits_and_places_from_elsewhere():
    seen = Observed.of([match((["U_Ahri"], [tally("T_Mage", 2, 1)]))] * TRAIT_BOARDS)

    static = roster("16.23.1", FILES, COMMUNITY, seen, "TFTSet19")

    ahri = static.units["U_Ahri"]
    assert (ahri.traits, ahri.attack_range, ahri.role, ahri.cost) == (("T_Mage",), 4, "APCarry", 4)
    assert ahri.icon == "https://ddragon.leagueoflegends.com/cdn/16.23.1/img/tft-champion/U_Ahri.png"
    newcomer = static.units["U_New"]
    assert (newcomer.traits, newcomer.attack_range, newcomer.playable) == ((), 0.0, True)
    stone = static.items["I_Stone"]
    assert (stone.components, stone.description, stone.stats) == (("I_Vest", "I_Vest"), "Blocks.", "+50 Armor")
    assert (static.augments["A_Gold"].description, static.mutator) == ("Gain 10 gold.", "TFTSet19")


def test_an_augments_text_has_no_markup():
    text = 'Gain 3%<img id="Icon.Critchance"/>\u00a0Critical Strike Chance.\r\n\r\n<Rules>Once per game.</>'
    files = {**FILES, "tft-augments": {"data": {"A_Crit": {"name": "Crit", "description": text}}}}

    static = roster("16.23.1", files, COMMUNITY, Observed(), "TFTSet19")

    assert static.augments["A_Crit"].description == "Gain 3% Critical Strike Chance.\nOnce per game."


def test_a_picture_named_with_a_plus_has_an_address_data_dragon_answers():
    image = {"full": "A_Gold+.png", "group": "tft-augment"}
    files = {**FILES, "tft-augments": {"data": {"A_Gold": {"name": "Gold+", "description": "", "image": image}}}}

    static = roster("16.23.1", files, COMMUNITY, Observed(), "TFTSet19")

    assert static.augments["A_Gold"].icon == "https://ddragon.leagueoflegends.com/cdn/16.23.1/img/tft-augment/A_Gold%2B.png"


def test_an_emblem_belongs_to_the_trait_of_its_name_whatever_the_capitals():
    static = roster("16.23.1", FILES, COMMUNITY, Observed(), "TFTSet19")

    assert static.items["I_MageEmblem"].emblem_of == "T_Mage"
