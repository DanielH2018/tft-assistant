"""The Explorer tab: its filters, checked against the boards the page was built from, and its tables."""

import re
from dataclasses import replace
from decimal import ROUND_HALF_UP, Decimal

import pytest
from playwright.sync_api import expect

from tft_assistant.explorer import write


@pytest.fixture
def explorer(app):
    app.tab("Explorer")
    expect(app.page.locator("#explore .big")).to_be_visible()
    return app


def keep_filter(app, text):
    app.page.locator("#filter").press_sequentially(text)
    app.page.keyboard.press("Enter")


def show_rare_rows(app):
    """Lowers the minimum sample, so the tables have the rows on few of the made-up boards."""
    app.page.get_by_label("Minimum sample size").select_option("20")


def table(app, title):
    return app.page.get_by_role("table", name=title, include_hidden=True)


def show_table(app, title):
    app.page.locator(".explore-tabs").get_by_role("button", name=title).click()


def row(app, title, name):
    return table(app, title).locator(f'tbody tr[data-explore="{name}"]')


def expect_boards(app, boards):
    """The figures beside the tables are those of these boards."""
    places = [board.placement for board in boards]
    expect(app.page.locator("#explore .big")).to_have_text(f"{len(places):,} boards")
    expect(app.page.locator("#explore dd:not(.against)")).to_have_text(
        [
            f"{sum(places) / len(places):.2f}",
            f"{sum(place <= 4 for place in places) / len(places):.0%}",
            f"{places.count(1) / len(places):.0%}",
        ]
    )


def holds(unit, item):
    """A radiant item counts as its base."""
    return any(held.removeprefix("Radiant ") == item for held in unit.items)


def ember_is_active(board):
    """Two Ember units turn the trait on."""
    tally = board.riot_traits.get("Ember")
    return tally is not None and tally.units >= 2


@pytest.mark.parametrize(
    ("typed", "passes"),
    [
        ("level 9", lambda board: board.level == 9),
        (
            "cinder",
            lambda board: any(unit.character_id == "Cinder" for unit in board.units),
        ),
        (
            "star staff",
            lambda board: any(holds(unit, "Star Staff") for unit in board.units),
        ),
        (
            "hunter's fang",
            lambda board: any(holds(unit, "Hunter's Fang") for unit in board.units),
        ),
        (
            "cinder: longshot",
            lambda board: any(
                unit.character_id == "Cinder" and holds(unit, "Longshot")
                for unit in board.units
            ),
        ),
        (
            "3 star brindle",
            lambda board: any(
                unit.character_id == "Brindle" and unit.stars == 3
                for unit in board.units
            ),
        ),
        (
            "brindle 2*",
            lambda board: any(
                unit.character_id == "Brindle" and unit.stars == 2
                for unit in board.units
            ),
        ),
        ("ember", ember_is_active),
        (
            "4 storm",
            lambda board: (
                board.riot_traits.get("Storm") and board.riot_traits["Storm"].units >= 4
            ),
        ),
    ],
)
def test_a_filter_keeps_the_boards_it_names(explorer, typed, passes):
    expect_boards(explorer, explorer.site.boards[0])

    keep_filter(explorer, typed)

    expect_boards(
        explorer, [board for board in explorer.site.boards[0] if passes(board)]
    )


def test_a_trait_taken_from_the_suggestions_filters_by_the_trait(explorer):
    explorer.page.locator("#filter").press_sequentially("ember")
    explorer.page.locator(
        "#suggestions li", has=explorer.page.locator(".note", has_text="trait")
    ).click()

    expect(explorer.page.get_by_label("Units of Ember")).to_have_value("2")
    expect_boards(
        explorer, [board for board in explorer.site.boards[0] if ember_is_active(board)]
    )


def test_a_suggested_trait_whose_name_starts_with_star_is_not_a_units_star_level(app):
    """Ember takes the name "Star Ember", and "1 Star Ember" could also be a one-star "Nix (Ember)"."""

    def rename(route):
        reply = route.fetch()
        route.fulfill(
            response=reply,
            body=reply.text().replace(
                '"Ember":{"name":"Ember"', '"Ember":{"name":"Star Ember"'
            ),
        )

    app.page.route(f"{app.address}/", rename)
    app.load()
    app.tab("Explorer")
    app.page.locator("#filter").press_sequentially("star e")
    app.page.locator("#suggestions li", has_text="Star Ember").click()

    expect_boards(
        app, [board for board in app.site.boards[0] if ember_is_active(board)]
    )


def test_every_filter_has_to_pass_and_one_that_names_nothing_is_marked_and_ignored(
    explorer,
):
    both = [
        board
        for board in explorer.site.boards[0]
        if board.level == 9 and any(unit.character_id == "Reef" for unit in board.units)
    ]
    for text in ("reef", "level 9", "nonsense"):
        keep_filter(explorer, text)

    expect_boards(explorer, both)
    expect(explorer.page.locator("#chips .unmatched")).to_have_text(
        [re.compile("nonsense")]
    )
    expect(explorer.page.locator("#explore .unread")).to_contain_text(
        "the filter is ignored: nonsense"
    )


def test_a_filter_no_board_passes_says_so(explorer):
    keep_filter(explorer, "level 5")

    expect(explorer.page.locator("#explore .big")).to_have_text("No board")
    expect(explorer.detail).to_contain_text("Remove a filter to see boards.")


def test_a_tables_row_agrees_with_the_item_stats_of_the_build(explorer):
    stat = next(
        stat for stat in explorer.live["item_stats"] if stat["item"] == "Longshot"
    )
    figures = row(explorer, "Items", "Longshot").locator("td:visible")

    expect(figures.nth(1)).to_have_text(f"{stat['share']:.0%}")
    expect(figures.nth(2)).to_have_text(f"{stat['avg_placement']:.2f}")
    expect(figures.nth(4)).to_have_text(f"{stat['top4']:.0%}")
    expect(figures.nth(5)).to_have_text(f"{stat['win_rate']:.0%}")


def test_a_click_on_a_row_adds_it_to_the_filters(explorer):
    show_rare_rows(explorer)
    row(explorer, "Units", "Leviathan").click()
    row(explorer, "Traits", "4 Storm").click()

    expect(explorer.page.locator("#chips .filter-chip")).to_have_text(
        [re.compile("^Leviathan"), re.compile("^Storm")]
    )
    expect(explorer.page.get_by_label("Units of Storm")).to_have_value("4")
    expect(row(explorer, "Units", "Leviathan")).to_have_count(0)


def test_a_clicked_items_name_reads_as_it_does_in_its_row(explorer):
    row(explorer, "Items", "Hunter's Fang").click()

    expect(explorer.page.locator("#chips .filter-chip")).to_have_text(
        [re.compile("^Hunter's Fang")]
    )
    expect_boards(
        explorer,
        [
            board
            for board in explorer.site.boards[0]
            if any(holds(unit, "Hunter's Fang") for unit in board.units)
        ],
    )


def test_units_that_share_a_name_are_filters_of_their_own(app):
    """Kelp takes Flint's name. Both are Duelists, so their origins tell them apart."""

    def share_a_name(route):
        reply = route.fetch()
        page = reply.text().replace('"name":"Kelp"', '"name":"Flint"')
        route.fulfill(response=reply, body=page)

    app.page.route(f"{app.address}/", share_a_name)
    app.load()
    app.tab("Explorer")
    fielding = lambda name: [
        board
        for board in app.site.boards[0]
        if any(unit.character_id == name for unit in board.units)
    ]
    chip = app.page.locator("#chips .filter-chip")

    for unit, name in (("Kelp", "Flint (Tide)"), ("Flint", "Flint (Ember)")):
        table(app, "Units").locator(
            "tbody tr", has=app.page.locator(f'[data-unit="{unit}"]')
        ).click()
        expect_boards(app, fielding(unit))
        expect(chip).to_have_text([re.compile(re.escape(name))])
        expect(table(app, f"Items on {name}")).to_be_visible()
        chip.get_by_role("button").click()

    keep_filter(app, "2 star flint (tide)")
    expect_boards(
        app,
        [
            board
            for board in fielding("Kelp")
            if any(
                unit.character_id == "Kelp" and unit.stars == 2 for unit in board.units
            )
        ],
    )

    app.page.locator("#filter").press_sequentially("flint")
    expect(app.page.locator("#suggestions .suggest-name")).to_have_text(
        ["Flint (Ember)", "Flint (Tide)"]
    )


def test_a_column_sorts_the_tables_both_ways(explorer):
    averages = table(explorer, "Units").locator("tbody td:nth-child(3)")
    column = table(explorer, "Units").locator('[data-explore-sort="avg"]')

    def shown():
        return [float(text) for text in averages.all_inner_texts()]

    assert len(shown()) > 5
    column.click()
    expect(column).to_contain_text("▼")
    assert shown() == sorted(shown())

    column.click()
    expect(column).to_contain_text("▲")
    assert shown() == sorted(shown(), reverse=True)


def test_a_sort_from_the_keyboard_keeps_the_focus_on_its_heading(explorer):
    column = table(explorer, "Items").locator('[data-explore-sort="avg"]')
    column.focus()

    explorer.page.keyboard.press("Enter")

    expect(column).to_contain_text("▼")
    expect(column).to_be_focused()


def test_the_kind_buttons_choose_the_items_of_the_table(explorer):
    show_rare_rows(explorer)
    names = table(explorer, "Items").locator("tbody .row-name")
    expect(names.filter(has_text="Sunken Idol")).to_have_count(0)

    explorer.page.get_by_role("button", name="Artifact").click()

    expect(names).to_have_text(["Sunken Idol"])


def test_one_unit_in_the_filters_lists_its_stars_and_the_items_it_holds(explorer):
    show_rare_rows(explorer)
    keep_filter(explorer, "brindle")

    expect(table(explorer, "Brindle by stars").locator("tbody tr")).to_have_count(3)
    expect(table(explorer, "Items on Brindle").locator("tbody .row-name")).to_have_text(
        [
            re.compile(name)
            for name in ("Longshot", "Keen Edge", "Hunter's Fang", "Night Blade")
        ]
    )

    explorer.page.get_by_text("Items on Brindle only").click()
    expect(row(explorer, "Items", "Stone Plate")).to_be_visible()


def test_two_units_in_the_filters_each_have_a_row_for_the_same_item(explorer):
    show_rare_rows(explorer)
    keep_filter(explorer, "pip")
    keep_filter(explorer, "cinder")
    both = [
        board
        for board in explorer.site.boards[0]
        if {"Pip", "Cinder"} <= {unit.character_id for unit in board.units}
    ]

    for name in ("Pip", "Cinder"):
        holding = [
            board
            for board in both
            if any(
                unit.character_id == name and holds(unit, "Longshot")
                for unit in board.units
            )
        ]
        shown = row(explorer, "Items by unit", f"{name}: Longshot")
        expect(shown).to_have_text(re.compile(f"Longshot.*{name}", re.DOTALL))
        expect(shown.locator("td:visible").nth(6)).to_have_text(f"{len(holding):,}")

    explorer.page.get_by_text("Items on these units only").click()
    expect(row(explorer, "Items", "Longshot")).to_be_visible()


def test_the_page_says_when_the_boards_do_not_load(app):
    app.page.route("**/explorer/*", lambda route: route.fulfill(status=404))

    app.tab("Explorer")

    expect(app.detail).to_contain_text("The boards did not load")
    expect(row(app, "Units", "Cinder")).to_be_visible()


def test_boards_that_did_not_load_are_asked_for_again_when_a_tab_opens(app):
    app.page.route("**/explorer/*", lambda route: route.fulfill(status=502))
    app.tab("Explorer")
    expect(app.detail).to_contain_text("The boards did not load")
    app.page.unroute("**/explorer/*")

    app.tab("Comps")
    app.tab("Explorer")

    keep_filter(app, "level 9")
    expect_boards(app, [board for board in app.site.boards[0] if board.level == 9])
    expect(app.detail).not_to_contain_text("The boards did not load")


def test_the_page_tallies_filtered_boards_as_the_build_tallies_every_board(
    explorer, tmp_path
):
    """The build counts the tables the tab opens with and the page counts the filtered ones, so the two must agree."""
    show_rare_rows(explorer)
    kept = [board for board in explorer.site.boards[0] if board.level == 9]
    tallies = write(kept, explorer.live, tmp_path)["explorer_opening"]

    def shown(share, digits):
        return str(
            (Decimal(share) * 10**digits).quantize(Decimal(1), ROUND_HALF_UP)
            / 10**digits
        )

    keep_filter(explorer, "level 9")
    expect_boards(explorer, kept)
    for title, asked in (("Units", tallies["units"]), ("Traits", tallies["traits"])):
        rows = table(explorer, title).locator("tbody tr[data-explore]")
        cells = [
            [cell.strip() for cell in row.locator("td:visible").all_inner_texts()][1:3]
            for row in rows.all()
        ]
        listed = sorted(
            (tally for tally in asked.values() if tally[0] >= 20),
            key=lambda tally: -tally[0],
        )
        expected = [
            [
                f"{shown(boards / len(kept) * 100, 0)}%",
                f"{Decimal(shown(placed / boards, 2)):.2f}",
            ]
            for boards, placed, *_ in listed
        ]
        assert len(cells) > 5
        assert sorted(cells) == sorted(expected)


def test_a_filters_menus_narrow_it(explorer):
    menu = explorer.page.get_by_label
    fields = lambda board, **asked: any(
        all(getattr(unit, key) == value for key, value in asked.items())
        for unit in board.units
    )
    boards = explorer.site.boards[0]

    keep_filter(explorer, "brindle")
    menu("Star level of Brindle").select_option("3")
    expect_boards(
        explorer,
        [board for board in boards if fields(board, character_id="Brindle", stars=3)],
    )
    menu("Star level of Brindle").select_option("")
    expect_boards(
        explorer, [board for board in boards if fields(board, character_id="Brindle")]
    )
    explorer.page.locator("#chips [data-remove]").click()

    keep_filter(explorer, "cinder")
    keep_filter(explorer, "longshot")
    fielding = [board for board in boards if fields(board, character_id="Cinder")]
    menu("Unit that holds Longshot").select_option("")
    expect_boards(
        explorer,
        [
            board
            for board in fielding
            if any(holds(unit, "Longshot") for unit in board.units)
        ],
    )
    menu("Unit that holds Longshot").select_option(label="Cinder")
    expect_boards(
        explorer,
        [
            board
            for board in fielding
            if any(
                unit.character_id == "Cinder" and holds(unit, "Longshot")
                for unit in board.units
            )
        ],
    )
    for _ in range(2):
        explorer.page.locator("#chips [data-remove]").first.click()

    keep_filter(explorer, "storm")
    menu("Units of Storm").select_option("4")
    expect_boards(
        explorer,
        [
            board
            for board in boards
            if board.riot_traits.get("Storm") and board.riot_traits["Storm"].units >= 4
        ],
    )


def holder_menu(app, item):
    return app.page.get_by_label(f"Unit that holds {item}")


def drop_filter(app, name):
    app.page.locator(
        "#chips .filter-chip", has_text=re.compile(f"^{re.escape(name)}")
    ).locator("[data-remove]").click()


def delta(boards, unit, item):
    """The average placement of the boards where the unit holds the item, less that of the others."""
    places = {True: [], False: []}
    for board in boards:
        places[
            any(
                fielded.character_id == unit and holds(fielded, item)
                for fielded in board.units
            )
        ].append(board.placement)
    return sum(places[True]) / len(places[True]) - sum(places[False]) / len(
        places[False]
    )


@pytest.mark.parametrize(
    ("item", "helped"), [("Longshot", "Cinder"), ("Keen Edge", "Nix (Ember)")]
)
def test_a_picked_item_starts_on_the_picked_unit_with_the_best_delta(
    explorer, item, helped
):
    picked = ["Cinder", "Nix (Ember)"]
    both = [
        board
        for board in explorer.site.boards[0]
        if set(picked) <= {unit.character_id for unit in board.units}
    ]
    assert min(picked, key=lambda unit: delta(both, unit, item)) == helped
    for unit in picked:
        row(explorer, "Units", unit).click()

    keep_filter(explorer, item)

    expect(holder_menu(explorer, item)).to_have_value(helped)
    expect(holder_menu(explorer, item).locator("option")).to_have_text(
        ["any unit", *picked]
    )
    expect_boards(
        explorer,
        [
            board
            for board in both
            if any(
                unit.character_id == helped and holds(unit, item)
                for unit in board.units
            )
        ],
    )


def test_an_item_picked_first_is_on_any_unit_until_a_unit_is_picked(explorer):
    keep_filter(explorer, "longshot")
    expect(explorer.page.locator("#chips .filter-chip")).to_have_text(
        [re.compile("^Longshoton any unit")]
    )
    expect(holder_menu(explorer, "Longshot")).to_have_count(0)

    keep_filter(explorer, "pip")
    expect(holder_menu(explorer, "Longshot")).to_have_value("Pip")

    keep_filter(explorer, "cinder")
    expect(holder_menu(explorer, "Longshot")).to_have_value("Pip")


def test_an_item_leaves_a_unit_whose_filter_is_removed(explorer):
    for text in ("pip", "cinder", "longshot"):
        keep_filter(explorer, text)
    expect(holder_menu(explorer, "Longshot")).to_have_value("Cinder")

    drop_filter(explorer, "Cinder")
    expect(holder_menu(explorer, "Longshot")).to_have_value("Pip")

    drop_filter(explorer, "Pip")
    expect_boards(
        explorer,
        [
            board
            for board in explorer.site.boards[0]
            if any(holds(unit, "Longshot") for unit in board.units)
        ],
    )


@pytest.mark.parametrize("chosen", ["", "Pip"])
def test_a_holder_the_reader_chose_stays(explorer, chosen):
    for text in ("pip", "cinder", "longshot"):
        keep_filter(explorer, text)
    holder_menu(explorer, "Longshot").select_option(chosen)

    keep_filter(explorer, "flint")
    drop_filter(explorer, "Pip")

    expect(holder_menu(explorer, "Longshot")).to_have_value(chosen)


@pytest.mark.parametrize(("minimum", "holder"), [("20", "Pip"), ("100", "Brindle")])
def test_a_unit_on_fewer_boards_than_the_minimum_sample_comes_after_the_others(
    explorer, minimum, holder
):
    """Longshot helps Pip more than Brindle, on 49 of the boards with both."""
    explorer.page.get_by_label("Minimum sample size").select_option(minimum)
    for text in ("brindle", "pip", "longshot"):
        keep_filter(explorer, text)

    expect(holder_menu(explorer, "Longshot")).to_have_value(holder)


def test_of_units_with_the_same_delta_the_one_on_more_boards_holds_the_item(
    app, tmp_path
):
    level = [replace(board, placement=4) for board in app.site.boards[0]]
    planted = tmp_path / write(level, app.live, tmp_path)["explorer"]
    app.page.route("**/explorer/*", lambda route: route.fulfill(path=planted))
    app.tab("Explorer")

    for text in ("pip", "cinder", "longshot"):
        keep_filter(app, text)

    expect(holder_menu(app, "Longshot")).to_have_value("Cinder")


def test_an_item_no_picked_unit_holds_on_one_patch_gets_its_holder_on_the_other(
    explorer,
):
    patch = lambda label: explorer.page.locator("#selection").select_option(label=label)
    tempest_holds = [
        [
            board
            for board in boards
            if any(
                unit.character_id == "Tempest" and holds(unit, "Keen Edge")
                for unit in board.units
            )
        ]
        for boards in explorer.site.boards
    ]
    assert tempest_holds[0] and not tempest_holds[1]
    keep_filter(explorer, "tempest")
    expect(explorer.page.locator("#explore .big")).to_be_visible()

    patch("Patch 99.1")
    keep_filter(explorer, "keen edge")
    expect(explorer.page.locator("#explore .big")).to_be_visible()
    expect(holder_menu(explorer, "Keen Edge")).to_have_value("")
    patch("Patch 99.2")

    expect(holder_menu(explorer, "Keen Edge")).to_have_value("Tempest")
    expect_boards(explorer, tempest_holds[0])


def test_a_typed_holder_that_is_not_a_filter_stays_and_is_in_the_menu(explorer):
    keep_filter(explorer, "pip")
    keep_filter(explorer, "cinder: longshot")

    expect(holder_menu(explorer, "Longshot")).to_have_value("Cinder")
    expect(holder_menu(explorer, "Longshot").locator("option")).to_have_text(
        ["any unit", "Pip", "Cinder"]
    )


def test_a_unit_picked_at_a_star_level_holds_the_item_at_any_level(explorer):
    keep_filter(explorer, "3 star brindle")
    keep_filter(explorer, "longshot")

    expect(holder_menu(explorer, "Longshot")).to_have_value("Brindle")
    expect(explorer.page.get_by_label("Star level of Brindle")).to_have_count(2)
    expect(explorer.page.get_by_label("Star level of Brindle").last).to_have_value("")


def test_an_address_with_an_item_on_any_unit_opens_as_it_was_saved(app):
    app.page.goto(f"{app.address}/?view=explorer&f=Cinder&f=Longshot")
    kept = [
        board
        for board in app.site.boards[0]
        if any(unit.character_id == "Cinder" for unit in board.units)
    ]

    expect_boards(
        app,
        [
            board
            for board in kept
            if any(holds(unit, "Longshot") for unit in board.units)
        ],
    )
    keep_filter(app, "pip")
    expect(holder_menu(app, "Longshot")).to_have_value("")


def test_an_item_picked_before_the_boards_load_gets_its_holder_when_they_do(app):
    waiting = []
    app.page.route("**/explorer/*", waiting.append)
    app.tab("Explorer")
    keep_filter(app, "cinder")
    keep_filter(app, "longshot")
    expect(holder_menu(app, "Longshot")).to_have_value("")

    waiting[0].continue_()

    expect(holder_menu(app, "Longshot")).to_have_value("Cinder")
    app.page.go_back()
    expect(app.page.locator("#chips .filter-chip")).to_have_text(
        [re.compile("^Cinder")]
    )


def test_the_empty_box_lists_every_name_when_it_is_clicked_and_closes_once_one_is_taken(
    explorer,
):
    names = explorer.page.locator("#suggestions li")
    explorer.page.locator("#filter").click()

    playable = [unit for unit in explorer.live["units"].values() if unit["playable"]]
    assert names.count() == len(playable) + len(explorer.live["traits"]) + len(
        explorer.live["item_stats"]
    )
    names.first.click()

    expect(names).to_have_count(0)
    expect(explorer.page.locator("#chips .filter-chip")).to_have_count(1)


def test_a_delta_compares_the_boards_with_a_unit_with_the_boards_without_it(explorer):
    places = {True: [], False: []}
    for board in explorer.site.boards[0]:
        places[any(unit.character_id == "Leviathan" for unit in board.units)].append(
            board.placement
        )
    apart = sum(places[True]) / len(places[True]) - sum(places[False]) / len(
        places[False]
    )

    cells = row(explorer, "Units", "Leviathan").locator("td:visible")
    expect(cells.nth(3)).to_have_text(f"{apart:+.2f}")
    expect(cells.nth(6)).to_have_text(f"{len(places[True]):,}")


def test_the_split_by_stars_gives_each_star_level_of_a_unit_a_row(explorer):
    show_rare_rows(explorer)
    explorer.page.get_by_text("Split units by stars").click()

    for stars in (2, 3):
        fielding = [
            board
            for board in explorer.site.boards[0]
            if any(
                unit.character_id == "Brindle" and unit.stars == stars
                for unit in board.units
            )
        ]
        expect(
            row(explorer, "Units", f"{stars} star Brindle").locator("td:visible").nth(6)
        ).to_have_text(f"{len(fielding):,}")

    explorer.page.get_by_text("Split units by stars").click()
    expect(row(explorer, "Units", "Brindle")).to_be_visible()


def test_a_row_needs_the_minimum_sample_which_starts_at_300_and_the_browser_keeps(
    explorer,
):
    rows = table(explorer, "Units").locator("tbody tr[data-explore]")
    minimum = explorer.page.get_by_label("Minimum sample size")
    fielded = [row[0] for row in explorer.live["explorer_opening"]["units"].values()]

    def expect_rows_from(floor):
        expect(rows).to_have_count(sum(boards >= floor for boards in fielded))

    expect(minimum).to_have_value("300")
    expect_rows_from(300)

    minimum.select_option("1000")
    expect_rows_from(1000)
    hidden = sum(boards < 1000 for boards in fielded)
    expect(table(explorer, "Units").locator("tbody .none")).to_have_text(
        f"{hidden} rows on fewer than 1,000 boards hidden"
    )

    explorer.page.reload()
    expect(minimum).to_have_value("1000")
    expect_rows_from(1000)


def test_the_search_finds_a_row_and_a_click_on_it_empties_the_search(explorer):
    rows = table(explorer, "Units").locator("tbody tr")
    explorer.page.locator("#explore-find").press_sequentially("levia")
    expect(rows).to_have_count(1)
    expect(explorer.page.locator("#explore-find")).to_be_focused()
    rows.click()
    expect(explorer.page.locator("#explore-find")).to_have_value("")


def test_filters_that_too_few_boards_pass_show_every_row_and_say_the_numbers_are_weak(
    explorer,
):
    weak = explorer.page.get_by_text("Fewer than 300 boards pass")
    expect(weak).to_have_count(0)

    keep_filter(explorer, "2 star brindle")
    keep_filter(explorer, "level 9")

    few = [
        board
        for board in explorer.site.boards[0]
        if board.level == 9
        and any(
            unit.character_id == "Brindle" and unit.stars == 2 for unit in board.units
        )
    ]
    assert 0 < len(few) < 20
    fielded = {unit.character_id for board in few for unit in board.units} - {"Brindle"}
    expect(table(explorer, "Units").locator("tbody tr")).to_have_count(len(fielded))
    expect(weak).to_be_visible()


def test_the_address_keeps_the_filters_and_back_undoes_the_last_one(explorer):
    keep_filter(explorer, "cinder: longshot")
    one = explorer.page.locator("#explore .big").inner_text()
    keep_filter(explorer, "level 9")
    chips = explorer.page.locator("#chips .filter-chip")
    expect(chips).to_have_count(2)

    explorer.page.reload()
    expect(chips).to_have_count(2)
    explorer.page.go_back()

    expect(chips).to_have_count(1)
    expect(explorer.page.locator("#explore .big")).to_have_text(one)
    explorer.tab("Comps")
    assert "?" not in explorer.page.url


def test_a_filters_figures_stand_beside_those_of_every_board(explorer):
    against = explorer.page.locator("#explore .against")
    bars = explorer.page.locator(".finishes li")
    expect(against).to_have_text(["", "", ""])
    expect(bars).to_have_count(0)

    keep_filter(explorer, "level 9")

    every = [board.placement for board in explorer.site.boards[0]]
    kept = [board.placement for board in explorer.site.boards[0] if board.level == 9]
    top4, wins = (
        [
            sum(place <= last for place in places) / len(places) * 100
            for places in (kept, every)
        ]
        for last in (4, 1)
    )
    figures = [
        f"{sum(kept) / len(kept) - sum(every) / len(every):+.2f}",
        f"{top4[0] - top4[1]:+.0f}%",
        f"{wins[0] - wins[1]:+.0f}%",
    ]
    expect(against).to_have_text([figure.replace("-", "−") for figure in figures])
    expect(against.first.locator("span")).to_have_class("better")
    expect(bars).to_have_text(
        [f"{kept.count(place) / len(kept):.0%}{place}" for place in range(1, 9)]
    )


def shown_tables(app):
    return app.page.locator(
        ".explore-tables .explore-part:visible .explore-caption > span:first-child"
    )


TITLES = ("Units", "Items", "Traits")


def test_a_page_with_room_for_the_three_tables_shows_them_without_buttons(explorer):
    expect(shown_tables(explorer)).to_have_text(list(TITLES))
    expect(explorer.page.locator(".explore-tabs")).to_be_hidden()


@pytest.mark.browser_context_args(viewport={"width": 1280, "height": 900})
def test_a_page_with_room_for_two_tables_shows_units_beside_items_and_traits_in_their_place(
    explorer,
):
    both = ["Units", "Items"]
    expect(explorer.page.locator(".explore-tabs button:visible")).to_have_text(
        list(TITLES)
    )
    expect(shown_tables(explorer)).to_have_text(both)

    show_table(explorer, "Traits")
    expect(shown_tables(explorer)).to_have_text(["Traits"])

    show_table(explorer, "Items")
    expect(shown_tables(explorer)).to_have_text(both)


@pytest.mark.browser_context_args(viewport={"width": 900, "height": 900})
def test_a_page_with_room_for_one_table_shows_the_one_its_button_names(explorer):
    for title in TITLES:
        show_table(explorer, title)
        expect(shown_tables(explorer)).to_have_text([title])


def assert_tables_line_up(app, tables):
    """The tables shown start at the same heights, title, headings and rows, and none reaches past the page or its own edge."""
    expect(shown_tables(app)).to_have_count(tables)
    shown = app.page.evaluate("""() => {
      const box = (node) => node.getBoundingClientRect();
      return [...document.querySelectorAll(".explore-tables .explore-part")].filter((part) => box(part).width).map((part) => {
        const table = part.querySelector("table");
        const cells = [...table.querySelectorAll("th, td")];
        return {
          tops: [part.querySelector("span"), table.tHead, ...[...table.tBodies[0].rows].slice(0, 3)].map((node) => box(node).top),
          right: Math.max(...cells.map((cell) => box(cell).left + cell.scrollWidth)),
          next: box(part.parentNode).right,
          left: box(part).left,
          scale: document.querySelector("#sheet").style.zoom,
        };
      });
    }""")
    for part, after in zip(shown, [*shown[1:], None], strict=True):
        assert part["tops"] == pytest.approx(shown[0]["tops"], abs=0.5)
        assert part["right"] <= (after["left"] if after else part["next"]) + 1
        assert part["scale"] == "1"


@pytest.mark.parametrize(
    ("width", "tables"), [(1280, 2), (1500, 3), (1900, 3), (2560, 3)]
)
def test_tables_side_by_side_line_up(explorer, width, tables):
    page = explorer.page
    page.set_viewport_size({"width": width, "height": 1000})

    assert_tables_line_up(explorer, tables)
    for column in ("avg", "delta", "top4", "win", "boards"):
        table(explorer, "Units").locator(f'[data-explore-sort="{column}"]').click()
        assert_tables_line_up(explorer, tables)
    page.locator("#adjusted").check()
    assert_tables_line_up(explorer, tables)
    page.locator("#names").uncheck()
    assert_tables_line_up(explorer, tables)
    keep_filter(explorer, "brindle")
    expect(table(explorer, "Items on Brindle")).to_be_visible()
    assert_tables_line_up(explorer, tables)


@pytest.mark.parametrize(
    ("smallest", "width", "tables"), [(16, 1522, 3), (18, 1500, 2), (18, 1900, 3)]
)
def test_tables_line_up_in_a_browser_that_enlarges_small_text(
    explorer, launch_browser, smallest, width, tables
):
    browser = launch_browser(args=[f"--blink-settings=minimumFontSize={smallest}"])
    page = browser.new_page(viewport={"width": width, "height": 1000})
    page.goto(explorer.address)
    enlarged = replace(explorer, page=page)
    enlarged.tab("Explorer")
    expect(page.locator("#explore .big")).to_be_visible()

    assert_tables_line_up(enlarged, tables)
    keep_filter(enlarged, "brindle")
    expect(table(enlarged, "Items on Brindle")).to_be_visible()
    assert_tables_line_up(enlarged, tables)
    browser.close()


def test_the_explorer_takes_the_width_of_the_list_and_the_next_tab_gives_it_back(
    explorer,
):
    width = explorer.page.viewport_size["width"]
    assert explorer.detail.bounding_box()["width"] == width

    explorer.tab("Comps")

    assert explorer.detail.bounding_box()["width"] < width
    expect(explorer.page.locator("#divider")).to_be_visible()
