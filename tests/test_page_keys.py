"""The page by keyboard, and where a tab opens."""

from playwright.sync_api import expect


def test_a_number_opens_a_tab_and_a_slash_goes_to_its_search_box(app):
    app.page.keyboard.press("5")
    expect(app.page.locator("#tabs .on")).to_have_text("Explorer")

    app.page.keyboard.press("/")
    expect(app.page.locator("#filter")).to_be_focused()

    app.page.keyboard.type("1")
    expect(app.page.locator("#filter")).to_have_value("1")
    expect(app.page.locator("#tabs .on")).to_have_text("Explorer")


def test_enter_presses_what_a_click_works_on_and_keeps_the_focus_there(app):
    app.tab("Planner")
    unit = app.page.locator("#roster .pick").first
    expect(unit).to_have_attribute("tabindex", "0")

    for boards in (1, 0):
        unit.focus()
        app.page.keyboard.press("Enter")
        expect(app.page.locator(".planner-board .hex[data-unit]")).to_have_count(boards)
        expect(unit).to_be_focused()


def test_a_tab_opens_where_the_reader_left_it_and_not_where_the_last_tab_was(app):
    app.page.set_viewport_size({"width": 1300, "height": 300})
    app.detail.evaluate("pane => pane.scrollTo(0, 150)")

    app.tab("Planner")
    assert app.detail.evaluate("pane => pane.scrollTop") == 0

    app.tab("Comps")
    assert app.detail.evaluate("pane => pane.scrollTop") == 150


def test_the_explorers_headings_stay_in_view_over_a_long_table(app):
    app.page.set_viewport_size({"width": 1700, "height": 420})
    app.tab("Explorer")
    app.detail.evaluate("pane => pane.scrollTo(0, 200)")

    expect(app.detail.locator("[data-table='units'] th").nth(1)).to_be_in_viewport(ratio=1)
