"""The Tables tab: the odds and rewards, and the way to the augments."""

import re

from playwright.sync_api import expect


def kind(app, name):
    return app.page.locator("#tables").get_by_role("button", name=name)


def test_the_tables_start_folded_and_an_opened_one_stays_open(app):
    app.tab("Tables")
    shop, augment = (
        app.section("Shop Odds").locator("table"),
        app.section("Augment Odds").locator("table"),
    )
    expect(app.section("Shop Odds").locator("h2")).to_be_visible()
    expect(shop).to_be_hidden()
    expect(augment).to_be_hidden()

    app.fold("Shop Odds")
    expect(shop).to_be_visible()
    # The page makes a heading it drew reachable by keyboard a frame later.
    expect(app.section("Augment Odds").locator("h2")).to_have_attribute("tabindex", "0")
    app.section("Augment Odds").locator("h2").press("Enter")
    expect(augment).to_be_visible()

    app.load()
    expect(shop).to_be_visible()
    app.fold("Shop Odds")
    expect(shop).to_be_hidden()
    expect(augment).to_be_visible()


def test_the_tab_opens_on_the_games_tables_and_its_buttons_open_the_others(app):
    app.tab("Tables")
    expect(app.section("Shop Odds").locator("tbody tr")).to_have_text(
        [re.compile(r"1\s*100%\s*0%"), re.compile(r"2\s*70%\s*30%")]
    )
    expect(app.page.locator("#filter")).to_be_hidden()

    kind(app, "Trait rewards").click()
    app.fold("Ember Coals")
    row = app.section("Ember Coals").locator("tbody tr")
    expect(row).to_have_text(
        re.compile(
            r"10 Coals\s*Coal level 1\s*6\s*25%\s*2x Longshot\s*4 gold\s*75%.*2-star Cinder"
        )
    )
    expect(
        row.locator(".reward [data-item='Longshot'], .reward [data-unit='Cinder']")
    ).to_have_count(2)
    app.load()
    expect(row).to_be_visible()

    kind(app, "Augments").click()
    expect(app.page.locator("#augments li").first).to_be_visible()
    expect(app.page.locator("#filter")).to_be_visible()


def test_an_odds_cell_is_tinted_by_its_share_in_the_colour_of_its_cost(app):
    app.tab("Tables")

    first, second = (
        app.section("Shop Odds").locator("tbody tr").nth(1).locator("td.share").all()
    )
    expect(first).to_have_class("share cost1")
    expect(first).to_have_attribute("style", "--share: 70%")
    expect(second).to_have_class("share cost2")
    expect(
        app.section("Shop Odds").locator("tbody tr").first.locator("td").nth(1)
    ).to_have_attribute("style", "--share: 100%")


def test_an_augment_odds_cell_has_the_colour_of_its_tier(app):
    app.tab("Tables")

    cells = app.section("Augment Odds").locator("td.tier-odds")
    expect(cells).to_have_text(["60% Silver", "40% Gold", "5% Prismatic", "50% Gold"])
    assert [cell.get_attribute("class") for cell in cells.all()] == [
        f"tier-odds tier{tier}" for tier in (1, 2, 3, 2)
    ]


def test_a_browser_that_was_left_on_the_augments_tab_opens_the_augments(app):
    app.page.evaluate("() => localStorage.setItem('tft-assistant.view', 'augments')")
    app.load()

    expect(app.page.locator("#tabs .on")).to_have_text("Tables")
    expect(app.page.locator("#augments li").first).to_be_visible()


def test_a_page_built_without_tables_opens_the_augments(app):
    app.page.evaluate("() => localStorage.setItem('tft-assistant.view', 'tables')")
    app.page.route(
        app.address,
        lambda route: route.fulfill(
            response=(got := route.fetch()),
            body=re.sub(r'"group": ?"(game|traits)"', '"group":"gone"', got.text()),
        ),
    )
    app.load()

    expect(app.page.locator("#tables").get_by_role("button")).to_have_text(["Augments"])
    expect(app.detail.locator("h1")).to_contain_text("High Water")
