"""The page on a phone: every tab fits the screen, a tapped comp takes the list's place, and a tap shows a card."""

import pytest
from playwright.sync_api import expect

UPRIGHT = pytest.mark.browser_context_args(
    viewport={"width": 360, "height": 740}, is_mobile=True, has_touch=True
)
WIDEST = pytest.mark.browser_context_args(
    viewport={"width": 430, "height": 932}, is_mobile=True, has_touch=True
)
SIDEWAYS = pytest.mark.browser_context_args(
    viewport={"width": 844, "height": 390}, is_mobile=True, has_touch=True
)
TABS = ["Comps", "Items", "Planner", "Tables", "Explorer"]

# How far the page scrolls sideways, and what sticks out of the screen's right edge. A phone's
# `innerWidth` grows with what sticks out, so the screen's width is the root's `clientWidth`.
PAST_THE_EDGE = """() => {
  const width = document.documentElement.clientWidth;
  const shown = [...document.querySelectorAll("body *")].filter((one) => one.getClientRects().length);
  const past = shown.filter((one) => one.getBoundingClientRect().right > width + 1);
  return [document.documentElement.scrollWidth - width, past.map((one) => one.outerHTML.slice(0, 80))];
}"""


def assert_fits(app):
    assert app.page.evaluate(PAST_THE_EDGE) == [0, []]


@pytest.mark.parametrize(
    "held",
    [
        pytest.param("upright", marks=UPRIGHT),
        pytest.param("widest", marks=WIDEST),
        pytest.param("sideways", marks=SIDEWAYS),
    ],
)
def test_every_tab_and_a_comp_fit_the_screen_at_full_size(app, held):
    for tab in TABS:
        app.page.locator("#tabs").get_by_text(tab, exact=True).tap()
        expect(app.page.locator("#tabs .on")).to_have_text(tab)
        assert_fits(app)

    app.tab("Comps")
    app.rows.first.tap()
    expect(app.detail.locator("h1")).to_be_visible()
    assert_fits(app)
    assert app.page.locator("#sheet").evaluate("(sheet) => sheet.currentCSSZoom") == 1


@UPRIGHT
def test_a_flex_group_of_six_long_named_units_fits_the_screen(app):
    app.rows.first.tap()
    group = app.page.locator(".package").first
    group.evaluate(
        """(group) => {
          const unit = group.querySelector(".unit");
          unit.querySelector(".unit-name").textContent = "Mordekaiser";
          while (group.querySelectorAll(".unit").length < 6) unit.after(unit.cloneNode(true));
        }"""
    )

    assert_fits(app)


@UPRIGHT
def test_a_tapped_comp_takes_the_lists_place_until_back(app):
    expect(app.detail).to_be_hidden()

    app.rows.filter(has_text="Tide Riptide").tap()

    expect(app.detail.locator("h1")).to_contain_text("Tide Riptide")
    expect(app.page.locator("#comps")).to_be_hidden()
    app.page.locator("#back").tap()
    expect(app.page.locator("#comps")).to_be_visible()
    expect(app.detail).to_be_hidden()


@UPRIGHT
def test_the_phones_back_gesture_returns_to_the_tab_a_comp_was_opened_from(app):
    app.rows.filter(has_text="Ember Cinder").tap()
    app.page.get_by_role("button", name="Open in planner").tap()
    app.page.get_by_role("button", name="Open Ember Cinder").tap()
    expect(app.page.locator("#tabs .on")).to_have_text("Comps")
    expect(app.detail.locator("h1")).to_be_visible()
    expect(app.page.locator("#tip")).to_be_hidden()

    app.page.go_back()

    expect(app.page.locator("#tabs .on")).to_have_text("Planner")


@UPRIGHT
def test_a_name_being_typed_is_saved_by_the_back_gesture(app):
    app.rows.filter(has_text="Tide Riptide").tap()
    app.page.locator("#comp-name").tap()
    app.page.locator("#name-edit").fill("Typed name")

    app.page.go_back()

    expect(app.rows.filter(has_text="Typed name")).to_have_count(1)
    app.settle()
    assert app.stored("Tide Riptide")["name"] == "Typed name"


@UPRIGHT
def test_a_tapped_tab_opens_at_its_top(app):
    app.tab("Planner")
    app.page.evaluate("scrollTo(0, 300)")
    assert app.page.evaluate("scrollY") == 300

    app.tab("Items")

    assert app.page.evaluate("scrollY") == 0


@UPRIGHT
def test_a_tap_shows_a_units_card_at_the_bottom_and_a_tap_elsewhere_closes_it(app):
    app.rows.first.tap()
    card = app.page.locator("#tip")

    app.section("Core").locator(".unit").first.tap()

    expect(card).to_be_visible()
    box = card.bounding_box()
    assert box["x"] >= 0 and box["x"] + box["width"] <= 360
    assert 740 - (box["y"] + box["height"]) == pytest.approx(8, abs=1)
    app.detail.locator("h1").tap()
    expect(card).to_be_hidden()


@UPRIGHT
def test_a_tapped_unit_goes_on_the_planners_board_above_the_roster(app):
    app.tab("Planner")

    app.page.locator("#roster .pick").first.tap()

    expect(app.detail.locator(".planner-board .hex[data-tip]")).to_have_count(1)
    board, roster = (
        app.section("Board").bounding_box(),
        app.page.locator("#roster").bounding_box(),
    )
    assert board["y"] < roster["y"] < app.section("Items").bounding_box()["y"]


def test_a_wide_window_keeps_the_list_beside_the_comp_and_no_back_button(app):
    app.rows.last.click()

    expect(app.page.locator("#comps")).to_be_visible()
    expect(app.detail.locator("h1")).to_be_visible()
    expect(app.page.locator("#back")).to_be_hidden()
    assert app.page.evaluate("history.length") == app.page.evaluate(
        "(document.querySelector('#comps li').click(), history.length)"
    )


@UPRIGHT
def test_the_explorer_shows_its_figures_then_the_one_table_its_button_names(app):
    app.tab("Explorer")
    tables = app.page.locator(
        ".explore-part:visible .explore-caption > span:first-child"
    )
    expect(tables).to_have_text(["Units"])
    top = lambda selector: app.page.locator(selector).first.bounding_box()["y"]
    assert (
        top("#filters")
        < top(".explore-figures")
        < top(".explore-tabs")
        < top(".explore-table:visible")
    )

    app.page.locator(".explore-tabs").get_by_role("button", name="Traits").tap()

    expect(tables).to_have_text(["Traits"])
    assert_fits(app)
