"""What the page may cost a reader, as counts that are the same on every run: see `page_speed.py`.

A limit is about a quarter above the cost it was set at. When a change goes past one, run
`uv run python tests/page_speed.py` before and after it. Raise the limit when what the change gives a
reader is worth the cost, and lower it when a change makes the page cheaper.
"""

from http.server import SimpleHTTPRequestHandler

from page_speed import ACTIONS, measure

from tft_assistant.edits import Edits
from tft_assistant.serve import server

# Of each action: steps of the script, requests, KB received and elements on the page.
LIMITS = {
    "first load": (210_000, 60, 115, 1_350),
    "open a comp": (115_000, 5, 5, 1_150),
    "next comp by arrow key": (275_000, 6, 5, 1_250),
    "filter the comps": (200_000, 3, 5, 1_150),
    "clear the filter": (170_000, 3, 5, 1_250),
    "open Items": (3_500, 10, 10, 1_050),
    "open Tables": (1_000, 4, 5, 1_000),
    "open the augments": (1_000, 4, 5, 1_000),
    "open Explorer": (65_000, 5, 20, 1_800),
    "sort the Explorer": (6_500, 3, 5, 1_800),
    "filter the Explorer": (105_000, 3, 5, 1_700),
    "clear the Explorer": (6_500, 3, 5, 1_800),
    "open Planner": (4_000, 4, 5, 1_500),
    "add a unit in Planner": (46_000, 3, 5, 1_750),
    "back to Comps": (170_000, 3, 5, 2_350),
}


def test_no_action_costs_a_reader_more_than_its_limit(
    site, browser, running, tmp_path, monkeypatch
):
    monkeypatch.setattr(SimpleHTTPRequestHandler, "log_message", lambda *_: None)
    assert LIMITS.keys() == {"first load", *ACTIONS}

    costs = measure(
        browser, running(server(site.path, Edits(tmp_path / "edits.db"), 0))
    )

    # Every action runs script. An action that ran none was not measured.
    assert all(cost.steps for cost in costs.values())
    over = [
        f"{name}: {found:,} {kind}, limit {limit:,}"
        for name, cost in costs.items()
        for kind, found, limit in zip(
            ("steps", "requests", "KB", "elements"),
            (cost.steps, cost.requests, cost.kb, cost.elements),
            LIMITS[name],
            strict=True,
        )
        if found > limit
    ]
    assert not over, "\n".join(over)
