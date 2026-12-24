"""The meta read: the live patch's strongest comps, and the comps whose play rate moved.

A comp moves against the previous patch: that patch's boards are counted toward the live patch's
comps, by the rule that counts the live patch's own. The comps found on the previous patch play no
part, because a comp whose core changed size would find no partner among them. Through a set's
first patch, and whenever the previous patch has too few boards, a comp moves by its trend
instead: its share of the patch's last days against its share of the days before.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from tft_assistant.context import Played, direction
from tft_assistant.sets import Patch

PATCH_NOTES = "https://teamfighttactics.leagueoflegends.com/en-us/news/tags/patch-notes/"
"""Riot's list of patch notes, which the read links when the calendar names no notes for the patch."""

MOVERS = 5
"""Risers and fallers each list at most this many comps."""

_STRONG = ("S", "A")

RARE_SHARE = 0.01
"""A strong comp on a smaller share of the boards is listed after the others, as rarely played."""

NEW_SHARE = 1 / 400
"""A comp that clearly rose from a smaller share of the previous patch's boards is new. The first
clustering finds no group on a smaller share of its sample."""


@dataclass(frozen=True)
class LastPatch:
    """The previous patch's boards, counted toward the live patch's comps."""

    label: str
    boards: int
    comps: tuple[Played, ...]
    """What each comp of the live snapshot has among them, in the snapshot's order."""


def _move(comp_id: str, share: float, share_before: float, avg: float | None, avg_before: float | None) -> dict[str, Any]:
    return {
        "id": comp_id,
        "share_change": round(share - share_before, 4),
        "avg_change": None if avg is None or avg_before is None else round(avg - avg_before, 3),
    }


def meta_read(live: dict[str, Any], previous: LastPatch | None, patch: Patch) -> dict[str, Any]:
    """The read of `live`, the live patch's snapshot, against `previous`, the previous patch or None.

    Against a previous patch, a comp moves when its play rate clearly changed, by the rule the trend
    uses. One that clearly rose from under `NEW_SHARE` is new, and is not among the risers. Without a
    previous patch, a comp moves when its trend names a direction, and its change is the trend's. The baseline's kind is "patch",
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
        for comp, before in zip(live["comps"], previous.comps, strict=True):
            share = before.boards / previous.boards
            way = direction(comp["share"], live["boards"], share, previous.boards)
            if way > 0 and share < NEW_SHARE:
                new.append(comp["id"])
            else:
                moves.append((way, _move(comp["id"], comp["share"], share, comp["avg_placement"], before.avg_placement)))
        baseline = {"kind": "patch", "label": previous.label}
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
