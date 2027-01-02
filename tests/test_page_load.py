"""How the page opens: on each tab, with no edits kept, from a file, and with nothing to show."""

import shutil

import pytest
from playwright.sync_api import expect

from tft_assistant import web_page
from tft_assistant.edits import Edits
from tft_assistant.serve import dev_server, server


@pytest.mark.parametrize(
    ("tab", "heading"),
    [
        ("Items", "Best items"),
        ("Planner", "Planner"),
        ("Tables", "Game"),
        ("Explorer", "Explorer"),
    ],
)
def test_the_page_opens_again_on_the_tab_it_was_left_on(app, tab, heading):
    app.tab(tab)
    expect(app.detail.locator("h1")).to_contain_text(heading)

    app.load()

    expect(app.page.locator("#tabs .on")).to_have_text(tab)
    expect(app.detail.locator("h1")).to_contain_text(heading)


def test_a_page_opened_from_a_file_shows_the_comps_and_offers_no_edit(site, page):
    faults = []
    page.on("pageerror", lambda error: faults.append(str(error)))

    page.goto((site.path / "index.html").as_uri())

    expect(page.locator("#comps li")).to_have_count(4)
    expect(page.locator("#detail h1")).to_be_visible()
    expect(page.locator("#comp-name, #plan-entry, #add-category")).to_have_count(0)
    page.locator("#tabs").get_by_text("Explorer").click()
    expect(page.locator("#detail")).to_contain_text("The boards did not load.")
    assert faults == []


def test_a_page_on_a_server_that_keeps_no_edits_says_nothing_of_them(app):
    app.page.route("**/api/edits/99", lambda route: route.fulfill(status=404))
    app.load()

    expect(app.detail.locator("h1")).to_be_visible()
    expect(app.page.locator("#comp-name")).to_have_count(0)
    expect(app.page.locator("#health")).not_to_contain_text("did not load")


def test_a_list_of_folded_sections_the_browser_garbled_folds_none(app):
    app.page.evaluate(
        "() => localStorage.setItem('tft-assistant.folded-sections', '[\"Fle')"
    )

    app.load()

    expect(app.section("Flex").locator(".package").first).to_be_visible()


def test_a_page_with_no_snapshot_says_what_it_waits_for(page, running, tmp_path):
    web_page.build_site([], tmp_path / "site")

    page.goto(running(server(tmp_path / "site", Edits(tmp_path / "edits.db"), 0)))

    expect(page.locator("#detail")).to_contain_text("No snapshot yet.")


def test_an_edit_to_a_module_reloads_the_dev_page(
    site, page, running, tmp_path, monkeypatch
):
    web = tmp_path / "web"
    shutil.copytree(web_page.WEB_DIR, web)
    monkeypatch.setattr(web_page, "WEB_DIR", web)
    source = running(server(site.path, Edits(tmp_path / "edits.db"), 0))
    # The page compares every later look at the files with its first.
    with page.expect_response("**/api/dev/stamp"):
        page.goto(running(dev_server(source, Edits(tmp_path / "scratch.db"), 0)))
    expect(page.locator("#comps li")).to_have_count(4)

    script = web / "js" / "app.js"
    script.write_text(f"{script.read_text()}\ndocument.title = 'Edited';\n")

    expect(page).to_have_title("Edited")
