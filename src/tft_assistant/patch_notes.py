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
import time
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from tft_assistant.static_data import CACHE_DIR

SITE = "https://teamfighttactics.leagueoflegends.com"
URL = f"{SITE}/en-us/news/game-updates/"

_MAX_AGE_SECONDS = 6 * 3600
_CACHE_NAME = "patch-notes.json"
_DATA = re.compile(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', re.DOTALL)
_SLUG = re.compile(r"/teamfight-tactics-patch-(\d+)-(\d+[a-z]?)/?$")


def parse(html: str) -> tuple[tuple[str, datetime, str], ...]:
    """Each patch the page has notes for, as (name, when the notes came out, notes address), oldest first.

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
            published = datetime.fromisoformat(record["analytics"]["publishDate"]).astimezone(UTC)
        except (KeyError, TypeError, ValueError):
            continue
        if match:
            name = f"{match[1]}.{match[2]}"
            patches[name] = (name, published, SITE + url.rstrip("/").removeprefix(SITE) + "/")
    return tuple(sorted(patches.values(), key=lambda patch: patch[1]))


def _records(node: Any) -> Iterator[dict[str, Any]]:
    if isinstance(node, dict):
        action = node.get("action")
        if isinstance(action, dict) and isinstance((action.get("payload") or {}).get("url"), str):
            yield node
        for value in node.values():
            yield from _records(value)
    elif isinstance(node, list):
        for value in node:
            yield from _records(value)


def _get(url: str) -> str:
    response = httpx.get(url, timeout=30.0, follow_redirects=True, headers={"User-Agent": "tft-assistant (a personal comp reference)"})
    response.raise_for_status()
    return response.text


def published(set_number: int, *, cache: Path | None = None, fetch: Callable[[str], str] = _get) -> tuple[tuple[str, datetime, str], ...]:
    """The set's patches with published notes, from a copy no older than `_MAX_AGE_SECONDS` where one can be had."""
    kept = (cache or CACHE_DIR) / _CACHE_NAME
    if not kept.exists() or time.time() - kept.stat().st_mtime > _MAX_AGE_SECONDS:
        try:
            found = parse(fetch(URL))
        except httpx.HTTPError as failure:
            print(f"kept the cached {_CACHE_NAME}: the download failed: {failure}", flush=True)
            found = ()
        else:
            if not found:
                print(f"the patch notes page lists no patch, so it may have changed: {URL}", flush=True)
        # A page with no patches is a changed page or a failed fetch, and does not replace a copy that has them.
        if found:
            kept.parent.mkdir(parents=True, exist_ok=True)
            kept.write_text(json.dumps([(name, out.isoformat(), notes) for name, out, notes in found]))
    if not kept.exists():
        return ()
    return tuple(
        (name, datetime.fromisoformat(out), notes)
        for name, out, notes in json.loads(kept.read_text())
        if name.split(".")[0] == str(set_number)
    )
