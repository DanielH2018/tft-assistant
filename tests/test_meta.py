from datetime import UTC, datetime

from tft_assistant.meta import PATCH_NOTES, meta_read
from tft_assistant.sets import Patch

PATCH = Patch("19.2", datetime(2026, 12, 15, tzinfo=UTC), "https://example.invalid/19-2")


def comp(comp_id, share, avg=4.5, tier="B", trend=None, core=None):
    """A comp whose core is one letter a unit. Without a core given, it shares no unit with another comp."""
    return {"id": comp_id, "share": share, "avg_placement": avg, "tier": tier, "trend": trend, "core": list(core or [f"{comp_id}'s unit"])}


def snapshot(*comps, label="Patch 19.2", boards=50_000):
    return {"label": label, "boards": boards, "recent_days": 3, "comps": list(comps)}


def trend(recent, earlier, direction, recent_avg=4.0, earlier_avg=4.4):
    return {"recent_share": recent, "earlier_share": earlier, "recent_avg": recent_avg, "earlier_avg": earlier_avg, "direction": direction}


def test_against_the_previous_patch_a_clear_change_in_play_rate_moves_a_comp_and_noise_does_not():
    live = snapshot(comp("up", 0.08, avg=4.1), comp("down", 0.02), comp("same", 0.050), comp("fresh", 0.03))
    previous = snapshot(comp("up", 0.04, avg=4.4), comp("down", 0.06), comp("same", 0.051), label="Patch 19.1")

    read = meta_read(live, previous, PATCH)

    assert read["baseline"] == {"kind": "patch", "label": "Patch 19.1"}
    assert read["risers"] == [{"id": "up", "share_change": 0.04, "avg_change": -0.3}]
    assert [move["id"] for move in read["fallers"]] == ["down"]
    assert read["new"] == ["fresh"]


def test_a_comp_whose_id_differs_between_the_patches_is_compared_by_its_units():
    live = snapshot(comp("second id", 0.08, avg=4.1, core="ABCDE"), comp("fresh", 0.03, core="ABXYZ"))
    previous = snapshot(comp("first id", 0.04, avg=4.4, core="ABCDF"), label="Patch 19.1")

    read = meta_read(live, previous, PATCH)

    assert read["risers"] == [{"id": "second id", "share_change": 0.04, "avg_change": -0.3}]
    assert read["new"] == ["fresh"]


def test_two_live_comps_do_not_pair_with_one_earlier_comp():
    previous = snapshot(comp("old", 0.04, core="ABCDE"), label="Patch 19.1")
    alike = snapshot(comp("near", 0.04, core="ABCDF"), comp("nearest", 0.04, core="ABCDE"))
    same_id = snapshot(comp("twin", 0.04, core="ABCDE"), comp("old", 0.04, core="ABCDF"))

    assert meta_read(alike, previous, PATCH)["new"] == ["near"]
    assert meta_read(same_id, previous, PATCH)["new"] == ["twin"]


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
