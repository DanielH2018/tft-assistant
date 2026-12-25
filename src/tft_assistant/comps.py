"""Derive comps from final boards: a core of units, and the flex packages played around it.

Finding the comps and counting them are two steps. The full boards find them: density clustering
runs on a sample of the boards with `MIN_UNITS` recognised units or more. Every full board is then assigned
to the nearest comp it resembles closely enough, so the clustering's own "noise" label does not
decide how many boards count. A second clustering, of the full boards that resemble none of those
comps, finds the comps the first one left inside a larger neighbour. What a comp is, from its core
to its subcomps, is read from its full boards.

Every board then counts. A short board joins the nearest comp by the same rule, so a comp's
placement, its rates and its trend hold the short boards too, and most of those lose.
A board that resembles no comp stays unclassified, and that share is the health check on the method.

A report counts another selection's boards by the same rule (`CompReport.count`), so a comp is
compared with an earlier patch without looking for the comps of that patch.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import combinations

import numpy as np
from sklearn.cluster import HDBSCAN

from tft_assistant.boards import Board
from tft_assistant.comp_detail import (
    CompTrait,
    ItemPick,
    KeyUnit,
    LevelUp,
    SpareComponent,
    SpecialItem,
    Tempo,
    carry_trait,
    components_to_take,
    item_priority,
    itemised_units,
    key_units,
    level_ups,
    main_trait,
    spare_components,
    special_items,
    tempo,
    typical_traits,
)
from tft_assistant.context import Context, Played, Trend
from tft_assistant.static_data import StaticData

MIN_UNITS = 7
"""A board with this many distinct units that `recognised_by` counts is full, and the full boards
say what a comp is. Most of the others lose: they say how a comp does, not what it is.
"""

MIN_CORE = 3
"""A group of boards that share fewer units than this is not a comp, unless it is a common pair."""

PAIR_CORE = 2
PAIR_SHARE = 0.004
"""A group that shares only two units is a comp when it holds this share of the full boards: two units
that many boards are built around, with no third unit they agree on."""

_PARTS = 5

_SECOND_PASS = 500
"""Fewer unplaced boards than this get no second clustering: it would find noise."""

_FIT_SAMPLE = 15_000
_PACKAGE_FLOOR = 0.10
_PACKAGE_LINK = 0.60
_SLOT_EXPECTED = 10
_SLOT_LIFT = 0.30
_SUBCOMP_FLOOR = 0.03
_SUBCOMP_BOARDS = 10
_SUBCOMPS_SHOWN = 6


@dataclass(frozen=True)
class FlexPackage:
    """Non-core units that are played together, with how the comp does when it holds them."""

    units: tuple[str, ...]
    share: float
    avg_placement: float
    top4: float
    win_rate: float


@dataclass(frozen=True)
class Subcomp:
    """The units that fill a comp's board beside its core, with how the comp does when it holds them all."""

    units: tuple[str, ...]
    share: float
    avg_placement: float
    top4: float
    win_rate: float


@dataclass(frozen=True)
class FlexSlot:
    """Flex packages that take each other's place: a board of the comp holds one of them, rarely two.

    The options run from the cheapest to the costliest, so an option is what the ones before it
    are played until. A package nothing replaces is a slot of one option.
    """

    options: tuple[FlexPackage, ...]


@dataclass(frozen=True)
class Identity:
    """What a comp is named from."""

    core: tuple[str, ...]
    carries: tuple[str, ...]
    main_trait: str | None
    carry_trait: str | None
    """A trait the carry and the second carry share, which names the comp when its main trait cannot."""


@dataclass(frozen=True)
class Comp(Identity):
    boards: int
    """How many boards play it, short ones too. The four figures after it are over these boards."""
    share: float
    avg_placement: float
    top4: float
    win_rate: float
    """The share of its boards that place first."""
    full_boards: int
    """How many of its boards are full. Every field that says what the comp is reads these alone."""
    full_avg: float
    """The average placement of its full boards, which the placements in those fields compare with."""
    flex: tuple[FlexSlot, ...]
    """The flex slots, the one whose commonest option is played most first."""
    traits: tuple[CompTrait, ...]
    tempo: Tempo
    item_priority: tuple[ItemPick, ...]
    take: tuple[str, ...]
    """The components to take first, from the item priority."""
    spare: tuple[SpareComponent, ...]
    """The components the comp wants least, with where its boards put them."""
    specials: tuple[SpecialItem, ...]
    """The emblems and artifacts its boards hold, with the units each brings in and pushes out."""
    level_ups: tuple[LevelUp, ...]
    key_units: tuple[KeyUnit, ...]
    parts: tuple[Identity, ...] = ()
    """The identity each of `_PARTS` equal parts of its boards gives it alone. A figure close to a limit differs between them."""
    subcomps: tuple[Subcomp, ...] = ()
    """The commonest ways its boards fill the places its core leaves, most played first."""
    avg_adjusted: float = 0.0
    """The average placement of all its boards among boards that ended at the same levels."""
    trend: Trend | None = None


@dataclass(frozen=True)
class _Centres:
    """The centre of each group of boards, how alike a board must be to it, and the group each comp is."""

    centroids: list[np.ndarray]
    floors: list[float]
    of_comps: tuple[int, ...]
    static: StaticData


@dataclass(frozen=True)
class CompReport:
    comps: tuple[Comp, ...]
    """The comp with the most full boards first. The ids are given in this order."""
    boards: int
    """Every board, short ones too."""
    unclassified: float
    centres: _Centres | None = None

    def count(self, boards: Sequence[Board]) -> tuple[Played, ...]:
        """What each comp of `comps` has among other boards, each placed as this report's own boards were."""
        if self.centres is None:
            return ()
        vectors = _vectors(boards, _columns(self.centres.static), self.centres.static)
        members = _members(boards, vectors, self.centres.centroids, self.centres.floors)
        placed = [[board.placement for board in members[at]] for at in self.centres.of_comps]
        return tuple(Played(len(places), sum(places) / len(places) if places else None) for places in placed)


def recognised_by(units: Iterable[str], static: StaticData) -> set[str]:
    """The units among `units` that a comp is recognised by: the ones a trait was read for.

    A unit without one is shown in its comp, and counts neither toward the units a board or a comp
    needs nor in the comp's id. The reader's notes are keyed by that id, so it must hold whether or
    not the page shows such a unit.
    """
    return {unit for unit in units if unit in static.units and static.units[unit].traits}


def _unit_ids(board: Board, static: StaticData) -> set[str]:
    return static.playable(unit.character_id for unit in board.units)


def _columns(static: StaticData) -> dict[str, int]:
    """The column of each unit in a board's row."""
    # Every unit has a column, a traitless one too. Without those columns the boards group another way:
    # a replay of a live page on 2026-12-23 kept 49 of its 55 comp ids in place of 52.
    return {unit: index for index, unit in enumerate(sorted(static.units))}


def _vectors(boards: Sequence[Board], columns: dict[str, int], static: StaticData) -> np.ndarray:
    """One unit-length row per board. A costly unit or an itemised unit weighs more than a filler.

    A board that holds no unit of `columns` is a row of zeros, which is like no comp.
    """
    rows = np.zeros((len(boards), len(columns)), dtype=np.float32)
    for row, board in zip(rows, boards):
        for unit in board.units:
            column = columns.get(unit.character_id)
            if column is not None:
                weight = (1 + 0.25 * min(static.units[unit.character_id].cost, 5)) * (1 + 0.5 * len(unit.items))
                row[column] = max(row[column], weight)
    lengths = np.linalg.norm(rows, axis=1, keepdims=True)
    return rows / np.where(lengths, lengths, 1)


def _centroid(rows: np.ndarray) -> np.ndarray:
    centroid = rows.mean(axis=0)
    return centroid / np.linalg.norm(centroid)


def _merge_variants(sample: np.ndarray, labels: np.ndarray, likeness: float) -> np.ndarray:
    """Relabel, in place, clusters whose centroids are alike: two variants of a comp are one comp.

    Density clustering separates a comp's variants when each is dense by itself. Merging them
    here is what lets a variant show as a flex package of its comp.
    """
    while True:
        found = sorted(set(labels) - {-1})
        centroids = np.array([_centroid(sample[labels == label]) for label in found])
        alike = centroids @ centroids.T
        np.fill_diagonal(alike, 0.0)
        if len(found) < 2 or alike.max() < likeness:
            return labels
        first, second = np.unravel_index(alike.argmax(), alike.shape)
        labels[labels == found[second]] = found[first]


def _dense(sample: np.ndarray, min_cluster: int, merge_likeness: float, fit_likeness: float) -> tuple[list[np.ndarray], list[float]]:
    """The centre of each dense group of a sample, and how alike a board must be to it to belong."""
    if len(sample) < min_cluster:
        return [], []
    labels = HDBSCAN(min_cluster_size=min_cluster, min_samples=5, cluster_selection_method="leaf", copy=True).fit_predict(sample)
    centroids, floors = [], []
    for label in sorted(set(_merge_variants(sample, labels, merge_likeness)) - {-1}):
        cluster = sample[labels == label]
        centroid = _centroid(cluster)
        centroids.append(centroid)
        floors.append(min(float(np.percentile(cluster @ centroid, 5)), fit_likeness))
    return centroids, floors


def _placed(vectors: np.ndarray, centroids: list[np.ndarray], floors: list[float]) -> tuple[np.ndarray, np.ndarray]:
    """For each board, the nearest centre and whether the board is alike enough to belong to it."""
    likeness = vectors @ np.array(centroids).T
    nearest = likeness.argmax(axis=1)
    return nearest, likeness[np.arange(len(vectors)), nearest] >= np.array(floors)[nearest]


def _members(boards: Sequence[Board], vectors: np.ndarray, centroids: list[np.ndarray], floors: list[float]) -> list[list[Board]]:
    """The boards that belong to each centre, in the centres' order."""
    members: list[list[Board]] = [[] for _ in centroids]
    for board, near, fits in zip(boards, *_placed(vectors, centroids, floors)):
        if fits:
            members[near].append(board)
    return members


def _flex(members: list[Board], core: set[str], static: StaticData) -> tuple[FlexSlot, ...]:
    """The comp's flex packages, grouped into the slots they compete for.

    Units that are usually played together form a package. Two packages take one slot when the
    comp's boards hold both far less often than chance would put them together: one is played
    in the other's place. The comparison needs `_SLOT_EXPECTED` boards expected to hold both,
    so two rare packages that merely never met stay apart.
    """
    held = [_unit_ids(board, static) - core for board in members]
    seen = Counter(unit for units in held for unit in units)
    flex = [unit for unit, count in seen.items() if count / len(members) >= _PACKAGE_FLOOR]
    together = Counter((a, b) for units in held for a in units for b in units if a < b)

    group = {unit: {unit} for unit in flex}
    for (a, b), count in together.items():
        if a in group and b in group and count / seen[a] >= _PACKAGE_LINK and count / seen[b] >= _PACKAGE_LINK:
            merged = group[a] | group[b]
            for unit in merged:
                group[unit] = merged

    found: list[tuple[FlexPackage, set[int]]] = []
    for units in {frozenset(units) for units in group.values()}:
        holding = {index for index, flexed in enumerate(held) if units <= flexed}
        if len(holding) / len(members) >= _PACKAGE_FLOOR:
            placements = [members[index].placement for index in holding]
            package = FlexPackage(
                tuple(sorted(units, key=lambda unit: (-static.units[unit].cost, unit))),
                len(holding) / len(members),
                float(np.mean(placements)),
                sum(1 for placement in placements if placement <= 4) / len(holding),
                placements.count(1) / len(holding),
            )
            found.append((package, holding))
    found.sort(key=lambda entry: (-entry[0].share, entry[0].units))

    def replace_each_other(first: set[int], second: set[int]) -> bool:
        by_chance = len(first) * len(second) / len(members)
        return by_chance >= _SLOT_EXPECTED and len(first & second) <= _SLOT_LIFT * by_chance

    slots: list[list[tuple[FlexPackage, set[int]]]] = []
    for package, holding in found:
        fits = next((slot for slot in slots if all(replace_each_other(holding, other) for _, other in slot)), None)
        if fits is None:
            slots.append([(package, holding)])
        else:
            fits.append((package, holding))

    def cost(package: FlexPackage) -> int:
        return max(static.units[unit].cost for unit in package.units)

    return tuple(
        FlexSlot(tuple(sorted((package for package, _ in slot), key=lambda package: (cost(package), -package.share))))
        for slot in slots
    )


def _board_size(pace: Tempo, core: int) -> int:
    """The board a subcomp fills: the level the comp rolls at, which is the level the list shows.

    A reroll comp rolls at a level below its core's size, so its board is the level its boards
    most often end at.
    """
    return pace.roll_level if pace.roll_level > core else max(pace.levels, key=lambda level: level[1])[0]


def _subcomps(members: list[Board], core: set[str], level: int, static: StaticData) -> tuple[Subcomp, ...]:
    """The commonest sets of units that fill a board of `level` beside the core.

    A subcomp has `level` less the core's size units, so with the core it is a whole board. A
    board counts toward every such set it holds, so a board with one unit more than the level
    counts toward several, and two subcomps of a comp can share boards. A set needs
    `_SUBCOMP_FLOOR` of the comp's boards and `_SUBCOMP_BOARDS` boards.
    """
    size = level - len(core)
    if size < 1:
        return ()
    holding: dict[tuple[str, ...], list[int]] = {}
    for board in members:
        others = sorted(_unit_ids(board, static) - core)
        for units in combinations(others, size):
            holding.setdefault(units, []).append(board.placement)
    floor = max(_SUBCOMP_BOARDS, _SUBCOMP_FLOOR * len(members))
    common = sorted((units for units, placed in holding.items() if len(placed) >= floor), key=lambda units: (-len(holding[units]), units))
    return tuple(
        Subcomp(
            tuple(sorted(units, key=lambda unit: (-static.units[unit].cost, unit))),
            len(holding[units]) / len(members),
            float(np.mean(holding[units])),
            sum(1 for placement in holding[units] if placement <= 4) / len(holding[units]),
            holding[units].count(1) / len(holding[units]),
        )
        for units in common[:_SUBCOMPS_SHOWN]
    )


def _identity(members: Sequence[Board], core_share: float, static: StaticData) -> Identity:
    seen = Counter(unit for board in members for unit in _unit_ids(board, static))
    core = [unit for unit, count in seen.items() if count / len(members) >= core_share]
    core.sort(key=lambda unit: (-static.units[unit].cost, unit))
    carries = itemised_units(members, static)[0][:2]
    traits = typical_traits(members)
    return Identity(tuple(core), tuple(carries), main_trait(traits, carries, static), carry_trait(traits, carries, static))


def _comp(members: list[Board], short: list[Board], context: Context, total: int, core_share: float, static: StaticData) -> Comp:
    """The comp whose full boards are `members`, counted over those and its `short` boards."""
    identity = _identity(members, core_share, static)
    core, carries = identity.core, identity.carries
    every = [*members, *short]
    placements = [board.placement for board in every]
    picks = item_priority(members, static)
    pace = tempo(members, carries[0] if carries else None, static)
    return Comp(
        core,
        carries,
        identity.main_trait,
        identity.carry_trait,
        len(every),
        len(every) / total,
        float(np.mean(placements)),
        sum(1 for placement in placements if placement <= 4) / len(every),
        placements.count(1) / len(every),
        len(members),
        float(np.mean([board.placement for board in members])),
        _flex(members, set(core), static),
        typical_traits(members),
        pace,
        picks,
        components_to_take(picks, static),
        spare_components(members, static),
        special_items(members, static),
        level_ups(members, static),
        key_units(members, static),
        tuple(_identity(part, core_share, static) for at in range(_PARTS) if (part := members[at::_PARTS])),
        _subcomps(members, set(core), _board_size(pace, len(core)), static),
        context.adjusted(every),
        context.trend(every),
    )


def find_comps(
    boards: Sequence[Board],
    static: StaticData,
    *,
    core_share: float = 0.85,
    merge_likeness: float = 0.7,
    fit_likeness: float = 0.7,
    min_cluster: int | None = None,
    seed: int = 0,
) -> CompReport:
    """Comps among the boards, and the share of boards that fit none.

    The full boards alone decide which comps there are, so a comp's core, its name and its id do
    not depend on the short ones.
    """
    full: list[Board] = []
    short: list[Board] = []
    for board in boards:
        size = len(recognised_by((unit.character_id for unit in board.units), static))
        (full if size >= MIN_UNITS else short).append(board)
    columns = _columns(static)
    vectors = _vectors(full, columns, static)

    def sampled(rows: np.ndarray) -> np.ndarray:
        if len(rows) <= _FIT_SAMPLE:
            return rows
        return rows[np.random.default_rng(seed).choice(len(rows), _FIT_SAMPLE, replace=False)]

    sample = sampled(vectors)
    centroids, floors = _dense(sample, min_cluster or max(10, len(sample) // 400), merge_likeness, fit_likeness)
    if not centroids:
        return CompReport((), len(boards), 1.0 if boards else 0.0)
    _, fits = _placed(vectors, centroids, floors)

    rest = sampled(vectors[~fits])
    if len(rest) >= _SECOND_PASS:
        # A centre alike a comp of the first clustering is that comp's variant, which the first one's floor left out.
        known = np.array(centroids)
        for centroid, floor in zip(*_dense(rest, min_cluster or max(10, len(rest) // 200), merge_likeness, fit_likeness)):
            if (known @ centroid).max() < merge_likeness:
                centroids.append(centroid)
                floors.append(floor)

    context = Context(boards)
    found: list[tuple[Comp, int]] = []
    for at, (members, joining) in enumerate(
        zip(_members(full, vectors, centroids, floors), _members(short, _vectors(short, columns, static), centroids, floors))
    ):
        if members:
            comp = _comp(members, joining, context, len(boards), core_share, static)
            shared = len(recognised_by(comp.core, static))
            if shared >= MIN_CORE or shared == PAIR_CORE and comp.full_boards / len(full) >= PAIR_SHARE:
                found.append((comp, at))
    found.sort(key=lambda entry: -entry[0].full_boards)
    comps = tuple(comp for comp, _ in found)
    centres = _Centres(centroids, floors, tuple(at for _, at in found), static)
    return CompReport(comps, len(boards), 1 - sum(comp.boards for comp in comps) / len(boards), centres)
