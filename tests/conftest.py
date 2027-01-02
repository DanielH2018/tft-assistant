"""Boards with two planted comps for the tests that run the real clustering, and the page in a browser."""

import atexit
import os
import random
import shutil
import socket
import tempfile
from contextlib import ExitStack
from dataclasses import dataclass
from functools import partial
from http.server import SimpleHTTPRequestHandler

import pytest
from made_up_set import NOW, Site, write_site
from playwright.sync_api import Locator, Page, expect
from serving import serving

# Read as the modules below load, so no test reads or writes the store and the cache of this machine.
os.environ["TFT_STATE_DIR"] = tempfile.mkdtemp(prefix="tft-tests-")

from tft_assistant.boards import Board, BoardUnit, RiotTrait
from tft_assistant.edits import Edits
from tft_assistant.serve import server
from tft_assistant.static_data import Augment, Breakpoint, Item, StaticData, Trait, Unit

A_CORE = [f"A{n}" for n in range(1, 7)]
B_CORE = [f"B{n}" for n in range(1, 9)]
B_CARRIES = ["B1", "B3"]
FILLERS = [f"F{n}" for n in range(60)]

# A busy machine can take more than the default 5 seconds to draw the page. A test that passes never waits for it.
expect.set_options(timeout=10_000)

atexit.register(shutil.rmtree, os.environ["TFT_STATE_DIR"])


@pytest.fixture(autouse=True)
def asked_hosts(monkeypatch):
    """Fails a test that asks for a host other than this machine, and keeps the request from leaving."""
    asked = []
    resolve = socket.getaddrinfo

    def only_this_machine(host, *args, **kwargs):
        if host in ("127.0.0.1", "127.0.0.2", "localhost", "", None):
            return resolve(host, *args, **kwargs)
        asked.append(host)
        raise socket.gaierror(f"a test asked for {host}")

    monkeypatch.setattr(socket, "getaddrinfo", only_this_machine)
    yield
    assert asked == []


@pytest.fixture(scope="session")
def planted_static():
    return StaticData(
        units={
            name: Unit(
                name, name, 2, ("T",), 1.0, None, f"https://icons.test/{name}.png"
            )
            for name in [*A_CORE, *B_CORE, *FILLERS, "X1", "X2", "Y1", "Y2", "Z1", "Z2"]
        }
        | {
            name: Unit(
                name, name, 2, ("T", "T_C"), 1.0, None, f"https://icons.test/{name}.png"
            )
            for name in B_CARRIES
        }
        | {"Dummy": Unit("Dummy", "Target Dummy", 8, (), 0.0, None)},
        traits={
            "T": Trait("T", "Trait", (Breakpoint(2, 3, 1), Breakpoint(4, 25000, 3))),
            "T_A": Trait("T_A", "Alpha", ()),
            "T_B": Trait("T_B", "Beta", ()),
            "T_C": Trait("T_C", "Hunter", ()),
        },
        items={
            "Edge": Item("Edge", "Edge", ("Sword", "Glove"), None, None, False),
            "Whisper": Item("Whisper", "Whisper", ("Bow", "Glove"), None, None, False),
            "Plate": Item("Plate", "Plate", (), None, None, False),
            "Sword": Item("Sword", "Sword", (), None, None, True),
            "Stone": Item(
                "Stone", "Stone", ("Vest", "Vest"), None, None, False, is_defensive=True
            ),
            "Cape": Item(
                "Cape", "Cape", ("Vest", "Belt"), None, None, False, is_defensive=True
            ),
        },
        augments={
            "Hunt": Augment(
                "Hunt", "The Hunt", "Gain 4 gold.", None, 1, ("T", "T_Unplayed"), (2, 3)
            )
        },
    )


def _board(
    units,
    placement,
    *,
    carry,
    items,
    trait="T_A",
    level=9,
    three_star=None,
    others=None,
    carry_trait=None,
):
    builds = {carry: items, **(others or {})}
    shared = {carry_trait: RiotTrait(2, 1, 3)} if carry_trait else {}
    return Board(
        "NA1_1",
        placement,
        level,
        34,
        tuple(
            BoardUnit(unit, 3 if unit == three_star else 2, tuple(builds.get(unit, ())))
            for unit in units
        ),
        {
            trait: RiotTrait(6, 2, 3),
            "T_Unique": RiotTrait(1, 1, 1),
            "T_Inactive": RiotTrait(1, 0, 3),
            **shared,
        },
    )


@pytest.fixture(scope="session")
def planted_boards():
    """Comp A in two variants, comp B (80 boards), 20 boards of noise and 10 short boards.

    Comp A's 60 level-8 boards hold X1 and X2 and place 2nd on average: 10 place 1st, 10 place 3rd
    and 40 place 2nd. Its 40 level-9 boards hold Y1 and Y2 and place 6th. Comp B itemises a carry (B1), a second carry (B3) and a tank (B2), and its two
    carries share a trait the comp has active (T_C). Half its boards hold Z1 and half hold Z2, as
    often together as chance would have it.
    """
    rng = random.Random(7)
    filler = lambda: rng.choice(FILLERS)
    x_variant = partial(
        _board,
        carry="A1",
        items=["Edge", "Whisper", "Sword"],
        three_star="A2",
        level=8,
    )
    y_variant = partial(_board, carry="A1", items=["Edge", "Plate", "Sword"], level=9)
    comp_b = partial(
        _board,
        carry="B1",
        items=["Edge", "Whisper", "Plate"],
        others={"B3": ["Edge", "Whisper"], "B2": ["Stone", "Cape", "Plate"]},
        trait="T_B",
        carry_trait="T_C",
    )
    return (
        [
            x_variant(
                [*A_CORE, "X1", "X2", filler(), "Dummy"],
                1 if n < 10 else 3 if n < 20 else 2,
            )
            for n in range(60)
        ]
        + [y_variant([*A_CORE, "Y1", "Y2", filler()], 6) for _ in range(40)]
        + [
            comp_b(
                [
                    *B_CORE,
                    *(["Z1"] if n < 40 else []),
                    *(["Z2"] if 20 <= n < 60 else []),
                ],
                4,
            )
            for n in range(80)
        ]
        + [_board(rng.sample(FILLERS, 9), 8, carry=None, items=[]) for _ in range(20)]
        + [_board(A_CORE[:5], 8, carry=None, items=[]) for _ in range(10)]
    )


@pytest.fixture(scope="session")
def site(tmp_path_factory) -> Site:
    """The invented set's built page."""
    return write_site(
        tmp_path_factory.mktemp("site"), tmp_path_factory.mktemp("scratch")
    )


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    return {**browser_context_args, "viewport": {"width": 1920, "height": 1080}}


@pytest.fixture
def running():
    """Runs servers in the background until the test ends, and gives each one's address."""
    with ExitStack() as made:
        yield lambda one: made.enter_context(serving(one))


_COUNT_SAVES = """
const { fetch } = window;
window.saving = 0;
window.heldBack = 0;
window.fetch = async (...asked) => {
    const save = Number(String(asked[0]).startsWith("api/edits"));
    window.saving += save;
    try {
        if (window.heldBack) await new Promise((done) => setTimeout(done, window.heldBack));
        return await fetch(...asked);
    } finally {
        window.saving -= save;
    }
};
const { json } = Response.prototype;
Response.prototype.json = async function () {
    const save = Number(this.url.includes("/api/edits/"));
    window.saving += save;
    try {
        return await json.call(this);
    } finally {
        window.saving -= save;
    }
};
"""
"""Counts the saves the page waits on, and can hold its requests back. A page sends a waiting save
as soon as the one before it is answered, or as soon as it has read the edits after a failed one, so
the count takes in every request for the edits until its body is read, and reads 0 only when no save
is left."""


@dataclass(frozen=True)
class App:
    """The page of the invented set, open in a browser on a server that keeps its edits."""

    page: Page
    site: Site
    address: str

    @property
    def live(self) -> dict:
        return self.site.snapshots[0]

    @property
    def detail(self) -> Locator:
        return self.page.locator("#detail")

    @property
    def rows(self) -> Locator:
        """The comp list's rows, subcomps left out."""
        return self.page.locator("#comps li:not(.sub)")

    def comp(self, name: str) -> dict:
        return next(comp for comp in self.live["comps"] if comp["name"] == name)

    def section(self, title: str) -> Locator:
        return self.detail.locator(f'section[data-section="{title}"]')

    def fold(self, title: str) -> None:
        """Clicks a section's heading at its first letter: the middle of a short one is its "i"."""
        self.section(title).locator("h2").click(position={"x": 5, "y": 5})

    def tab(self, name: str) -> None:
        self.page.locator("#tabs").get_by_text(name, exact=True).click()

    def slow_network(self) -> None:
        """Holds back every request the page makes from here on, so a quick reader acts before the answers."""
        self.page.evaluate("() => (window.heldBack = 600)")

    def settle(self) -> None:
        """Waits until the page has an answer to every save."""
        self.page.wait_for_function("() => !window.saving")

    def load(self) -> None:
        """Loads the page, or loads it again after its saves, and waits until it has drawn the edits."""
        if self.page.url.startswith(self.address):
            self.settle()
        with self.page.expect_response("**/api/edits/*"):
            self.page.goto(self.address)
        self.settle()

    def edit_elsewhere(self, comp: str, /, **fields: str) -> None:
        """Saves fields of a comp's edit as a page open on another device does."""
        held = self.stored(comp)
        sent = {
            field: {"text": text, "seen": [held.get(field, "")]}
            for field, text in fields.items()
        }
        assert self.page.request.put(
            f"{self.address}/api/edits/99/{self.comp(comp)['id']}", data=sent
        ).ok

    def stored(self, name: str) -> dict:
        """What the server holds of a comp's edit."""
        return (
            self.page.request.get(f"{self.address}/api/edits/99")
            .json()
            .get(self.comp(name)["id"], {})
        )

    def open_comp(self, name: str) -> None:
        self.rows.filter(has_text=name).click()
        expect(self.detail.locator("h1")).to_contain_text(name)


@pytest.fixture
def app(site, page, running, tmp_path, monkeypatch):
    """The page at its Comps tab, on a comp whose name can be edited.

    The test fails when the script throws, or when the page asks for anything outside its server.
    """
    monkeypatch.setattr(SimpleHTTPRequestHandler, "log_message", lambda *_: None)
    address = running(server(site.path, Edits(tmp_path / "edits.db"), 0))
    faults = []
    page.on("pageerror", lambda error: faults.append(f"the script threw: {error}"))
    page.on(
        "request",
        lambda sent: (
            sent.url.startswith((address, "data:"))
            or faults.append(f"the page asked for {sent.url}")
        ),
    )
    page.clock.set_fixed_time(NOW)
    page.add_init_script(_COUNT_SAVES)
    opened = App(page, site, address)
    opened.load()
    expect(page.locator("#comp-name")).to_be_attached()
    yield opened
    assert faults == []
