"""The Comps tab: the list, its filters and columns, and one comp's page."""

import re

import pytest
from playwright.sync_api import expect

BY_NAME = ["Ember Cinder", "Grove Brindle", "Storm Monsoon", "Tide Riptide"]
BY_PLACEMENT = ["Ember Cinder", "Tide Riptide", "Grove Brindle", "Storm Monsoon"]


def names(app):
    return app.rows.locator(".c-name")


def shows(app, comps):
    """The list holds these comps in this order. Each row's text opens on the mark for its subcomps."""
    expect(names(app)).to_have_text(
        [re.compile(rf"^\W?{re.escape(comp)}$") for comp in comps]
    )


def type_filter(app, text):
    app.page.locator("#filter").press_sequentially(text)


def test_the_list_shows_each_comps_figures_best_placement_first(app):
    shows(app, BY_PLACEMENT)
    comp = app.comp("Tide Riptide")
    row = app.rows.filter(has_text="Tide Riptide")

    expect(row.locator(".tier")).to_have_text(comp["tier"])
    expect(row.locator(".c-level")).to_have_text(str(comp["roll_level"]))
    expect(row.locator(".c-core .unit-name")).to_have_text(comp["core"])
    expect(row.locator(".c-avg")).to_have_text(f"{comp['avg_placement']:.2f}")
    expect(row.locator(".c-top4")).to_have_text(f"{comp['top4']:.0%}")
    expect(row.locator(".c-win")).to_have_text(f"{comp['win_rate']:.0%}")
    expect(row.locator(".c-play")).to_have_text(f"{comp['share']:.1%}")
    expect(row.locator(".c-trend")).to_contain_text("▼")


def test_a_comp_few_boards_play_is_listed_once_its_switch_is_on_and_after_a_reload(app):
    switch = app.page.get_by_text("Show low play rate comps (1)")

    switch.click()
    shows(app, ["Mystic Elder", *BY_PLACEMENT])
    app.load()
    shows(app, ["Mystic Elder", *BY_PLACEMENT])

    switch.click()
    shows(app, BY_PLACEMENT)


def test_a_list_the_filter_empties_says_whether_the_switch_would_fill_it(app):
    empty = app.page.locator("#comps .none")

    app.page.locator("#filter").fill("mystic elder")
    expect(empty).to_have_text(
        "Only comps of low play rate match (1). The switch above lists them."
    )

    app.page.locator("#filter").fill("zzzz")
    expect(empty).to_have_text("No comp matches. Remove a filter to list the comps.")


@pytest.mark.parametrize(
    ("heading", "key"),
    [
        ("Comp", lambda comp: comp["name"]),
        ("Level", lambda comp: (comp["roll_level"], comp["avg_placement"])),
        ("Win", lambda comp: -comp["win_rate"]),
        ("Play", lambda comp: -comp["share"]),
        (
            "Trend",
            lambda comp: comp["trend"]["earlier_share"] - comp["trend"]["recent_share"],
        ),
    ],
)
def test_a_column_sorts_the_list_and_a_second_click_turns_it_round(app, heading, key):
    app.page.get_by_text("Show low play rate comps").click()
    ordered = [comp["name"] for comp in sorted(app.live["comps"], key=key)]
    column = app.page.locator("#head").get_by_role("button", name=heading)

    column.click()
    shows(app, ordered)

    column.click()
    shows(app, ordered[::-1])


@pytest.mark.parametrize(
    ("typed", "left"),
    [
        ("Reef", ["Ember Cinder", "Tide Riptide"]),
        ("sunken idol", ["Ember Cinder"]),
        ("reroll", ["Grove Brindle"]),
        ("level 9", ["Storm Monsoon"]),
        # Part of the name of an augment in Ember's guide. Tide fields both a Kelp and a Reef.
        ("kelp ree", ["Ember Cinder"]),
        ("eddy wisp", ["Tide Riptide"]),
    ],
    ids=[
        "unit",
        "item",
        "style",
        "level",
        "one name before words of two",
        "words of two names",
    ],
)
def test_the_filter_box_lists_the_comps_that_hold_what_is_typed(app, typed, left):
    type_filter(app, typed)

    shows(app, left)


def test_kept_filters_narrow_the_list_together_and_come_off_one_by_one(app):
    chips = app.page.locator("#chips .filter-chip")
    for text in ("wisp", "level 6"):
        type_filter(app, text)
        app.page.keyboard.press("Enter")

    expect(chips).to_have_text([re.compile("wisp"), re.compile("level 6")])
    shows(app, ["Grove Brindle"])

    app.page.keyboard.press("Backspace")
    shows(app, ["Tide Riptide", "Grove Brindle"])

    chips.first.get_by_role("button").click()
    expect(chips).to_have_count(0)
    shows(app, BY_PLACEMENT)


def test_the_filter_box_suggests_names_and_takes_the_marked_one(app):
    suggested = app.page.locator("#suggestions li")
    type_filter(app, "ri")

    expect(suggested.locator(".suggest-name")).to_have_text(
        ["Riptide", "Brindle", "Wellspring"]
    )

    app.page.keyboard.press("ArrowDown")
    app.page.keyboard.press("ArrowDown")
    app.page.keyboard.press("Enter")
    expect(app.page.locator("#chips .filter-chip")).to_have_text(
        [re.compile("Brindle")]
    )
    expect(suggested).to_have_count(0)
    shows(app, ["Grove Brindle"])


def test_the_arrow_keys_move_through_the_suggestions_and_not_the_comps(app):
    type_filter(app, "reef")
    shows(app, ["Ember Cinder", "Tide Riptide"])

    app.page.keyboard.press("ArrowDown")

    expect(app.page.locator("#suggestions li.on .suggest-name")).to_have_text("Reef")
    expect(app.detail.locator("h1")).to_contain_text("Ember Cinder")

    app.page.keyboard.press("Escape")
    app.page.keyboard.press("ArrowDown")
    expect(app.detail.locator("h1")).to_contain_text("Tide Riptide")


def test_the_arrow_keys_change_the_focused_patch_menu(app):
    menu = app.page.locator("#selection")
    menu.focus()

    app.page.keyboard.press("ArrowDown")

    expect(menu.locator("option:checked")).to_have_text("Patch 99.1")
    expect(app.page.locator("#health")).to_contain_text("1,160 boards")
    expect(app.detail.locator("h1")).to_contain_text("Ember Cinder")


def test_a_comp_opens_to_its_subcomps_and_a_switch_opens_every_comp(app):
    tide = app.comp("Tide Riptide")
    subcomps = app.page.locator("#comps li.sub")

    app.rows.filter(has_text="Tide Riptide").locator(".expand").click()
    expect(subcomps.locator(".c-name")).to_have_text(
        [f"+ {', '.join(sub['units'])}" for sub in tide["subcomps"]]
    )

    app.page.get_by_text("Expand all subcomps").click()
    listed = [comp for comp in app.live["comps"] if comp["share"] >= 0.01]
    expect(subcomps).to_have_count(sum(len(comp["subcomps"]) for comp in listed))


def test_a_comps_row_counts_every_board_and_its_subcomps_count_full_boards_as_the_list_says(
    app,
):
    ember = app.comp("Ember Cinder")
    note = app.page.locator("#subcomp-note")
    sub = app.page.locator("#comps li.sub")
    expect(note).to_be_hidden()

    app.rows.filter(has_text="Ember Cinder").locator(".expand").click()

    expect(note).to_have_text(
        "A comp's averages and rates count every board. Those of its subcomps count only full boards: 7 or more different units with a known trait."
    )
    expect(app.rows.filter(has_text="Ember Cinder").locator(".c-play")).to_have_text(
        f"{ember['boards'] / app.live['boards']:.1%}"
    )
    expect(sub.locator(".c-play")).to_have_text(
        [
            f"{found['share'] * ember['full_boards'] / app.live['boards']:.1%}"
            for found in ember["subcomps"]
        ]
    )


def test_a_comps_page_compares_an_item_and_a_flex_unit_with_its_full_boards(app):
    """Ember's short boards all lose, so its own average is worse than that of its full boards."""
    ember = app.comp("Ember Cinder")
    app.open_comp("Ember Cinder")
    assert ember["avg_placement"] - ember["full_avg"] > 0.1

    expect(app.detail.locator("#full-boards")).to_have_attribute(
        "data-tip",
        "The tier and these figures count every board. The style, and everything else read from the comp's boards,"
        f" comes from its {ember['full_boards']:,} full boards: 7 or more different units with a known trait. Those place {ember['full_avg']:.2f} on average."
        "\nMost of the other boards lose. They say how the comp does, not what it is.",
    )
    expect(app.section("Notes")).to_contain_text("Full boards end at level 8")
    special = ember["specials"][0]
    without = (ember["full_avg"] - special["share"] * special["avg_placement"]) / (
        1 - special["share"]
    )
    expect(
        app.section("Emblems, artifacts").locator(".special-item .figures > span").first
    ).to_have_attribute(
        "data-tip",
        f"Average placement {special['avg_placement']:.2f} with it, {without:.2f} without",
    )
    package = ember["flex"][0][0]
    gap = package["avg_placement"] - ember["full_avg"]
    expect(app.section("Flex").locator(".package .figures > span").first).to_have_class(
        "good" if gap < -0.05 else "bad" if gap > 0.05 else ""
    )


def test_the_arrow_keys_open_the_next_comp_and_the_one_before(app):
    app.open_comp("Ember Cinder")

    app.page.keyboard.press("ArrowDown")
    expect(app.detail.locator("h1")).to_contain_text("Tide Riptide")
    expect(app.page.locator("#comps li.selected")).to_contain_text("Tide Riptide")

    app.page.keyboard.press("ArrowUp")
    expect(app.detail.locator("h1")).to_contain_text("Ember Cinder")


def test_the_page_opens_on_a_listed_comp(app):
    """Mystic Elder places best, and under 1% of boards play it."""
    expect(app.detail.locator("h1")).to_contain_text("Ember Cinder")


def test_the_arrow_keys_pass_over_a_comp_the_list_leaves_out(app):
    """Mystic Elder comes after Storm Monsoon by play rate."""
    app.page.locator("#head").get_by_role("button", name="Play").click()
    app.open_comp("Storm Monsoon")

    app.page.keyboard.press("ArrowDown")

    expect(app.page.locator("#comps li.selected")).to_contain_text("Storm Monsoon")
    expect(app.detail.locator("h1")).to_contain_text("Storm Monsoon")


def test_the_arrow_keys_step_from_a_comp_the_list_leaves_out_to_its_neighbour(app):
    app.page.get_by_text("Show low play rate comps").click()
    app.page.locator("#head").get_by_role("button", name="Play").click()
    app.open_comp("Mystic Elder")
    app.page.get_by_text("Show low play rate comps").click()
    expect(app.detail.locator("h1")).to_contain_text("Mystic Elder")

    app.page.keyboard.press("ArrowUp")

    expect(app.detail.locator("h1")).to_contain_text("Storm Monsoon")


def test_a_comps_page_gives_its_core_traits_key_units_items_and_level_ups(app):
    comp = app.comp("Ember Cinder")
    app.open_comp("Ember Cinder")

    expect(app.detail.locator("header .stats")).to_contain_text(
        f"avg {comp['avg_placement']:.2f}"
    )
    expect(app.section("Core").locator(".unit-name")).to_have_text(comp["core"])
    expect(app.section("Traits").locator(".trait")).to_have_text(
        [f"{trait['units']} {trait['trait']}" for trait in comp["traits"]]
    )
    expect(app.section("Key units").locator(".role")).to_have_text(
        ["carry", "2nd carry", "tank"]
    )
    listed = app.section("Items").locator("table.items tr td:nth-child(2) img")
    expect(listed).to_have_count(min(6, len(comp["items"])))
    assert listed.evaluate_all("(all) => all.map((item) => item.dataset.item)") == [
        pick["item"] for pick in comp["items"][:6]
    ]
    expect(app.section("Level up").locator(".level-up > b")).to_have_text(
        [f"Level {up['level']}" for up in comp["level_ups"]]
    )
    expect(
        app.section("Emblems, artifacts").locator(".special-item .row-name")
    ).to_have_text(["Ember Emblem", "Sunken Idol"])
    expect(app.section("Notes").locator("li").first).to_contain_text("Hold Pip early.")


def test_a_three_star_unit_is_marked(app):
    app.open_comp("Grove Brindle")

    expect(app.section("Core").locator(".unit:has(.stars)")).to_have_attribute(
        "data-unit", "Brindle"
    )
    expect(
        app.rows.filter(has_text="Grove Brindle").locator(".c-core .unit:has(.stars)")
    ).to_have_attribute("data-unit", "Brindle")
    app.section("Core").locator('[data-unit="Brindle"]').hover()
    expect(app.page.locator("#tip")).to_contain_text(
        "The comp takes it to three stars."
    )


def test_a_three_star_mark_stays_within_its_picture_at_a_large_minimum_font_size(
    app, launch_browser
):
    page = launch_browser(args=["--blink-settings=minimumFontSize=16"]).new_page()
    page.goto(app.address)
    page.locator("#comps li", has_text="Grove Brindle").click()

    for place in ("#comps .c-core", '#detail section[data-section="Core"]'):
        unit = page.locator(place).locator(".unit:has(.stars)")
        expect(unit).to_have_count(1)
        mark, picture = (
            unit.locator(".stars").bounding_box(),
            unit.locator("img, .blank").bounding_box(),
        )
        assert picture["x"] <= mark["x"]
        assert mark["x"] + mark["width"] <= picture["x"] + picture["width"]
        assert mark["y"] + mark["height"] <= picture["y"] + picture["height"] / 3


def test_a_row_shows_the_items_its_main_carry_holds_most(app):
    comp = app.comp("Grove Brindle")
    [carry] = [key for key in comp["key_units"] if key["unit"] == comp["carries"][0]]
    cell = app.rows.filter(has_text="Grove Brindle").locator(".c-carry")

    expect(cell.locator("[data-unit]")).to_have_attribute("data-unit", carry["unit"])
    assert cell.locator("[data-item]").evaluate_all(
        "(all) => all.map((item) => item.dataset.item)"
    ) == [pick["item"] for pick in carry["build"][:3]]


def test_a_list_too_narrow_for_every_column_drops_the_carrys_items_first(app):
    row = app.rows.filter(has_text="Grove Brindle")
    expect(row.locator(".c-carry")).to_be_visible()

    app.page.set_viewport_size({"width": 1280, "height": 900})

    expect(row.locator(".c-carry")).to_be_hidden()
    expect(app.page.locator("#head .c-carry")).to_be_hidden()
    expect(row.locator(".c-avg")).to_be_in_viewport()


def team_code(app, units):
    numbers = [app.live["units"][unit]["planner_code"] for unit in units]
    return f"02{''.join(f'{number:03x}' for number in [*numbers, *[0] * (10 - len(numbers))])}MadeUpSet99"


def test_a_picked_flex_unit_takes_its_slot_and_joins_the_board_and_the_team_code(app):
    app.page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    app.open_comp("Ember Cinder")
    flex = app.section("Flex")
    on_board = app.section("Positioning").locator(".hex[data-unit]")
    core = app.comp("Ember Cinder")["core"]
    expect(flex.locator(".picked")).to_have_text(
        [re.compile("^Moss"), re.compile("^Bulwark"), re.compile("^Reef")]
    )
    expect(on_board).to_have_count(len(core) + 3)

    flex.locator(".package", has_text="Phoenix").click()
    flex.locator(".package", has_text="Reef").click()

    expect(flex.locator(".picked")).to_have_text(
        [re.compile("^Phoenix"), re.compile("^Bulwark")]
    )
    expect(on_board).to_have_count(len(core) + 2)
    app.page.get_by_role("button", name="Copy team code").click()
    expect(app.page.locator("#copy-team")).to_have_text("Copied")
    assert app.page.evaluate("navigator.clipboard.readText()") == team_code(
        app, [*core, "Phoenix", "Bulwark"]
    )


def test_units_stand_in_their_rows_with_the_carry_in_a_back_corner(app):
    app.open_comp("Ember Cinder")
    board = app.section("Positioning")

    expect(board.locator('[data-hex="0,3"]')).to_have_attribute("data-unit", "Bulwark")
    expect(board.locator('[data-hex="1,3"]')).to_have_attribute("data-unit", "Flint")
    expect(board.locator('[data-hex="3,0"]')).to_have_attribute("data-unit", "Cinder")
    expect(board.locator('[data-hex="3,1"]')).to_have_attribute(
        "data-unit", "Nix (Ember)"
    )


def test_a_pivot_opens_the_comp_it_carries(app):
    app.open_comp("Ember Cinder")

    app.section("Key units").locator(".key-unit").first.locator(
        ".pivot", has_text="Brindle"
    ).click()

    expect(app.detail.locator("h1")).to_contain_text("Grove Brindle")


def test_a_folded_section_stays_folded_on_another_comp_and_after_a_reload(app):
    app.fold("Flex")
    app.open_comp("Tide Riptide")
    expect(app.section("Flex").locator(".package").first).to_be_hidden()

    app.load()
    expect(app.section("Flex").locator(".package").first).to_be_hidden()

    app.fold("Flex")
    expect(app.section("Flex").locator(".package").first).to_be_visible()


def test_the_other_patch_shows_its_own_comps_and_boards(app):
    app.page.locator("#selection").select_option(label="Patch 99.1")

    shows(app, ["Ember Cinder", "Tide Riptide", "Grove Brindle"])
    expect(app.page.locator("#health")).to_contain_text("1,160 boards")
    expect(app.page.locator("#health")).to_contain_text(
        "newest match 6d ago · ranks down to Diamond I on KR"
    )


def test_the_level_adjusted_switch_shows_its_column(app):
    comp = app.comp("Grove Brindle")
    cell = app.rows.filter(has_text="Grove Brindle").locator(".c-adj")
    expect(cell).to_be_hidden()

    app.page.get_by_label("level-adjusted").check()

    expect(cell).to_have_text(f"{comp['avg_adjusted']:.2f}")
    expect(cell).to_be_visible()


def test_the_names_switch_hides_the_names_under_the_pictures(app):
    name = app.section("Core").locator(".unit-name").first
    expect(name).to_be_visible()

    app.page.get_by_label("names").uncheck()
    expect(name).to_be_hidden()

    app.load()
    expect(name).to_be_hidden()


def test_the_comp_page_takes_the_whole_window_and_gives_the_list_back(app):
    aside = app.page.locator("aside")
    before = aside.bounding_box()["width"]

    app.page.locator("#maximize").click()
    expect(app.page.locator("body")).to_have_class(re.compile("maximized"))
    assert app.detail.bounding_box()["width"] > 1900

    app.page.locator("#maximize").click()
    expect(app.page.locator("body")).not_to_have_class(re.compile("maximized"))
    assert aside.bounding_box()["width"] == before


def test_the_border_drags_to_a_width_the_browser_keeps_and_a_double_click_resets_it(
    app,
):
    aside, divider = app.page.locator("aside"), app.page.locator("#divider")
    before = aside.bounding_box()["width"]
    box = divider.bounding_box()

    app.page.mouse.move(box["x"] + box["width"] / 2, 500)
    app.page.mouse.down()
    app.page.mouse.move(400, 500, steps=4)
    app.page.mouse.up()
    app.load()
    assert aside.bounding_box()["width"] == pytest.approx(400, abs=2)

    divider.dblclick()
    assert aside.bounding_box()["width"] == before


def test_a_hover_card_describes_the_unit_item_or_trait_under_the_pointer(app):
    app.open_comp("Ember Cinder")
    card = app.page.locator("#tip")

    app.section("Core").locator('[data-unit="Cinder"]').hover()
    expect(card).to_contain_text("4 cost")
    expect(card).to_contain_text("Cinder's ability")

    app.section("Items").locator('[data-item="Longshot"]').first.hover()
    expect(card).to_contain_text("Longshot helps its holder.")
    expect(card).to_contain_text("Recommended holders")

    app.section("Traits").locator('[data-trait="Ember"]').hover()
    expect(card.locator(".tip-rows .on")).to_have_text("(4) more")

    app.page.locator("#health").hover()
    expect(card).to_be_hidden()
