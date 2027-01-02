"""Riot's patch notes, for the patches a set's calendar does not list.

A match payload carries no patch number, so a set's calendar names each patch and when it
started. Riot publishes the notes of each patch on the TFT site's list of game updates, whose
page carries every article as data: the address, which names the patch, and the time it was
published. `sets.GameSet` works out from that time when the patch before ends and this one starts.

The page is fetched at most once in `_MAX_AGE_SECONDS`. A fetch that fails, or a page this
cannot read, leaves the last copy in use, and a build with no copy has the calendar alone.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from tft_assistant.downloads import DownloadFailed, download, kept

URL = "https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/"

_MAX_AGE_SECONDS = 6 * 3600
_CACHE_NAME = "patch-notes.json"
_DATA = re.compile(
    r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', re.DOTALL
)
_SLUG = re.compile(r"/teamfight-tactics-patch-(\d+)-(\d+[a-z]?)/?$")


def parse(html: str) -> tuple[tuple[str, datetime], ...]:
    """Each patch the page has notes for, as (name, when the notes came out), oldest first.

    A page without its data, or with data this cannot read, has none.
    """
    found = _DATA.search(html)
    try:
        data = json.loads(found.group(1)) if found else None
    except ValueError:
        return ()
    patches = {}
    for record in _records(data):
        url = record["action"]["payload"]["url"]
        match = _SLUG.search(url)
        try:
            published = datetime.fromisoformat(
                record["analytics"]["publishDate"]
            ).astimezone(UTC)
        except KeyError, TypeError, ValueError:
            continue
        if match:
            name = f"{match[1]}.{match[2]}"
            patches[name] = (name, published)
    return tuple(sorted(patches.values(), key=lambda patch: patch[1]))


def _records(node: object) -> Iterator[dict[str, Any]]:
    if isinstance(node, dict):
        action = node.get("action")
        if isinstance(action, dict) and isinstance(
            (action.get("payload") or {}).get("url"), str
        ):
            yield node
        for value in node.values():
            yield from _records(value)
    elif isinstance(node, list):
        for value in node:
            yield from _records(value)


def _dated(content: bytes) -> tuple[tuple[str, datetime], ...]:
    # A copy kept by a release before 0.2.64 has a third column.
    return tuple(
        (name, datetime.fromisoformat(out)) for name, out, *_ in json.loads(content)
    )


def published(
    set_number: int,
    *,
    cache: Path | None = None,
    fetch: Callable[[str], bytes] = download,
) -> tuple[tuple[str, datetime], ...]:
    """The set's patches with published notes. The copy the cache keeps is the patches, not the page."""

    def patches(url: str) -> bytes:
        return json.dumps(
            [(name, out.isoformat()) for name, out in parse(fetch(url).decode())]
        ).encode()

    try:
        found = kept(
            URL,
            _CACHE_NAME,
            _dated,
            max_age=_MAX_AGE_SECONDS,
            cache=cache,
            fetch=patches,
        )
    except DownloadFailed as failure:
        print(f"the calendar has the set file's patches alone: {failure}", flush=True)
        return ()
    return tuple(
        (name, out) for name, out in found if name.split(".")[0] == str(set_number)
    )
