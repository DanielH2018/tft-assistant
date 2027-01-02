"""Fetch a tournament's whole field ahead of time, so a later lobby scout reads its players from disk.

A stage seats a thousand players or more, and a personal key reads about 3,000 requests an
hour, so the field takes hours. The run spends the key breadth-first, so a run stopped early
still leaves every player partly read:

1. each player's account, from the name search alone;
2. each found player's newest `FIRST_GAMES` ranked games, the highest ranked first;
3. a tag guess for each name the search did not find, about twenty-six requests each;
4. each player's games up to the scout's limit.

A stopped run starts again where it stopped. The `IdBook` keeps the accounts and the names
nothing found, the `MatchCache` keeps the matches, and `Windows` keeps each player's match IDs.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from tft_assistant.paths import write_whole
from tft_assistant.riot import RiotClient, RiotError
from tft_assistant.scout.report import (
    CACHE_DIR,
    Identity,
    IdBook,
    MatchCache,
    rank_strength,
    boards_in,
    match_window,
    your_account,
)

if TYPE_CHECKING:
    from tft_assistant.sets import GameSet

FIRST_GAMES = 10

REQUESTS_PER_HOUR = 3000
"""What a personal key's 100 requests per 2 minutes allow on one region, where a field's matches all route."""


class Windows:
    """Each player's match IDs, as `match_window` read them for a set, one JSON line per player.

    A window spans one set. The file is written with the lines of the set being read alone.
    """

    def __init__(self, path: Path = CACHE_DIR / "windows.jsonl") -> None:
        self._path = path
        lines = path.read_text().splitlines() if path.exists() else []
        self._kept: dict[str, dict[str, Any]] = {
            kept["puuid"]: kept for kept in map(json.loads, lines)
        }

    def ids(
        self, client: RiotClient, identity: Identity, game_set: GameSet, games: int
    ) -> list[str]:
        if self._kept.get(identity.puuid, {}).get("set") != game_set.number:
            window = match_window(client, identity, game_set, games)
            self._kept = {
                puuid: kept
                for puuid, kept in self._kept.items()
                if kept.get("set") == game_set.number
            }
            self._kept[identity.puuid] = {
                "puuid": identity.puuid,
                "set": game_set.number,
                "ids": window,
            }
            write_whole(
                self._path,
                "".join(json.dumps(kept) + "\n" for kept in self._kept.values()),
            )
        return self._kept[identity.puuid]["ids"]


@dataclass(frozen=True)
class Field:
    found: tuple[Identity, ...]
    """The players whose account and games were read."""
    missing: tuple[str, ...]
    """The display names nothing found: each needs its Riot ID passed by hand."""
    failed: tuple[tuple[str, str], ...]
    """Each display name whose lookups or games failed to load, with the error. A rerun tries them again."""


def prefetch(
    client: RiotClient,
    players: Sequence[str],
    me: str,
    *,
    game_set: GameSet,
    games: int,
    given_ids: Mapping[str, str],
    book: IdBook,
    cache: MatchCache,
    windows: Windows,
    search: Callable[[str, str], str | None] | None = None,
    log: Callable[[str], None] = print,
) -> Field:
    """Read every player's account and newest `games` ranked games into the caches a lobby scout reads.

    Your own account comes first, from the book or `given_ids`, as it does in a scout, and this
    raises what `your_account` raises.
    """
    given = {name.casefold(): riot_id for name, riot_id in given_ids.items()}
    mine, home, on_home = your_account(
        client, me, given.get(me.casefold()), book, search
    )
    first_spelling: dict[str, str] = {}
    for name in players:
        first_spelling.setdefault(name.casefold(), name)
    others = [
        name for folded, name in first_spelling.items() if folded != me.casefold()
    ]
    found: dict[str, Identity] = {me: mine}
    failed: dict[str, str] = {}

    def attempt(display: str, step: Callable[[], Identity | None]) -> None:
        try:
            identity = step()
        except RiotError as error:
            failed[display] = str(error)
            log(f"{display}: {error}")
            return
        failed.pop(display, None)
        if identity:
            found[display] = identity

    def read(depth: int) -> None:
        ranked = sorted(
            found.items(), key=lambda pair: rank_strength(pair[1].rank), reverse=True
        )
        for n, (display, identity) in enumerate(ranked, 1):

            def step(identity: Identity = identity) -> Identity:
                boards_in(
                    client,
                    identity,
                    windows.ids(client, identity, game_set, games),
                    cache,
                    game_set,
                    depth,
                )
                return identity

            attempt(display, step)
            if n % 50 == 0 or n == len(ranked):
                log(f"{depth} games: {n}/{len(ranked)} players read")

    most = (len(others) + 1) * (games + 1)
    log(
        f"{len(others) + 1} players: at most {most} match requests, less the cached ones,"
        f" about {most / REQUESTS_PER_HOUR:.1f} hours on a key nobody else spends"
    )
    for display in others:
        attempt(
            display,
            lambda display=display: book.resolve(
                client,
                display,
                given.get(display.casefold()),
                home,
                on_home,
                guess=False,
            ),
        )
    unfound = [name for name in others if name not in found and name not in failed]
    log(
        f"{len(found)} accounts found; {len(unfound)} names left to guess: {', '.join(unfound)}"
    )
    read(min(FIRST_GAMES, games))
    for display in unfound:
        attempt(
            display,
            lambda display=display: book.resolve(client, display, None, home, on_home),
        )
    read(games)
    missing = tuple(name for name in others if name not in found and name not in failed)
    read_whole = tuple(
        identity for display, identity in found.items() if display not in failed
    )
    return Field(read_whole, missing, tuple(failed.items()))
