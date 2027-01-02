"""The Planner tab: the roster, the board, what it suggests, and the boards the server saves."""

import itertools
import json
import re
import threading

import pytest
from playwright.sync_api import expect

from tft_assistant.edits import Edits


def read_boards(app):
    """Has the page read the boards of real games, which the planner is otherwise drawn again for once they arrive."""
    app.tab("Explorer")
    expect(app.page.locator("#explore .big")).to_be_visible()


@pytest.fixture
def comps(app):
    read_boards(app)
    app.tab("Comps")
    return app


@pytest.fixture
def planner(app):
    read_boards(app)
    app.tab("Planner")
    expect(app.detail.locator("h1")).to_have_text("Planner")
    return app


def add(app, *units):
    for unit in units:
        app.page.locator(f'#roster [data-pick="{unit}"]').first.click()


def on_board(app):
    return app.detail.locator(".planner-board .hex[data-unit]")


def places(app, board):
    """The units of a drawn board, as hex → unit."""
    hexes = app.detail.locator(board).locator(".hex[data-unit]")
    return dict(
        hexes.evaluate_all(
            "(all) => all.map((hex) => [hex.dataset.hex, hex.dataset.unit])"
        )
    )


def expect_board(app, units):
    expect(on_board(app)).to_have_count(len(units))
    assert sorted(places(app, ".planner-board").values()) == sorted(units)


def test_the_roster_groups_its_units_by_cost_origin_or_trait(planner):
    table = planner.live["units"]
    traits = planner.live["traits"]
    group = lambda label: planner.page.locator(
        "#roster .roster-cost",
        has=planner.page.locator("> .note", has_text=re.compile(f"^{label}$")),
    )
    labels = planner.page.locator("#roster .roster-cost > .note")
    by = lambda name: (
        planner.page.locator("#roster .roster-by")
        .get_by_role("button", name=name)
        .click()
    )

    expect(labels).to_have_text(["1 cost", "2 cost", "3 cost", "4 cost", "5 cost"])
    expect(group("5 cost").locator(".unit-name")).to_have_text(
        sorted(unit for unit in table if table[unit]["cost"] == 5)
    )

    by("Origin")
    expect(labels).to_have_text(
        sorted(name for name in traits if traits[name]["origin"])
    )
    # Within a group the units run by cost, and a variant is labelled with its origin alone.
    expect(group("Tide").locator(".unit-name")).to_have_text(
        ["Dew", "Eddy", "Kelp", "Tide", "Reef", "Riptide", "Leviathan"]
    )

    by("Trait")
    expect(labels).to_have_text(
        sorted(name for name in traits if not traits[name]["origin"])
    )

    planner.load()
    expect(labels).to_have_text(
        sorted(name for name in traits if not traits[name]["origin"])
    )


def test_a_roster_group_shares_a_row_when_it_fits_there_whole_and_starts_the_next_when_it_does_not(
    planner,
):
    planner.page.locator("#roster .roster-by").get_by_role(
        "button", name="Trait"
    ).click()
    groups = [
        group.bounding_box()
        for group in planner.page.locator("#roster .roster-cost").all()
    ]
    roster = planner.page.locator("#roster").bounding_box()
    pairs = list(itertools.pairwise(groups))
    shared = [after["y"] == before["y"] for before, after in pairs]

    assert any(shared) and not all(shared)
    for (before, after), beside in zip(pairs, shared, strict=True):
        fits = (
            before["x"] + before["width"] + after["width"]
            < roster["x"] + roster["width"] - 40
        )
        assert beside or not fits


def test_a_shop_unit_with_no_trait_is_in_the_roster_and_is_a_filter_of_the_explorer(
    app,
):
    def without_traits(route):
        reply = route.fetch()
        page = re.sub(
            r'("Moss":\{"name":"Moss","cost":1,"traits":)\[[^]]*\]',
            r"\1[]",
            reply.text(),
        )
        route.fulfill(response=reply, body=page)

    app.page.route(f"{app.address}/", without_traits)
    app.load()
    app.tab("Planner")
    expect(app.page.locator('#roster [data-pick="Moss"]')).to_be_visible()

    app.tab("Explorer")
    app.page.locator("#filter").press_sequentially("moss")
    app.page.keyboard.press("Enter")
    fielding = [
        board
        for board in app.site.boards[0]
        if any(unit.character_id == "Moss" for unit in board.units)
    ]
    expect(app.page.locator("#explore .big")).to_have_text(f"{len(fielding):,} boards")


def test_a_roster_unit_goes_on_the_board_in_its_row_and_comes_off(planner):
    add(planner, "Moss", "Cinder", "Coal")

    assert places(planner, ".planner-board") == {
        "0,3": "Moss",
        "3,3": "Cinder",
        "0,2": "Coal",
    }
    expect(planner.detail.locator("header .stats")).to_contain_text(
        "3 units on the board"
    )

    add(planner, "Moss")
    expect_board(planner, ["Cinder", "Coal"])

    planner.detail.locator('.planner-board [data-unit="Coal"]').click()
    planner.detail.get_by_role("button", name="Take off the board").click()
    expect_board(planner, ["Cinder"])

    planner.detail.get_by_role("button", name="Clear").click()
    expect_board(planner, [])


def test_the_board_is_kept_across_a_reload(planner):
    add(planner, "Moss", "Cinder")

    planner.load()

    expect_board(planner, ["Moss", "Cinder"])


def test_enter_in_the_search_box_puts_the_first_unit_it_leaves_on_the_board(planner):
    find = planner.page.locator("#roster-find")
    find.fill("moss")
    expect(planner.page.locator("#roster .pick")).to_have_count(1)

    find.press("Enter")

    expect(on_board(planner)).to_have_attribute("data-unit", "Moss")
    expect(find).to_have_value("")
    expect(find).to_be_focused()
    find.fill("nobody")
    expect(planner.page.locator("#roster")).to_contain_text("No unit has that name")


def test_undo_takes_back_one_change_at_a_time_and_a_cleared_board_whole(planner):
    undo = planner.page.locator("#undo-plan")
    expect(undo).to_be_disabled()
    add(planner, "Moss", "Cinder")
    planner.page.locator("#clear-plan").click()
    expect(on_board(planner)).to_have_count(0)

    undo.click()
    expect(on_board(planner)).to_have_count(2)

    planner.page.keyboard.press("Control+z")
    expect(on_board(planner)).to_have_count(1)


def test_a_unit_drags_to_another_hex_and_swaps_with_the_unit_there(planner):
    add(planner, "Moss", "Cinder")
    hex_at = lambda place: planner.detail.locator(
        f'.planner-board [data-hex="{place}"]'
    )

    hex_at("0,3").drag_to(hex_at("1,1"))
    expect(hex_at("1,1")).to_have_attribute("data-unit", "Moss")

    hex_at("1,1").drag_to(hex_at("3,3"))
    expect(hex_at("3,3")).to_have_attribute("data-unit", "Moss")
    expect(hex_at("1,1")).to_have_attribute("data-unit", "Cinder")


def test_a_unit_drags_while_the_comps_filter_leaves_no_comp(comps):
    comps.page.locator("#filter").press_sequentially("zzzz")
    expect(comps.detail).to_contain_text("No comp matches.")
    comps.tab("Planner")
    add(comps, "Moss")
    hex_at = lambda place: comps.detail.locator(f'.planner-board [data-hex="{place}"]')

    hex_at("0,3").drag_to(hex_at("1,1"))

    expect(hex_at("1,1")).to_have_attribute("data-unit", "Moss")


def test_the_boards_arriving_in_the_middle_of_a_drag_do_not_drop_the_unit(app):
    held = []
    app.page.route("**/explorer/*", held.append)
    app.tab("Planner")
    add(app, "Moss")
    hex_at = lambda place: app.detail.locator(f'.planner-board [data-hex="{place}"]')

    hex_at("0,3").hover()
    app.page.mouse.down()
    hex_at("1,1").hover()
    with app.page.expect_response("**/explorer/*"):
        held[0].continue_()
    app.page.wait_for_timeout(200)
    app.page.mouse.up()

    expect(hex_at("1,1")).to_have_attribute("data-unit", "Moss")


def test_a_suggested_units_card_names_the_picked_item_it_holds(planner):
    planner.detail.locator('[data-select-item="Hunter\'s Fang"]').click()

    planner.detail.locator(".offer .unit").first.hover()

    expect(planner.page.locator("#tip")).to_contain_text("Holds Hunter's Fang on")


def test_the_traits_count_the_units_and_an_emblem_adds_one(planner):
    traits = planner.section("Traits").locator(".trait")
    add(planner, "Coal", "Moss", "Reef")
    expect(traits.first).to_have_text("3/4 Warden")
    expect(traits.first).to_have_class(re.compile("top"))
    expect(traits.filter(has_text="Ember")).to_have_text("1/2 Ember")

    emblem = planner.section("Emblems").locator('[data-emblem="Ember"]')
    emblem.click()
    expect(traits.filter(has_text="Ember")).to_have_text("2/4 Ember")

    emblem.click()
    expect(traits.filter(has_text="Ember")).to_have_text("1/2 Ember")


def test_a_trait_that_counts_stars_takes_every_unit_as_two_and_the_page_says_so(app):
    def counting_stars(route):
        reply = route.fetch()
        page = re.sub(
            r'("Ember":\{"name":"Ember".*?"counts_stars":)false',
            r"\1true",
            reply.text(),
            count=1,
        )
        route.fulfill(response=reply, body=page)

    app.page.route(f"{app.address}/", counting_stars)
    app.load()
    app.tab("Planner")
    ember = app.section("Traits").locator(".trait", has_text="Ember")
    note = app.section("Traits").locator("p.note")

    add(app, "Moss")
    expect(note).to_have_count(0)

    add(app, "Coal")
    expect(ember).to_have_text("2/4 Ember")
    expect(note).to_contain_text(
        "a unit taken as 2 stars until you set its level: Ember"
    )
    # One more unit adds two, so a trait two short of its next step is one unit from it.
    reasons = app.page.evaluate(
        "async () => (await import('js/planner-advice.js')).suggestions(['Coal'], {}, [], null).flatMap((one) => one.reasons)"
    )
    assert "Takes Ember to 4." in reasons

    app.section("Emblems").locator('[data-emblem="Ember"]').click()
    add(app, "Reef")
    expect(ember).to_have_text("4/6 Ember")

    app.detail.locator('.planner-board [data-unit="Coal"]').click()
    app.detail.get_by_role("button", name="3 stars").click()
    expect(ember).to_have_text("5/6 Ember")


def test_a_comps_board_opens_in_the_planner_as_its_page_draws_it_and_leads_back(comps):
    app = comps
    app.open_comp("Ember Cinder")
    app.section("Flex").locator(".package", has_text="Phoenix").click()
    drawn = places(app, ".board")
    assert "Phoenix" in drawn.values()

    app.page.get_by_role("button", name="Open in planner").click()

    expect(app.detail.locator("h1")).to_have_text("Planner")
    assert places(app, ".planner-board") == drawn
    app.page.get_by_role("button", name="Open Ember Cinder").click()
    expect(app.detail.locator("h1")).to_contain_text("Ember Cinder")


def test_a_look_at_a_patch_that_lacks_the_boards_comp_does_not_forget_it(comps):
    comps.open_comp("Storm Monsoon")
    comps.page.get_by_role("button", name="Open in planner").click()
    back = comps.page.get_by_role("button", name="Open Storm Monsoon")
    expect(back).to_be_visible()

    comps.page.locator("#selection").select_option(label="Patch 99.1")
    expect(back).to_have_count(0)
    comps.page.locator("#selection").select_option(label="Patch 99.2")

    expect(back).to_be_visible()


def test_a_copy_button_says_copied_and_then_its_own_name_again(planner):
    planner.page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    add(planner, "Moss")
    button = planner.page.locator("#copy-link")

    button.click()

    expect(button).to_have_text("Copied")
    assert planner.page.evaluate("navigator.clipboard.readText()") == planner.page.url
    expect(button).to_have_text("Copy link")


def test_an_item_on_a_comps_page_opens_the_planner_with_the_item_selected(comps):
    comps.open_comp("Ember Cinder")

    comps.section("Items").locator('table [data-item="Longshot"]').first.click()

    expect(comps.section("Items").locator(".emblem.on")).to_have_attribute(
        "data-select-item", "Longshot"
    )
    expect_board(comps, comps.comp("Ember Cinder")["fielded"])


def test_a_selected_item_suggests_the_units_that_hold_it_before_the_rest(planner):
    held = planner.live["item_groups"][1]["held"]
    holders = [unit for unit in held if "Star Staff" in held[unit]["items"]]
    expect(planner.section("Items").locator(".item-kind .note")).to_have_text(
        ["Carry", "Tank"]
    )

    planner.section("Items").locator('[data-select-item="Star Staff"]').click()

    offers = planner.section("Suggested units").locator(".offer")
    expect(
        offers.filter(has=planner.page.locator('.offer-items [data-item="Star Staff"]'))
    ).to_have_count(len(holders))
    offered = offers.evaluate_all("(all) => all.map((offer) => offer.dataset.pick)")
    assert sorted(offered[: len(holders)]) == sorted(holders)


def test_the_units_real_boards_add_are_suggested_with_their_share_and_a_click_adds_one(
    planner,
):
    core = ["Riptide", "Reef", "Kelp", "Eddy"]
    like = [
        board
        for board in planner.site.boards[0]
        if set(core) <= {unit.character_id for unit in board.units}
    ]
    with_dew = [
        board
        for board in like
        if any(unit.character_id == "Dew" for unit in board.units)
    ]
    add(planner, *core)
    first = planner.section("Suggested units").locator(".offer").first

    expect(first).to_have_attribute("data-pick", "Dew")
    expect(first.locator(".offer-share")).to_have_text(
        f"{len(with_dew) / len(like):.0%}"
    )

    first.click()
    expect_board(planner, [*core, "Dew"])


def test_a_comp_beside_a_suggested_group_puts_its_core_on_the_board(planner):
    add(planner, "Brindle", "Bough")

    planner.section("Suggested groups").locator(
        ".plays", has_text="Grove Brindle"
    ).first.click()

    expect_board(planner, planner.comp("Grove Brindle")["core"])
    expect(
        planner.page.get_by_role("button", name="Open Grove Brindle")
    ).to_be_visible()


def test_the_units_of_a_suggested_group_go_on_the_board_together(planner):
    core = planner.comp("Storm Monsoon")["core"]
    add(planner, "Monsoon", "Tempest")
    rest = [unit for unit in core if unit not in ("Monsoon", "Tempest")]

    planner.section("Suggested groups").locator(
        f'[data-picks="{",".join(rest)}"]'
    ).click()

    expect_board(planner, core)


def test_a_unit_on_the_board_lists_its_usual_items_and_comps(planner):
    add(planner, "Pip")
    fielded = planner.section("On the board").locator(".fielded")

    held = planner.live["item_groups"][0]["held"]["Pip"]["items"]
    most_held = sorted(held, key=lambda item: -held[item][0])[:4]
    icons = fielded.locator(".fielded-items img")
    expect(icons).to_have_count(len(most_held))
    assert (
        icons.evaluate_all("(all) => all.map((item) => item.dataset.item)") == most_held
    )
    # Pip costs less than these comps' carries and builds as they do. The most played comes first.
    expect(fielded.locator(".plays")).to_have_text(
        [
            re.compile("Ember Cinder"),
            re.compile("Grove Brindle"),
            re.compile("Storm Monsoon"),
        ]
    )


def hex_of(app, unit):
    return app.detail.locator(f'.planner-board .hex[data-unit="{unit}"]')


def items_of(app, unit):
    """The items the board draws on a unit."""
    drawn = app.detail.locator(
        ".planner-board .spot", has=app.page.locator(f'[data-unit="{unit}"]')
    ).locator(".hex-items [data-item]")
    return drawn.evaluate_all("(all) => all.map((item) => item.dataset.item)")


def offer(app, item):
    return app.detail.locator(f'[data-select-item="{item}"]')


def test_a_picked_unit_takes_items_and_a_star_level_and_gives_them_back(planner):
    add(planner, "Moss", "Cinder")
    stars = planner.detail.locator(".planner-board .hex-stars")
    hex_of(planner, "Cinder").click()

    offer(planner, "Longshot").click()
    offer(planner, "Keen Edge").click()
    planner.detail.get_by_role("button", name="3 stars").click()
    expect(stars).to_have_accessible_name("3 stars")
    assert items_of(planner, "Cinder") == ["Longshot", "Keen Edge"]
    assert items_of(planner, "Moss") == []

    planner.detail.get_by_role("button", name="Take off Longshot").click()
    planner.detail.get_by_role("button", name="2 stars").click()
    expect(stars).to_have_count(0)
    assert items_of(planner, "Cinder") == ["Keen Edge"]

    planner.page.locator("#undo-plan").click()
    expect(stars).to_have_accessible_name("3 stars")
    planner.load()
    expect(stars).to_have_accessible_name("3 stars")
    assert items_of(planner, "Cinder") == ["Keen Edge"]


def test_a_unit_takes_three_items_and_the_page_says_when_it_is_full(planner):
    add(planner, "Cinder")
    hex_of(planner, "Cinder").click()
    for item in ("Longshot", "Longshot", "Keen Edge", "Night Blade"):
        offer(planner, item).click()

    assert items_of(planner, "Cinder") == ["Longshot", "Longshot", "Keen Edge"]
    expect(planner.section("Items")).to_contain_text(
        "Cinder holds 3 items. Take one off to give another."
    )


def test_an_item_drags_onto_a_unit_which_keeps_it_when_it_moves(planner):
    add(planner, "Moss", "Cinder")

    offer(planner, "Stone Plate").drag_to(hex_of(planner, "Moss"))
    assert items_of(planner, "Moss") == ["Stone Plate"]

    hex_of(planner, "Moss").drag_to(
        planner.detail.locator('.planner-board [data-hex="1,1"]')
    )
    expect(planner.detail.locator('.planner-board [data-hex="1,1"]')).to_have_attribute(
        "data-unit", "Moss"
    )
    assert items_of(planner, "Moss") == ["Stone Plate"]


def test_a_unit_is_picked_and_taken_off_by_keyboard(planner):
    add(planner, "Moss", "Cinder")
    # The page makes a thing it drew reachable by keyboard a frame later.
    expect(hex_of(planner, "Cinder")).to_have_attribute("tabindex", "0")
    hex_of(planner, "Cinder").press("Enter")
    expect(planner.detail.locator(".picked-unit b").first).to_have_text("Cinder")
    expect(hex_of(planner, "Cinder")).to_be_focused()

    planner.page.keyboard.press("Delete")
    expect_board(planner, ["Moss"])


def test_an_emblem_a_unit_holds_counts_for_its_trait_and_a_unit_of_the_trait_takes_none(
    planner,
):
    ember = planner.section("Traits").locator(".trait", has_text="Ember")
    emblem = planner.section("Emblems").locator('[data-emblem="Ember"]')
    add(planner, "Coal", "Moss")
    expect(ember).to_have_text("1/2 Ember")

    hex_of(planner, "Coal").click()
    emblem.click()
    expect(ember).to_have_text("1/2 Ember")

    hex_of(planner, "Moss").click()
    emblem.click()
    expect(ember).to_have_text("2/4 Ember")
    assert items_of(planner, "Moss") == ["Ember Emblem"]


def test_a_comp_opens_in_the_planner_with_its_items_and_three_star_units(comps):
    comp = comps.comp("Grove Brindle")
    comps.open_comp("Grove Brindle")
    comps.page.get_by_role("button", name="Open in planner").click()

    for key in comp["key_units"]:
        assert items_of(comps, key["unit"]) == [
            pick["item"] for pick in key["build"][:3]
        ]
    starred = comps.detail.locator(".planner-board .spot:has(.hex-stars) .hex")
    expect(starred).to_have_attribute("data-unit", "Brindle")


def test_the_address_opens_the_board_elsewhere_and_undo_brings_the_readers_own_back(
    planner,
):
    add(planner, "Moss", "Cinder")
    hex_of(planner, "Cinder").click()
    offer(planner, "Longshot").click()
    planner.detail.get_by_role("button", name="3 stars").click()
    planner.section("Emblems").locator('[data-emblem="Tide"]').drag_to(
        hex_of(planner, "Moss")
    )
    drawn = places(planner, ".planner-board")
    link = planner.page.url

    planner.page.locator("#clear-plan").click()
    add(planner, "Reef")
    planner.page.goto(link)

    expect(planner.detail.locator("h1")).to_have_text("Planner")
    expect_board(planner, ["Moss", "Cinder"])
    assert places(planner, ".planner-board") == drawn
    assert (items_of(planner, "Cinder"), items_of(planner, "Moss")) == (
        ["Longshot"],
        ["Tide Emblem"],
    )
    expect(planner.detail.locator(".planner-board .hex-stars")).to_have_accessible_name(
        "3 stars"
    )

    planner.page.locator("#undo-plan").click()
    expect_board(planner, ["Reef"])


@pytest.mark.parametrize("stranger", ["Stranger", "constructor"])
def test_an_address_with_no_unit_of_this_set_leaves_the_board_alone(planner, stranger):
    add(planner, "Moss")

    planner.page.goto(
        f"{planner.address}/?view=planner&u=03.{stranger}.2&u=99.Cinder.2"
    )

    expect_board(planner, ["Moss"])
    expect(planner.page.locator("#undo-plan")).to_be_disabled()


def save_as(app, name, stage="", comp=""):
    app.page.locator("#save-name").fill(name)
    app.page.locator("#save-stage").select_option(stage)
    app.page.locator("#save-comp").select_option(label=comp or "no comp")
    app.page.get_by_role("button", name="Save", exact=True).click()


def test_a_saved_board_is_listed_loads_again_and_is_deleted(planner):
    saved = planner.section("Saved boards").locator(".saved-row")
    add(planner, "Moss", "Cinder")
    offer(planner, "Longshot").drag_to(hex_of(planner, "Cinder"))
    save_as(planner, "Opener", stage="Stage 2")
    expect(saved).to_contain_text("Opener")
    expect(saved).to_contain_text("Stage 2 · no comp · 2 units")

    planner.detail.get_by_role("button", name="Clear").click()
    planner.load()
    read_boards(planner)
    planner.tab("Planner")
    expect_board(planner, [])
    saved.click()
    expect_board(planner, ["Moss", "Cinder"])
    assert items_of(planner, "Cinder") == ["Longshot"]

    saved.get_by_role("button").click()
    expect(planner.section("Saved boards")).to_contain_text("No saved board yet.")


def test_a_board_saved_before_units_had_items_opens(planner):
    planner.edit_elsewhere(
        "Ember Cinder",
        boards=json.dumps(
            [{"name": "Old", "stage": "", "units": {"0,3": "Moss"}, "emblems": {}}]
        ),
    )
    planner.load()
    planner.tab("Planner")

    planner.section("Saved boards").locator(".saved-row").click()

    expect_board(planner, ["Moss"])
    assert items_of(planner, "Moss") == []


def test_two_boards_saved_in_quick_succession_are_both_kept(planner):
    add(planner, "Moss")
    planner.slow_network()

    save_as(planner, "Opener")
    save_as(planner, "Closer")
    planner.settle()

    planner.load()
    read_boards(planner)
    planner.tab("Planner")
    expect(planner.section("Saved boards").locator(".saved-name")).to_have_text(
        ["Opener", "Closer"]
    )


def test_every_comp_whose_boards_were_not_saved_is_named(planner):
    planner.page.route("**/api/edits/99/*", lambda route: route.fulfill(status=500))
    add(planner, "Moss")

    save_as(planner, "Opener", comp="Tide Riptide")
    save_as(planner, "Closer")

    state = planner.page.locator("#save-state")
    expect(state).to_contain_text(
        "Boards of Tide Riptide not saved: the server answered 500."
    )
    expect(state).to_contain_text(
        "Boards of no comp not saved: the server answered 500."
    )


def test_a_board_name_being_typed_outlives_a_failed_save(planner):
    planner.page.route("**/api/edits/99/*", lambda route: route.fulfill(status=500))
    planner.slow_network()
    add(planner, "Moss")
    save_as(planner, "Opener")
    planner.page.locator("#save-name").fill("")

    planner.page.keyboard.type("Clo")
    expect(planner.page.locator("#save-state")).to_contain_text(
        "not saved: the server answered 500."
    )
    planner.page.keyboard.type("ser")

    expect(planner.page.locator("#save-name")).to_have_value("Closer")


def test_a_closed_tab_sends_a_large_save_that_waits_behind_another(comps, monkeypatch):
    kept = json.dumps(
        [
            {
                "name": f"Kept {n}",
                "stage": "",
                "emblems": {},
                "units": {"3,0": "Cinder"},
            }
            for n in range(90)
        ],
        separators=(",", ":"),
    )
    comps.edit_elsewhere("Ember Cinder", boards=kept)
    comps.load()
    comps.tab("Planner")
    comps.detail.get_by_role("button", name="Clear").click()
    add(comps, "Moss")
    comps.page.locator("#save-comp").select_option(label="Ember Cinder")
    # A browser with no tab left drops what a closed page still sends.
    other_tab = comps.page.context.new_page()
    arrived = []
    closed = threading.Event()
    put = Edits.put

    def hold(edits, set_number, comp_id, fields, seen=None):
        arrived.append([board["name"] for board in json.loads(fields["boards"])][90:])
        closed.wait(10)
        put(edits, set_number, comp_id, fields, seen)

    def wait_for(count):
        for _ in range(50):
            if len(arrived) >= count:
                break
            other_tab.wait_for_timeout(100)
        assert len(arrived) == count

    monkeypatch.setattr(Edits, "put", hold)
    # The first six saves and the read after each fail, so the page names all six texts in the seventh.
    comps.page.route(
        "**/api/edits/**", lambda route: route.fulfill(status=500), times=12
    )
    comps.page.evaluate("""() => {
        for (let n = 0; n < 8; n += 1) {
            const box = document.getElementById("save-name");
            box.value = `New ${n}`;
            box.dispatchEvent(new InputEvent("input", { bubbles: true }));
            document.getElementById("save-board").click();
        }
    }""")
    wait_for(1)

    comps.page.close()
    wait_for(2)
    closed.set()

    assert arrived == [[f"New {n}" for n in range(7)], [f"New {n}" for n in range(8)]]


def test_a_board_saved_under_the_name_and_stage_of_another_replaces_it(planner):
    saved = planner.section("Saved boards").locator(".saved-row")
    add(planner, "Moss")
    save_as(planner, "Opener")
    expect(saved).to_contain_text("no comp · 1 unit")

    add(planner, "Cinder")
    save_as(planner, "Opener")

    expect(saved).to_contain_text("2 units")
    expect(saved).to_have_count(1)

    save_as(planner, "Opener", stage="Stage 3")
    expect(saved).to_have_count(2)


def test_a_board_saved_on_a_patch_that_lacks_its_comp_is_attached_to_none(comps):
    comps.open_comp("Storm Monsoon")
    comps.page.get_by_role("button", name="Open in planner").click()
    comps.page.locator("#selection").select_option(label="Patch 99.1")
    expect(comps.page.locator("#save-comp option:checked")).to_have_text("no comp")

    comps.page.get_by_role("button", name="Save", exact=True).click()

    expect(comps.section("Saved boards").locator(".saved-row")).to_contain_text(
        "no comp"
    )


def test_a_board_saved_for_a_comp_shows_on_its_page_and_opens_from_there(planner):
    add(planner, "Moss", "Cinder")
    save_as(planner, "Late game", comp="Tide Riptide")
    expect(planner.section("Saved boards").locator(".saved-row")).to_contain_text(
        "Tide Riptide"
    )
    planner.detail.get_by_role("button", name="Clear").click()

    planner.tab("Comps")
    planner.open_comp("Tide Riptide")
    planner.section("Saved boards").locator(".saved-card", has_text="Late game").click()

    expect_board(planner, ["Moss", "Cinder"])
    expect(planner.page.locator("#save-name")).to_have_value("Late game")


def test_an_early_board_opens_in_the_planner_and_shows_as_yours_once_saved(comps):
    app = comps
    app.open_comp("Ember Cinder")
    level_five = app.section("Early boards").locator('.early-cell[data-early$=":5:0"]')
    named = "(all) => all.map((unit) => unit.dataset.unit)"
    units = level_five.locator("[data-unit]").evaluate_all(named)
    # A player at level 5 buys units of up to 3 cost.
    assert len(units) == 5 and all(
        app.live["units"][unit]["cost"] <= 3 for unit in units
    )
    level_five.click()

    expect_board(app, units)
    expect(app.page.locator("#save-name")).to_have_value("Level 5")
    expect(app.page.locator("#save-stage")).to_have_value("Stage 2")
    app.page.get_by_role("button", name="Save", exact=True).click()
    expect(app.section("Saved boards").locator(".saved-row")).to_contain_text("Level 5")

    app.tab("Comps")
    yours = app.section("Early boards").locator(".early-cell[data-load]")
    expect(yours.locator("[data-unit]")).to_have_count(5)
    assert sorted(yours.locator("[data-unit]").evaluate_all(named)) == sorted(units)
    expect(app.section("Saved boards")).to_have_count(0)


def test_two_units_of_one_name_carry_the_names_the_explorer_gives_them(app):
    def one_name(route):
        reply = route.fetch()
        page = re.sub(r'"name":"Nix \((?:Ember|Tide)\)"', '"name":"Nix"', reply.text())
        route.fulfill(response=reply, body=page)

    app.page.route(f"{app.address}/", one_name)
    app.load()
    app.tab("Planner")
    names = ["Nix (Ember)", "Nix (Tide)"]
    for name in names:
        label = app.page.locator(f'#roster [data-pick="{name}"] .unit-name').first
        expect(label).to_have_text(name)
        assert label.evaluate("(e) => e.scrollWidth <= e.clientWidth"), (
            f"{name} is cut off"
        )

    add(app, *names)

    expect(app.section("On the board").locator(".fielded .suggest-name")).to_have_text(
        names
    )
    app.detail.locator('.planner-board [data-unit="Nix (Tide)"]').hover()
    expect(app.page.locator("#tip .tip-title")).to_have_text("Nix (Tide)")
    app.section("Traits").locator(".trait", has_text="Archer").hover()
    for name in names:
        expect(
            app.page.locator("#tip").get_by_alt_text(name, exact=True)
        ).to_have_count(1)
