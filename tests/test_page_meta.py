"""The Meta tab: the live patch's strongest comps and the comps whose play rate moved."""

import re

import pytest
from playwright.sync_api import expect


@pytest.fixture
def meta(app):
    app.tab("Meta")
    expect(app.detail.locator("h1")).to_have_text("Meta read · Patch 99.2")
    return app


def named(app, ids):
    comps = {comp["id"]: comp["name"] for comp in app.live["comps"]}
    return [re.compile(comps[one]) for one in ids]


def test_the_list_pane_holds_the_strongest_comps_best_placement_first(meta):
    rows = meta.page.locator("#meta tbody tr")
    strongest = sorted((comp for comp in meta.live["comps"] if comp["tier"] in "SA"), key=lambda comp: comp["avg_placement"])

    expect(rows.locator(".plays")).to_have_text(named(meta, [comp["id"] for comp in strongest]))
    expect(rows.first.locator("td.num")).to_have_text(
        [f"{strongest[0]['avg_placement']:.2f}", f"{strongest[0]['top4']:.0%}", f"{strongest[0]['share']:.1%}"]
    )


def test_the_risers_the_fallers_and_the_new_comps_are_listed_with_their_change(meta):
    read = meta.live["meta"]
    share_change = lambda title: meta.section(title).locator("tbody td:nth-child(6)")

    expect(meta.section("Rising comps").locator(".plays")).to_have_text(named(meta, ["11f329f34f"]))
    expect(share_change("Rising comps")).to_have_text(f"+{read['risers'][0]['share_change'] * 100:.1f}")
    expect(meta.section("Falling comps").locator(".plays")).to_have_text(named(meta, ["7ae870bbf9"]))
    expect(share_change("Falling comps")).to_have_text(f"−{-read['fallers'][0]['share_change'] * 100:.1f}")
    expect(meta.section("New comps").locator(".plays")).to_have_text(named(meta, read["new"]))
    expect(meta.detail.locator("header")).to_contain_text("Against Patch 99.1.")
    expect(meta.page.get_by_role("link", name="Riot's patch notes")).to_have_attribute("href", "https://notes.invalid/")


def test_a_comp_that_moved_opens_on_the_live_patch_whatever_patch_is_selected(app):
    app.page.locator("#selection").select_option(label="Patch 99.1")
    app.tab("Meta")

    app.section("New comps").locator(".plays", has_text="Storm Monsoon").click()

    expect(app.detail.locator("h1")).to_contain_text("Storm Monsoon")
    expect(app.page.locator("#selection option:checked")).to_have_text("Patch 99.2")
    expect(app.page.locator("#comps li.selected")).to_contain_text("Storm Monsoon")
