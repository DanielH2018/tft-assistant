import dataclasses
import random

import pytest
from conftest import A_CORE, B_CORE, FILLERS

from tft_assistant.boards import Board, BoardUnit
from tft_assistant.categories import categories_of
from tft_assistant.comp_detail import (
    CARRY,
    TANK,
    BuildItem,
    CompTrait,
    ItemPick,
    KeyUnit,
    SpareComponent,
    SpecialItem,
    Swap,
    build_notes,
    key_units,
    level_ups,
    main_trait,
    spare_components,
    special_items,
    tempo,
)
from tft_assistant import comps
from tft_assistant.comps import FlexPackage, FlexSlot, Subcomp, find_comps
from tft_assistant.item_groups import ItemGroup
from tft_assistant.snapshot import tank_groups_last
from tft_assistant.static_data import Item, Unit


@pytest.fixture(scope="module")
def report(planted_boards, planted_static):
    return find_comps(planted_boards, planted_static)


def test_two_variants_of_a_comp_are_one_comp_and_a_different_comp_stays_apart(report):
    assert [set(comp.core) for comp in report.comps] == [set(A_CORE), set(B_CORE)]


def test_a_shop_unit_with_no_trait_read_for_it_is_in_its_comps_core(
    planted_boards, planted_static
):
    traitless = dataclasses.replace(planted_static.units["A6"], traits=(), in_shop=True)
    static = dataclasses.replace(
        planted_static, units=planted_static.units | {"A6": traitless}
    )

    assert set(find_comps(planted_boards, static).comps[0].core) == set(A_CORE)


def test_a_unit_with_no_trait_joins_its_comp_and_does_not_change_what_makes_a_comp(
    planted_boards, planted_static
):
    """Half of comp B's boards take a traitless unit, which holds three items and so would weigh most in a board."""
    lone = Unit("Lone", "Lone", 5, (), 1.0, None, in_shop=True)
    static = dataclasses.replace(
        planted_static, units=planted_static.units | {"Lone": lone}
    )
    placed = BoardUnit("Lone", 2, ("Edge", "Whisper", "Plate"))
    joined = [
        dataclasses.replace(board, units=(*board.units, placed))
        if index % 2 and board.units[0].character_id == "B1"
        else board
        for index, board in enumerate(planted_boards)
    ]
    # Six units with a trait, one under the least a board needs, with the lone one and without it.
    short = [
        Board("NA1_1", 8, 7, 30, tuple(BoardUnit(unit, 1, ()) for unit in A_CORE), {})
    ] * 10

    before = find_comps([*planted_boards, *short], static)
    after = find_comps(
        [
            *joined,
            *(
                dataclasses.replace(board, units=(*board.units, placed))
                for board in short
            ),
        ],
        static,
    )

    assert [(comp.core, comp.full_boards) for comp in after.comps] == [
        (comp.core, comp.full_boards) for comp in before.comps
    ]
    assert ("Lone",) in [
        package.units for slot in after.comps[1].flex for package in slot.options
    ]
    # The ten six-unit boards join comp A, beside its ten of five units, until the lone one outweighs the six.
    assert (before.comps[0].boards, after.comps[0].boards) == (120, 110)


def test_a_comp_reports_its_share_placement_carry_and_main_trait(report):
    comp_a, comp_b = report.comps

    assert (comp_b.boards, comp_b.share) == (80, 80 / 210)
    assert (comp_b.avg_placement, comp_b.top4, comp_b.win_rate) == (4.0, 1.0, 0.0)
    assert (comp_a.carries, comp_a.main_trait) == (("A1",), "T_A")


def test_a_comps_short_boards_count_in_its_figures_and_change_nothing_else_about_it(
    report, planted_boards, planted_static
):
    """Comp A's ten short boards all place 8th."""
    full = [board for board in planted_boards if len(board.units) >= comps.MIN_UNITS]
    comp_a, before = report.comps[0], find_comps(full, planted_static).comps[0]
    counted = ("boards", "share", "avg_placement", "top4", "win_rate", "avg_adjusted")

    assert (before.boards, before.avg_placement) == (100, pytest.approx(3.6))
    assert (comp_a.boards, comp_a.share, comp_a.avg_placement) == (
        110,
        110 / 210,
        pytest.approx(4.0),
    )
    assert (comp_a.top4, comp_a.win_rate) == (60 / 110, 10 / 110)
    assert (comp_a.full_boards, comp_a.full_avg) == (100, pytest.approx(3.6))
    assert (
        dataclasses.replace(comp_a, **{name: getattr(before, name) for name in counted})
        == before
    )


def test_the_adjusted_average_compares_all_of_a_comps_boards_with_every_board_of_their_levels(
    report,
):
    """The 210 boards sum to 920. Level 8 is comp A's 60 boards that average 2. Level 9 is 150 boards that sum to 800:
    40 of comp A at 6, its 10 short ones at 8, comp B's 80 at 4 and 20 of noise at 8."""
    comp_a, comp_b = report.comps
    level_9 = 800 / 150

    assert comp_a.avg_adjusted == pytest.approx(
        920 / 210 + (60 * 0 + 40 * (6 - level_9) + 10 * (8 - level_9)) / 110
    )
    assert comp_b.avg_adjusted == pytest.approx(920 / 210 + 4 - level_9)


def test_a_trend_counts_a_comps_short_boards_and_every_short_board(planted_static):
    """Each day has 1,000 boards, and 200 of the last day's are comp A's short ones."""
    rng = random.Random(11)

    def played(day, core, count):
        return [
            dataclasses.replace(
                _built_around(core, [rng.choice(FILLERS[10:])]), played=day * 86_400_000
            )
            for _ in range(count)
        ]

    short = [
        Board(
            "NA1_1",
            8,
            6,
            20,
            tuple(BoardUnit(unit, 1, ()) for unit in A_CORE),
            {},
            9 * 86_400_000,
        )
    ] * 200
    boards = [
        *played(1, A_CORE, 500),
        *played(1, B_CORE, 500),
        *played(9, A_CORE, 400),
        *played(9, B_CORE, 400),
        *short,
    ]

    trend = next(
        comp
        for comp in find_comps(boards, planted_static).comps
        if set(comp.core) == set(A_CORE)
    ).trend

    assert (trend.earlier_share, trend.recent_share) == (0.5, 0.6)
    assert (trend.earlier_avg, trend.recent_avg) == (
        4.0,
        pytest.approx((400 * 4 + 200 * 8) / 600),
    )


def test_the_comp_with_the_most_full_boards_comes_first_although_another_has_more_boards(
    planted_boards, planted_static
):
    """The ids are given in this order, so a short board must not move a comp in it."""
    short = [
        Board(
            "NA1_1", 8, 6, 20, tuple(BoardUnit(unit, 1, ()) for unit in B_CORE[:6]), {}
        )
    ] * 50

    found = find_comps([*planted_boards, *short], planted_static).comps

    assert [(set(comp.core), comp.full_boards, comp.boards) for comp in found] == [
        (set(A_CORE), 100, 110),
        (set(B_CORE), 80, 130),
    ]


def test_a_short_board_that_is_like_no_comp_is_in_none(
    report, planted_boards, planted_static
):
    """One holds fillers and one holds nothing the set's data knows."""
    odd = [
        Board("NA1_1", 8, 5, 20, tuple(BoardUnit(unit, 1, ()) for unit in units), {})
        for units in (FILLERS[:5], ["Unheard of"])
    ]

    after = find_comps([*planted_boards, *odd], planted_static)

    assert [comp.boards for comp in after.comps] == [
        comp.boards for comp in report.comps
    ]
    assert (after.boards, after.unclassified) == (212, pytest.approx(22 / 212))


def test_flex_units_played_together_are_a_package_and_packages_never_played_together_share_a_slot(
    report,
):
    comp_a, comp_b = report.comps

    assert comp_a.flex == (
        FlexSlot(
            (
                FlexPackage(("X1", "X2"), 0.6, 2.0, 1.0, 10 / 60),
                FlexPackage(("Y1", "Y2"), 0.4, 6.0, 0.0, 0.0),
            )
        ),
    )
    assert comp_b.flex == (
        FlexSlot((FlexPackage(("Z1",), 0.5, 4.0, 1.0, 0.0),)),
        FlexSlot((FlexPackage(("Z2",), 0.5, 4.0, 1.0, 0.0),)),
    )


@pytest.mark.parametrize("held", [0, 3])
def test_too_few_boards_for_any_group_have_no_comp(
    planted_boards, planted_static, held
):
    found = find_comps(planted_boards[:held], planted_static)

    assert (found.comps, found.boards) == ((), held)


def test_boards_that_resemble_no_comp_are_unclassified(report):
    assert report.boards == 210
    assert report.unclassified == pytest.approx(20 / 210)


def test_a_comp_shows_the_traits_riot_counts_as_active_on_most_of_its_boards(report):
    assert report.comps[0].traits == (
        CompTrait("T_A", units=6, tier=2, tiers=3, share=1.0),
        CompTrait("T_Unique", units=1, tier=1, tiers=1, share=1.0),
    )


def test_tempo_gives_the_final_levels_and_the_units_usually_taken_to_three_stars(
    report,
):
    comp_a, comp_b = report.comps

    assert comp_a.tempo.levels == ((8, 0.6), (9, 0.4))
    assert comp_a.tempo.three_stars == ("A2",)
    assert comp_b.tempo.three_stars == ()


def test_a_comps_style_is_the_cost_it_rerolls_for_or_else_the_level_that_finds_its_carry(
    report, planted_static
):
    comp_a, comp_b = report.comps
    costs = {"A1": 1, "A3": 4, "A4": 5}
    static = dataclasses.replace(
        planted_static,
        units=planted_static.units
        | {
            unit: dataclasses.replace(planted_static.units[unit], cost=cost)
            for unit, cost in costs.items()
        },
    )

    def style(carry, *, level, three_star=()):
        units = tuple(
            BoardUnit(unit, 3 if unit in three_star else 2, ())
            for unit in ["A1", "A2", "A3", "A4", "Dummy"]
        )
        found = tempo(
            [Board("NA1_1", 4, level, 30, units, {}) for _ in range(10)], carry, static
        )
        return found.style, found.roll_level

    assert (comp_a.tempo.style, comp_a.tempo.roll_level) == ("2-cost reroll", 6)
    assert (comp_b.tempo.style, comp_b.tempo.roll_level) == ("Fast 9", 9)
    assert style("A1", level=8, three_star=("A1", "A2")) == ("1-cost reroll", 5)
    assert style("A3", level=9) == ("Level 8", 8)
    assert style("A4", level=8, three_star=("Dummy",)) == ("Fast 9", 9)
    assert style("A2", level=7) == ("Level 7", 7)


def test_a_comp_is_named_for_its_largest_vertical_and_otherwise_for_a_trait_of_its_carry(
    planted_static,
):
    small_but_full, vertical = (
        CompTrait("T_B", 2, 2, 2, 1.0),
        CompTrait("T_A", 7, 3, 5, 1.0),
    )
    larger, carrys_own, one_tier = (
        CompTrait("T_A", 3, 1, 4, 1.0),
        CompTrait("T", 2, 1, 3, 1.0),
        CompTrait("T_U", 3, 1, 1, 1.0),
    )

    assert main_trait([small_but_full, vertical], ("A1",), planted_static) == "T_A"
    assert main_trait([one_tier, larger, carrys_own], ("A1",), planted_static) == "T"
    assert main_trait([one_tier, larger], ("A1",), planted_static) == "T_A"
    assert main_trait([one_tier], ("A1",), planted_static) is None


def test_the_carry_trait_is_an_active_trait_the_carry_and_the_second_carry_both_have(
    report,
):
    comp_a, comp_b = report.comps

    assert (comp_a.carries, comp_a.carry_trait) == (("A1",), None)
    assert (comp_b.carries, comp_b.carry_trait) == (("B1", "B3"), "T_C")


def test_item_priority_orders_item_and_holder_pairs_and_compares_placement_with_and_without(
    report,
):
    assert report.comps[0].item_priority == (
        ItemPick(
            "Edge", "A1", share=1.0, avg_with=pytest.approx(3.6), avg_without=None
        ),
        ItemPick("Whisper", "A1", share=0.6, avg_with=2.0, avg_without=6.0),
        ItemPick("Plate", "A1", share=0.4, avg_with=6.0, avg_without=2.0),
    )


def test_components_to_take_come_from_the_recipes_of_the_item_priority(report):
    assert report.comps[0].take == ("Glove", "Sword", "Bow")


def test_the_two_components_a_comp_uses_least_list_the_items_its_boards_build_with_them(
    report,
):
    comp_a, comp_b = report.comps

    assert comp_b.spare == (
        SpareComponent("Belt", share=pytest.approx(1 / 12), uses=("Cape",)),
        SpareComponent("Bow", share=pytest.approx(2 / 12), uses=("Whisper",)),
    )
    assert [(spare.component, spare.share) for spare in comp_a.spare] == [
        ("Bow", 0.1875),
        ("Sword", 0.3125),
    ]


def test_a_component_that_mostly_builds_emblems_is_never_one_of_the_least_used(
    planted_static,
):
    emblems = {
        name: Item(name, name, recipe, "T_A", None, False)
        for name, recipe in {
            "Alpha Emblem": ("Spatula", "Vest"),
            "Beta Emblem": ("Spatula", "Glove"),
            "Gamma Emblem": ("Pan", "Vest"),
            "Delta Emblem": ("Pan", "Glove"),
        }.items()
    }
    crown = {"Crown": Item("Crown", "Crown", ("Spatula", "Pan"), None, None, False)}
    units = (BoardUnit("A1", 2, ("Crown", "Edge")), BoardUnit("A2", 2, ("Edge",)))
    boards = [Board("NA1_1", 4, 8, 30, units, {})] * 20

    def least_used(items):
        static = dataclasses.replace(planted_static, items=planted_static.items | items)
        return [spare.component for spare in spare_components(boards, static)]

    assert least_used(crown | emblems) == ["Glove", "Sword"]
    assert least_used(crown) == ["Pan", "Spatula"]


def test_an_artifact_lists_its_holder_the_items_beside_it_and_the_units_its_boards_add_and_drop(
    planted_static,
):
    relic = Item("Relic", "Relic", (), None, None, False, is_artifact=True)
    static = dataclasses.replace(
        planted_static, items=planted_static.items | {"Relic": relic}
    )

    def board(flex, held, placement):
        units = (
            BoardUnit("A1", 2, tuple(held)),
            BoardUnit("A2", 2, ()),
            BoardUnit(flex, 2, ()),
        )
        return Board("NA1_1", placement, 8, 30, units, {})

    with_relic = [board("X1", ["Relic", "Edge"], 2) for _ in range(30)]
    without = [board("Y1", ["Edge", "Whisper"], 5) for _ in range(70)]

    assert special_items(with_relic + without, static) == (
        SpecialItem(
            "Relic",
            share=0.3,
            avg_placement=2.0,
            holder="A1",
            holder_share=1.0,
            beside=("Edge",),
            adds=(Swap("X1", 1.0, 0.0),),
            drops=(Swap("Y1", 0.0, 1.0),),
        ),
    )
    assert special_items(with_relic[:19] + without, static) == ()


def test_a_level_above_the_usual_one_lists_the_units_that_come_in_and_the_units_that_go_out(
    report,
):
    comp_a, comp_b = report.comps
    (up,) = comp_a.level_ups

    assert (up.level, up.share, up.avg_placement) == (9, 0.4, 6.0)
    assert [(shift.unit, shift.share, shift.share_below) for shift in up.adds] == [
        ("Y1", 1.0, 0.0),
        ("Y2", 1.0, 0.0),
    ]
    assert [(shift.unit, shift.share, shift.share_below) for shift in up.drops] == [
        ("X1", 0.0, 1.0),
        ("X2", 0.0, 1.0),
    ]
    assert comp_b.level_ups == ()


def test_key_units_are_the_carry_the_second_carry_and_the_tank_whose_build_is_mostly_defensive(
    report,
):
    comp_a, comp_b = report.comps

    assert [(key.unit, key.role) for key in comp_b.key_units] == [
        ("B1", "carry"),
        ("B3", "2nd carry"),
        ("B2", "tank"),
    ]
    assert comp_b.carries == ("B1", "B3")
    assert [(key.unit, key.role) for key in comp_a.key_units] == [("A1", "carry")]


def unit_builds(*builds):
    """Boards on which U holds the given items, as (items, placement, how many boards)."""
    return [
        Board("NA1_1", placement, 9, 30, (BoardUnit("U", 2, tuple(items)),), {})
        for items, placement, count in builds
        for _ in range(count)
    ]


@pytest.mark.parametrize(
    ("costs", "ahead", "order"),
    [
        ({"B1": 2, "B3": 3}, 5, ("B3", "B1")),
        ({"B1": 2, "B3": 3}, 6, ("B1", "B3")),
        ({"B1": 3, "B3": 2}, 5, ("B1", "B3")),
        ({"B1": 2, "B3": 2}, 5, ("B1", "B3")),
        ({"B1": 2, "B3": 2}, -5, ("B1", "B3")),
        ({"B1": 2, "B3": 2}, -6, ("B3", "B1")),
    ],
)
def test_carries_within_a_twentieth_of_an_item_of_each_other_are_ordered_by_cost_and_then_by_id(
    planted_static, costs, ahead, order
):
    """On 100 boards B1 holds `ahead` more items than B3, so 5 is a twentieth of an item a board."""
    static = dataclasses.replace(
        planted_static,
        units=planted_static.units
        | {
            unit: dataclasses.replace(planted_static.units[unit], cost=cost)
            for unit, cost in costs.items()
        },
    )
    more, fewer = ("Edge", "Whisper", "Plate"), ("Edge", "Whisper")
    members = [
        Board(
            "NA1_1",
            4,
            8,
            30,
            (
                BoardUnit("B1", 2, more if n < ahead else fewer),
                BoardUnit("B3", 2, more if n < -ahead else fewer),
            ),
            {},
        )
        for n in range(100)
    ]

    assert tuple(key.unit for key in key_units(members, static)) == order


def test_an_item_is_critical_when_most_builds_have_it_or_a_common_item_is_clearly_missed(
    planted_static,
):
    members = unit_builds(
        (["Edge", "Plate"], 3, 30),
        (["Edge", "Whisper"], 3, 30),
        (["Stone", "Cape"], 6, 20),
    )

    notes = {note.item: note for note in build_notes(members, "U", planted_static)}

    assert (notes["Edge"].share, notes["Edge"].critical) == (0.75, True)
    assert (notes["Plate"].share, notes["Plate"].critical) == (0.375, False)
    assert (
        notes["Stone"].avg_with,
        notes["Stone"].avg_without,
        notes["Stone"].critical,
    ) == (6.0, 3.0, False)
    assert notes["Whisper"].critical is False

    missed = unit_builds(
        (["Edge", "Plate"], 2, 40),
        (["Whisper", "Plate"], 6, 30),
        (["Whisper", "Stone"], 6, 30),
    )
    edge = next(
        note for note in build_notes(missed, "U", planted_static) if note.item == "Edge"
    )
    assert (edge.share, edge.avg_without, edge.critical) == (0.4, 6.0, True)


def test_an_item_needs_a_partner_when_it_places_better_beside_it_than_the_partner_explains_alone(
    planted_static,
):
    members = unit_builds(
        (["Edge", "Whisper"], 2, 30),
        (["Edge", "Plate"], 6, 30),
        (["Whisper", "Plate"], 4, 30),
        (["Plate", "Stone"], 4, 70),
    )

    notes = {note.item: note for note in build_notes(members, "U", planted_static)}

    assert [
        (pair.partner, pair.avg_together, pair.avg_apart)
        for pair in notes["Edge"].needs
    ] == [("Whisper", 2.0, 6.0)]
    assert [pair.partner for pair in notes["Whisper"].needs] == ["Edge"]
    assert notes["Plate"].needs == () and notes["Stone"].needs == ()


def test_an_item_is_not_said_to_need_a_critical_item(planted_static):
    members = unit_builds(
        (["Edge", "Whisper"], 2, 30),
        (["Edge", "Plate"], 6, 70),
        (["Whisper", "Plate"], 6, 20),
        (["Plate", "Stone"], 4, 20),
    )

    notes = {note.item: note for note in build_notes(members, "U", planted_static)}

    assert (notes["Edge"].critical, notes["Whisper"].critical) == (True, False)
    assert notes["Whisper"].needs == ()
    assert [pair.partner for pair in notes["Edge"].needs] == ["Whisper"]


def test_only_builds_of_the_units_usual_size_are_compared(planted_static):
    members = unit_builds(
        (["Edge", "Whisper", "Plate"], 2, 30), (["Edge", "Whisper"], 8, 10)
    )

    notes = {note.item: note for note in build_notes(members, "U", planted_static)}

    assert (notes["Plate"].share, notes["Edge"].avg_with) == (1.0, 2.0)


def test_a_comparison_with_too_few_builds_on_one_side_yields_no_note(planted_static):
    members = unit_builds(
        (["Edge", "Whisper"], 2, 30),
        (["Edge", "Plate"], 6, 5),
        (["Whisper", "Plate"], 4, 30),
    )

    notes = {note.item: note for note in build_notes(members, "U", planted_static)}

    assert notes["Edge"].needs == ()
    assert build_notes(unit_builds((["Edge"], 2, 30)), "U", planted_static) == ()


def test_a_level_that_too_few_boards_reach_is_not_reported(planted_static):
    def board(level, extra):
        units = tuple(BoardUnit(unit, 2, ()) for unit in [*A_CORE, extra])
        return Board("NA1_1", 4, level, 30, units, {})

    members = [board(8, "X1") for _ in range(40)] + [board(9, "Y1") for _ in range(5)]

    assert level_ups(members, planted_static) == ()


def test_a_comp_is_in_the_categories_of_its_tempo_its_critical_item_and_its_vertical(
    report,
):
    reroll, fast_nine = report.comps

    assert categories_of(reroll) == ("reroll", "items", "trait:T_A")
    assert categories_of(fast_nine) == ("fast-9", "items", "trait:T_B")


def test_a_comp_just_short_of_every_rule_is_in_no_category(report):
    comp = report.comps[0]
    carry = next(key for key in comp.key_units if key.role == CARRY)
    optional = tuple(dataclasses.replace(note, critical=False) for note in carry.build)
    plain = dataclasses.replace(
        comp,
        tempo=dataclasses.replace(comp.tempo, three_stars=(), roll_level=8),
        key_units=(
            dataclasses.replace(carry, build=optional),
            KeyUnit(
                "A1", TANK, (BuildItem("Tank", 0.9, 3.0, 5.0, critical=True, needs=()),)
            ),
        ),
        traits=(CompTrait("T_A", 3, 1, 3, 0.9), CompTrait("T_Unique", 4, 1, 1, 0.9)),
    )

    assert categories_of(plain) == ()
    vertical = dataclasses.replace(plain, traits=(CompTrait("T_A", 4, 1, 3, 0.9),))
    assert categories_of(vertical) == ("trait:T_A",)


def test_the_groups_tanks_build_in_come_after_the_groups_carries_build_in(report):
    comp = dataclasses.replace(
        report.comps[0],
        key_units=(KeyUnit("C1", CARRY), KeyUnit("T1", TANK), KeyUnit("B1", TANK)),
    )
    swing = dataclasses.replace(report.comps[1], key_units=(KeyUnit("B1", CARRY),))
    for_tanks, for_carries = (
        ItemGroup(("Plate",), ("T1", "B1")),
        ItemGroup(("Edge",), ("C1", "B1")),
    )
    for_neither = ItemGroup(("Odd",), ("Z9",))

    ordered = tank_groups_last([for_tanks, for_carries, for_neither], [comp, swing])

    assert ordered == [for_carries, for_neither, for_tanks]


def test_a_subcomp_fills_the_board_beside_the_core_up_to_the_comps_level(report):
    comp_a, comp_b = report.comps

    # Comp A rolls at level 6 with a core of six, so its board is the level its boards most often
    # end at, 8. Comp B rolls at 9 with a core of eight.
    assert comp_a.subcomps == (
        Subcomp(("X1", "X2"), 0.6, 2.0, 1.0, 10 / 60),
        Subcomp(("Y1", "Y2"), 0.4, 6.0, 0.0, 0.0),
    )
    assert comp_b.subcomps == (
        Subcomp(("Z1",), 0.5, 4.0, 1.0, 0.0),
        Subcomp(("Z2",), 0.5, 4.0, 1.0, 0.0),
    )


def _built_around(units, fillers, placement=4):
    held = {unit: ["Edge", "Whisper", "Plate"] for unit in units}
    return Board(
        "NA1_1",
        placement,
        9,
        34,
        tuple(
            BoardUnit(unit, 2, tuple(held.get(unit, ()))) for unit in [*units, *fillers]
        ),
        {},
    )


def test_a_comp_smaller_than_the_first_clusterings_floor_is_found_among_the_boards_it_left(
    planted_static, monkeypatch
):
    rng = random.Random(3)
    c_core = ["F0", "F1", "F2", "F3", "F4", "F5", "X1", "Y1"]
    d_core = ["F6", "F7", "F8", "F9", "X2", "Y2", "Z1", "Z2"]
    boards = (
        [_built_around(A_CORE, [rng.choice(FILLERS[10:])]) for _ in range(2400)]
        + [_built_around(B_CORE, [rng.choice(FILLERS[10:])]) for _ in range(2400)]
        + [_built_around(c_core, [], placement=2) for _ in range(11)]
        + [_built_around(d_core, [], placement=2) for _ in range(11)]
    )
    monkeypatch.setattr(comps, "_SECOND_PASS", 20)

    cores = [set(comp.core) for comp in find_comps(boards, planted_static).comps]

    assert cores == [set(A_CORE), set(B_CORE), set(c_core), set(d_core)]


def test_two_units_are_a_comp_only_when_enough_boards_are_built_around_them(
    planted_boards, planted_static, monkeypatch
):
    rng = random.Random(5)
    pair = [_built_around(["X1", "Y1"], rng.sample(FILLERS, 7)) for _ in range(100)]

    assert {"X1", "Y1"} in [
        set(comp.core)
        for comp in find_comps([*planted_boards, *pair], planted_static).comps
    ]
    # A third of the full boards hold the pair, and a tenth of all the boards once the short ones count too.
    monkeypatch.setattr(comps, "PAIR_SHARE", 0.3)
    short = [
        Board(
            "NA1_1", 8, 5, 20, tuple(BoardUnit(unit, 1, ()) for unit in FILLERS[:5]), {}
        )
    ] * 700
    assert {"X1", "Y1"} in [
        set(comp.core)
        for comp in find_comps([*planted_boards, *pair, *short], planted_static).comps
    ]
    monkeypatch.setattr(comps, "PAIR_SHARE", 0.9)
    assert {"X1", "Y1"} not in [
        set(comp.core)
        for comp in find_comps([*planted_boards, *pair], planted_static).comps
    ]
