"""The Explorer tab: its filters, checked against the boards the page was built from, and its tables."""

import re
from decimal import ROUND_HALF_UP, Decimal

import made_up_set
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


def table(app, title):
    return app.page.locator("table.explore-table", has=app.page.locator("caption", has_text=re.compile(f"^{re.escape(title)}")))


def row(app, title, name):
    return table(app, title).locator(f'tbody tr[data-explore="{name}"]')


def expect_boards(app, boards):
    """The figures beside the tables are those of these boards."""
    places = [board.placement for board in boards]
    expect(app.page.locator("#explore .big")).to_have_text(f"{len(places):,} boards")
    expect(app.page.locator("#explore dd")).to_have_text(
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
    """Two Ember units turn the trait on, and the page counts an emblem's holder as one."""
    tally = board.riot_traits.get("Ember")
    return (tally.units if tally else 0) + sum("Ember Emblem" in unit.items for unit in board.units) >= 2


@pytest.mark.parametrize(
    ("typed", "passes"),
    [
        ("level 9", lambda board: board.level == 9),
        ("cinder", lambda board: any(unit.character_id == "Cinder" for unit in board.units)),
        ("star staff", lambda board: any(holds(unit, "Star Staff") for unit in board.units)),
        ("hunter's fang", lambda board: any(holds(unit, "Hunter's Fang") for unit in board.units)),
        ("cinder: longshot", lambda board: any(unit.character_id == "Cinder" and holds(unit, "Longshot") for unit in board.units)),
        ("3 star brindle", lambda board: any(unit.character_id == "Brindle" and unit.stars == 3 for unit in board.units)),
        ("brindle 2*", lambda board: any(unit.character_id == "Brindle" and unit.stars == 2 for unit in board.units)),
        ("ember", ember_is_active),
        ("4 storm", lambda board: board.riot_traits.get("Storm") and board.riot_traits["Storm"].units >= 4),
    ],
)
def test_a_filter_keeps_the_boards_it_names(explorer, typed, passes):
    expect_boards(explorer, explorer.site.boards[0])

    keep_filter(explorer, typed)

    expect_boards(explorer, [board for board in explorer.site.boards[0] if passes(board)])


def test_a_trait_taken_from_the_suggestions_filters_by_the_trait(explorer):
    explorer.page.locator("#filter").press_sequentially("ember")
    explorer.page.locator("#suggestions li", has=explorer.page.locator(".note", has_text="trait")).click()

    expect(explorer.page.locator("#chips .filter-chip")).to_have_text([re.compile("^1 Ember")])
    expect_boards(explorer, [board for board in explorer.site.boards[0] if ember_is_active(board)])


def test_a_suggested_trait_whose_name_starts_with_star_is_not_a_units_star_level(app):
    """Ember takes the name "Star Ember", and "1 Star Ember" could also be a one-star "Nix (Ember)"."""

    def rename(route):
        reply = route.fetch()
        route.fulfill(response=reply, body=reply.text().replace('"Ember":{"name":"Ember"', '"Ember":{"name":"Star Ember"'))

    app.page.route(f"{app.address}/", rename)
    app.load()
    app.tab("Explorer")
    app.page.locator("#filter").press_sequentially("star e")
    app.page.locator("#suggestions li", has_text="Star Ember").click()

    expect_boards(app, [board for board in app.site.boards[0] if ember_is_active(board)])


def test_every_filter_has_to_pass_and_one_that_names_nothing_is_marked_and_ignored(explorer):
    both = [
        board
        for board in explorer.site.boards[0]
        if board.level == 9 and any(unit.character_id == "Reef" for unit in board.units)
    ]
    for text in ("reef", "level 9", "nonsense"):
        keep_filter(explorer, text)

    expect_boards(explorer, both)
    expect(explorer.page.locator("#chips .unmatched")).to_have_text([re.compile("nonsense")])


def test_a_filter_no_board_passes_says_so(explorer):
    keep_filter(explorer, "level 5")

    expect(explorer.page.locator("#explore .big")).to_have_text("No board")
    expect(explorer.detail).to_contain_text("Remove a filter to see boards.")


def test_a_tables_row_agrees_with_the_item_stats_of_the_build(explorer):
    stat = next(stat for stat in explorer.live["item_stats"] if stat["item"] == "Longshot")
    figures = row(explorer, "Items", "Longshot").locator("td:visible")

    expect(figures.nth(1)).to_have_text(f"{stat['share']:.0%}")
    expect(figures.nth(2)).to_have_text(f"{stat['avg_placement']:.2f}")
    expect(figures.nth(4)).to_have_text(f"{stat['top4']:.0%}")
    expect(figures.nth(5)).to_have_text(f"{stat['win_rate']:.0%}")


def test_a_click_on_a_row_adds_it_to_the_filters(explorer):
    row(explorer, "Units", "Leviathan").click()
    row(explorer, "Traits", "4 Storm").click()

    expect(explorer.page.locator("#chips .filter-chip")).to_have_text([re.compile("Leviathan"), re.compile("4 Storm")])
    expect(row(explorer, "Units", "Leviathan")).to_have_count(0)


def test_a_clicked_items_name_reads_as_it_does_in_its_row(explorer):
    row(explorer, "Items", "Hunter's Fang").click()

    expect(explorer.page.locator("#chips .filter-chip")).to_have_text([re.compile("^Hunter's Fang")])
    expect_boards(explorer, [board for board in explorer.site.boards[0] if any(holds(unit, "Hunter's Fang") for unit in board.units)])


def test_units_that_share_a_name_are_filters_of_their_own(app):
    """Kelp takes Flint's name. Both are Duelists, so their origins tell them apart."""

    def share_a_name(route):
        reply = route.fetch()
        page = reply.text().replace('"name":"Kelp"', '"name":"Flint"')
        route.fulfill(response=reply, body=page)

    app.page.route(f"{app.address}/", share_a_name)
    app.load()
    app.tab("Explorer")
    fielding = lambda name: [board for board in app.site.boards[0] if any(unit.character_id == name for unit in board.units)]
    chip = app.page.locator("#chips .filter-chip")

    for unit, name in (("Kelp", "Flint (Tide)"), ("Flint", "Flint (Ember)")):
        table(app, "Units").locator("tbody tr", has=app.page.locator(f'[data-unit="{unit}"]')).click()
        expect_boards(app, fielding(unit))
        expect(chip).to_have_text([re.compile(re.escape(name))])
        expect(table(app, f"Items on {name}")).to_be_visible()
        chip.get_by_role("button").click()

    keep_filter(app, "2 star flint (tide)")
    expect_boards(app, [board for board in fielding("Kelp") if any(unit.character_id == "Kelp" and unit.stars == 2 for unit in board.units)])

    app.page.locator("#filter").press_sequentially("flint")
    expect(app.page.locator("#suggestions .suggest-name")).to_have_text(["Flint (Ember)", "Flint (Tide)"])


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


def test_the_kind_buttons_choose_the_items_of_the_table(explorer):
    names = table(explorer, "Items").locator("tbody .row-name")
    expect(names.filter(has_text="Sunken Idol")).to_have_count(0)

    table(explorer, "Items").get_by_role("button", name="Artifact").click()

    expect(names).to_have_text(["Sunken Idol"])


def test_one_unit_in_the_filters_lists_its_stars_and_the_items_it_holds(explorer):
    keep_filter(explorer, "brindle")

    expect(table(explorer, "Brindle by stars").locator("tbody tr")).to_have_count(3)
    expect(table(explorer, "Items on Brindle").locator("tbody .row-name")).to_have_text(
        [re.compile(name) for name in ("Longshot", "Keen Edge", "Hunter's Fang", "Night Blade")]
    )

    explorer.page.get_by_text("Items on Brindle only").click()
    expect(row(explorer, "Items", "Stone Plate")).to_be_visible()


def test_the_page_says_when_the_boards_do_not_load(app):
    app.page.route("**/explorer/*", lambda route: route.fulfill(status=404))

    app.tab("Explorer")

    expect(app.detail).to_contain_text("The boards did not load. Reload the page")


def test_the_page_tallies_filtered_boards_as_the_build_tallies_every_board(explorer, tmp_path):
    """The build counts the tables the tab opens with and the page counts the filtered ones, so the two must agree."""
    kept = [board for board in explorer.site.boards[0] if board.level == 9]
    tallies = write(kept, explorer.live, made_up_set.static_data(), tmp_path)["explorer_opening"]

    def shown(share, digits):
        return str((Decimal(share) * 10**digits).quantize(Decimal(1), ROUND_HALF_UP) / 10**digits)

    keep_filter(explorer, "level 9")
    expect_boards(explorer, kept)
    for title, asked in (("Units", tallies["units"]), ("Traits", tallies["traits"])):
        rows = table(explorer, title).locator("tbody tr")
        cells = [[cell.strip() for cell in row.locator("td:visible").all_inner_texts()][1:3] for row in rows.all()]
        listed = sorted((tally for tally in asked.values() if tally[0] >= max(20, 0.005 * len(kept))), key=lambda tally: -tally[0])
        expected = [[f"{shown(boards / len(kept) * 100, 0)}%", f"{Decimal(shown(placed / boards, 2)):.2f}"] for boards, placed, *_ in listed]
        assert len(cells) > 5
        assert sorted(cells) == sorted(expected)
