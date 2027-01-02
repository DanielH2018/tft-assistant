"""A Riot ID from a player's name alone, through a statistics site's player search.

Riot finds an account only by its exact name and tag. The search answers a name without a tag on
one platform, with the player whose games of a set the site holds, and it matches loosely:
"CanSpell" can find "TM CnSpell". The API is the site's own and undocumented, so an answer is a guess for a reader to confirm, and an answer of another shape is a failure.
"""

from __future__ import annotations

from urllib.parse import quote

import httpx

BASE = "https://ap.tft.tools"


class SearchFailed(Exception):
    """The search gave no answer, which says nothing about the name."""


def riot_id(
    platform: str,
    name: str,
    set_number: int,
    *,
    transport: httpx.BaseTransport | None = None,
) -> str | None:
    """The Riot ID the search finds for a name on a platform, or None when it finds no one.

    The site numbers a set as ten times its number: Set 18 is 180 and Set 19 is 190.

    Raises:
        SearchFailed: the site did not answer, or answered with something else than players.
    """
    season = set_number * 10
    url = f"{BASE}/player/stats/{platform}/{quote(name.lower(), safe='')}/{season}/1"
    try:
        with httpx.Client(
            timeout=15.0, transport=transport, headers={"User-Agent": "tft-assistant"}
        ) as http:
            response = http.get(url)
        if response.status_code == 404:
            return None
        matches = response.raise_for_status().json()["matches"]
        info = matches[0]["info"] if matches else None
        return f"{info['name']}#{info['tag']}" if info else None
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        raise SearchFailed(f"the player search failed: {error!r}") from error
