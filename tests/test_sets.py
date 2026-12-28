import dataclasses
from datetime import UTC, datetime, timedelta

import pytest

from tft_assistant.sets import GameSet, Patch, latest_set_number
from tft_assistant.static_data import CACHE_DIR
from tft_assistant.store import Store


def at(day):
    return datetime(2026, 12, day, tzinfo=UTC)


SET = GameSet(19, "TFTSet19", 1100, (Patch("19.1", at(2)), Patch("19.2", at(16))))


def test_a_patch_window_runs_to_the_next_patch_and_the_last_one_is_open():
    assert SET.window("19.1") == (at(2), at(16))
    assert SET.window("19.2") == (at(16), None)
    with pytest.raises(KeyError, match="no patch '19.9'"):
        SET.window("19.9")


def test_patch_at_names_the_live_patch_and_nothing_before_the_calendar():
    assert SET.patch_at(at(10)) == "19.1"
    assert SET.patch_at(at(16)) == "19.2"
    assert SET.patch_at(at(1)) is None


def test_a_selection_intersects_a_patch_with_a_time_window():
    assert (SET.selection().since, SET.selection().until) == (None, None)

    whole_patch = SET.selection(patch="19.1", platforms=("kr",))
    assert (whole_patch.set_number, whole_patch.queue_id, whole_patch.platforms) == (19, 1100, ("kr",))
    assert (whole_patch.since, whole_patch.until) == (at(2), at(16))

    last_days = SET.selection(patch="19.1", since=at(10), until=at(20))
    assert (last_days.since, last_days.until) == (at(10), at(16))

    assert SET.selection(patch="19.2", since=at(1)).since == at(16)


def test_the_standing_selections_cover_the_live_patch_its_recent_days_the_previous_patch_and_the_set():
    standing = SET.standing_selections(at(20), SET.patches[1])

    assert [(label, patch, selection.since, selection.until) for label, patch, selection in standing] == [
        ("Patch 19.2", "19.2", at(16), None),
        ("Patch 19.2, last 3 days", "19.2", at(17), None),
        ("Patch 19.2, last 24 hours", "19.2", at(19), None),
        ("Patch 19.1", "19.1", at(2), at(16)),
        ("Set 19, every stored match", "Set 19", None, None),
    ]


def test_the_previous_patch_is_the_one_before_the_live_one_while_a_later_patch_waits():
    waiting = dataclasses.replace(SET, patches=(*SET.patches, Patch("19.3", at(30))))

    assert [label for label, _, _ in waiting.standing_selections(at(31), SET.patches[1])][3:] == ["Patch 19.1", "Set 19, every stored match"]


def test_the_last_days_of_a_patch_that_has_ended_run_to_its_end():
    standing = SET.standing_selections(at(17), SET.patches[0])

    assert [(label, selection.since, selection.until) for label, _, selection in standing[:3]] == [
        ("Patch 19.1", at(2), at(16)),
        ("Patch 19.1, last 3 days", at(13), at(16)),
        ("Patch 19.1, last 24 hours", at(15), at(16)),
    ]


@pytest.mark.skipif(
    not all((CACHE_DIR / name).exists() for name in ("cdragon-latest.json", "cdragon-planner-latest.json")),
    reason="needs Community Dragon's files in the cache; any command that loads static data fetches them",
)
def test_a_sets_roster_knows_its_defensive_items_from_the_components_the_set_file_names():
    game_set = GameSet.load(18)
    roster = game_set.roster(Store(":memory:"))

    named = [*game_set.defensive_components, *game_set.offensive_components]
    assert len(named) == 7
    assert all(roster.items[component].is_component for component in named)
    assert 5 <= sum(item.is_defensive for item in roster.items.values()) < len(roster.items) / 2


def test_a_set_file_loads_its_queue_and_a_calendar_of_timezone_aware_starts():
    game_set = GameSet.load(18)

    assert latest_set_number() >= 18
    assert game_set.ranked_queue == 1100
    assert game_set.patch_at(datetime(2026, 11, 20, tzinfo=UTC)) == "18.7"


def test_a_calendar_entry_carries_its_patch_notes_when_it_names_them():
    assert GameSet.load(19).patches[0].notes.endswith("/teamfight-tactics-patch-19-1/")
    assert GameSet.load(18).patches[0].notes is None


def test_published_patch_notes_extend_the_calendar_after_its_first_entry_and_never_replace_one():
    notes = "https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/teamfight-tactics-patch-{}/"
    game_set = GameSet.load(
        19,
        published=lambda number: (
            ("18.7", datetime(2026, 11, 17, tzinfo=UTC), notes.format("18-7")),
            ("19.1", at(1), "https://elsewhere.test/"),
            ("19.2", at(15), notes.format("19-2")),
        ),
    )

    assert [patch.name for patch in game_set.patches] == ["19.1", "19.2"]
    assert game_set.patches[0].starts == at(1)
    assert game_set.patches[0].notes.endswith("/teamfight-tactics-patch-19-1/")


def test_a_patchs_notes_end_the_patch_before_and_the_patch_starts_17_and_a_half_hours_later():
    out = at(15) + timedelta(hours=19)
    game_set = GameSet.load(19, published=lambda number: (("19.2", out, "https://notes.test/"),))
    starts = out + timedelta(hours=17.5)

    assert game_set.window("19.1") == (at(1), out)
    assert game_set.window("19.2") == (starts, None)
    assert game_set.patch_at(starts - timedelta(seconds=1)) == "19.1"
    assert game_set.patch_at(starts) == "19.2"


def test_the_set_file_names_the_origins_and_the_star_traits_and_the_roster_marks_them(planted_static):
    game_set = GameSet(19, "TFTSet19", 1100, (Patch("19.1", at(1)),), origins=frozenset({"T_A", "T_Gone"}), star_traits=frozenset({"T_B"}))

    marked = game_set.mark_traits(planted_static)

    loaded = GameSet.load(19, published=lambda number: ())
    assert {"DA_KDA19", "DA_TrueDamage19"} <= loaded.origins and loaded.star_traits == {"DA_KDA19"}
    assert [name for name, trait in marked.traits.items() if trait.origin] == ["T_A"]
    assert [name for name, trait in marked.traits.items() if trait.counts_stars] == ["T_B"]
    assert marked.units == planted_static.units
