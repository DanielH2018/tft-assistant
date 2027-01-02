"""A set's roster from Community Dragon: units, traits and items, keyed by the names a match uses.

A match payload names a unit by `character_id`, a trait by `name` and an item by its entry in
`itemNames`. Each of those equals an `apiName` here, so the keys of these tables join to a
payload directly.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from tft_assistant import downloads
from tft_assistant.descriptions import render, render_ability, render_trait
from tft_assistant.downloads import kept

DOCUMENT_URL = "https://raw.communitydragon.org/{channel}/cdragon/tft/en_us.json"
PLANNER_URL = (
    "https://raw.communitydragon.org/{channel}/plugins/rcp-be-lol-game-data/global/default/v1/"
    "tftchampions-teamplanner.json"
)
ICON_BASE = "https://raw.communitydragon.org/latest/game/"


@dataclass(frozen=True)
class Unit:
    api_name: str
    name: str
    cost: int
    traits: tuple[str, ...]
    attack_range: float
    role: str | None
    icon: str | None = None
    planner_code: int | None = None
    """The unit's number in Riot's team planner, which a team code is made of."""
    ability: str = ""
    """The ability's name, then what it does."""
    in_shop: bool = False
    """The set's data lists the unit as one a player buys, whether or not it gives the unit a trait."""

    @property
    def playable(self) -> bool:
        """Whether a player fields the unit by choice. Nobody chooses a training dummy or an anvil."""
        return self.in_shop or bool(self.traits)


@dataclass(frozen=True)
class Breakpoint:
    min_units: int
    max_units: int
    style: int


@dataclass(frozen=True)
class Trait:
    api_name: str
    name: str
    breakpoints: tuple[Breakpoint, ...]
    icon: str | None = None
    description: str = ""
    """What the trait does, before its breakpoints."""
    rows: tuple[str, ...] = ()
    """What each breakpoint gives, in the order of `breakpoints`."""
    origin: bool = False
    """An origin, as the set file names it. Every other trait is a class."""
    counts_stars: bool = False
    """The trait counts each unit's star level and not the unit, as the set file names it."""


@dataclass(frozen=True)
class Item:
    api_name: str
    name: str
    components: tuple[str, ...]
    emblem_of: str | None
    radiant_of: str | None
    is_component: bool
    icon: str | None = None
    is_defensive: bool = False
    """The recipe has a defensive component and no offensive one, as the set file lists them."""
    is_artifact: bool = False
    description: str = ""
    stats: str = ""
    """The stats the item adds to its holder, as a line: "+20% Crit Chance · +150 Health"."""


_ITEM_STATS = {
    "AD": ("Attack Damage", True),
    "AP": ("Ability Power", False),
    "AS": ("Attack Speed", True),
    "CritChance": ("Crit Chance", True),
    "Health": ("Health", False),
    "Armor": ("Armor", False),
    "MagicResist": ("Magic Resist", False),
    "ManaRegen": ("Mana Regen", False),
    "Mana": ("Mana", False),
}
"""The effect of an item that is a plain stat: its name on the card, and whether it is a percentage."""


def _item_stats(item: dict[str, Any], described: Mapping[str, dict[str, Any]]) -> str:
    """The stats an item adds, read where its text is read. The data writes some percentages as fractions."""
    effects = (
        item.get("effects")
        or described.get((item.get("name") or "").lower(), {}).get("effects")
        or {}
    )
    parts = []
    for key, (name, percent) in _ITEM_STATS.items():
        value = effects.get(key)
        if not value:
            continue
        shown = value * 100 if percent and abs(value) < 2 else value
        parts.append(f"+{round(shown, 1):g}{'%' if percent else ''} {name}")
    return " · ".join(parts)


def _item_text(
    item: dict[str, Any],
    described: Mapping[str, dict[str, Any]],
    emblem_of: Trait | None,
) -> str:
    """What an item does.

    A set's own record of a standard item has no text, so the text is read from the record of
    the same name that has one. The data describes no emblem, and an emblem does one thing.
    """
    for record in (item, described.get((item.get("name") or "").lower(), {})):
        text = render(record.get("desc"), record.get("effects") or {})
        if text:
            return text
    return f"The holder gains the {emblem_of.name} trait." if emblem_of else ""


def ability_text(ability: Mapping[str, Any]) -> str:
    text = render_ability(ability.get("desc"), ability.get("variables"))
    return "\n".join(part for part in (ability.get("name"), text) if part)


def _icon_url(path: str | None) -> str | None:
    """Where Community Dragon serves a game asset: the path lower-cased, as a PNG."""
    return f"{ICON_BASE}{path.lower().removesuffix('.tex')}.png" if path else None


DAY = 24 * 3600
"""How many seconds a copy of a data file stays in use."""


def daily(url: str, name: str) -> dict[str, Any]:
    """A JSON file that holds one object, downloaded at most once a day. Raises what `downloads.kept` raises."""
    return kept(url, name, json.loads, max_age=DAY)


def forget(pattern: str, *, keep: str) -> None:
    """Delete the cached files that match `pattern`, but for those whose name starts with `keep`."""
    for cached in downloads.CACHE_DIR.glob(pattern):
        if not cached.name.startswith(keep):
            cached.unlink()


def document(channel: str = "latest") -> dict[str, Any]:
    """Community Dragon's TFT document."""
    return daily(DOCUMENT_URL.format(channel=channel), f"cdragon-{channel}.json")


def planner_codes(mutator: str, channel: str = "latest") -> dict[str, int]:
    """The number Riot's team planner gives each unit of one set; empty for a set the file lacks."""
    table = daily(
        PLANNER_URL.format(channel=channel), f"cdragon-planner-{channel}.json"
    )
    return {
        entry["character_id"]: entry["team_planner_code"]
        for entry in table.get(mutator, [])
    }


def of_set(
    document: Mapping[str, Any], mutator: str
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """Community Dragon's entry for one set, and the item records it lists: the one reading of a set's data.

    The document holds every set at once, and an item record does not say which set its numbers
    are of. So a record the set does not list is not read, and a set the document lacks has no
    entry and no record. Its numbers and texts stay empty until the document describes it.
    """
    entry = next(
        (entry for entry in document["setData"] if entry["mutator"] == mutator), None
    )
    listed = set(entry["items"]) if entry else set()
    return entry, [item for item in document["items"] if item["apiName"] in listed]


def _described(records: Iterable[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """The record of each name that has a text, a standard item's before any other's."""
    described: dict[str, dict[str, Any]] = {}
    for item in sorted(
        records, key=lambda item: not item["apiName"].startswith("TFT_Item_")
    ):
        if item.get("desc"):
            described.setdefault((item.get("name") or "").lower(), item)
    return described


def _emblem_trait(item: dict[str, Any], traits: Iterable[Trait]) -> str | None:
    """The trait an emblem gives, by its name. The data can write one name with other capitals than the other."""
    name = item.get("name") or ""
    if not name.endswith(" Emblem"):
        return None
    excluded = item.get("incompatibleTraits") or []
    if len(excluded) == 1:
        return excluded[0]
    wanted = name.removesuffix(" Emblem").casefold()
    return next(
        (trait.api_name for trait in traits if trait.name.casefold() == wanted), None
    )


def _is_defensive(
    recipe: Sequence[str], defensive: set[str], offensive: set[str]
) -> bool:
    return any(part in defensive for part in recipe) and not any(
        part in offensive for part in recipe
    )


def _radiant_base(item: dict[str, Any], by_name: dict[str, str]) -> str | None:
    name = item.get("name") or ""
    return (
        by_name.get(name.removeprefix("Radiant ").lower())
        if name.startswith("Radiant ")
        else None
    )


def items_of(
    records: Sequence[dict[str, Any]],
    texts: Iterable[dict[str, Any]],
    traits: Mapping[str, Trait],
    icon: Callable[[dict[str, Any]], str | None],
    defensive_components: Iterable[str],
    offensive_components: Iterable[str],
    artifact_prefixes: Iterable[str],
) -> dict[str, Item]:
    """The items `records` describe, by id.

    A record without a text or stats of its own takes those of the record of its name in `texts`.
    """
    defensive, offensive = set(defensive_components), set(offensive_components)
    artifact_starts = tuple(artifact_prefixes)
    described = _described(texts)
    by_name = {(item.get("name") or "").lower(): item["apiName"] for item in records}
    built_from = {part for item in records for part in item.get("composition") or ()}
    items = {}
    for item in records:
        recipe = tuple(item.get("composition") or ())
        emblem = _emblem_trait(item, traits.values())
        items[item["apiName"]] = Item(
            item["apiName"],
            item.get("name") or item["apiName"],
            recipe,
            emblem,
            _radiant_base(item, by_name),
            item["apiName"] in built_from,
            icon(item),
            _is_defensive(recipe, defensive, offensive),
            item["apiName"].startswith(artifact_starts),
            _item_text(item, described, traits.get(emblem or "")),
            _item_stats(item, described),
        )
    return items


@dataclass(frozen=True)
class Augment:
    api_name: str
    name: str
    description: str
    icon: str | None
    tier: int | None
    """1 for silver, 2 for gold, 3 for prismatic; None where the data does not say."""
    traits: tuple[str, ...] = ()
    """The traits the data ties the augment to."""
    stages: tuple[int, ...] = ()
    """Which of a game's three augment picks offer it: 1 is the pick at stage 2-1, 2 at 3-2, 3 at 4-2."""
    aliases: tuple[str, ...] = ()
    """The other ids the data lists this augment under."""


_TIER_TAGS = {"{d11fd6d5}": 1, "{ce1fd21c}": 2, "{cf1fd3af}": 3}
"""The tag that gives an augment's tier. The data hides a tag's name behind a hash; these three
are on one augment each, and agree with the tier in the name of the picture's file."""
_STAGE_TAGS = {"{d02ae323}": 1, "{d12ae4b6}": 2, "{d22ae649}": 3}
"""The tags read as the picks that offer an augment. Their names are hidden too. Their hashes
are those of three names that end in consecutive characters, and an augment has any number of
them whatever its tier, which is how an offer at the first, second or third pick would look."""
_TIER_MARKS = {"i": 1, "ii": 2, "iii": 3, "t1": 1, "t2": 2, "t3": 3}
_TIER_MARK = re.compile(r"[-_](iii|ii|i|t[123])$")
_NO_PICTURE = re.compile(r"^missing-t[123]$")


def _augment(record: dict[str, Any], trait_by_name: Mapping[str, str]) -> Augment:
    """An augment of the set. Its tier is a tag, or else the end of the name of its icon's file.

    An augment with no picture of its own has the file of its tier's placeholder, and gets no icon.
    """
    file = (record.get("icon") or "").lower().rsplit("/", 1)[-1].removesuffix(".tex")
    mark = _TIER_MARK.search(file)
    tags = record.get("tags") or ()
    tagged = [_TIER_TAGS[tag] for tag in tags if tag in _TIER_TAGS]
    return Augment(
        record["apiName"],
        record.get("name") or record["apiName"],
        render(record.get("desc"), record.get("effects") or {}),
        None if _NO_PICTURE.match(file) else _icon_url(record.get("icon")),
        tagged[0] if tagged else _TIER_MARKS[mark.group(1)] if mark else None,
        tuple(
            trait_by_name[name]
            for name in record.get("associatedTraits") or ()
            if name in trait_by_name
        ),
        tuple(sorted(_STAGE_TAGS[tag] for tag in tags if tag in _STAGE_TAGS)),
    )


def _one_per_name(augments: Iterable[Augment]) -> dict[str, Augment]:
    """One augment for each name and tier.

    The data lists an augment a set brought back under the set's own id and under the id of the
    set it came from, and either record may lack the text or the picture. The record with the
    most is kept, and takes from the others what it lacks.
    """
    kept: dict[tuple[str, int | None], Augment] = {}
    for augment in sorted(
        augments,
        key=lambda augment: (
            not augment.description,
            augment.icon is None,
            augment.api_name,
        ),
    ):
        first = kept.get((augment.name, augment.tier))
        kept[(augment.name, augment.tier)] = (
            augment
            if first is None
            else replace(
                first,
                icon=first.icon or augment.icon,
                traits=first.traits or augment.traits,
                stages=first.stages or augment.stages,
                aliases=(*first.aliases, augment.api_name),
            )
        )
    return {augment.api_name: augment for augment in kept.values()}


@dataclass(frozen=True)
class StaticData:
    units: dict[str, Unit]
    traits: dict[str, Trait]
    items: dict[str, Item]
    mutator: str = ""
    """The set's name in Riot's data, which a team code ends with."""
    augments: dict[str, Augment] = field(default_factory=dict)

    def playable(self, ids: Iterable[str]) -> set[str]:
        """The units among `ids` that a player fields by choice."""
        return {
            unit for unit in ids if unit in self.units and self.units[unit].playable
        }

    def finished_items(self, held: Iterable[str]) -> set[str]:
        """The items among `held` that say how a unit is built: no emblem, no loose component.

        A radiant item counts as its base item.
        """
        build = set()
        for name in held:
            item = self.items.get(name)
            if item and not item.emblem_of and not item.is_component:
                build.add(item.radiant_of or name)
        return build

    @classmethod
    def from_document(
        cls,
        source: dict[str, Any],
        mutator: str,
        defensive_components: Iterable[str] = (),
        offensive_components: Iterable[str] = (),
        planner: Mapping[str, int] | None = None,
        artifact_prefixes: Iterable[str] = (),
    ) -> StaticData:
        """The roster of one game mode of one set, named as in Community Dragon's `setData`.

        The document marks no item as defensive, so the caller names the defensive and the
        offensive components. A component in neither list, such as one that gives mana, is neutral.
        The document holds no team planner numbers either; `planner` gives each unit's. It marks
        no artifact, so an item whose API name starts with one of `artifact_prefixes` is one.
        """
        planner = planner or {}
        entry, records = of_set(source, mutator)
        if entry is None:
            raise KeyError(
                f"no {mutator!r} in the document; it has {sorted(e['mutator'] for e in source['setData'])}"
            )
        traits = {}
        for trait in entry["traits"]:
            effects = sorted(trait["effects"], key=lambda effect: effect["minUnits"])
            text, lines = render_trait(trait.get("desc"), trait["effects"])
            traits[trait["apiName"]] = Trait(
                trait["apiName"],
                trait["name"],
                tuple(
                    Breakpoint(effect["minUnits"], effect["maxUnits"], effect["style"])
                    for effect in effects
                ),
                _icon_url(trait.get("icon")),
                text,
                tuple(lines.get(effect["minUnits"], "") for effect in effects),
            )
        trait_by_name = {trait.name: trait.api_name for trait in traits.values()}
        # The planner lists one unit where the roster has a variant of it per origin, named
        # "Unit (Origin)". A variant takes the number of the unit it is a variant of.
        planner_by_name = {
            unit["name"]: planner[unit["apiName"]]
            for unit in entry["champions"]
            if unit["apiName"] in planner
        }
        units = {
            unit["apiName"]: Unit(
                unit["apiName"],
                unit["name"],
                unit["cost"],
                tuple(
                    trait_by_name[name]
                    for name in unit["traits"]
                    if name in trait_by_name
                ),
                unit["stats"].get("range") or 0.0,
                unit.get("role"),
                _icon_url(unit.get("tileIcon") or unit.get("squareIcon")),
                planner.get(
                    unit["apiName"],
                    planner_by_name.get((unit["name"] or "").split(" (")[0]),
                ),
                ability_text(unit.get("ability") or {}),
            )
            for unit in entry["champions"]
        }
        items = items_of(
            records,
            records,
            traits,
            lambda item: _icon_url(item.get("icon")),
            defensive_components,
            offensive_components,
            artifact_prefixes,
        )
        offered = set(entry.get("augments") or ())
        # The data ties an augment to a trait by the trait's id.
        named = {**trait_by_name, **{trait: trait for trait in traits}}
        augments = _one_per_name(
            _augment(record, named)
            for record in source["items"]
            if record["apiName"] in offered and record.get("name")
        )
        return cls(units, traits, items, mutator, augments)
