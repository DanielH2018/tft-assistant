"""A set's roster from Riot's Data Dragon export, for a set Community Dragon does not describe.

Data Dragon names each unit, trait, item and augment by the id a match payload uses, with its
picture, and a unit's cost. It gives no unit's traits, no trait's breakpoints and no item's
recipe. Those come from elsewhere:

- A unit's traits and a trait's breakpoints are read from the trait tallies of the set's stored
  boards (`Observed`). A breakpoint is the fewest units any board counted at that tier.
- An item Community Dragon knows under the same id keeps its recipe, text and stats there.
- A unit's range and role are those of the unit of the same name in the newest set Community
  Dragon describes. A unit new to the game has neither.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any
from urllib.parse import quote

from tft_assistant.descriptions import render
from tft_assistant.static_data import (
    Augment,
    Breakpoint,
    Item,
    StaticData,
    Trait,
    Unit,
    _emblem_trait,
    _is_defensive,
    _item_stats,
    _item_text,
    _radiant_base,
    daily,
)

VERSIONS_URL = "https://ddragon.leagueoflegends.com/api/versions.json"
DATA_URL = "https://ddragon.leagueoflegends.com/cdn/{version}/data/en_US/{name}.json"
IMAGE_URL = "https://ddragon.leagueoflegends.com/cdn/{version}/img/{group}/{file}"
FILES = ("tft-champion", "tft-trait", "tft-item", "tft-augments")

TRAIT_SHARE = 0.99
"""The share of a unit's boards whose tally must hold a trait for the trait to be the unit's."""
TRAIT_WEIGHT = 0.5
"""The weight a unit must have in a trait's count for the trait to be the unit's."""
TRAIT_BOARDS = 30
"""The boards a unit must be on before its traits are read; with fewer, it has none."""
_LAST_MAX_UNITS = 25
_SET_MUTATOR = re.compile(r"^TFTSet(\d+)$")


def documents() -> tuple[str, dict[str, dict[str, Any]]]:
    """The newest Data Dragon version and its TFT files, each downloaded at most once a day."""
    version = daily(VERSIONS_URL, "ddragon-versions.json")[0]
    return version, {name: daily(DATA_URL.format(version=version, name=name), f"ddragon-{version}-{name}.json") for name in FILES}


@dataclass
class Observed:
    """What the trait tallies of a set's boards show about its units and traits.

    A trait is a unit's when two readings agree. Its tally is on nearly every board that fields
    the unit, which a mechanic that puts a trait on most boards also passes. And a fit of each
    board's count of the trait to the units the board fields gives the unit a weight near 1,
    which a unit only often seen beside the trait does not get.
    """

    boards: Counter[str] = field(default_factory=Counter)
    """How many boards field each unit."""
    beside: dict[str, Counter[str]] = field(default_factory=lambda: defaultdict(Counter))
    """For each unit, how many of its boards hold each trait in their tally."""
    together: Counter[tuple[str, str]] = field(default_factory=Counter)
    """How many boards field each pair of units, a unit with itself included."""
    counted: dict[str, Counter[str]] = field(default_factory=lambda: defaultdict(Counter))
    """For each unit, the sum over its boards of each trait's count."""
    fewest: dict[str, dict[int, int]] = field(default_factory=lambda: defaultdict(dict))
    """For each trait, the fewest units a board counted at each tier it reached."""
    styles: dict[str, dict[int, Counter[int]]] = field(default_factory=lambda: defaultdict(lambda: defaultdict(Counter)))

    @classmethod
    def of(cls, matches: Iterable[Mapping[str, Any]]) -> Observed:
        seen = cls()
        for match in matches:
            for player in match["info"]["participants"]:
                tally = [trait for trait in player["traits"] if trait["num_units"] >= 1]
                for trait in tally:
                    tier = trait["tier_current"]
                    if tier >= 1:
                        fewest = seen.fewest[trait["name"]]
                        fewest[tier] = min(fewest.get(tier, trait["num_units"]), trait["num_units"])
                        seen.styles[trait["name"]][tier][trait["style"]] += 1
                fielded = sorted({unit["character_id"] for unit in player["units"]})
                for unit in fielded:
                    seen.boards[unit] += 1
                    seen.beside[unit].update(trait["name"] for trait in tally)
                    seen.counted[unit].update({trait["name"]: trait["num_units"] for trait in tally})
                    seen.together.update((unit, other) for other in fielded)
        return seen

    @cached_property
    def _weights(self) -> dict[tuple[str, str], float]:
        """Each unit's weight in each trait's count, from a least-squares fit over the boards."""
        import numpy as np  # here, so serve and crawl load no numpy

        units = sorted(self.boards)
        traits = sorted({trait for counts in self.counted.values() for trait in counts})
        gram = np.array([[self.together[(a, b)] for b in units] for a in units], dtype=float)
        sums = np.array([[self.counted[unit][trait] for trait in traits] for unit in units], dtype=float)
        weights = np.linalg.lstsq(gram, sums, rcond=None)[0] if units and traits else np.zeros((0, 0))
        return {(unit, trait): float(weights[i, j]) for i, unit in enumerate(units) for j, trait in enumerate(traits)}

    def traits_of(self, unit: str) -> tuple[str, ...]:
        fielded = self.boards[unit]
        if fielded < TRAIT_BOARDS:
            return ()
        return tuple(
            sorted(
                trait
                for trait, count in self.beside[unit].items()
                if count / fielded >= TRAIT_SHARE and self._weights.get((unit, trait), 0.0) >= TRAIT_WEIGHT
            )
        )

    def breakpoints(self, trait: str) -> tuple[Breakpoint, ...]:
        """The unit counts at which the trait reaches a tier, each once and in rising order.

        A trait can have several tiers at one count, told apart by something other than its units.
        The count then has the style of the lowest of them. A tier no board reached is left out.
        """
        lowest: dict[int, int] = {}
        for tier, fewest in sorted(self.fewest[trait].items()):
            lowest.setdefault(fewest, tier)
        counts = sorted(lowest)
        return tuple(
            Breakpoint(count, following - 1, self.styles[trait][lowest[count]].most_common(1)[0][0])
            for count, following in zip(counts, [*counts[1:], _LAST_MAX_UNITS + 1])
        )


def _image(version: str, record: Mapping[str, Any], key: str = "full") -> str | None:
    image = record.get("image") or {}
    return IMAGE_URL.format(version=version, group=image["group"], file=quote(image[key])) if image.get(key) else None


def _range_and_role(community: Mapping[str, Any]) -> dict[str, tuple[float, str | None]]:
    """Each unit name's range and role, as the newest set Community Dragon describes has it."""
    found: dict[str, tuple[float, str | None]] = {}
    entries = [entry for entry in community["setData"] if _SET_MUTATOR.match(entry["mutator"])]
    for entry in sorted(entries, key=lambda entry: int(_SET_MUTATOR.match(entry["mutator"]).group(1)), reverse=True):
        for unit in entry["champions"]:
            found.setdefault(unit.get("name") or "", ((unit.get("stats") or {}).get("range") or 0.0, unit.get("role")))
    return found


def roster(
    version: str,
    files: Mapping[str, Mapping[str, Any]],
    community: Mapping[str, Any],
    observed: Observed,
    mutator: str,
    defensive_components: Iterable[str] = (),
    offensive_components: Iterable[str] = (),
    artifact_prefixes: Iterable[str] = (),
) -> StaticData:
    """The set's roster from Data Dragon's files, Community Dragon's document and the observed boards.

    Data Dragon lists only the units a player buys, so each one is in the shop, traits or not.
    """
    defensive, offensive = set(defensive_components), set(offensive_components)
    artifact_starts = tuple(artifact_prefixes)
    traits = {
        api_name: Trait(api_name, record.get("name") or api_name, observed.breakpoints(api_name), _image(version, record))
        for api_name, record in files["tft-trait"]["data"].items()
    }
    placed = _range_and_role(community)
    units = {}
    for api_name, record in files["tft-champion"]["data"].items():
        name = record.get("name") or api_name
        attack_range, role = placed.get(name, (0.0, None))
        units[api_name] = Unit(
            api_name,
            name,
            record.get("cost") or 0,
            tuple(trait for trait in observed.traits_of(api_name) if trait in traits),
            attack_range,
            role,
            _image(version, record, "icon"),
            in_shop=True,
        )
    known = {item["apiName"]: item for item in community["items"]}
    described: dict[str, dict[str, Any]] = {}
    for item in sorted(community["items"], key=lambda item: not item["apiName"].startswith("TFT_Item_")):
        if item.get("desc"):
            described.setdefault((item.get("name") or "").lower(), item)
    records = {
        api_name: {**known.get(api_name, {}), "apiName": api_name, "name": record.get("name") or api_name, "image": record.get("image")}
        for api_name, record in files["tft-item"]["data"].items()
    }
    by_name = {record["name"].lower(): api_name for api_name, record in records.items()}
    built_from = {part for record in records.values() for part in record.get("composition") or ()}
    items = {}
    for api_name, record in records.items():
        recipe = tuple(record.get("composition") or ())
        emblem = _emblem_trait(record, traits.values())
        items[api_name] = Item(
            api_name,
            record["name"],
            recipe,
            emblem,
            _radiant_base(record, by_name),
            api_name in built_from,
            _image(version, record),
            _is_defensive(recipe, defensive, offensive),
            api_name.startswith(artifact_starts),
            _item_text(record, described, traits.get(emblem or "")),
            _item_stats(record, described),
        )
    augments = {
        api_name: Augment(api_name, record.get("name") or api_name, render(record.get("description"), {}), _image(version, record), None)
        for api_name, record in files["tft-augments"]["data"].items()
    }
    return StaticData(units, traits, items, mutator, augments)
