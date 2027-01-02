"""A site of an invented set, for the tests that drive the page in a browser.

Every unit, trait, item, augment and board here is made up, so the tests need no Riot key and no
network, and hold nothing of a real player. The boards go through the build's own analysis, so
the page reads what `tft build` writes for a real set.

Five comps are planted. Ember, Tide and Grove are played on both patches and carry the figures
most tests read. Storm is on the live patch alone. Mystic is on under 1% of boards, so the comp
list hides it until its switch is on. Ember has short boards too, which all lose.
"""

from __future__ import annotations

import random
import struct
import zlib
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import Any

from tft_assistant import explorer
from tft_assistant.academy import Guide
from tft_assistant.boards import Board, BoardUnit, RiotTrait
from tft_assistant.build import build_site
from tft_assistant.comp_ids import CompIds
from tft_assistant.comps import find_comps
from tft_assistant.icons import mirror
from tft_assistant.snapshot import build_snapshot
from tft_assistant.static_data import Augment, Breakpoint, Item, StaticData, Trait, Unit
from tft_assistant.store import Selection

NOW = datetime(2026, 12, 3, 12, tzinfo=UTC)
LIVE, PREVIOUS = "Patch 99.2", "Patch 99.1"
_SET = 99
_DAYS = 6

_ORIGINS = ("Ember", "Tide", "Grove", "Storm")
_CLASSES = ("Warden", "Archer", "Mystic", "Duelist")

# Name → cost, origin, class. A Warden stands in front.
_ROSTER = {
    "Pip": (1, "Ember", "Archer"),
    "Moss": (1, "Grove", "Warden"),
    "Dew": (1, "Tide", "Mystic"),
    "Spark": (1, "Storm", "Duelist"),
    "Thorn": (1, "Grove", "Duelist"),
    "Brindle": (2, "Grove", "Archer"),
    "Coal": (2, "Ember", "Warden"),
    "Eddy": (2, "Tide", "Warden"),
    "Gale": (2, "Storm", "Archer"),
    "Wisp": (2, "Grove", "Mystic"),
    "Flint": (3, "Ember", "Duelist"),
    "Kelp": (3, "Tide", "Duelist"),
    "Bolt": (3, "Storm", "Mystic"),
    "Bough": (3, "Grove", "Warden"),
    "Nix (Ember)": (3, "Ember", "Archer"),
    "Nix (Tide)": (3, "Tide", "Archer"),
    "Cinder": (4, "Ember", "Archer"),
    "Riptide": (4, "Tide", "Mystic"),
    "Tempest": (4, "Storm", "Duelist"),
    "Bulwark": (4, "Grove", "Warden"),
    "Reef": (4, "Tide", "Warden"),
    "Phoenix": (5, "Ember", "Mystic"),
    "Leviathan": (5, "Tide", "Warden"),
    "Monsoon": (5, "Storm", "Archer"),
    "Elder": (5, "Grove", "Mystic"),
}

# Id → name. The page orders components by how their ids end.
_COMPONENTS = {
    "BFSword": "Blade",
    "RecurveBow": "Bow",
    "ChainVest": "Vest",
    "NegatronCloak": "Cloak",
    "NeedlesslyLargeRod": "Rod",
    "TearOfTheGoddess": "Tear",
    "GiantsBelt": "Belt",
    "SparringGloves": "Gloves",
    "Spatula": "Ladle",
}
_DEFENSIVE = {"ChainVest", "NegatronCloak", "GiantsBelt"}
_CRAFTABLES = {
    "Longshot": ("RecurveBow", "RecurveBow"),
    "Keen Edge": ("BFSword", "SparringGloves"),
    "Hunter's Fang": ("BFSword", "RecurveBow"),
    "Night Blade": ("BFSword", "ChainVest"),
    "Star Staff": ("NeedlesslyLargeRod", "NeedlesslyLargeRod"),
    "Wellspring": ("TearOfTheGoddess", "TearOfTheGoddess"),
    "Hex Orb": ("NeedlesslyLargeRod", "TearOfTheGoddess"),
    "Stone Plate": ("ChainVest", "NegatronCloak"),
    "Bramble Coat": ("ChainVest", "ChainVest"),
    "Heartwood": ("GiantsBelt", "GiantsBelt"),
    # No board holds it, so the recipe grid shows an item that no comp builds.
    "Frost Rod": ("NeedlesslyLargeRod", "GiantsBelt"),
}

_ATTACK = {"Longshot": 0.8, "Keen Edge": 0.7, "Hunter's Fang": 0.6, "Night Blade": 0.2}
_MAGIC = {"Star Staff": 0.8, "Wellspring": 0.7, "Hex Orb": 0.6}
_ARMOUR = {"Stone Plate": 0.8, "Bramble Coat": 0.7, "Heartwood": 0.6}
_HOLDS = {"Archer": _ATTACK, "Duelist": _ATTACK, "Mystic": _MAGIC, "Warden": _ARMOUR}


@dataclass(frozen=True)
class _Plan:
    """How one planted comp is played: `flex` is each slot's options with the share of boards on each."""

    core: tuple[str, ...]
    carries: tuple[str, ...]
    tank: str
    flex: tuple[dict[str, float], ...]
    levels: dict[int, float]
    place: float
    three_star: str | None = None
    extras: dict[str, tuple[str, float]] = field(default_factory=dict)


_PLANS = {
    "Ember": _Plan(
        ("Cinder", "Nix (Ember)", "Flint", "Coal", "Pip"),
        ("Cinder", "Nix (Ember)"),
        "Coal",
        (
            {"Moss": 0.55, "Phoenix": 0.4},
            {"Bulwark": 0.45},
            {"Reef": 0.35},
            {"Gale": 0.3},
        ),
        {7: 0.2, 8: 0.6, 9: 0.2},
        3.8,
        extras={"Ember Emblem": ("Gale", 0.12), "Sunken Idol": ("Cinder", 0.08)},
    ),
    "Tide": _Plan(
        ("Riptide", "Reef", "Kelp", "Eddy", "Dew"),
        ("Riptide",),
        "Reef",
        ({"Nix (Tide)": 0.5}, {"Leviathan": 0.4}, {"Bolt": 0.35, "Wisp": 0.5}),
        {8: 0.7, 9: 0.3},
        4.2,
        extras={
            "Tide Emblem": ("Bolt", 0.12),
            "Radiant Star Staff": ("Riptide", 0.15),
            "Crown": ("Reef", 0.12),
        },
    ),
    "Grove": _Plan(
        ("Bough", "Brindle", "Wisp", "Moss", "Thorn"),
        ("Brindle",),
        "Bough",
        ({"Bulwark": 0.5}, {"Elder": 0.3, "Gale": 0.5}, {"Pip": 0.4}),
        {7: 0.7, 8: 0.3},
        4.5,
        three_star="Brindle",
    ),
    "Storm": _Plan(
        ("Monsoon", "Tempest", "Bolt", "Gale", "Spark"),
        ("Monsoon", "Tempest"),
        "Leviathan",
        ({"Leviathan": 0.9}, {"Kelp": 0.5}, {"Flint": 0.4}, {"Eddy": 0.5}),
        {8: 0.4, 9: 0.6},
        5.2,
    ),
    "Mystic": _Plan(
        ("Elder", "Phoenix", "Leviathan", "Bolt", "Wisp", "Dew", "Bulwark"),
        ("Elder",),
        "Leviathan",
        ({"Reef": 0.5},),
        {9: 1.0},
        2.0,
    ),
}

# How many of a patch's boards play each comp, on its first days and on its last.
_LIVE_BOARDS = {
    "Ember": (380, 620),
    "Tide": (520, 300),
    "Grove": (260, 250),
    "Storm": (100, 100),
    "Mystic": (8, 8),
}
_PREVIOUS_BOARDS = {"Ember": (200, 200), "Tide": (240, 240), "Grove": (110, 110)}
_NOISE = 60
_SHORT_EMBER = 40


def static_data() -> StaticData:
    """The invented set, with every picture at an address `site` answers itself."""

    def icon(kind: str, name: str) -> str:
        return f"http://pictures.invalid/{kind}/{name}.png"

    tiers = lambda *counts: tuple(
        Breakpoint(count, count, at + 1) for at, count in enumerate(counts)
    )
    items = {
        name: Item(name, _COMPONENTS[name], (), None, None, True, icon("item", name))
        for name in _COMPONENTS
    } | {
        name: Item(
            name,
            name,
            recipe,
            None,
            None,
            False,
            icon("item", name),
            is_defensive=bool(set(recipe) & _DEFENSIVE)
            and not set(recipe) & {"BFSword", "NeedlesslyLargeRod"},
            description=f"{name} helps its holder.",
            stats="+150 Health" if set(recipe) & _DEFENSIVE else "+10% Attack Speed",
        )
        for name, recipe in _CRAFTABLES.items()
    }
    items["Ember Emblem"] = Item(
        "Ember Emblem",
        "Ember Emblem",
        ("BFSword", "Spatula"),
        "Ember",
        None,
        False,
        icon("item", "Ember Emblem"),
    )
    items["Tide Emblem"] = Item(
        "Tide Emblem",
        "Tide Emblem",
        (),
        "Tide",
        None,
        False,
        icon("item", "Tide Emblem"),
    )
    items["Sunken Idol"] = Item(
        "Sunken Idol",
        "Sunken Idol",
        (),
        None,
        None,
        False,
        icon("item", "Sunken Idol"),
        is_artifact=True,
    )
    items["Radiant Star Staff"] = Item(
        "Radiant Star Staff",
        "Radiant Star Staff",
        (),
        None,
        "Star Staff",
        False,
        icon("item", "Radiant Star Staff"),
    )
    items["Crown"] = Item(
        "Crown",
        "Crown",
        ("Spatula", "Spatula"),
        None,
        None,
        False,
        icon("item", "Crown"),
    )
    return StaticData(
        units={
            name: Unit(
                name,
                name,
                cost,
                (origin, group),
                1.0 if group == "Warden" else 2.0 if group == "Duelist" else 4.0,
                None,
                icon("unit", name),
                number,
                f"{name}'s ability\nDeals damage.",
            )
            for number, (name, (cost, origin, group)) in enumerate(
                _ROSTER.items(), start=1
            )
        }
        | {"Dummy": Unit("Dummy", "Training Dummy", 0, (), 0.0, None)},
        traits={
            name: Trait(
                name,
                name,
                tiers(2, 4, 6),
                icon("trait", name),
                f"{name} units fight better together.",
                ("(2) a little", "(4) more", "(6) most"),
                name in _ORIGINS,
            )
            for name in (*_ORIGINS, *_CLASSES)
        },
        items=items,
        mutator="MadeUpSet99",
        augments={
            "Kindling": Augment(
                "Kindling",
                "Kindling",
                "Ember units start with more Attack Damage.",
                icon("augment", "Kindling"),
                1,
                ("Ember",),
                (1,),
            ),
            "High Water": Augment(
                "High Water",
                "High Water",
                "Tide units heal.",
                icon("augment", "High Water"),
                2,
                ("Tide",),
                (1, 2),
            ),
            "Kelp Reef": Augment(
                "Kelp Reef",
                "Kelp Reef",
                "Gain 20 gold.",
                icon("augment", "Kelp Reef"),
                2,
                (),
                (2, 3),
            ),
            "Second Dawn": Augment(
                "Second Dawn", "Second Dawn", "Revive once.", None, 3, (), (3,)
            ),
            "Odd Relic": Augment("Odd Relic", "Odd Relic", "", None, None),
        },
    )


TABLES = [
    {
        "slug": "shop-odds",
        "title": "Shop Odds",
        "group": "game",
        "patch": "99.2",
        "columns": ["Level", "1-cost", "2-cost"],
        "rows": [["1", "100%", "0%"], ["2", "70%", "30%"]],
    },
    {
        "slug": "augment-odds",
        "title": "Augment Odds",
        "group": "game",
        "patch": "99.2",
        "columns": ["1st", "2nd", "Chance"],
        "rows": [
            ["60% Silver", "40% Gold", "24%"],
            ["5% Prismatic", "50% Gold", "2.5%"],
        ],
    },
    {
        "slug": "ember-coals",
        "title": "Ember Coals",
        "group": "traits",
        "patch": "99.2",
        "columns": ["", "Worth in gold", "Reward"],
        "rows": [
            [
                {"text": "10 Coals", "note": "Coal level 1"},
                "6",
                {
                    "rewards": [
                        {"chance": "25%", "things": ["2x Longshot", "4 gold"]},
                        {"chance": "75%", "things": ["2-star Cinder"]},
                    ]
                },
            ]
        ],
    },
]
"""TFT Academy's tables, as a build reads them."""

GUIDE = Guide(
    "Ember",
    "ember",
    "S",
    "Cinder",
    frozenset(("Cinder", "Nix (Ember)", "Flint", "Coal", "Pip", "Moss")),
    ("Kindling", "Kelp Reef"),
    ("ECON", "COMBAT"),
    "Hold Pip early.",
    (("Stage 2", "Lose on purpose."), ("Stage 3", "Roll at the second carousel.")),
)


def _traits_of(units: Sequence[BoardUnit]) -> dict[str, RiotTrait]:
    """Riot's own tally for a board."""
    counts = Counter(
        trait
        for unit in {unit.character_id for unit in units}
        if unit in _ROSTER
        for trait in _ROSTER[unit][1:]
    )
    return {
        trait: RiotTrait(count, sum(count >= at for at in (2, 4, 6)), 3)
        for trait, count in counts.items()
    }


class _Dealer:
    """Deals boards, the same ones on every run."""

    def __init__(self, seed: int) -> None:
        self._random = random.Random(seed)
        self._dealt = 0

    def _board(
        self, units: Sequence[BoardUnit], level: int, place: float, played: datetime
    ) -> Board:
        self._dealt += 1
        placement = min(8, max(1, round(self._random.gauss(place, 1.7))))
        return Board(
            f"MADE_{self._dealt}",
            placement,
            level,
            30,
            tuple(units),
            _traits_of(units),
            int(played.timestamp() * 1000),
        )

    def _items(self, unit: str, chance: float = 1.0) -> list[str]:
        if self._random.random() > chance:
            return []
        return [
            item
            for item, share in _HOLDS[_ROSTER[unit][2]].items()
            if self._random.random() < share
        ][:3]

    def comp(self, plan: _Plan, played: datetime) -> Board:
        level = self._random.choices(list(plan.levels), list(plan.levels.values()))[0]
        names = list(plan.core)
        for slot in plan.flex:
            drawn = self._random.random()
            for unit, share in slot.items():
                if drawn < share:
                    names.append(unit)
                    break
                drawn -= share
        others = [unit for unit in _ROSTER if unit not in names]
        names += self._random.sample(others, max(0, 7 - len(names)))
        held = {unit: self._items(unit) for unit in (*plan.carries, plan.tank)}
        held |= {unit: self._items(unit, 0.25) for unit in names if unit not in held}
        for item, (holder, share) in plan.extras.items():
            if holder in names and self._random.random() < share / max(
                (slot[holder] for slot in plan.flex if holder in slot), default=1.0
            ):
                held[holder] = [
                    item,
                    *[other for other in held[holder] if not item.endswith(other)],
                ][:3]
        units = [
            BoardUnit(
                unit, 3 if unit == plan.three_star else 2, tuple(held.get(unit, ()))
            )
            for unit in names
        ]
        # A carry without the first item of its kind places worse, so that item reads as critical.
        first = next(iter(_HOLDS[_ROSTER[plan.carries[0]][2]]))
        lacking = 0.0 if any(first in item for item in held[plan.carries[0]]) else 1.0
        return self._board(
            units,
            level,
            plan.place + lacking - 0.6 * (level - min(plan.levels)),
            played,
        )

    def noise(self, played: datetime) -> Board:
        names = self._random.sample(list(_ROSTER), 8)
        return self._board(
            [BoardUnit(unit, 1, ()) for unit in names] + [BoardUnit("Dummy", 1, ())],
            8,
            6.0,
            played,
        )

    def short(self, plan: _Plan, played: datetime) -> Board:
        """The board of a player who lost with the comp's core and nothing else."""
        return self._board(
            [BoardUnit(unit, 2, ()) for unit in plan.core], 6, 9.0, played
        )

    def patch(self, counts: dict[str, tuple[int, int]], ends: datetime) -> list[Board]:
        """A patch's boards over `_DAYS` days, each comp with the boards of its first half and of its last."""
        half = timedelta(days=_DAYS / 2)

        def when(late: int) -> datetime:
            return ends - half * (1 - late) - half * self._random.random()

        dealt = [
            self.comp(_PLANS[name], when(late))
            for name, halves in counts.items()
            for late in (0, 1)
            for _ in range(halves[late])
        ]
        return dealt + [self.noise(when(at % 2)) for at in range(_NOISE)]


def _swatch(url: str) -> bytes:
    """A picture of one colour that depends on its address, as a PNG."""

    def chunk(kind: bytes, body: bytes) -> bytes:
        return (
            struct.pack(">I", len(body))
            + kind
            + body
            + struct.pack(">I", zlib.crc32(kind + body))
        )

    size = 32
    pixels = (b"\0" + sha256(url.encode()).digest()[:3] * size) * size
    header = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(pixels))
        + chunk(b"IEND", b"")
    )


@dataclass(frozen=True)
class Site:
    """The built page's directory, with what it was built from: the live patch first."""

    path: Path
    snapshots: list[dict[str, Any]]
    boards: list[list[Board]]


def write_site(out: Path, scratch: Path) -> Site:
    """Build the invented set's page under `out`."""
    static = static_data()
    dealer = _Dealer(seed=99)
    snapshots, dealt, ids = [], [], CompIds(scratch / "comp-ids.json")
    for label, counts, ends in (
        (LIVE, _LIVE_BOARDS, NOW),
        (PREVIOUS, _PREVIOUS_BOARDS, NOW - timedelta(days=_DAYS)),
    ):
        boards = dealer.patch(counts, ends)
        if label == LIVE:
            # Dealt by a dealer of its own, so the boards above and the other patch stay as they were.
            losing = _Dealer(seed=7)
            boards += [
                losing.short(
                    _PLANS["Ember"],
                    ends - timedelta(days=_DAYS * (at + 0.5) / _SHORT_EMBER),
                )
                for at in range(_SHORT_EMBER)
            ]
        dealt.append(boards)
        snapshot = build_snapshot(
            label,
            Selection(_SET, 1100, since=ends - timedelta(days=_DAYS)),
            boards,
            find_comps(boards, static),
            static,
            built_at=NOW,
            newest_match=ends - timedelta(hours=2),
            ids=ids,
            patch=label,
            floors={"kr": "diamond I"},
            guides=[GUIDE],
        )
        snapshots.append(
            snapshot | explorer.write(boards, snapshot, out) | {"tables": TABLES}
        )
    mirror(snapshots, out, fetch=_swatch, cache=scratch / "pictures")
    build_site(snapshots, out)
    return Site(out, snapshots, dealt)
