"""What a reader writes on a comp's page: its name, notes, categories and positions."""

import json
import re

import pytest
from playwright.sync_api import expect


@pytest.fixture
def ember(app):
    app.open_comp("Ember Cinder")
    return app


def notes(app):
    return app.section("Notes").locator("li")


def rename(app, name):
    app.page.locator("#comp-name").click()
    app.page.locator("#name-edit").fill(name)


def test_a_comp_renamed_in_its_heading_has_the_name_everywhere_until_it_is_emptied(ember):
    rename(ember, "My comp")
    ember.page.keyboard.press("Enter")
    expect(ember.page.locator("#comp-name")).to_have_text("My comp")
    expect(ember.rows.filter(has_text="My comp")).to_have_count(1)

    ember.load()
    expect(ember.rows.filter(has_text="My comp")).to_have_count(1)
    expect(ember.rows.filter(has_text="Ember Cinder")).to_have_count(0)

    ember.open_comp("My comp")
    rename(ember, "")
    ember.page.keyboard.press("Enter")
    expect(ember.page.locator("#comp-name")).to_have_text("Ember Cinder")


def test_escape_leaves_the_name_and_leaving_the_box_keeps_it(ember):
    rename(ember, "Dropped")
    ember.page.keyboard.press("Escape")
    expect(ember.page.locator("#comp-name")).to_have_text("Ember Cinder")

    rename(ember, "Kept")
    ember.page.locator("#health").click()
    expect(ember.page.locator("#comp-name")).to_have_text("Kept")


def test_a_note_is_added_reworded_and_removed_and_is_kept(ember):
    derived = notes(ember).count()

    ember.page.locator("#plan-entry").fill("Scout the lobby.")
    ember.page.keyboard.press("Enter")
    expect(notes(ember)).to_have_count(derived + 1)
    expect(notes(ember).first).to_contain_text("Scout the lobby.")

    notes(ember).first.get_by_role("button", name="Reword this line").click()
    ember.page.locator(".plan-edit").fill("Scout twice.")
    ember.page.keyboard.press("Enter")
    expect(notes(ember).first).to_contain_text("Scout twice.")

    ember.load()
    ember.open_comp("Ember Cinder")
    expect(notes(ember).first).to_contain_text("Scout twice.")

    notes(ember).first.locator("[data-plan-remove]").click()
    expect(notes(ember)).to_have_count(derived)


def test_a_derived_note_is_reworded_or_removed_and_comes_back(ember):
    before = notes(ember).all_inner_texts()
    restore = ember.page.get_by_role("button", name="Restore the derived lines")
    expect(restore).to_have_count(0)

    notes(ember).filter(has_text="Hold Pip early.").locator("[data-plan-remove]").click()
    expect(notes(ember)).to_have_count(len(before) - 1)
    notes(ember).filter(has_text="Lose on purpose.").get_by_role("button", name="Reword this line").click()
    ember.page.locator(".plan-edit").fill("Win early.")
    ember.page.keyboard.press("Enter")
    expect(notes(ember).first).to_contain_text("Win early.")

    restore.click()
    expect(notes(ember)).to_have_text([re.compile(re.escape(line.strip())) for line in before])


def test_a_category_is_taken_off_and_put_on_and_the_filter_box_finds_it(ember):
    categories = ember.detail.locator(".categories .filter-chip")
    expect(categories).to_have_text([re.compile("Item Dependent"), re.compile("Ember")])

    categories.filter(has_text="Item Dependent").get_by_role("button").click()
    expect(categories).to_have_text([re.compile("Ember")])

    ember.page.locator("#add-category").fill("my favourites")
    ember.page.keyboard.press("Enter")
    expect(categories).to_have_text([re.compile("Ember"), re.compile("My Favourites")])

    ember.page.locator("#filter").press_sequentially("my favourites")
    expect(ember.rows).to_have_count(1)
    expect(ember.rows).to_contain_text("Ember Cinder")


def test_a_unit_dragged_to_another_hex_swaps_with_the_unit_there_until_the_positions_are_reset(ember):
    hex_at = lambda place: ember.section("Positioning").locator(f'[data-hex="{place}"]')

    hex_at("3,0").drag_to(hex_at("2,6"))
    expect(hex_at("2,6")).to_have_attribute("data-unit", "Cinder")
    hex_at("2,6").drag_to(hex_at("0,3"))
    expect(hex_at("0,3")).to_have_attribute("data-unit", "Cinder")
    expect(hex_at("2,6")).to_have_attribute("data-unit", "Bulwark")
    expect(ember.section("Positioning")).to_contain_text("your positions")

    ember.load()
    ember.open_comp("Ember Cinder")
    expect(hex_at("0,3")).to_have_attribute("data-unit", "Cinder")

    ember.page.get_by_role("button", name="Derived positions").click()
    expect(hex_at("3,0")).to_have_attribute("data-unit", "Cinder")


def test_a_note_the_server_refuses_says_it_is_not_saved(ember):
    ember.page.route("**/api/edits/**", lambda route: route.fulfill(status=500))

    ember.page.locator("#plan-entry").fill("Lost.")
    ember.page.keyboard.press("Enter")

    expect(ember.section("Notes")).to_contain_text("not saved: the server answered 500")


def test_a_note_added_on_a_stale_page_leaves_the_notes_another_page_saved(ember):
    theirs = json.dumps({"own": ["From the phone."], "hidden": [], "changed": {}})
    ember.edit_elsewhere("Ember Cinder", plan=theirs)

    ember.page.locator("#plan-entry").fill("From the desk.")
    ember.page.keyboard.press("Enter")

    expect(ember.section("Notes")).to_contain_text("not saved: another page changed this first")
    expect(notes(ember).first).to_contain_text("From the phone.")
    assert ember.stored("Ember Cinder")["plan"] == theirs

    ember.page.locator("#plan-entry").fill("From the desk.")
    ember.page.keyboard.press("Enter")
    expect(notes(ember).first).to_contain_text("From the desk.")
    assert json.loads(ember.stored("Ember Cinder")["plan"])["own"] == ["From the desk.", "From the phone."]


def test_saving_one_field_does_not_let_the_next_save_overwrite_another_pages_change_to_a_second(ember):
    ember.edit_elsewhere("Ember Cinder", name="Phone name")
    ember.page.locator("#plan-entry").fill("From the desk.")
    ember.page.keyboard.press("Enter")
    expect(notes(ember).first).to_contain_text("From the desk.")

    rename(ember, "Desk name")
    ember.page.keyboard.press("Enter")

    expect(ember.page.locator("#comp-name")).to_have_text("Phone name")
    assert ember.stored("Ember Cinder")["name"] == "Phone name"
