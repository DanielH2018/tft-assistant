"""What a reader writes on a comp's page: its name, notes, categories and positions."""

import json
import re

import pytest
from playwright.sync_api import expect


@pytest.fixture
def ember(app):
    app.open_comp("Ember Cinder")
    return app


def plan(*own):
    """The `plan` field of notes that hold these lines of the reader's own."""
    return json.dumps({"own": list(own), "hidden": [], "changed": {}})


def own_notes(app):
    """The reader's own lines the server holds for the comp the tests edit."""
    return json.loads(app.stored("Ember Cinder")["plan"])["own"]


def add_note(app, text):
    app.page.locator("#plan-entry").fill(text)
    app.page.keyboard.press("Enter")


def expect_saved(app):
    app.settle()
    expect(app.detail.locator(".edit-state", has_text="not saved")).to_have_count(0)


def notes(app):
    return app.section("Notes").locator("li")


def rename(app, name):
    app.page.locator("#comp-name").click()
    app.page.locator("#name-edit").fill(name)


def test_a_comp_renamed_in_its_heading_has_the_name_everywhere_until_it_is_emptied(
    ember,
):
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

    notes(ember).filter(has_text="Hold Pip early.").locator(
        "[data-plan-remove]"
    ).click()
    expect(notes(ember)).to_have_count(len(before) - 1)
    notes(ember).filter(has_text="Lose on purpose.").get_by_role(
        "button", name="Reword this line"
    ).click()
    ember.page.locator(".plan-edit").fill("Win early.")
    ember.page.keyboard.press("Enter")
    expect(notes(ember).first).to_contain_text("Win early.")

    restore.click()
    expect(notes(ember)).to_have_text(
        [re.compile(re.escape(line.strip())) for line in before]
    )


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


def test_a_unit_dragged_to_another_hex_swaps_with_the_unit_there_until_the_positions_are_reset(
    ember,
):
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


def test_a_text_the_server_does_not_take_is_refused_in_the_servers_words(ember):
    ember.edit_elsewhere("Ember Cinder", plan=plan(*["x" * 590] * 10))
    ember.load()
    ember.open_comp("Ember Cinder")

    add_note(ember, "y" * 100)

    expect(ember.section("Notes")).to_contain_text(
        "not saved: plan takes 6000 characters"
    )
    expect(ember.page.locator("#plan-entry")).to_have_value("y" * 100)


def test_edits_that_do_not_load_are_asked_for_again_and_the_page_says_so(ember):
    ember.edit_elsewhere("Ember Cinder", name="Cinders")
    ember.page.route("**/api/edits/99", lambda route: route.fulfill(status=502))
    ember.load()
    expect(ember.page.locator("#health")).to_contain_text(
        "Your notes and names did not load."
    )

    ember.page.unroute("**/api/edits/99")

    expect(ember.rows.filter(has_text="Cinders")).to_be_visible(timeout=10_000)
    expect(ember.page.locator("#health")).not_to_contain_text("did not load")


CONFLICT = "not saved: another page changed this first"


def test_a_note_added_on_a_stale_page_leaves_the_notes_another_page_saved_and_stays_in_the_box(
    ember,
):
    ember.edit_elsewhere("Ember Cinder", plan=plan("From the phone."))

    add_note(ember, "From the desk.")

    expect(ember.section("Notes")).to_contain_text(CONFLICT)
    expect(notes(ember).first).to_contain_text("From the phone.")
    expect(ember.page.locator("#plan-entry")).to_have_value("From the desk.")
    assert own_notes(ember) == ["From the phone."]

    ember.page.locator("#plan-entry").press("Enter")
    expect(notes(ember).first).to_contain_text("From the desk.")
    expect_saved(ember)
    assert own_notes(ember) == ["From the desk.", "From the phone."]


def test_a_change_that_another_page_saves_while_this_page_is_saving_is_not_overwritten(
    ember,
):
    def behind_another(route):
        ember.edit_elsewhere("Ember Cinder", plan=plan("From the phone."))
        route.continue_()

    ember.page.route("**/api/edits/99/*", behind_another)

    add_note(ember, "From the desk.")

    expect(ember.section("Notes")).to_contain_text(CONFLICT)
    assert own_notes(ember) == ["From the phone."]


def test_saving_one_field_does_not_let_the_next_save_overwrite_another_pages_change_to_a_second(
    ember,
):
    ember.edit_elsewhere("Ember Cinder", name="Phone name")
    add_note(ember, "From the desk.")
    expect(notes(ember).first).to_contain_text("From the desk.")

    rename(ember, "Desk name")
    ember.page.keyboard.press("Enter")

    expect(ember.detail.locator(".title")).to_contain_text(f"Desk name {CONFLICT}")
    expect(ember.page.locator("#comp-name")).to_have_text("Phone name")
    assert ember.stored("Ember Cinder")["name"] == "Phone name"
    ember.page.locator("#comp-name").click()
    expect(ember.page.locator("#name-edit")).to_have_value("Desk name")


def test_rewording_a_note_another_page_moved_closes_the_box_and_keeps_the_words(ember):
    add_note(ember, "Mine.")
    expect_saved(ember)
    notes(ember).first.get_by_role("button", name="Reword this line").click()
    ember.edit_elsewhere("Ember Cinder", plan=plan("From the phone.", "Mine."))

    ember.page.locator(".plan-edit").fill("Mine, reworded.")
    ember.page.keyboard.press("Enter")

    expect(ember.section("Notes")).to_contain_text(CONFLICT)
    expect(ember.page.locator(".plan-edit")).to_have_count(0)
    expect(ember.page.locator("#plan-entry")).to_have_value("Mine, reworded.")
    assert own_notes(ember) == ["From the phone.", "Mine."]


def test_two_quick_notes_show_at_once_and_are_both_saved(ember):
    ember.slow_network()

    add_note(ember, "First.")
    add_note(ember, "Second.")

    expect(notes(ember).first).to_contain_text("Second.", timeout=400)
    expect(notes(ember).nth(1)).to_contain_text("First.", timeout=400)
    expect_saved(ember)
    assert own_notes(ember) == ["Second.", "First."]


def test_quick_notes_that_are_not_saved_both_stay_in_the_box(ember):
    ember.page.route("**/api/edits/**", lambda route: route.fulfill(status=500))
    ember.slow_network()

    add_note(ember, "Hold Dew.")
    add_note(ember, "Sell Dew.")

    expect(ember.page.locator("#plan-entry")).to_have_value("Hold Dew. Sell Dew.")
    expect(notes(ember).filter(has_text="Dew")).to_have_count(0)


def test_two_quick_categories_are_both_saved(ember):
    ember.slow_network()

    for category in ("my favourites", "late game"):
        ember.page.locator("#add-category").fill(category)
        ember.page.keyboard.press("Enter")

    expect_saved(ember)
    assert ember.stored("Ember Cinder")["categories"] == "my favourites,late game"


def test_a_conflict_drops_no_save_of_another_field_or_comp(ember):
    ember.edit_elsewhere("Ember Cinder", name="Phone name")
    ember.slow_network()

    rename(ember, "Desk name")
    ember.page.keyboard.press("Enter")
    add_note(ember, "On Ember.")
    ember.open_comp("Tide Riptide")
    add_note(ember, "On Tide.")

    expect(ember.rows.filter(has_text="Phone name")).to_have_count(1)
    expect_saved(ember)
    assert own_notes(ember) == ["On Ember."]
    assert json.loads(ember.stored("Tide Riptide")["plan"])["own"] == ["On Tide."]


def test_notes_added_as_the_page_closes_are_saved(ember):
    ember.page.evaluate("""() => {
        for (const text of ["First.", "Second."]) {
            const box = document.getElementById("plan-entry");
            box.value = text;
            box.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
        }
        location.href = "about:blank";
    }""")
    ember.page.wait_for_url("about:blank")

    for _ in range(50):
        if "Second." in ember.stored("Ember Cinder").get("plan", ""):
            break
        ember.page.wait_for_timeout(100)
    assert own_notes(ember) == ["Second.", "First."]


SAVES = "**/api/edits/99/*"


def lose_the_answer(route):
    route.fetch()
    route.abort()


def fail(route):
    route.fulfill(status=500)


def test_a_save_after_a_failed_one_does_not_overwrite_the_same_text_from_another_page(
    ember,
):
    ember.page.route(SAVES, fail, times=1)
    rename(ember, "Shared name")
    ember.page.keyboard.press("Enter")
    expect(ember.detail.locator(".title")).to_contain_text(
        "Shared name not saved: the server answered 500"
    )
    ember.settle()

    ember.edit_elsewhere("Ember Cinder", name="Shared name")
    rename(ember, "Desk name")
    ember.page.keyboard.press("Enter")

    expect(ember.detail.locator(".title")).to_contain_text(f"Desk name {CONFLICT}")
    expect(ember.page.locator("#comp-name")).to_have_text("Shared name")
    assert ember.stored("Ember Cinder")["name"] == "Shared name"


def test_a_note_whose_answer_was_lost_is_kept_and_the_saves_after_two_failures_go_through(
    ember,
):
    ember.page.route(SAVES, lose_the_answer, times=1)
    add_note(ember, "Answer lost.")
    ember.settle()
    ember.page.route(SAVES, fail, times=2)
    for _ in range(2):
        add_note(ember, "Refused.")
        expect(ember.section("Notes")).to_contain_text(
            "not saved: the server answered 500"
        )
        ember.settle()

    add_note(ember, "Fourth.")

    expect(notes(ember).first).to_contain_text("Fourth.")
    expect_saved(ember)
    assert own_notes(ember) == ["Fourth.", "Answer lost."]


def test_a_save_that_landed_while_the_edits_could_not_be_read_is_not_blamed_on_another_page(
    ember,
):
    ember.page.route("**/api/edits/99", lambda route: route.abort(), times=1)
    ember.page.route(SAVES, lose_the_answer, times=1)
    add_note(ember, "Landed.")
    expect(ember.section("Notes")).to_contain_text(
        "not saved: the server did not answer"
    )
    ember.settle()

    add_note(ember, "Next.")

    expect(ember.section("Notes")).to_contain_text(
        "not saved: an earlier change reached the server after all"
    )
    expect(notes(ember).first).to_contain_text("Landed.")
    expect(ember.page.locator("#plan-entry")).to_have_value("Next.")
    assert own_notes(ember) == ["Landed."]


def test_an_old_note_is_listed_once_when_the_first_of_two_quick_saves_fails(ember):
    ember.edit_elsewhere("Ember Cinder", notes="From before.")
    ember.load()
    ember.open_comp("Ember Cinder")
    ember.page.route(SAVES, fail, times=1)
    ember.slow_network()

    add_note(ember, "First.")
    add_note(ember, "Second.")

    expect_saved(ember)
    assert own_notes(ember) == ["Second.", "First.", "From before."]
    ember.load()
    ember.open_comp("Ember Cinder")
    expect(notes(ember).filter(has_text="From before.")).to_have_count(1)


def test_a_line_being_reworded_keeps_its_box_when_a_failed_save_moves_the_lines(ember):
    ember.edit_elsewhere("Ember Cinder", plan=plan("Ex.", "Why."))
    ember.load()
    ember.open_comp("Ember Cinder")
    ember.page.route(SAVES, fail, times=1)
    ember.slow_network()
    add_note(ember, "Lost.")
    notes(ember).filter(has_text="Ex.").get_by_role(
        "button", name="Reword this line"
    ).click()
    ember.page.locator(".plan-edit").fill("Ex, reworded.")

    expect(ember.page.locator("#plan-entry")).to_have_value("Lost.")
    ember.page.locator(".plan-edit").press("Enter")

    expect_saved(ember)
    assert own_notes(ember) == ["Ex, reworded.", "Why."]


def test_words_whose_rewording_failed_are_kept_when_a_note_is_added_to_another_comp(
    ember,
):
    add_note(ember, "Mine.")
    expect_saved(ember)
    ember.page.route(SAVES, fail, times=1)
    notes(ember).first.get_by_role("button", name="Reword this line").click()
    ember.page.locator(".plan-edit").fill("Mine, reworded.")
    ember.page.keyboard.press("Enter")
    expect(ember.section("Notes")).to_contain_text("not saved: the server answered 500")
    expect(ember.page.locator(".plan-edit")).to_have_value("Mine, reworded.")

    ember.open_comp("Tide Riptide")
    add_note(ember, "On Tide.")
    ember.open_comp("Ember Cinder")

    expect(ember.page.locator("#plan-entry")).to_have_value("Mine, reworded.")


def test_an_old_note_deleted_on_another_page_does_not_come_back_with_the_next_note(
    ember,
):
    ember.edit_elsewhere("Ember Cinder", notes="From before.")
    ember.load()
    ember.open_comp("Ember Cinder")
    ember.edit_elsewhere("Ember Cinder", notes="")

    add_note(ember, "From the desk.")

    expect(ember.section("Notes")).to_contain_text(CONFLICT)
    expect(notes(ember).filter(has_text="From before.")).to_have_count(0)
    expect(ember.page.locator("#plan-entry")).to_have_value("From the desk.")
    assert ember.stored("Ember Cinder") == {}


def test_every_category_that_was_not_saved_is_named(ember):
    ember.page.route(SAVES, fail)

    ember.page.evaluate("""() => {
        for (const text of ["my favourites", "late game"]) {
            const box = document.getElementById("add-category");
            box.value = text;
            box.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
        }
    }""")

    expect(ember.detail.locator(".categories")).to_contain_text(
        "my favourites, late game not saved: the server answered 500"
    )


def test_a_failed_save_says_so_before_the_edits_are_read_back_and_goes_out_again_if_the_page_closes(
    ember,
):
    ember.page.route(SAVES, fail, times=1)
    ember.page.route("**/api/edits/99", lambda route: None, times=1)
    add_note(ember, "Refused once.")

    expect(ember.section("Notes")).to_contain_text("not saved: the server answered 500")
    ember.page.goto("about:blank")

    for _ in range(50):
        if ember.stored("Ember Cinder"):
            break
        ember.page.wait_for_timeout(100)
    assert own_notes(ember) == ["Refused once."]


def test_a_half_typed_name_outlives_a_failed_save_of_another_field_and_is_not_saved(
    ember,
):
    ember.page.route(SAVES, fail, times=1)
    ember.slow_network()
    ember.page.locator("#add-category").fill("my favourites")
    ember.page.keyboard.press("Enter")
    rename(ember, "Half a na")

    expect(ember.detail.locator(".categories")).to_contain_text(
        "not saved: the server answered 500"
    )

    ember.page.keyboard.type("me")
    expect(ember.page.locator("#name-edit")).to_have_value("Half a name")
    ember.settle()
    assert ember.stored("Ember Cinder") == {}


def test_a_note_the_server_holds_is_not_given_back_when_the_note_after_it_fails(ember):
    def answer(route):
        if not sent:
            route.fetch()
        sent.append(route)
        route.fulfill(status=500)

    sent = []
    ember.page.route(SAVES, answer)
    ember.page.route("**/api/edits/99", lambda route: route.abort(), times=1)
    ember.slow_network()

    add_note(ember, "Landed.")
    add_note(ember, "Refused.")

    expect(ember.page.locator("#plan-entry")).to_have_value("Refused.")
    expect(notes(ember).first).to_contain_text("Landed.")


def test_a_note_being_typed_goes_on_when_a_category_fails_to_save(ember):
    ember.page.route(SAVES, fail)
    ember.slow_network()
    ember.page.locator("#add-category").fill("my favourites")
    ember.page.keyboard.press("Enter")
    ember.page.locator("#plan-entry").fill("Half a no")
    expect(ember.detail.locator(".categories")).to_contain_text(
        "not saved: the server answered 500"
    )

    ember.page.keyboard.type("te")

    expect(ember.page.locator("#plan-entry")).to_have_value("Half a note")


def test_a_half_typed_category_outlives_a_failed_save_of_another_field(ember):
    ember.page.route(SAVES, fail)
    ember.slow_network()
    rename(ember, "Desk name")
    ember.page.keyboard.press("Enter")

    ember.page.locator("#add-category").fill("my fav")

    expect(ember.detail.locator(".title")).to_contain_text("Desk name not saved")
    expect(ember.page.locator("#add-category")).to_have_value("my fav")


def test_a_request_that_is_never_answered_ends_and_lets_the_next_save_through(ember):
    ember.page.evaluate("""() => {
        const { timeout } = AbortSignal;
        AbortSignal.timeout = () => timeout.call(AbortSignal, 300);
    }""")
    ember.page.route("**/api/edits/99/*", lambda route: None, times=1)

    add_note(ember, "Never answered.")
    expect(ember.section("Notes")).to_contain_text(
        "not saved: the server did not answer"
    )
    add_note(ember, "Answered.")

    expect(notes(ember).first).to_contain_text("Answered.")
    expect_saved(ember)
    assert own_notes(ember) == ["Answered."]


def test_a_comp_pressed_while_its_neighbour_is_being_renamed_opens(ember):
    rename(ember, "Kept")

    ember.rows.filter(has_text="Tide Riptide").click()

    expect(ember.detail.locator("h1")).to_contain_text("Tide Riptide")
    expect(ember.rows.filter(has_text="Kept")).to_have_count(1)


def test_a_name_is_saved_when_the_reader_leaves_its_box_by_dragging_a_unit(ember):
    hex_at = lambda place: ember.section("Positioning").locator(f'[data-hex="{place}"]')
    rename(ember, "Kept")

    hex_at("3,0").drag_to(hex_at("2,6"))

    expect(ember.page.locator("#comp-name")).to_have_text("Kept")
    expect(hex_at("2,6")).to_have_attribute("data-unit", "Cinder")
