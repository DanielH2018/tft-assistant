"""The game view: a comp at a glance in a window of its own, for a second screen beside a game."""

import json

import pytest
from playwright.sync_api import expect

NARROW = pytest.mark.browser_context_args(viewport={"width": 360, "height": 740})
PHONE = pytest.mark.browser_context_args(
    viewport={"width": 360, "height": 740}, is_mobile=True, has_touch=True
)


def part(page, name):
    return page.locator(f'#game [data-part="{name}"]')


def units_of(place):
    return place.locator("[data-unit]").evaluate_all(
        "(tiles) => tiles.map((tile) => tile.dataset.unit)"
    )


def open_game(app, name):
    """Opens a comp's game view in its own address, as its window does."""
    app.page.goto(f"{app.address}/?view=game&comp={app.comp(name)['id']}")
    expect(app.page.locator("#game h1")).to_have_text(name)
    app.settle()


def test_the_button_opens_the_comp_in_one_window_that_the_next_comp_takes_over(app):
    app.open_comp("Tide Riptide")
    with app.page.expect_popup() as opened:
        app.page.get_by_role("button", name="Game view").click()
    window = opened.value
    expect(window.locator("#game h1")).to_have_text("Tide Riptide")
    expect(window.locator("#tabs")).to_be_hidden()

    app.open_comp("Ember Cinder")
    app.page.get_by_role("button", name="Game view").click()

    expect(window.locator("#game h1")).to_have_text("Ember Cinder")
    expect(app.detail.locator("h1")).to_contain_text("Ember Cinder")


def test_it_shows_the_team_its_items_the_components_and_every_early_level(app):
    comp = app.comp("Ember Cinder")
    open_game(app, "Ember Cinder")
    team = part(app.page, "team")

    assert units_of(team) == comp["fielded"]
    carry = team.locator(".game-unit").filter(has_text="Cinder")
    expect(carry.locator(".item-icon")).to_have_count(
        len(comp["key_units"][0]["build"])
    )
    expect(part(app.page, "take").locator(".game-take")).to_have_text(
        ["Bow", "Vest", "Blade"]
    )
    levels = part(app.page, "levels").locator(".game-cell")
    expect(levels.locator("h3")).to_have_text([f"Level {n}" for n in range(4, 8)])
    for level, cell in enumerate(levels.all(), 4):
        expect(cell).to_be_visible()
        assert len(units_of(cell)) == level


def test_a_flex_unit_picked_there_joins_the_team_and_its_positions(app):
    open_game(app, "Ember Cinder")
    assert "Phoenix" not in units_of(part(app.page, "team"))

    part(app.page, "flex").locator(".package").filter(has_text="Phoenix").click()

    for name in ("team", "places"):
        units = units_of(part(app.page, name))
        assert "Phoenix" in units
        assert "Moss" not in units


def test_another_way_changes_the_early_boards(app):
    open_game(app, "Ember Cinder")
    levels = part(app.page, "levels")
    first = units_of(levels)

    levels.get_by_role("button", name="Way 2").click()

    expect(levels.get_by_role("button", name="Way 2")).to_have_class("on")
    assert units_of(levels) != first


def test_the_readers_notes_and_saved_board_show_under_their_stage_and_level(app):
    app.edit_elsewhere(
        "Ember Cinder",
        plan=json.dumps(
            {
                "own": ["Stage 3: Slam a tank item.", "Mute everyone."],
                "hidden": [],
                "changed": {},
            }
        ),
        boards=json.dumps(
            [
                {
                    "name": "Level 4",
                    "stage": "Stage 2",
                    "units": {"0,3": "Coal", "3,0": "Cinder"},
                }
            ]
        ),
    )
    open_game(app, "Ember Cinder")
    plan = part(app.page, "plan")

    expect(
        plan.locator(".game-cell").filter(has_text="Stage 3").locator("li")
    ).to_have_text(["Slam a tank item.", "Roll at the second carousel."])
    expect(plan.locator("li").filter(has_text="Mute everyone.")).to_be_visible()
    yours = part(app.page, "levels").locator(".game-cell").first
    expect(yours).to_contain_text("yours")
    assert units_of(yours) == ["Coal", "Cinder"]


@NARROW
def test_a_narrow_window_shows_the_level_and_the_stage_that_were_clicked(app):
    open_game(app, "Ember Cinder")
    levels = part(app.page, "levels")
    plan = part(app.page, "plan")
    assert len(units_of(levels.locator(".game-cell:visible"))) == 4

    levels.get_by_role("button", name="Level 6").click()
    plan.get_by_role("button", name="Stage 3").click()

    assert len(units_of(levels.locator(".game-cell:visible"))) == 6
    expect(plan.locator(".game-cell:visible")).to_contain_text(
        "Roll at the second carousel."
    )
    assert app.page.evaluate("document.documentElement.scrollWidth") == 360


def test_the_full_page_button_returns_to_the_comps_page(app):
    open_game(app, "Tide Riptide")

    app.page.keyboard.press("2")
    expect(app.page.locator("#game")).to_be_visible()
    app.page.get_by_role("button", name="Full page").click()

    expect(app.detail.locator("h1")).to_contain_text("Tide Riptide")
    expect(app.page.locator("#game")).to_be_hidden()
    assert app.page.url == f"{app.address}/"


@PHONE
def test_a_phone_opens_it_in_place_and_goes_back_to_the_comp(app):
    app.rows.filter(has_text="Tide Riptide").tap()
    app.page.get_by_role("button", name="Game view").tap()
    expect(app.page.locator("#game h1")).to_have_text("Tide Riptide")

    app.page.go_back()

    expect(app.detail.locator("h1")).to_contain_text("Tide Riptide")
    expect(app.detail).to_be_visible()


def test_an_address_with_a_comp_the_live_patch_lacks_shows_it_from_the_last_patch(app):
    gone = app.comp("Tide Riptide")["id"]

    def without_it(route):
        page = route.fetch()
        # The live snapshot is the first in the page.
        route.fulfill(
            response=page,
            body=page.text().replace(f'"id":"{gone}"', '"id":"0123456789"', 1),
        )

    app.page.route(f"{app.address}/?*", without_it)

    open_game(app, "Tide Riptide")

    assert (
        app.page.evaluate(
            "JSON.parse(document.getElementById('snapshots').textContent)[0].comps.map((comp) => comp.id)"
        ).count(gone)
        == 0
    )


def pin(app, *names):
    for name in names:
        row = app.rows.filter(has_text=name)
        row.hover()
        row.get_by_role("button", name=f"Pin {name}").click()


def test_a_pin_leaves_the_open_comp_alone_survives_a_reload_and_comes_off(app):
    app.open_comp("Ember Cinder")
    pin(app, "Tide Riptide")
    expect(app.detail.locator("h1")).to_contain_text("Ember Cinder")

    app.load()
    row = app.rows.filter(has_text="Tide Riptide")
    unpin = row.get_by_role("button", name="Unpin Tide Riptide")
    expect(unpin).to_be_visible()
    unpin.click()

    expect(app.page.locator("#comps .pin.on")).to_have_count(0)


def test_a_click_or_a_number_key_switches_between_the_pinned_comps(app):
    pin(app, "Tide Riptide", "Ember Cinder")
    open_game(app, "Ember Cinder")
    pins = app.page.locator("#game-pins button")
    expect(pins).to_contain_text(["Tide Riptide", "Ember Cinder"])

    pins.first.click()
    expect(app.page.locator("#game h1")).to_have_text("Tide Riptide")
    assert app.page.url.endswith(app.comp("Tide Riptide")["id"])

    app.page.keyboard.press("2")
    expect(app.page.locator("#game h1")).to_have_text("Ember Cinder")


def test_a_comp_pinned_on_the_page_shows_in_the_open_game_view(app):
    with app.page.expect_popup() as opened:
        app.page.get_by_role("button", name="Game view").click()
    pins = opened.value.locator("#game-pins button")
    expect(opened.value.locator("#game")).to_contain_text("Pin the comps")

    pin(app, "Grove Brindle")

    expect(pins).to_contain_text(["Grove Brindle"])


def test_the_list_of_all_comps_finds_one_by_a_unit_and_opens_it(app):
    open_game(app, "Ember Cinder")
    app.page.get_by_role("button", name="All comps").click()
    found = app.page.locator(".game-all button")
    expect(found).to_have_count(4)

    app.page.keyboard.type("riptide")

    expect(found).to_contain_text(["Tide Riptide"])
    expect(app.page.locator("#game h1")).to_have_text("Ember Cinder")
    found.click()
    expect(app.page.locator("#game h1")).to_have_text("Tide Riptide")
    expect(found).to_have_count(0)


def float_from(app, place):
    """Presses Float in a place, and returns the floating window and the game view in it."""
    with app.page.context.expect_page() as opened:
        place.get_by_role("button", name="Float").click()
    window = opened.value
    return window, window.frame_locator("iframe")


@pytest.mark.parametrize("opener", ["comp page", "game view"])
def test_float_opens_a_small_game_view_whose_clicks_work(app, opener):
    pin(app, "Tide Riptide")
    if opener == "game view":
        open_game(app, "Ember Cinder")
        place = app.page.locator("#game")
    else:
        app.open_comp("Ember Cinder")
        place = app.detail
    _, game = float_from(app, place)
    expect(game.locator("#game h1")).to_have_text("Ember Cinder")
    expect(game.get_by_role("button", name="Float")).to_have_count(0)
    expect(game.get_by_role("button", name="Full page")).to_have_count(0)

    game.locator("#game-pins button").filter(has_text="Tide Riptide").click()

    expect(game.locator("#game h1")).to_have_text("Tide Riptide")


def test_another_comp_takes_over_the_open_floating_window(app):
    app.open_comp("Ember Cinder")
    window, game = float_from(app, app.detail)
    expect(game.locator("#game h1")).to_have_text("Ember Cinder")
    windows = len(app.page.context.pages)

    app.open_comp("Tide Riptide")
    app.detail.get_by_role("button", name="Float").click()

    expect(game.locator("#game h1")).to_have_text("Tide Riptide")
    assert len(app.page.context.pages) == windows
    assert not window.is_closed()


@NARROW
def test_the_floating_window_shows_what_a_round_needs_without_scrolling(app):
    app.page.evaluate("window.name = 'tft-float'")
    app.page.set_viewport_size({"width": 344, "height": 600})
    open_game(app, "Ember Cinder")

    for needed in (
        part(app.page, "team").locator(".game-unit").last,
        part(app.page, "take"),
        part(app.page, "levels"),
        part(app.page, "plan").locator(".game-cells"),
    ):
        expect(needed).to_be_in_viewport(ratio=1)
    assert app.page.evaluate("document.documentElement.scrollWidth") == 344


def test_a_browser_without_such_a_window_shows_no_float_button(app):
    app.page.add_init_script("delete window.documentPictureInPicture")
    app.load()
    app.open_comp("Ember Cinder")

    expect(app.detail.get_by_role("button", name="Game view")).to_be_visible()
    expect(app.detail.get_by_role("button", name="Float")).to_have_count(0)
