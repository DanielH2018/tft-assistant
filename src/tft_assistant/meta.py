"""The meta read: the live patch's strongest comps, and the comps whose play rate moved.

A comp moves against the previous patch when the build has a snapshot of it. Through a set's
first patch, and whenever the previous patch has too few boards, a comp moves by its trend
instead: its share of the patch's last days against its share of the days before.
"""

from __future__ import annotations

from typing import Any

from tft_assistant.comp_ids import same_comps
from tft_assistant.context import direction
from tft_assistant.sets import Patch

PATCH_NOTES = "https://teamfighttactics.leagueoflegends.com/en-us/news/tags/patch-notes/"
"""Riot's list of patch notes, which the read links when the calendar names no notes for the patch."""

MOVERS = 5
"""Risers and fallers each list at most this many comps."""

_STRONG = ("S", "A")

RARE_SHARE = 0.01
"""A strong comp on a smaller share of the boards is listed after the others, as rarely played."""


def _move(comp_id: str, share: float, share_before: float, avg: float | None, avg_before: float | None) -> dict[str, Any]:
    return {
        "id": comp_id,
        "share_change": round(share - share_before, 4),
        "avg_change": None if avg is None or avg_before is None else round(avg - avg_before, 3),
    }


def _earlier(live: list[dict[str, Any]], previous: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """The previous patch's comp of each live comp that has one, by the live comp's id.

    A comp can hold two ids: its core drifts until the clustering finds it as a comp of its own. So
    the comps whose ids find no partner are then paired by their units.
    """
    before = {comp["id"]: comp for comp in previous}
    found = {comp["id"]: before.pop(comp["id"]) for comp in live if comp["id"] in before}
    left = [comp for comp in live if comp["id"] not in found]
    pairs = same_comps([comp["core"] for comp in left], {comp_id: comp["core"] for comp_id, comp in before.items()})
    return found | {left[position]["id"]: before[comp_id] for position, comp_id in pairs.items()}


def meta_read(live: dict[str, Any], previous: dict[str, Any] | None, patch: Patch) -> dict[str, Any]:
    """The read of `live`, the live patch's snapshot, against `previous`, the previous patch's or None.

    Against a previous patch, a comp in both snapshots moves when its play rate clearly changed,
    by the rule the trend uses, and a comp only `live` has is new. A comp is in both when its id is,
    or else when its units are nearly another's. Without a previous patch, a comp moves when its
    trend names a direction, and its change is the trend's. The baseline's kind is "patch",
    "trend", or "none" when no comp of `live` has a trend to move by.

    The strongest comps are in the order the page lists them, the rarely played ones last, and
    `rare` names those.
    """
    strongest = sorted(
        (comp for comp in live["comps"] if comp["tier"] in _STRONG),
        key=lambda comp: (comp["share"] < RARE_SHARE, comp["avg_placement"]),
    )
    moves: list[tuple[int, dict[str, Any]]] = []
    new: list[str] = []
    if previous is not None:
        earlier = _earlier(live["comps"], previous["comps"])
        for comp in live["comps"]:
            old = earlier.get(comp["id"])
            if old is None:
                new.append(comp["id"])
                continue
            way = direction(comp["share"], live["boards"], old["share"], previous["boards"])
            moves.append((way, _move(comp["id"], comp["share"], old["share"], comp["avg_placement"], old["avg_placement"])))
        baseline = {"kind": "patch", "label": previous["label"]}
    else:
        for comp in live["comps"]:
            trend = comp["trend"]
            if trend:
                move = _move(comp["id"], trend["recent_share"], trend["earlier_share"], trend["recent_avg"], trend["earlier_avg"])
                moves.append((trend["direction"], move))
        baseline = {"kind": "trend" if moves else "none"}
    by_change = sorted(moves, key=lambda pair: -pair[1]["share_change"])
    return {
        "patch": patch.name,
        "notes": patch.notes or PATCH_NOTES,
        "baseline": baseline,
        "strongest": [comp["id"] for comp in strongest],
        "rare": [comp["id"] for comp in strongest if comp["share"] < RARE_SHARE],
        "risers": [move for way, move in by_change if way > 0][:MOVERS],
        "fallers": [move for way, move in reversed(by_change) if way < 0][:MOVERS],
        "new": new,
    }
