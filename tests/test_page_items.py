"""The Items tab: the recipe grid, the item stats and the item groups."""

import re

import pytest
from playwright.sync_api import expect


@pytest.fixture
def items(app):
    app.tab("Items")
    expect(app.detail.locator("h1")).to_contain_text("Best items")
    return app


@pytest.fixture
def grouped(items):
    items.detail.get_by_role("button", name="By group").click()
    expect(items.detail.locator("h1")).to_contain_text("Item groups")
    return items


def groups(app):
    return app.detail.locator(".group")


def recipe(app, item):
    return app.page.locator(f'#slams .slam[data-slam="{item}"]')


def stat_names(app):
    return app.page.locator("#slams table.item-stats tbody tr:visible .stat-item")


def test_the_grid_puts_an_item_where_its_components_cross_with_the_comps_that_build_it(
    items,
):
    components = [
        items.live["items"][part]["name"] for part in items.live["components"]
    ]
    heads = items.page.locator("#slams table.slams tr").first.locator("th img")
    expect(heads).to_have_count(len(components))
    cell = recipe(items, "Keen Edge")

    assert cell.evaluate(
        "(cell) => [cell.parentElement.rowIndex - 1, cell.cellIndex - 1]"
    ) == [
        components.index("Blade"),
        components.index("Gloves"),
    ]
    # Ember and Grove build it. Storm does too, and a comp of tier C does not count.
    expect(cell).to_have_text("2")
    expect(cell).to_have_class(re.compile("safe"))
    expect(recipe(items, "Frost Rod")).to_have_class(re.compile("unused"))


def test_a_component_lights_its_row_and_column(items):
    vest = items.page.locator('#slams [data-component="ChainVest"]').first
    in_its_row, in_its_column = (
        recipe(items, "Stone Plate"),
        recipe(items, "Night Blade"),
    )

    vest.click()
    expect(in_its_row).to_have_class(re.compile("lit"))
    expect(in_its_column).to_have_class(re.compile("lit"))
    expect(recipe(items, "Longshot")).not_to_have_class(re.compile("lit"))

    vest.click()
    expect(in_its_row).not_to_have_class(re.compile("lit"))
    expect(in_its_column).not_to_have_class(re.compile("lit"))


def test_the_numbers_on_the_grid_go_with_their_switch_and_stay_gone_after_a_reload(
    items,
):
    number = recipe(items, "Keen Edge").locator("b")
    expect(number).to_be_visible()

    items.page.get_by_text("Numbers on the items").click()
    expect(number).to_be_hidden()

    items.load()
    expect(recipe(items, "Keen Edge")).to_be_visible()
    expect(number).to_be_hidden()


def test_each_unit_has_a_card_with_the_three_items_it_holds_most(items):
    held = {
        unit: group["held"][unit]
        for group in items.live["item_groups"]
        for unit in group["units"]
    }
    cards = items.detail.locator(".best-items")
    expect(cards).to_have_count(len(held))

    for unit, holds in held.items():
        most = sorted(holds["items"].items(), key=lambda entry: -entry[1][0])[:3]
        card = cards.filter(has=items.page.locator(f'[data-unit="{unit}"]'))
        assert card.locator(".best-held [data-item]").evaluate_all(
            "(all) => all.map((item) => item.dataset.item)"
        ) == [item for item, _ in most]


def test_the_names_switch_takes_the_name_off_a_card_and_makes_the_card_smaller(items):
    unit, holds = next(
        (unit, group["held"][unit])
        for group in items.live["item_groups"]
        for unit in group["units"]
    )
    card = items.detail.locator(".best-items").filter(
        has=items.page.locator(f'[data-unit="{unit}"]')
    )
    name = card.locator(".best-name b")
    expect(name).to_be_visible()
    named_width = card.bounding_box()["width"]

    items.page.get_by_label("names").uncheck()

    expect(name).to_be_hidden()
    expect(card.get_by_text(f"{holds['avg']:.2f}")).to_be_visible()
    assert card.bounding_box()["width"] < named_width
    assert card.evaluate("(card) => card.scrollWidth <= card.clientWidth")


def test_the_item_groups_open_with_their_button_and_stay_after_a_reload(items):
    items.detail.get_by_role("button", name="By group").click()
    expect(groups(items).first).to_be_visible()

    items.load()
    expect(groups(items).first).to_be_visible()

    items.detail.get_by_role("button", name="By unit").click()
    expect(items.detail.locator(".best-items").first).to_be_visible()
    expect(groups(items)).to_have_count(0)


def test_the_groups_list_the_units_that_build_alike(grouped):
    items = grouped
    built = items.live["item_groups"]

    expect(groups(items)).to_have_count(len(built))
    for at, group in enumerate(built):
        held = group["held"]
        best_first = sorted(group["units"], key=lambda unit: held[unit]["avg"])
        expect(groups(items).nth(at).locator(".group-units .unit-name")).to_have_text(
            best_first
        )
        expect(groups(items).nth(at).locator(".group-items img")).to_have_count(
            len(group["items"])
        )


def test_a_picked_item_leaves_its_holders_the_one_it_helps_most_first(grouped):
    items = grouped
    group = items.live["item_groups"][0]
    held = group["held"]
    gain = {
        unit: held[unit]["items"]["Night Blade"][1] - held[unit]["avg"]
        for unit in group["units"]
        if "Night Blade" in held[unit]["items"]
    }
    holders = sorted(gain, key=gain.__getitem__)

    recipe(items, "Night Blade").click()

    expect(groups(items)).to_have_count(1)
    expect(groups(items).locator(".unit-card .unit-name")).to_have_text(holders)
    avg = held[holders[0]]["items"]["Night Blade"][1]
    apart = f"{gain[holders[0]]:+.2f}".replace("-", "−")
    expect(groups(items).locator(".unit-card .card-lines").first).to_have_text(
        f"{apart}{avg:.2f}"
    )

    items.detail.get_by_role("button", name="Clear").click()
    expect(groups(items)).to_have_count(len(items.live["item_groups"]))


def test_two_picked_items_list_the_pairs_of_units_that_hold_both(items):
    both = [
        board
        for board in items.site.boards[0]
        if all(
            any(item in unit.items for unit in board.units)
            for item in ("Night Blade", "Heartwood")
        )
    ]
    on_cinder_and_coal = [
        board
        for board in both
        if any(
            unit.character_id == "Cinder" and "Night Blade" in unit.items
            for unit in board.units
        )
        and any(
            unit.character_id == "Coal" and "Heartwood" in unit.items
            for unit in board.units
        )
    ]
    recipe(items, "Night Blade").click()
    recipe(items, "Heartwood").click()

    expect(items.detail.locator("#sheet > .note")).to_contain_text(
        f"{len(both)} boards hold both"
    )
    row = items.detail.locator(
        ".pair-table tbody tr", has=items.page.locator('[data-unit="Cinder"]')
    ).filter(has=items.page.locator('[data-unit="Coal"]'))
    expect(row.locator("td").last).to_have_text(str(len(on_cinder_and_coal)))

    boards = items.detail.locator(".pair-table tbody td:last-child")
    counts = [int(text) for text in boards.all_inner_texts()]
    assert counts == sorted(counts, reverse=True)
    items.detail.locator('[data-pair-sort="play"]').click()
    expect(boards.first).to_have_text(str(counts[-1]))


def test_the_headings_of_the_two_item_table_stand_over_their_own_figures(items):
    boards = items.site.boards[0]
    both = [
        board
        for board in boards
        if all(
            any(item in unit.items for unit in board.units)
            for item in ("Night Blade", "Heartwood")
        )
    ]
    pair = [
        board
        for board in both
        if any(
            unit.character_id == "Cinder" and "Night Blade" in unit.items
            for unit in board.units
        )
        and any(
            unit.character_id == "Coal" and "Heartwood" in unit.items
            for unit in board.units
        )
    ]
    average = lambda some: sum(board.placement for board in some) / len(some)
    at_level = {
        level: average([board for board in boards if board.level == level])
        for level in {board.level for board in pair}
    }
    apart = sum(board.placement - at_level[board.level] for board in pair) / len(pair)
    figures = {
        "Play": f"{len(pair) / len(both):.0%}",
        "Avg": f"{average(pair):.2f}",
        "Delta": f"{average(pair) - average(both):+.2f}".replace("-", "−"),
        "Top 4": f"{sum(board.placement <= 4 for board in pair) / len(pair):.0%}",
        "Win": f"{sum(board.placement == 1 for board in pair) / len(pair):.0%}",
        "Boards": str(len(pair)),
    }
    table = items.detail.locator(".pair-table")
    row = table.locator(
        "tbody tr", has=items.page.locator('[data-unit="Cinder"]')
    ).filter(has=items.page.locator('[data-unit="Coal"]'))

    def shown():
        headings = [
            heading.rstrip("▲▼").strip().lower()
            for heading in table.locator("th:visible").all_inner_texts()
        ]
        return dict(
            zip(
                headings[1:],
                row.locator("> td:visible").all_inner_texts()[1:],
                strict=True,
            )
        )

    recipe(items, "Night Blade").click()
    recipe(items, "Heartwood").click()
    expect(row).to_be_visible()
    assert shown() == {heading.lower(): figure for heading, figure in figures.items()}

    items.page.get_by_label("level-adjusted").check()
    assert shown() == {
        heading.lower(): figure
        for heading, figure in (
            figures | {"Adj": f"{average(boards) + apart:.2f}"}
        ).items()
    }


def test_a_unit_of_a_group_lists_the_comps_that_field_it(grouped):
    items = grouped
    groups(items).locator('[data-filter="Eddy"]').click()

    expect(items.page.locator("#chips .filter-chip")).to_have_text([re.compile("Eddy")])
    expect(items.rows.locator(".c-name")).to_have_text(
        [re.compile("Tide Riptide"), re.compile("Storm Monsoon")]
    )


@pytest.mark.parametrize(
    ("typed", "fits"),
    [
        ("4", lambda unit: unit["cost"] == 4),
        ("4 cost", lambda unit: unit["cost"] == 4),
        ("mystic", lambda unit: "Mystic" in unit["traits"]),
    ],
)
def test_the_filter_box_narrows_the_groups_by_cost_or_trait(grouped, typed, fits):
    items = grouped
    table = items.live["units"]
    grouped = sorted(
        unit
        for group in items.live["item_groups"]
        for unit in group["units"]
        if fits(table[unit])
    )

    items.page.locator("#filter").press_sequentially(typed)

    shown = groups(items).locator(".group-units .unit-name")
    expect(shown).to_have_count(len(grouped))
    assert sorted(shown.all_inner_texts()) == grouped


def test_the_stats_list_one_kind_of_item_best_placement_first(items):
    def listed(kind):
        stats = [stat for stat in items.live["item_stats"] if stat["kind"] == kind]
        return [
            stat["item"]
            for stat in sorted(stats, key=lambda stat: stat["avg_placement"])
        ]

    expect(stat_names(items)).to_have_text(listed("craftable"))

    for button, kind in (
        ("Artifact", "artifact"),
        ("Radiant", "radiant"),
        ("Other", "other"),
        ("Emblem", "emblem"),
    ):
        items.page.locator("#slams .stat-kinds").get_by_role(
            "button", name=button, exact=True
        ).click()
        expect(stat_names(items)).to_have_text(listed(kind))

    items.page.locator("#slams").get_by_role("button", name="Uncraftable").click()
    expect(stat_names(items)).to_have_text(["Tide Emblem"])


def test_a_stat_row_gives_the_items_figures_and_its_holders(items):
    stat = next(
        stat for stat in items.live["item_stats"] if stat["item"] == "Star Staff"
    )
    row = items.page.locator('#slams table.item-stats [data-slam="Star Staff"]')

    expect(row.locator("td.num:visible")).to_have_text(
        [
            f"{stat['avg_placement']:.2f}",
            f"{stat['top4']:.0%}",
            f"{stat['win_rate']:.0%}",
            f"{stat['share']:.1%}",
        ]
    )
    held = items.live["item_groups"][1]["held"]
    by_share = sorted(
        (unit for unit in held if "Star Staff" in held[unit]["items"]),
        key=lambda unit: -held[unit]["items"]["Star Staff"][0],
    )
    expect(row.locator(".stat-holders .unit-name")).to_have_text(by_share[:4])


def test_a_stat_column_sorts_both_ways(items):
    craftable = [
        stat for stat in items.live["item_stats"] if stat["kind"] == "craftable"
    ]
    most_held = [
        stat["item"] for stat in sorted(craftable, key=lambda stat: -stat["share"])
    ]
    column = items.page.locator('#slams [data-stat-sort="play"]')

    column.click()
    expect(stat_names(items)).to_have_text(most_held)

    column.click()
    expect(stat_names(items)).to_have_text(most_held[::-1])


def test_the_item_search_narrows_the_rows_and_says_when_none_matches(items):
    search = items.page.locator("#item-search")

    search.press_sequentially("st")
    expect(stat_names(items)).to_have_text(
        [re.compile("Stone Plate"), re.compile("Star Staff")]
    )

    search.press_sequentially("zz")
    expect(stat_names(items)).to_have_count(0)
    expect(
        items.page.get_by_text("No item of this kind matches the search.")
    ).to_be_visible()
    expect(search).to_be_focused()
