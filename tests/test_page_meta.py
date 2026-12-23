"""The Meta tab: the live patch's strongest comps and the comps whose play rate moved."""

import json
import re

import pytest
from made_up_set import NOW
from playwright.sync_api import expect

from tft_assistant.meta import meta_read
from tft_assistant.sets import Patch


@pytest.fixture
def meta(app):
    app.tab("Meta")
    expect(app.detail.locator("h1")).to_have_text("Meta read · Patch 99.2")
    return app


def test_the_list_pane_holds_the_strongest_comps_best_placement_first(meta):
    rows = meta.page.locator("#meta tbody tr")
    common = [comp for comp in meta.live["comps"] if comp["tier"] in "SA" and comp["share"] >= 0.01]
    strongest = [*sorted(common, key=lambda comp: comp["avg_placement"]), meta.comp("Mystic Elder")]

    expect(rows.locator(".plays")).to_have_text([re.compile(comp["name"]) for comp in strongest])
    expect(rows.first.locator("td.num")).to_have_text(
        [f"{strongest[0]['avg_placement']:.2f}", f"{strongest[0]['top4']:.0%}", f"{strongest[0]['share']:.1%}"]
    )


@pytest.mark.parametrize(
    ("shares", "listed"),
    [
        ({}, ["Ember Cinder", "Tide Riptide", "Rarely played", "Mystic Elder"]),
        ({"Mystic Elder": 0.01}, ["Mystic Elder", "Ember Cinder", "Tide Riptide"]),
        ({"Ember Cinder": 0.004, "Tide Riptide": 0.009}, ["Rarely played", "Mystic Elder", "Ember Cinder", "Tide Riptide"]),
    ],
    ids=["one is rare", "none is rare", "all are rare"],
)
def test_the_strongest_comps_under_one_percent_of_boards_are_listed_last_below_a_divider(app, shares, listed):
    """Mystic Elder places best of the three, on 0.7% of the boards."""
    comps = [comp | {"share": shares.get(comp["name"], comp["share"])} for comp in app.live["comps"]]
    read = meta_read(app.live | {"comps": comps}, None, Patch("99.2", NOW))
    packed = lambda meta: '"meta":' + json.dumps(meta, separators=(",", ":"), ensure_ascii=False)

    def with_read(route):
        reply = route.fetch()
        assert packed(app.live["meta"]) in reply.text()
        route.fulfill(response=reply, body=reply.text().replace(packed(app.live["meta"]), packed(read)))

    app.page.route(f"{app.address}/", with_read)
    app.load()
    app.tab("Meta")

    expect(app.page.locator("#meta tbody td:first-child")).to_have_text([re.compile(name) for name in listed])


def test_the_risers_the_fallers_and_the_new_comps_are_listed_with_their_change(meta):
    read = meta.live["meta"]
    share_change = lambda title: meta.section(title).locator("tbody td:nth-child(6)")

    expect(meta.section("Rising comps").locator(".plays")).to_have_text([re.compile("Ember Cinder")])
    expect(share_change("Rising comps")).to_have_text(f"+{read['risers'][0]['share_change'] * 100:.1f}")
    expect(meta.section("Falling comps").locator(".plays")).to_have_text([re.compile("Tide Riptide")])
    expect(share_change("Falling comps")).to_have_text(f"−{-read['fallers'][0]['share_change'] * 100:.1f}")
    expect(meta.section("New comps").locator(".plays")).to_have_text([re.compile("Storm Monsoon"), re.compile("Mystic Elder")])
    expect(meta.detail.locator("header")).to_contain_text("Against Patch 99.1.")
    expect(meta.page.get_by_role("link", name="Riot's patch notes")).to_have_attribute("href", "https://notes.invalid/")


@pytest.mark.parametrize(
    ("pane", "comp"), [("#detail", "Storm Monsoon"), ("#meta", "Tide Riptide")], ids=["a comp that moved", "a strongest comp"]
)
def test_a_comp_opens_on_the_live_patch_whatever_patch_is_selected(app, pane, comp):
    app.page.locator("#selection").select_option(label="Patch 99.1")
    app.tab("Meta")

    app.page.locator(f"{pane} .plays", has_text=comp).click()

    expect(app.page.locator("#tabs .on")).to_have_text("Comps")
    expect(app.detail.locator("h1")).to_contain_text(comp)
    expect(app.page.locator("#selection option:checked")).to_have_text("Patch 99.2")
    expect(app.page.locator("#comps li.selected")).to_contain_text(comp)
