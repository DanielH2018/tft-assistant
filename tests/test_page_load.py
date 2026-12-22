"""How the page opens: on each tab, with no edits kept, from a file, and with nothing to show."""

import pytest
from playwright.sync_api import expect

from tft_assistant.build import build_site
from tft_assistant.edits import Edits
from tft_assistant.serve import server


@pytest.mark.parametrize(
    ("tab", "heading"),
    [
        ("Meta", "Meta read · Patch 99.2"),
        ("Items", "Item groups"),
        ("Planner", "Planner"),
        ("Augments", "High Water"),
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


def test_a_page_with_no_snapshot_says_what_it_waits_for(page, running, tmp_path):
    build_site([], tmp_path / "site")

    page.goto(running(server(tmp_path / "site", Edits(tmp_path / "edits.db"), 0)))

    expect(page.locator("#detail")).to_contain_text("No snapshot yet.")
