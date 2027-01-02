"""TFT Academy's comp guides and augment list, for what the match data cannot give.

No match records an augment, so the page derives none. TFT Academy publishes a guide for each
comp of its tier list, and a guide names its augments by Riot's own ids and gives its advice
for the comp and for each stage. The build reads the
tier list's page, which carries every guide as data, and gives each comp the guide that
describes it. The reader's own augments for a comp still come first on the page.

The site's list of a set's augments gives each one's tier and the picks that offer it, by Riot's
own ids. The build reads them where the game's data states neither, as in Set 19.

A page is fetched at most once in `_MAX_AGE_SECONDS`. A fetch that fails leaves the last
copy in use, and a build with no copy has no guides: the comps are built all the same.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from tft_assistant.downloads import DownloadFailed, download, kept
from tft_assistant.static_data import StaticData

URL = "https://tftacademy.com/tierlist/comps"
AUGMENTS_URL = "https://tftacademy.com/api/assets/augments?set={number}"
GUIDE_URL = "https://tftacademy.com/tierlist/comps/{slug}"

_MAX_AGE_SECONDS = 6 * 3600
_CACHE_NAME = "academy-comps.html"
_MARKER = '\\"compSlug\\"'
_TIERS = "SABC"
"""The tiers of the published list, best first. A guide of any other tier is a draft or a joke."""
_CORE_HELD = 0.75
_PICKS = {"2-1": 1, "3-2": 2, "4-2": 3}
"""The number `Augment.stages` gives each pick."""


@dataclass(frozen=True)
class Guide:
    title: str
    slug: str
    tier: str
    carry: str
    """The unit the guide is built around."""
    units: frozenset[str]
    """Its final board."""
    augments: tuple[str, ...]
    priority: tuple[str, ...]
    """The kinds of augment to take, the first before the rest, as the guide words them."""
    tip: str = ""
    """Its advice on the comp as a whole."""
    stages: tuple[tuple[str, str], ...] = ()
    """Its advice for each stage, as (stage, advice), in the guide's order."""


def parse(html: str, set_number: int) -> tuple[Guide, ...]:
    """The published guides of one set that a tier list page carries, in the page's order.

    The page holds its data as JSON inside a JavaScript string. A page without that string, or
    with one this cannot read, has no guides. A guide that cannot be read is left out, with a
    line that names it, and the others are kept.
    """
    at = html.find(_MARKER)
    if at < 0:
        return ()
    start = at
    while start > 0 and not (html[start] == '"' and html[start - 1] != "\\"):
        start -= 1
    end = at
    while end < len(html) and not (
        html[end] == '"' and (len(html[:end]) - len(html[:end].rstrip("\\"))) % 2 == 0
    ):
        end += 1
    try:
        records = json.loads(json.loads(html[start : end + 1]))["guides"]
    except ValueError, KeyError, TypeError:
        return ()
    if not isinstance(records, list):
        return ()
    found = []
    for place, record in enumerate(records, 1):
        try:
            if (
                record.get("set") == set_number
                and record.get("isPublic")
                and record.get("tier") in _TIERS
            ):
                found.append(_guide(record))
        except (AttributeError, KeyError, TypeError) as failure:
            named = isinstance(record, dict) and (
                record.get("compSlug") or record.get("title")
            )
            print(
                f"skipped a TFT Academy guide that could not be read, {named or f'number {place}'!r}: {failure!r}",
                flush=True,
            )
    return tuple(found)


def _guide(record: dict[str, Any]) -> Guide:
    return Guide(
        record["title"],
        record["compSlug"],
        record["tier"],
        (record.get("mainChampion") or {}).get("apiName", ""),
        frozenset(unit["apiName"] for unit in record.get("finalComp") or ()),
        tuple(
            augment["apiName"]
            for augment in record.get("augments") or ()
            if not augment.get("disabled")
        ),
        tuple(record.get("augmentTypes") or ()),
        (record.get("augmentsTip") or "").strip(),
        tuple(
            (note["stage"], note["tip"].strip())
            for note in record.get("tips") or ()
            if note.get("stage") and (note.get("tip") or "").strip()
        ),
    )


def kept_page[Found](
    url: str,
    name: str,
    read: Callable[[str], Found | None],
    *,
    cache: Path | None = None,
    fetch: Callable[[str], bytes] = download,
) -> Found | None:
    """What `read` finds in a page of the site, or None where neither the site nor the cache has one it can read."""
    try:
        return kept(
            url,
            name,
            lambda content: read(content.decode()),
            max_age=_MAX_AGE_SECONDS,
            cache=cache,
            fetch=fetch,
        )
    except DownloadFailed as failure:
        print(f"the page goes without it: {failure}", flush=True)
        return None


def guides(
    set_number: int,
    *,
    cache: Path | None = None,
    fetch: Callable[[str], bytes] = download,
) -> tuple[Guide, ...]:
    """The set's published guides."""
    return (
        kept_page(
            URL,
            _CACHE_NAME,
            lambda html: parse(html, set_number),
            cache=cache,
            fetch=fetch,
        )
        or ()
    )


@dataclass(frozen=True)
class Offer:
    """What the site says of one augment."""

    name: str
    tier: int
    """1 silver, 2 gold, 3 prismatic."""
    stages: tuple[int, ...]


def parse_offers(text: str, set_number: int) -> dict[str, Offer]:
    """The set's augments in the site's list, by Riot's ids; empty for a list this cannot read or of another set."""
    try:
        return {
            record["apiName"]: Offer(
                record["name"],
                record["tier"],
                tuple(
                    sorted(
                        _PICKS[stage]
                        for stage in record["stages"] or ()
                        if stage in _PICKS
                    )
                ),
            )
            for record in json.loads(text)["augments"]
            if record["set"] == set_number and record["tier"] in (1, 2, 3)
        }
    except ValueError, KeyError, TypeError:
        return {}


def offers(
    set_number: int,
    *,
    cache: Path | None = None,
    fetch: Callable[[str], bytes] = download,
) -> dict[str, Offer]:
    """The set's augments as TFT Academy lists them."""
    url = AUGMENTS_URL.format(number=set_number)
    return (
        kept_page(
            url,
            "academy-augments.json",
            lambda text: parse_offers(text, set_number),
            cache=cache,
            fetch=fetch,
        )
        or {}
    )


def with_offers(static: StaticData, listed: dict[str, Offer]) -> StaticData:
    """`static` with the tier and the picks of each augment whose data states no tier.

    The site can list an augment under another id than the game's file. Such an augment takes what
    every augment of its name agrees on.
    """
    named: dict[str, list[Offer]] = {}
    for offer in listed.values():
        named.setdefault(offer.name, []).append(offer)
    augments = {}
    for api_name, augment in static.augments.items():
        same = [listed[api_name]] if api_name in listed else named.get(augment.name, [])
        tiers, stages = {offer.tier for offer in same}, {offer.stages for offer in same}
        if augment.tier is None and len(tiers) == 1:
            augment = replace(
                augment,
                tier=tiers.pop(),
                stages=stages.pop() if len(stages) == 1 else (),
            )
        augments[api_name] = augment
    return replace(static, augments=augments)


def guide_for(
    core: Sequence[str], carries: Sequence[str], found: Sequence[Guide]
) -> Guide | None:
    """The guide that describes a comp, or None.

    A guide describes a comp when it is built around one of the comp's key units and its final
    board holds `_CORE_HELD` of the comp's core. Among those, the one built around the comp's
    own carry wins, then the one whose board holds more of the core, then the better tier.
    """
    fits = [
        (
            guide.carry != (carries[0] if carries else None),
            -len(guide.units & set(core)) / len(core),
            _TIERS.index(guide.tier),
            place,
            guide,
        )
        for place, guide in enumerate(found)
        if core
        and (guide.carry in carries or guide.carry in core)
        and len(guide.units & set(core)) / len(core) >= _CORE_HELD
    ]
    return min(fits)[-1] if fits else None
