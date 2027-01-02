from tft_assistant.boards import RiotTrait, boards


def match(match_id):
    return {
        "metadata": {"match_id": match_id},
        "info": {
            "game_datetime": 1_700_000_000_000,
            "participants": [
                {
                    "placement": 2,
                    "level": 9,
                    "last_round": 34,
                    "units": [
                        {"character_id": "U_Sivir", "tier": 2, "itemNames": ["I_Sword"]}
                    ],
                    "traits": [
                        {
                            "name": "T_Hunter",
                            "num_units": 1,
                            "tier_current": 0,
                            "tier_total": 2,
                        }
                    ],
                }
            ],
        },
    }


def test_boards_reads_each_participants_units_and_riots_trait_counts():
    (board,) = boards([match("NA1_1")])

    assert (board.placement, board.level, board.last_round, board.played) == (
        2,
        9,
        34,
        1_700_000_000_000,
    )
    assert (
        board.units[0].character_id,
        board.units[0].stars,
        board.units[0].items,
    ) == ("U_Sivir", 2, ("I_Sword",))
    assert board.riot_traits == {"T_Hunter": RiotTrait(units=1, tier=0, tiers=2)}


def test_boards_that_field_the_same_unit_share_one_object_for_it():
    first, second = boards([match("NA1_1"), match("NA1_2")])

    assert (first.match_id, second.match_id) == ("NA1_1", "NA1_2")
    assert first.units[0] is second.units[0]
    assert first.riot_traits["T_Hunter"] is second.riot_traits["T_Hunter"]
