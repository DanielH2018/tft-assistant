"""The document a page reads: one analysis of one selection, as plain JSON.

Analysis writes a snapshot and the pages read nothing else, so this shape is the contract
between them. A change that removes or renames a field raises `web_page.SCHEMA`.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator, Sequence
from datetime import datetime
from importlib.metadata import version
from typing import Any

from tft_assistant.boards import Board
from tft_assistant.categories import TRAIT, categories_of
from tft_assistant.comp_detail import TANK, ItemPick, Swap
from tft_assistant.comp_ids import CompIds, Wish
from tft_assistant.comp_guides import Guide, guide_for
from tft_assistant.comps import MIN_UNITS, Comp, CompReport, Identity, recognised_by
from tft_assistant.context import Trend, recent_days
from tft_assistant.item_groups import ItemGroup, find_item_groups
from tft_assistant.item_stats import ItemStat, find_item_stats
from tft_assistant.positioning import built_as_tanks, usual_row
from tft_assistant.riot import APEX_TIERS
from tft_assistant.static_data import StaticData
from tft_assistant.store import Selection
from tft_assistant.web_page import SCHEMA

_TIERS = ((4.15, "S"), (4.35, "A"), (4.60, "B"))
"""A comp's tier is the first whose average placement it does not exceed; the rest are C."""


def _tier(avg_placement: float) -> str:
    return next((tier for limit, tier in _TIERS if avg_placement <= limit), "C")


def _fielded(comp: Comp) -> list[str]:
    """The comp as usually fielded: its core, then the commonest option of each flex slot, up to its usual level."""
    size = max(comp.tempo.levels, key=lambda level: level[1])[0]
    units = list(comp.core)
    for slot in comp.flex:
        commonest = max(slot.options, key=lambda package: package.share)
        units += [unit for unit in commonest.units if unit not in units]
    return units[: max(size, len(comp.core))]


def _as_a_group(trait_name: str) -> str:
    """A trait named for what its units do reads as a group in the plural; other names stay as they are."""
    return f"{trait_name}s" if trait_name.endswith(("er", "or")) else trait_name


def _wishes(
    comps: Sequence[Comp], comp_ids: Sequence[str], static: StaticData
) -> list[Wish]:
    """The names each comp could have.

    The best is its main trait and its main carry, its plain name. For when another comp has that,
    the trait its two carries share replaces the carry, and after that a core unit is added: the
    costliest of those the fewest comps of the same plain name have. A name fits a comp while one of
    the equal parts of its boards still gives it that name.
    """

    def trait_name(trait: str | None) -> str:
        return static.traits[trait].name if trait in static.traits else ""

    def names(identity: Identity) -> list[str]:
        main, carry = (
            trait_name(identity.main_trait),
            static.units[identity.carries[0]].name if identity.carries else "",
        )
        plain = f"{main} {carry}".strip() or "Unnamed"
        by_trait = (
            identity.carry_trait in static.traits
            and identity.carry_trait != identity.main_trait
        )
        others = sorted(
            (unit for unit in identity.core if unit not in identity.carries[:1]),
            key=lambda unit: having[plain, unit],
        )
        return [
            plain,
            *(
                [f"{main} {_as_a_group(trait_name(identity.carry_trait))}"]
                if by_trait
                else []
            ),
            *(f"{plain} · {static.units[unit].name}" for unit in others),
        ]

    having: Counter[tuple[str, str]] = Counter()
    having.update([(names(comp)[0], unit) for comp in comps for unit in comp.core])
    wishes = []
    for comp, comp_id in zip(comps, comp_ids, strict=True):
        own = names(comp)
        fits = {
            name: given[0] for given in [*map(names, comp.parts), own] for name in given
        }
        wishes.append(Wish(comp_id, comp.boards, tuple(own), fits))
    return wishes


def _recipes(static: StaticData, built: set[str]) -> dict[str, list[str]]:
    """The two components of every item a player can build, whether or not a comp builds it.

    The static data also holds the recipes of earlier sets, under other component names. The
    components in play are the ones the `built` items are made of, and a recipe counts when both
    of its components are among them.
    """
    every = {
        name: list(item.components)
        for name, item in sorted(static.items.items())
        if len(item.components) == 2 and not item.radiant_of
    }
    in_play = {part for name in built & set(every) for part in every[name]}
    return {name: parts for name, parts in every.items() if set(parts) <= in_play}


def _group(group: ItemGroup) -> dict[str, Any]:
    return {
        "items": list(group.items),
        "units": list(group.units),
        "also": list(group.also),
        "held": {
            unit: {
                "boards": held.boards,
                "avg": held.avg_placement,
                "items": {item: list(found) for item, found in held.items.items()},
            }
            for unit, held in group.held.items()
        },
    }


def tank_groups_last(
    groups: Sequence[ItemGroup], comps: Sequence[Comp]
) -> list[ItemGroup]:
    """The groups with the ones tanks build in at the end, each part in the order given.

    A group is a tank group when more of its units are some comp's tank than some comp's carry.
    The reader looks up a carry's items far more often, so those groups come first.
    """
    roles = {(key.unit, key.role == TANK) for comp in comps for key in comp.key_units}
    tanks = {unit for unit, tank in roles if tank}
    carries = {unit for unit, tank in roles if not tank}

    def for_tanks(group: ItemGroup) -> bool:
        return len(tanks & set(group.units)) > len(carries & set(group.units))

    return sorted(groups, key=for_tanks)


def below_master(floors: dict[str, str], selection: Selection) -> list[list[str]]:
    """The selection's platforms whose latest crawl went below Master, each with the tier it reached."""
    return [
        [platform, tier]
        for platform, tier in sorted(floors.items())
        if tier not in APEX_TIERS
        and (not selection.platforms or platform in selection.platforms)
    ]


def buyable_units(static: StaticData) -> set[str]:
    """The units a player can buy: the playable ones that Riot's team planner lists.

    The static data also holds what a board cannot field by choice, such as a training dummy
    or an anvil. The page's planner offers these units, whether or not a comp fields them.
    For a set the team planner does not list, every playable unit counts.
    """
    listed = any(unit.planner_code for unit in static.units.values())
    return {
        name
        for name, unit in static.units.items()
        if (unit.planner_code or not listed) and unit.playable
    }


def _strings(document: object) -> Iterator[str]:
    """Every string in a JSON document, its keys too, so each id that the document names is among them."""
    if isinstance(document, str):
        yield document
    elif isinstance(document, dict):
        for key, value in document.items():
            yield key
            yield from _strings(value)
    elif isinstance(document, list):
        for value in document:
            yield from _strings(value)


def _rounded(document: object) -> object:
    """A JSON document with its numbers to four decimals, which is more than the page shows of any."""
    if isinstance(document, float):
        return round(document, 4)
    if isinstance(document, dict):
        return {key: _rounded(value) for key, value in document.items()}
    if isinstance(document, list):
        return [_rounded(value) for value in document]
    return document


COMPONENT_ORDER = (
    "BFSword",
    "RecurveBow",
    "ChainVest",
    "NegatronCloak",
    "NeedlesslyLargeRod",
    "TearOfTheGoddess",
    "GiantsBelt",
    "SparringGloves",
    "Spatula",
    "FryingPan",
)
"""The order the owner reads components in: damage, defence, magic, utility, then the emblem makers.

Each entry is the ending of a component's id. A set changes the prefix of the ids and keeps
the endings: Set 18 has `DA_Component_BFSword`.
"""


def components_in_order(recipes: dict[str, list[str]], static: StaticData) -> list[str]:
    """The components the recipes use, in `COMPONENT_ORDER`, then any other by name."""

    def place(part: str) -> tuple[int, str, str]:
        known = [
            at for at, ending in enumerate(COMPONENT_ORDER) if part.endswith(ending)
        ]
        name = static.items[part].name if part in static.items else part
        return (known[0] if known else len(COMPONENT_ORDER), name, part)

    return sorted({part for parts in recipes.values() for part in parts}, key=place)


def _pick(pick: ItemPick) -> dict[str, Any]:
    return {
        "item": pick.item,
        "holder": pick.holder,
        "share": pick.share,
        "avg_with": pick.avg_with,
        "avg_without": pick.avg_without,
    }


def _swap(swap: Swap) -> dict[str, Any]:
    return {
        "unit": swap.unit,
        "share_with": swap.share_with,
        "share_without": swap.share_without,
    }


def _trend(trend: Trend | None) -> dict[str, Any] | None:
    if trend is None:
        return None
    return {
        "recent_share": trend.recent_share,
        "earlier_share": trend.earlier_share,
        "recent_avg": trend.recent_avg,
        "earlier_avg": trend.earlier_avg,
        "direction": trend.direction,
        "days": [[day, share] for day, share in trend.days],
    }


def _guide(guide: Guide | None, static: StaticData) -> dict[str, Any] | None:
    """A guide as the page reads it, with the augments the set's data knows, under the ids the page lists them by."""
    if guide is None:
        return None
    listed = {
        name: augment.api_name
        for augment in static.augments.values()
        for name in (augment.api_name, *augment.aliases)
    }
    return {
        "augments": list(
            dict.fromkeys(listed[name] for name in guide.augments if name in listed)
        ),
        "priority": [kind.capitalize() for kind in guide.priority],
        "tip": guide.tip,
        "stages": [list(note) for note in guide.stages],
    }


def _stat(stat: ItemStat) -> dict[str, Any]:
    return {
        "item": stat.item,
        "kind": stat.kind,
        "has_recipe": stat.has_recipe,
        "boards": stat.boards,
        "share": stat.share,
        "avg_placement": stat.avg_placement,
        "avg_adjusted": stat.avg_adjusted,
        "top4": stat.top4,
        "win_rate": stat.win_rate,
    }


def _comp(
    comp: Comp,
    comp_id: str,
    name: str,
    static: StaticData,
    guides: Sequence[Guide] = (),
) -> dict[str, Any]:
    return {
        "guide": _guide(guide_for(comp.core, comp.carries, guides), static),
        "id": comp_id,
        "name": name,
        "tier": _tier(comp.avg_placement),
        "boards": comp.boards,
        "share": comp.share,
        "avg_placement": comp.avg_placement,
        "avg_adjusted": comp.avg_adjusted,
        "trend": _trend(comp.trend),
        "top4": comp.top4,
        "win_rate": comp.win_rate,
        "full_boards": comp.full_boards,
        "full_avg": comp.full_avg,
        "core": list(comp.core),
        "carries": list(comp.carries),
        "key_units": [
            {
                "unit": key.unit,
                "role": key.role,
                "build": [
                    {
                        "item": note.item,
                        "share": note.share,
                        "avg_with": note.avg_with,
                        "avg_without": note.avg_without,
                        "critical": note.critical,
                        "needs": [
                            {
                                "item": pair.partner,
                                "avg_together": pair.avg_together,
                                "avg_apart": pair.avg_apart,
                            }
                            for pair in note.needs
                        ],
                    }
                    for note in key.build
                ],
            }
            for key in comp.key_units
        ],
        "flex": [
            [
                {
                    "units": list(package.units),
                    "share": package.share,
                    "avg_placement": package.avg_placement,
                }
                for package in slot.options
            ]
            for slot in comp.flex
        ],
        "subcomps": [
            {
                "units": list(sub.units),
                "share": sub.share,
                "avg_placement": sub.avg_placement,
                "top4": sub.top4,
                "win_rate": sub.win_rate,
            }
            for sub in comp.subcomps
        ],
        "traits": [
            {
                "trait": trait.name,
                "units": trait.units,
                "tier": trait.tier,
                "tiers": trait.tiers,
            }
            for trait in comp.traits
        ],
        "levels": [[level, share] for level, share in comp.tempo.levels],
        "three_stars": list(comp.tempo.three_stars),
        "style": comp.tempo.style,
        "roll_level": comp.tempo.roll_level,
        "items": [_pick(pick) for pick in comp.item_priority],
        "take": list(comp.take),
        "spare": [
            {
                "component": spare.component,
                "uses": list(spare.uses),
            }
            for spare in comp.spare
        ],
        "specials": [
            {
                "item": special.item,
                "share": special.share,
                "avg_placement": special.avg_placement,
                "holder": special.holder,
                "holder_share": special.holder_share,
                "beside": list(special.beside),
                "adds": [_swap(swap) for swap in special.adds],
                "drops": [_swap(swap) for swap in special.drops],
            }
            for special in comp.specials
        ],
        "level_ups": [
            {
                "level": up.level,
                "share": up.share,
                "avg_placement": up.avg_placement,
                "adds": [
                    {"unit": s.unit, "share": s.share, "share_below": s.share_below}
                    for s in up.adds
                ],
                "drops": [
                    {"unit": s.unit, "share": s.share, "share_below": s.share_below}
                    for s in up.drops
                ],
            }
            for up in comp.level_ups
        ],
        "fielded": _fielded(comp),
        "categories": list(categories_of(comp)),
    }


def build_snapshot(
    label: str,
    selection: Selection,
    boards: Sequence[Board],
    report: CompReport,
    static: StaticData,
    *,
    built_at: datetime,
    newest_match: datetime | None,
    ids: CompIds,
    patch: str,
    floors: dict[str, str],
    guides: Sequence[Guide] = (),
) -> dict[str, Any]:
    """Analyse the boards of one selection into the document the page reads.

    `report` holds the comps found among the boards, and the document lists them in its order.
    A comp takes the id `ids` remembers for it, so it has one id in every snapshot it is in, and
    one name in every snapshot of one build that covers the same `patch`.
    `guides` are the published ones, and a comp takes the one that describes it.
    `floors` is each platform's lowest tier in its latest crawl. The snapshot names the
    platforms whose crawl went below Master, so the page can say its data is not all from
    the top of the ladder.
    """
    groups = tank_groups_last(find_item_groups(boards, static), report.comps)
    comp_ids = ids.assign(
        selection.set_number,
        [sorted(recognised_by(comp.core, static)) for comp in report.comps],
    )
    names = ids.name(
        selection.set_number, patch, _wishes(report.comps, comp_ids, static)
    )
    comps = [
        _comp(comp, comp_id, names[comp_id], static, guides)
        for comp, comp_id in zip(report.comps, comp_ids, strict=True)
    ]

    item_groups = [_group(group) for group in groups]
    stats = [_stat(stat) for stat in find_item_stats(boards, static)]
    buyable = buyable_units(static)
    named = set(_strings([comps, item_groups, stats])) | buyable
    units = named & static.units.keys()
    # The planner offers every emblem of the set, held on a board or not.
    emblems = {
        name for name, item in static.items.items() if item.emblem_of in static.traits
    }
    items = (named & static.items.keys()) | emblems
    recipes = _recipes(static, items)
    items |= set(recipes) | {part for parts in recipes.values() for part in parts}
    fielded = {trait for unit in units for trait in static.units[unit].traits}
    given = {static.items[item].emblem_of for item in items if item in static.items}
    grouped_by = {name.removeprefix(TRAIT) for name in named}
    traits = static.traits.keys() & (named | fielded | given | grouped_by)

    tanks = built_as_tanks(boards, static)

    document = {
        "schema": SCHEMA,
        "version": version("tft-assistant"),
        "label": label,
        "team_code_set": static.mutator,
        "selection": {
            "set": selection.set_number,
            "since": selection.since.isoformat() if selection.since else None,
            "until": selection.until.isoformat() if selection.until else None,
            "platforms": list(selection.platforms),
        },
        "built_at": built_at.isoformat(),
        "newest_match": newest_match.isoformat() if newest_match else None,
        "below_master": below_master(floors, selection),
        "boards": report.boards,
        "unclassified": report.unclassified,
        "full_board_units": MIN_UNITS,
        "recent_days": recent_days(boards),
        "comps": comps,
        "item_groups": item_groups,
        "item_stats": stats,
        "recipes": recipes,
        "components": components_in_order(recipes, static),
        "units": {
            unit: {
                "name": static.units[unit].name,
                "cost": static.units[unit].cost,
                "traits": list(static.units[unit].traits),
                "playable": static.units[unit].playable,
                "icon": static.units[unit].icon,
                "planner_code": static.units[unit].planner_code,
                "buyable": unit in buyable,
                "row": usual_row(static.units[unit], unit in tanks),
                "ability": static.units[unit].ability,
            }
            for unit in sorted(units)
        },
        "items": {
            item: {
                "name": static.items[item].name,
                "icon": static.items[item].icon,
                "recipe": [
                    static.items[part].name if part in static.items else part
                    for part in static.items[item].components
                ],
                "emblem_of": static.items[item].emblem_of,
                "radiant_of": static.items[item].radiant_of,
                "desc": static.items[item].description,
                "stats": static.items[item].stats,
                "defensive": static.items[item].is_defensive,
            }
            for item in sorted(items)
            if item in static.items
        },
        "augments": {
            augment.api_name: {
                "name": augment.name,
                "desc": augment.description,
                "icon": augment.icon,
                "tier": augment.tier,
                "traits": [trait for trait in augment.traits if trait in traits],
                "stages": list(augment.stages),
            }
            for augment in sorted(
                static.augments.values(), key=lambda augment: augment.name
            )
        },
        "traits": {
            trait: {
                "name": static.traits[trait].name,
                "icon": static.traits[trait].icon,
                "breakpoints": [
                    breakpoint.min_units
                    for breakpoint in static.traits[trait].breakpoints
                ],
                "desc": static.traits[trait].description,
                "rows": list(static.traits[trait].rows),
                "origin": static.traits[trait].origin,
                "counts_stars": static.traits[trait].counts_stars,
            }
            for trait in sorted(traits)
        },
    }
    return {field: _rounded(value) for field, value in document.items()}
