"""A Riot ID from a player's name alone, through tactics.tools' player search.

Riot finds an account only by its exact name and tag. tactics.tools answers a name without a
tag on one platform, with the player whose games of a set it holds, and it matches loosely:
"CanSpell" can find "TM CnSpell". The API is tactics.tools' own and undocumented, so
any failure counts as no answer, and an answer is a guess for a reader to confirm.
"""

from __future__ import annotations

from urllib.parse import quote

import httpx

BASE = "https://ap.tft.tools"


def riot_id(platform: str, name: str, set_number: int, *, transport: httpx.BaseTransport | None = None) -> str | None:
    """The Riot ID tactics.tools finds for a name on a platform, or None when it finds no one.

    tactics.tools numbers a set as ten times its number: Set 18 is 180 and Set 19 is 190.
    """
    season = set_number * 10
    url = f"{BASE}/player/stats/{platform}/{quote(name.lower(), safe='')}/{season}/1"
    try:
        with httpx.Client(timeout=15.0, transport=transport, headers={"User-Agent": "tft-assistant"}) as http:
            response = http.get(url)
        matches = response.json().get("matches") if response.is_success else None
        info = matches[0]["info"] if matches else None
        return f"{info['name']}#{info['tag']}" if info else None
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        return None
