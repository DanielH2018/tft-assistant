"""Measure what the page costs a reader: at first load, and at each thing they do most.

The counts are the same on every run and every machine, so `test_page_speed.py` holds a limit on
each. They are read on the invented set, at one window size:

    steps      how often the blocks of the page's script ran, from Chrome's precise coverage. Work
               that grows with the boards of a selection shows here long before it is felt.
    requests   what the page asked its server for
    kb         the bytes of those answers' bodies
    elements   how many elements the page holds afterwards

The times are for a person to read, since they differ from run to run. This prints both:

    uv run python tests/page_speed.py                                    # the invented set
    uv run python tests/page_speed.py --source http://<serve-host>:8080  # the page of a running server
    uv run python tests/page_speed.py --slow                             # a slow phone: 4x slower, 1.6 Mbit/s

To compare two versions of the page, run it on each.
"""

from __future__ import annotations

import argparse
import statistics
import tempfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from http.server import SimpleHTTPRequestHandler
from pathlib import Path
from unittest import mock

from made_up_set import write_site
from playwright.sync_api import (
    Browser,
    CDPSession,
    Page,
    ViewportSize,
    sync_playwright,
)
from serving import serving

from tft_assistant.edits import Edits
from tft_assistant.serve import server

WINDOW: ViewportSize = {"width": 1440, "height": 900}
PHONE: ViewportSize = {"width": 390, "height": 844}

_TYPE = """(text) => {
    const box = document.querySelector("#filter");
    box.value = text;
    box.dispatchEvent(new Event("input", { bubbles: true }));
}"""


def _click(selector: str) -> Callable[[Page], None]:
    return lambda page: page.evaluate(
        "(selector) => document.querySelector(selector).click()", selector
    )


def _type(text: str) -> Callable[[Page], None]:
    return lambda page: page.evaluate(_TYPE, text)


ACTIONS: dict[str, Callable[[Page], None]] = {
    "open a comp": _click("#comps li:nth-child(3)"),
    "next comp by arrow key": lambda page: page.evaluate(
        "() => document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true, cancelable: true }))"
    ),
    "filter the comps": _type("level 9"),
    "clear the filter": _type(""),
    "open Items": _click("[data-view=items]"),
    "open Tables": _click("[data-view=tables]"),
    "open the augments": _click("[data-tables-kind=augments]"),
    "open Explorer": _click("[data-view=explorer]"),
    "sort the Explorer": _click("[data-explore-sort=avg]"),
    "filter the Explorer": _type("level 9"),
    "clear the Explorer": _type(""),
    "open Planner": _click("[data-view=planner]"),
    "add a unit in Planner": _click("#roster [data-unit]"),
    "back to Comps": _click("[data-view=comps]"),
}
"""What a reader does, in the order it is measured. Each starts where the one before it ended."""


@dataclass
class Cost:
    steps: int
    requests: int
    kb: float
    elements: int
    ms: float
    """Until the page has drawn what the action asked for. The first load's is until the window's icons are in too."""


class _Meter:
    """Counts what a page does between one `cost` and the next."""

    def __init__(self, page: Page, devtools: CDPSession) -> None:
        self._page, self._devtools = page, devtools
        self._requests, self._bytes = 0, 0
        self._open: set[str] = set()
        devtools.on("Network.requestWillBeSent", self._asked)
        devtools.on("Network.loadingFinished", self._answered)
        devtools.on(
            "Network.loadingFailed",
            lambda event: self._open.discard(event["requestId"]),
        )
        devtools.send("Network.enable")
        devtools.send("Profiler.enable")
        devtools.send(
            "Profiler.startPreciseCoverage", {"callCount": True, "detailed": True}
        )

    def _asked(self, event: dict) -> None:
        if event["request"]["url"].startswith("http"):
            self._requests += 1
            self._open.add(event["requestId"])

    def _answered(self, event: dict) -> None:
        if event["requestId"] in self._open:
            self._open.remove(event["requestId"])
            self._bytes += event["encodedDataLength"]

    def _settle(self) -> None:
        """Waits until every request has its answer and the page has asked for nothing more."""
        quiet = 0
        while quiet < 4:
            self._page.wait_for_timeout(50)
            quiet = 0 if self._open else quiet + 1

    def _steps(self) -> int:
        """The runs of the script's blocks since the last call. The page's own modules are `data:` scripts."""
        found = self._devtools.send("Profiler.takePreciseCoverage")["result"]
        return sum(
            block["count"]
            for script in found
            if script["url"].startswith(("data:", "web/"))
            for function in script["functions"]
            for block in function["ranges"]
        )

    def cost(self, act: Callable[[], float]) -> Cost:
        self._requests, self._bytes = 0, 0
        ms = act()
        self._settle()
        elements = self._page.evaluate("() => document.querySelectorAll('*').length")
        return Cost(
            self._steps(), self._requests, round(self._bytes / 1024, 1), elements, ms
        )


def _timed(page: Page, act: Callable[[Page], None]) -> Callable[[], float]:
    def run() -> float:
        start = page.evaluate("() => performance.now()")
        act(page)
        drawn = page.evaluate(
            "() => new Promise((done) => requestAnimationFrame(() => setTimeout(() => done(performance.now()))))"
        )
        return drawn - start

    return run


def measure(browser: Browser, address: str, *, slow: bool = False) -> dict[str, Cost]:
    """What a first load of the page at `address` costs, then each of `ACTIONS`."""
    context = browser.new_context(viewport=PHONE if slow else WINDOW)
    page = context.new_page()
    page.set_default_timeout(120_000)
    devtools = context.new_cdp_session(page)
    meter = _Meter(page, devtools)
    if slow:
        speed = {
            "offline": False,
            "latency": 150,
            "downloadThroughput": 200_000,
            "uploadThroughput": 94_000,
        }
        devtools.send("Network.emulateNetworkConditions", speed)
        devtools.send("Emulation.setCPUThrottlingRate", {"rate": 4})

    def load() -> float:
        page.goto(address)
        page.wait_for_selector("#comps li")
        return page.evaluate(
            "() => performance.getEntriesByType('navigation')[0].loadEventEnd"
        )

    costs = {"first load": meter.cost(load)}
    for name, act in ACTIONS.items():
        costs[name] = meter.cost(_timed(page, act))
    context.close()
    return costs


@contextmanager
def _invented_page() -> Iterator[str]:
    with tempfile.TemporaryDirectory() as scratch:
        folder = Path(scratch)
        write_site(folder / "site", folder)
        with (
            mock.patch.object(SimpleHTTPRequestHandler, "log_message"),
            serving(server(folder / "site", Edits(folder / "edits.db"), 0)) as address,
        ):
            yield address


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--source",
        help="the address of a running `tft serve`; the invented set's page without it",
    )
    parser.add_argument(
        "--slow", action="store_true", help="a slow phone on a slow network"
    )
    parser.add_argument(
        "--runs", type=int, default=3, help="how many runs each time is the median of"
    )
    asked = parser.parse_args()

    def report(address: str) -> None:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            runs = [
                measure(browser, address, slow=asked.slow) for _ in range(asked.runs)
            ]
            browser.close()
        print(
            f"{'':24}{'steps':>12}{'requests':>10}{'kb':>10}{'elements':>10}{'ms':>8}"
        )
        for name, cost in runs[0].items():
            ms = statistics.median(run[name].ms for run in runs)
            print(
                f"{name:24}{cost.steps:>12,}{cost.requests:>10}{cost.kb:>10,.0f}{cost.elements:>10,}{ms:>8.0f}"
            )
        unsteady = [
            name for name in runs[0] if len({run[name].steps for run in runs}) > 1
        ]
        print(f"steps that differed between runs: {', '.join(unsteady) or 'none'}")

    if asked.source:
        report(asked.source)
    else:
        with _invented_page() as address:
            report(address)


if __name__ == "__main__":
    main()
