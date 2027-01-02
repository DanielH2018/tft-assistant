"""The augments of the Tables tab, and the augments on a comp's page."""

import re

import pytest
from playwright.sync_api import expect


@pytest.fixture
def augments(app):
    app.tab("Tables")
    app.page.locator("#tables").get_by_role("button", name="Augments").click()
    expect(app.page.locator("#augments li").first).to_be_visible()
    return app


def listed(app):
    return app.page.locator("#augments li .augment-name")


def on_comp(app):
    return app.section("Augments").locator(".augment-chip .augment-name")


def test_the_buttons_and_the_filter_box_narrow_the_list(augments):
    press = lambda name: (
        augments.page.locator("#augments").get_by_role("button", name=name).click()
    )
    expect(listed(augments)).to_have_text(
        ["High Water", "Kelp Reef", "Kindling", "Odd Relic", "Second Dawn"]
    )

    press("Gold")
    expect(listed(augments)).to_have_text(["High Water", "Kelp Reef"])

    press("4-2")
    expect(listed(augments)).to_have_text(["Kelp Reef"])

    press("All tiers")
    expect(listed(augments)).to_have_text(["Kelp Reef", "Second Dawn"])

    press("Any stage")
    augments.page.locator("#filter").press_sequentially("ember")
    expect(listed(augments)).to_have_text(["Kindling"])


def test_a_set_whose_augments_state_no_tier_and_no_pick_has_no_buttons_for_them(
    augments,
):
    def untold(route):
        body = re.sub(
            r'"stages": ?\[\d[\d, ]*\]',
            '"stages": []',
            re.sub(r'"tier": ?\d', '"tier": null', route.fetch().text()),
        )
        route.fulfill(body=body, content_type="text/html")

    augments.page.route(augments.address, untold)
    augments.load()

    expect(listed(augments)).to_have_count(5)
    expect(augments.page.locator("#augments button")).to_have_count(0)


def test_an_augment_lists_the_comps_it_is_on_and_offers_the_comps_of_its_trait(
    augments,
):
    augments.page.locator("#augments li", has_text="Kindling").click()
    expect(augments.section("What it does")).to_contain_text(
        "Ember units start with more Attack Damage."
    )
    expect(augments.section("Comps").locator(".plays")).to_have_text(
        [re.compile("Ember Cinder")]
    )

    augments.page.locator("#augments li", has_text="High Water").click()
    expect(augments.section("Comps").locator(".plays")).to_have_count(0)
    # The page shows the change before the server has it.
    with augments.page.expect_response("**/api/edits/99/*"):
        augments.section("Trait comps").locator(
            ".augment-chip", has_text="Tide Riptide"
        ).get_by_role("button").click()

    expect(augments.section("Comps").locator(".plays")).to_have_text(
        [re.compile("Tide Riptide")]
    )
    augments.load()
    expect(
        augments.page.locator("#augments li", has_text="High Water")
    ).to_contain_text("1 comp")


def test_a_comp_shows_its_guides_augments_until_the_reader_picks_their_own(app):
    app.open_comp("Ember Cinder")
    expect(on_comp(app)).to_have_text(["Kindling", "Kelp Reef"])

    app.section("Augments").get_by_role("button", name="Edit").click()
    picker = app.page.locator("#picker")
    picker.locator("#picker-search").press_sequentially("dawn")
    picker.locator("#picker-grid .picker-tile").click()
    picker.locator("#picker-chosen .picker-tile", has_text="Kindling").click()
    expect(picker.locator("#picker-chosen .picker-tile")).to_have_text(
        [re.compile("Kelp Reef"), re.compile("Second Dawn")]
    )
    app.page.keyboard.press("Escape")

    expect(picker).to_have_count(0)
    expect(on_comp(app)).to_have_text(["Kelp Reef", "Second Dawn"])
    app.section("Augments").get_by_role("button", name="Use the guide's").click()
    expect(on_comp(app)).to_have_text(["Kindling", "Kelp Reef"])


def test_a_reader_who_takes_every_augment_off_a_comp_has_none_until_they_ask_for_the_guides(
    app,
):
    app.open_comp("Ember Cinder")
    for name in ("Kindling", "Kelp Reef"):
        app.section("Augments").locator(".augment-chip", has_text=name).locator(
            "[data-unaugment]"
        ).click()

    expect(on_comp(app)).to_have_count(0)
    app.load()
    app.open_comp("Ember Cinder")
    expect(on_comp(app)).to_have_count(0)
    app.section("Augments").get_by_role("button", name="Use the guide's").click()
    expect(on_comp(app)).to_have_text(["Kindling", "Kelp Reef"])


def test_two_quick_clicks_in_the_picker_leave_the_list_another_page_saved(app):
    app.open_comp("Ember Cinder")
    app.section("Augments").get_by_role("button", name="Edit").click()
    chosen = app.page.locator("#picker-chosen .picker-tile")
    sent = []
    app.page.on(
        "request",
        lambda request: request.method == "PUT" and sent.append(request.post_data_json),
    )
    app.edit_elsewhere("Ember Cinder", augments="Odd Relic")

    app.slow_network()
    app.page.evaluate("""() => {
        for (const id of ["Second Dawn", "High Water"]) document.querySelector(`#picker-grid [data-picker-toggle="${id}"]`).click();
    }""")

    expect(chosen).to_have_text([re.compile("Odd Relic")])
    expect(app.page.locator("#picker-chosen")).to_contain_text(
        "not saved: another page changed this first"
    )
    with app.page.expect_response(lambda reply: reply.request.method == "PUT"):
        app.page.locator('#picker-grid [data-picker-toggle="Kindling"]').click()
    expect(chosen).to_have_text([re.compile("Odd Relic"), re.compile("Kindling")])
    assert [save["augments"]["text"] for save in sent] == [
        "Kindling,Kelp Reef,Second Dawn",
        "Odd Relic,Kindling",
    ]
    assert app.stored("Ember Cinder")["augments"] == "Odd Relic,Kindling"


def test_an_augments_page_names_every_comp_whose_augments_were_not_saved(augments):
    augments.page.route("**/api/edits/99/*", lambda route: route.fulfill(status=500))

    for comp in ("Ember Cinder", "Tide Riptide"):
        augments.page.locator(".add-augment-comp").fill(comp)
        augments.page.keyboard.press("Enter")

    for comp in ("Ember Cinder", "Tide Riptide"):
        expect(augments.section("Comps")).to_contain_text(
            f"{comp} not saved: the server answered 500."
        )


def test_a_comp_being_typed_outlives_a_failed_save(augments):
    augments.page.route("**/api/edits/99/*", lambda route: route.fulfill(status=500))
    augments.slow_network()
    box = augments.page.locator(".add-augment-comp")
    box.fill("Ember Cinder")
    augments.page.keyboard.press("Enter")

    augments.page.keyboard.type("Tide ")
    expect(augments.section("Comps")).to_contain_text(
        "Ember Cinder not saved: the server answered 500."
    )
    augments.page.keyboard.type("Riptide")

    expect(box).to_have_value("Tide Riptide")


def test_an_augment_on_a_comps_page_opens_among_the_tables(app):
    app.open_comp("Ember Cinder")

    on_comp(app).filter(has_text="Kelp Reef").click()

    expect(app.detail.locator("h1")).to_contain_text("Kelp Reef")
    expect(app.page.locator("#augments li.selected")).to_contain_text("Kelp Reef")
