from datetime import UTC, datetime

from tft_assistant.context import Played
from tft_assistant.meta import PATCH_NOTES, LastPatch, meta_read
from tft_assistant.sets import Patch

PATCH = Patch("19.2", datetime(2026, 12, 15, tzinfo=UTC), "https://example.invalid/19-2")


def comp(comp_id, share, avg=4.5, tier="B", trend=None):
    return {"id": comp_id, "share": share, "avg_placement": avg, "tier": tier, "trend": trend}


def snapshot(*comps):
    return {"label": "Patch 19.2", "boards": 50_000, "recent_days": 3, "comps": list(comps)}


def last_patch(*comps):
    """Patch 19.1's 50,000 boards, as the boards and the average placement of each live comp."""
    return LastPatch("Patch 19.1", 50_000, tuple(Played(boards, avg) for boards, avg in comps))


def trend(recent, earlier, direction, recent_avg=4.0, earlier_avg=4.4):
    return {"recent_share": recent, "earlier_share": earlier, "recent_avg": recent_avg, "earlier_avg": earlier_avg, "direction": direction}


def test_against_the_previous_patch_a_clear_change_in_play_rate_moves_a_comp_and_noise_does_not():
    live = snapshot(comp("up", 0.08, avg=4.1), comp("down", 0.02), comp("same", 0.050))

    read = meta_read(live, last_patch((2000, 4.4), (3000, 4.5), (2550, 4.5)), PATCH)

    assert read["baseline"] == {"kind": "patch", "label": "Patch 19.1"}
    assert read["risers"] == [{"id": "up", "share_change": 0.04, "avg_change": -0.3}]
    assert [move["id"] for move in read["fallers"]] == ["down"]
    assert read["new"] == []


def test_a_comp_is_new_when_it_clearly_rose_from_under_a_quarter_of_a_percent_of_the_boards():
    live = snapshot(comp("at the limit", 0.03), comp("under it", 0.03), comp("unplayed", 0.03), comp("still rare", 0.001))

    read = meta_read(live, last_patch((125, 4.5), (124, 4.5), (0, None), (60, 4.5)), PATCH)

    assert read["new"] == ["under it", "unplayed"]
    assert [move["id"] for move in read["risers"]] == ["at the limit"]
    assert read["fallers"] == []


def test_without_a_previous_patch_a_comp_moves_by_its_trend():
    live = snapshot(
        comp("rising", 0.05, trend=trend(0.07, 0.03, 1)),
        comp("noisy", 0.05, trend=trend(0.06, 0.05, 0)),
        comp("short", 0.01),
    )

    read = meta_read(live, None, PATCH)

    assert read["baseline"]["kind"] == "trend"
    assert read["risers"] == [{"id": "rising", "share_change": 0.04, "avg_change": -0.4}]
    assert read["fallers"] == [] and read["new"] == []


def test_without_a_previous_patch_or_any_trend_the_read_has_no_baseline():
    assert meta_read(snapshot(comp("short", 0.05)), None, PATCH)["baseline"] == {"kind": "none"}


def test_the_strongest_comps_are_the_s_and_a_tiers_best_placed_first():
    live = snapshot(comp("a", 0.05, avg=4.3, tier="A"), comp("s", 0.05, avg=4.0, tier="S"), comp("b", 0.05, avg=4.5))

    assert meta_read(live, None, PATCH)["strongest"] == ["s", "a"]


def test_the_read_links_the_patchs_notes_or_riots_list_when_the_calendar_names_none():
    live = snapshot()

    assert meta_read(live, None, PATCH)["notes"] == "https://example.invalid/19-2"
    assert meta_read(live, None, Patch("19.2", PATCH.starts))["notes"] == PATCH_NOTES
