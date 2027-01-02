"""The lobbies of a tournament stage, read from the data its server embeds in the page.

The tournament site renders the page with Next.js, which ships the data behind it as a stream of
`self.__next_f.push([1, "<text>"])` calls. Each heat of the stage is one JSON object in that
stream, holding its lobbies in station order. A lobby names its players by their display name
on the site, which is not their Riot ID.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

import httpx

_PUSH = re.compile(r"self\.__next_f\.push\((\[.*?\])\)</script>", re.S)
_HEAT = '{"__typename":"CompeteHeatStandings"'


@dataclass(frozen=True)
class Lobby:
    heat: str
    station: int
    """The lobby's place in its heat, counted from 1, as the site numbers its stations."""
    players: tuple[str, ...]
    """Display names on the site, in the order the site lists them."""


def _stream(page: str) -> str:
    pushed = (json.loads(call) for call in _PUSH.findall(page))
    return "".join(
        chunk[1] for chunk in pushed if len(chunk) > 1 and isinstance(chunk[1], str)
    )


def lobbies(page: str) -> list[Lobby]:
    """Every lobby of the stage a page shows, heat by heat."""
    stream, decoder, found = _stream(page), json.JSONDecoder(), []
    for start in (match.start() for match in re.finditer(re.escape(_HEAT), stream)):
        heat, _ = decoder.raw_decode(stream, start)
        for station, lobby in enumerate(heat["lobbies"], 1):
            names = tuple(p["displayName"] for p in lobby["standings"]["participants"])
            found.append(Lobby(heat["name"], station, names))
    return found


def lobby_of(page: str, player: str) -> Lobby:
    """The lobby a player is seated in, matching their display name without regard to case.

    Raises:
        LookupError: no lobby on the page seats the player, or the stage seats no one yet,
            as a later round does until the round before it ends.
    """
    wanted = player.casefold()
    found = lobbies(page)
    if not any(lobby.players for lobby in found):
        raise LookupError(
            "the stage seats no one yet; run the scout again once its lobbies are drawn"
        )
    for lobby in found:
        if any(name.casefold() == wanted for name in lobby.players):
            return lobby
    raise LookupError(f"no lobby on the page seats {player!r}")


def stage_page(url: str) -> str:
    response = httpx.get(
        url,
        follow_redirects=True,
        timeout=30.0,
        headers={"User-Agent": "tft-assistant"},
    )
    response.raise_for_status()
    return response.text
