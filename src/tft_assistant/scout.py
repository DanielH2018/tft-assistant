"""Scout a tournament lobby: what each player plays in ranked, how they place, and where they overlap.

Each player's recent ranked boards are named after the comps of a built snapshot, so the report
uses the page's comp names. A board that fields too little of every comp's core is named after
its strongest trait and its main carry instead, and counts as off-meta.

A tournament site names players by display name, not Riot ID. Riot finds an account only by
its exact name and tag, so the scout asks a name search first, then tries the display name with
common tags, and keeps the likeliest account: one in the operator's own region first, then the
highest ranked. The other accounts it found are kept, so a reader can tell when the guess may
be wrong and pass the right ID.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from functools import cache as remembered
from pathlib import Path
from typing import TYPE_CHECKING, Any

from tft_assistant.boards import Board, boards
from tft_assistant.competetft import Lobby
from tft_assistant.paths import state_path, write_whole
from tft_assistant.riot import (
    REGION_OF_PLATFORM,
    AlwaysFails,
    NotFound,
    Rank,
    RiotClient,
    RiotError,
    Unreachable,
)
from tft_assistant.tactics_tools import SearchFailed

if TYPE_CHECKING:
    from tft_assistant.sets import GameSet

CACHE_DIR = state_path("scout", "~/.cache/tft-assistant/scout")

GUESSED_TAGS = (
    "NA1",
    "NA",
    "NA2",
    "TFT",
    "000",
    "001",
    "1",
    "BR1",
    "LAN",
    "LAS",
    "OCE",
    "EUW",
    "KR1",
)
"""The tags tried with a display name, the commonest default tags first."""

CORE_FIT = 0.6
"""A board counts as a comp when it fields at least this share of the comp's core."""

POOL_SHARE = 0.2
POOL_GAMES = 2
"""A comp is in a player's pool when it is at least this share of their games, and this many."""

FORCES = 0.5
LEANS = 0.3
"""A player forces a comp played in at least half their games, and leans on one played in 30%."""

RECENT = 10

_TIERS = (
    "IRON",
    "BRONZE",
    "SILVER",
    "GOLD",
    "PLATINUM",
    "EMERALD",
    "DIAMOND",
    "MASTER",
    "GRANDMASTER",
    "CHALLENGER",
)
_DIVISIONS = ("IV", "III", "II", "I")
_APEX = {"MASTER", "GRANDMASTER", "CHALLENGER"}


def rank_text(rank: Rank | None) -> str:
    if rank is None:
        return "Unranked"
    tier = rank.tier.title()
    named = tier if rank.tier in _APEX else f"{tier} {rank.division}"
    return f"{named} · {rank.league_points} LP ({rank.wins}W–{rank.losses}L)"


def rank_strength(rank: Rank | None) -> tuple[int, int, int]:
    if rank is None:
        return (-1, -1, -1)
    division = _DIVISIONS.index(rank.division) if rank.division in _DIVISIONS else 0
    return (
        _TIERS.index(rank.tier) if rank.tier in _TIERS else -1,
        division,
        rank.league_points,
    )


@dataclass(frozen=True)
class Identity:
    display: str
    riot_id: str
    puuid: str
    platform: str
    rank: Rank | None
    guessed: bool
    """True when the scout chose the account from a guess, not from a Riot ID it was given."""
    others: tuple[str, ...] = ()
    """The other accounts a guess found, each with its platform and rank."""


def _game_names(display: str) -> list[str]:
    """The display name, and the name without a leading team tag such as "TM " in "TM Player"."""
    team, _, rest = display.partition(" ")
    return [display, rest] if rest and team.isupper() and len(team) <= 5 else [display]


class Unsure(RiotError):
    """Nothing was found, and a lookup failed, so the name may have an account all the same."""


class Unnamed(Unsure):
    """A guess found only accounts for which Riot's API answers 500 on every attempt."""


def _best(
    client: RiotClient,
    display: str,
    riot_ids: Sequence[str],
    home: str | None,
    *,
    given: bool,
) -> Identity | None:
    """The likeliest account of those the Riot IDs name: in the `home` region first, then the highest ranked.

    A guess passes over an account that has never played TFT, and one unranked this set: a
    common name matches many idle accounts, and an unranked one has no games to scout. A guess
    also passes over an account whose platform Riot's API cannot name: it answers 500 on every
    try for some accounts, and one such account would otherwise fail every guess beside it.

    Raises:
        Unnamed: a guess finds no account, and passed over some for which Riot's API always fails.
        Unsure: the same, and Riot's API failed for one of them in a way that can pass.
        RiotError: Riot's API failed on a given ID, or did not answer at all.
    """
    found = [client.account(*riot_id.rsplit("#", 1)) for riot_id in riot_ids]
    candidates = []
    unread: dict[str, RiotError] = {}
    for account in {a.puuid: a for a in found if a}.values():
        try:
            platform = client.tft_platform(account.puuid)
        except NotFound:
            continue
        except Unreachable:
            raise
        except RiotError as error:
            if given:
                raise
            unread[account.riot_id] = error
            continue
        rank = client.rank(platform, account.puuid)
        if rank or given:
            candidates.append((account, platform, rank))
    if not candidates and unread:
        problem = f"no ranked account matches this name, and Riot's API failed for {', '.join(unread)}; run it again"
        if all(isinstance(error, AlwaysFails) for error in unread.values()):
            raise Unnamed(f"{problem} after a day, or pass --riot-id")
        raise Unsure(f"{problem} or pass --riot-id")
    if not candidates:
        return None
    candidates.sort(
        key=lambda c: (REGION_OF_PLATFORM.get(c[1]) == home, rank_strength(c[2])),
        reverse=True,
    )
    (account, platform, rank), rest = candidates[0], candidates[1:]
    others = tuple(f"{a.riot_id} ({p}, {rank_text(r)})" for a, p, r in rest)
    return Identity(
        display, account.riot_id, account.puuid, platform, rank, not given, others
    )


def resolve(
    client: RiotClient,
    display: str,
    riot_id: str | None = None,
    home: str | None = None,
    search: Callable[[str], str | None] | None = None,
    *,
    guess: bool = True,
) -> Identity | None:
    """The account a display name belongs to, or None when nothing tried finds a ranked one.

    With `riot_id` the account is that ID's. Without it, `search` turns the name into a Riot ID
    first, when it is given. A search answers only with a player who has games this set, so its
    answer stands even when the player is still in placements and unranked. Otherwise every
    name and common tag pair is tried, unless `guess` is false: a guess costs a Riot request per
    pair, about twenty-six, where a search costs none.

    Raises:
        Unsure: the search or Riot's API failed on the way to finding no one.
        RiotError: Riot's API failed on an account that was named, or did not answer at all.
    """
    if riot_id:
        return _best(client, display, [riot_id], home, given=True)
    failure = None
    if search:
        for name in _game_names(display):
            try:
                hint = search(name)
            except SearchFailed as error:
                failure = error
                continue
            found = _best(client, display, [hint], home, given=True) if hint else None
            if found:
                return replace(found, guessed=True)
    if not guess:
        return None
    guesses = [f"{name}#{tag}" for name in _game_names(display) for tag in GUESSED_TAGS]
    found = _best(client, display, guesses, home, given=False)
    if found is None and failure:
        raise Unsure(
            f"no ranked account matches this name, and {failure}; run it again or pass --riot-id"
        )
    return found


_MISS = {"missing": 2}
"""The entry of a name nothing found. Releases before 0.2.55 wrote {"missing": True}, and wrote it
for a name whose lookups had failed too, so an entry of that form says nothing."""

_GUESS_AGAIN = timedelta(days=1)
"""How long a name keeps an `Unnamed` guess. Riot's API can answer 500 for an account on every try,
and a guess that meets one costs six requests for it."""


class IdBook:
    """The account chosen for each display name, kept between runs so a later round guesses no one twice.

    An ID the reader passed replaces a guess and stays. A kept account is read again only for
    its rank. A name that nothing found is kept as not found when every lookup answered, so a
    later run guesses it again only when the reader passes its ID. A name whose guess was `Unnamed`
    is guessed again after a day.
    """

    def __init__(self, path: Path = CACHE_DIR / "riot-ids.json") -> None:
        self._path = path
        entries = json.loads(path.read_text()) if path.exists() else {}
        self._entries: dict[str, dict[str, Any]] = {
            name: entry for name, entry in entries.items() if entry != {"missing": True}
        }

    def resolve(
        self,
        client: RiotClient,
        display: str,
        given: str | None,
        home: str | None,
        search: Callable[[str], str | None] | None = None,
        *,
        guess: bool = True,
    ) -> Identity | None:
        """The kept account, or `resolve`'s. With `guess` false a name nothing found is not kept as not found.

        Raises:
            Unnamed: the guess was so, on this call or within the last day. Only `search` looks for
                the name again within that day.
            RiotError: what else `resolve` raises.
        """
        kept = self._entries.get(display.casefold())
        unsure = None
        if kept and "unsure" in kept:
            if (
                not given
                and timedelta(0)
                <= datetime.now(UTC) - datetime.fromisoformat(kept["at"])
                < _GUESS_AGAIN
            ):
                unsure, guess = Unnamed(kept["unsure"]), False
            kept = None
        if not given and kept and kept.get("missing"):
            return None
        if not given and kept and "puuid" in kept:
            rank = client.rank(kept["platform"], kept["puuid"])
            return Identity(
                display,
                kept["riot_id"],
                kept["puuid"],
                kept["platform"],
                rank,
                kept["guessed"],
                tuple(kept["others"]),
            )
        if given or not kept:
            try:
                identity = resolve(client, display, given, home, search, guess=guess)
            except Unnamed as error:
                self._keep(
                    display, {"unsure": str(error), "at": datetime.now(UTC).isoformat()}
                )
                raise
            if identity is None and unsure:
                raise unsure
        else:
            identity = resolve(client, display, kept["riot_id"], home)
            if identity:
                identity = replace(
                    identity, guessed=kept["guessed"], others=tuple(kept["others"])
                )
        if identity:
            self._keep(
                display,
                {
                    "riot_id": identity.riot_id,
                    "puuid": identity.puuid,
                    "platform": identity.platform,
                    "guessed": identity.guessed,
                    "others": list(identity.others),
                },
            )
        elif guess and not given:
            self._keep(display, _MISS)
        return identity

    def _keep(self, display: str, entry: dict[str, Any]) -> None:
        self._entries[display.casefold()] = entry
        write_whole(self._path, json.dumps(self._entries, indent=1, ensure_ascii=False))


def your_account(
    client: RiotClient,
    me: str,
    given: str | None,
    book: IdBook,
    search: Callable[[str, str], str | None] | None,
) -> tuple[Identity, str | None, Callable[[str], str | None] | None]:
    """Your own account, its region, and `search` on its platform: what finding the other players starts from.

    `given` is your Riot ID, or None to take the kept account or guess one. You are never
    searched, because `search` needs the platform your account names. It is None when there is none.
    An answer is remembered and a failure is not, so asking again costs a request only after a failure.

    Raises:
        LookupError: nothing finds your account. Guessing the others without it would miss
            players the search finds, and the book would keep each miss.
        RiotError: Riot's API failed to look your account up.
    """
    mine = book.resolve(client, me, given, None)
    if mine is None:
        raise LookupError(
            f"no account matches {given or me!r}; pass your own with --riot-id"
        )
    on_home = remembered(lambda name: search(mine.platform, name)) if search else None
    return mine, REGION_OF_PLATFORM.get(mine.platform), on_home


class MatchCache:
    """Match payloads on disk. A finished match never changes, so a later run reads it here."""

    def __init__(self, directory: Path = CACHE_DIR / "matches") -> None:
        self._directory = directory

    def match(self, client: RiotClient, platform: str, match_id: str) -> dict[str, Any]:
        path = self._directory / f"{match_id}.json"
        if path.exists():
            return json.loads(path.read_text())
        match = client.match(platform, match_id)
        write_whole(path, json.dumps(match, separators=(",", ":")))
        return match


def match_window(
    client: RiotClient, identity: Identity, game_set: GameSet, games: int
) -> list[str]:
    """The IDs of a player's newest matches of a set's span, newest first, that `games` boards are read from.

    The window holds twice `games`, because some of a player's games are in other queues.
    """
    since = int(game_set.patches[0].starts.timestamp())
    return client.match_ids(
        identity.platform, identity.puuid, since=since, count=min(100, games * 2)
    )


def ranked_boards(
    client: RiotClient,
    identity: Identity,
    cache: MatchCache,
    game_set: GameSet,
    games: int,
) -> list[Board]:
    """A player's final boards from their newest ranked games of a set, newest first, at most `games`."""
    return boards_in(
        client,
        identity,
        match_window(client, identity, game_set, games),
        cache,
        game_set,
        games,
    )


def boards_in(
    client: RiotClient,
    identity: Identity,
    ids: Sequence[str],
    cache: MatchCache,
    game_set: GameSet,
    games: int,
) -> list[Board]:
    """A player's final boards from the ranked games of a set among `ids`, in their order, at most `games`.

    The set's ranked queue also carries games of an older set after a new one opens, so a game
    counts only when its payload names the set.
    """
    found = []
    for match_id in ids:
        match = cache.match(client, identity.platform, match_id)
        info = match["info"]
        if (
            info.get("queue_id") != game_set.ranked_queue
            or info.get("tft_set_number") != game_set.number
        ):
            continue
        players = [
            participant["puuid"] for participant in match["info"]["participants"]
        ]
        found.append(boards([match])[players.index(identity.puuid)])
        if len(found) == games:
            break
    return found


@dataclass(frozen=True)
class MetaComp:
    name: str
    core: frozenset[str]
    avg_placement: float


@dataclass(frozen=True)
class Meta:
    """The comps of one built snapshot, and the names of its units and traits."""

    label: str
    comps: tuple[MetaComp, ...]
    unit_names: Mapping[str, str]
    trait_names: Mapping[str, str]

    @classmethod
    def of(cls, snapshot: Mapping[str, Any], set_number: int) -> Meta:
        """The snapshot's comps and names.

        Raises:
            ValueError: the snapshot is of another set, whose comps say nothing about this one.
        """
        if (found := snapshot["selection"]["set"]) != set_number:
            raise ValueError(f"the source page is of set {found}, not set {set_number}")
        return cls(
            snapshot["label"],
            tuple(
                MetaComp(c["name"], frozenset(c["core"]), c["avg_placement"])
                for c in snapshot["comps"]
                if c["core"]
            ),
            {unit: facts["name"] for unit, facts in snapshot["units"].items()},
            {trait: facts["name"] for trait, facts in snapshot["traits"].items()},
        )

    def unit(self, unit: str) -> str:
        return self.unit_names.get(unit, unit)

    def trait(self, trait: str) -> str:
        return self.trait_names.get(trait, trait)


def _counted(trait_tier: int, trait_tiers: int) -> bool:
    """A trait counts as played when it is past its first breakpoint; a one-step trait never does."""
    return trait_tiers > 1 and trait_tier >= 2


def _carry(board: Board) -> str | None:
    held = [unit for unit in board.units if len(unit.items) >= 2]
    return (
        max(held, key=lambda unit: (len(unit.items), unit.stars)).character_id
        if held
        else None
    )


def comp_of(board: Board, meta: Meta) -> tuple[str, MetaComp | None]:
    """The name of the comp a board plays, and the snapshot's comp when it is one.

    Of the comps whose core the board fields enough of, the one it fields the most core units
    of wins: three units of a five-unit core say more than both units of a pair.
    """
    units = {unit.character_id for unit in board.units}
    fitting = [c for c in meta.comps if len(c.core & units) / len(c.core) >= CORE_FIT]
    if fitting:
        best = max(
            fitting,
            key=lambda c: (len(c.core & units), len(c.core & units) / len(c.core)),
        )
        return best.name, best
    played = [
        (t.tier, t.units, name)
        for name, t in board.riot_traits.items()
        if _counted(t.tier, t.tiers)
    ]
    trait = meta.trait(max(played)[2]) if played else ""
    carry = _carry(board)
    return " ".join(
        part for part in ("Off-meta:", trait, meta.unit(carry) if carry else "") if part
    ), None


@dataclass(frozen=True)
class CompPlay:
    name: str
    games: int
    share: float
    avg_placement: float
    top4: float
    meta_avg: float | None
    """The comp's average placement across the snapshot's ladder games, or None when off-meta."""


@dataclass(frozen=True)
class Profile:
    identity: Identity
    games: int
    avg_placement: float
    top4: float
    win_rate: float
    recent: tuple[int, ...]
    """Placements of the newest games, newest first."""
    comps: tuple[CompPlay, ...]
    """Most played first."""
    traits: tuple[tuple[str, int], ...]
    carries: tuple[tuple[str, int], ...]
    avg_level: float

    @property
    def pool(self) -> tuple[CompPlay, ...]:
        return tuple(
            c for c in self.comps if c.share >= POOL_SHARE and c.games >= POOL_GAMES
        )

    @property
    def off_meta(self) -> float:
        """The share of games whose board fits none of the snapshot's comps."""
        return sum(c.share for c in self.comps if c.meta_avg is None)

    @property
    def style(self) -> str:
        if not self.comps:
            return "No ranked games this set"
        top = self.comps[0]
        if top.share >= FORCES:
            return f"Forces {top.name}"
        if top.share >= LEANS:
            return f"Leans on {top.name}"
        return f"Flexes: {len(self.comps)} comps in {self.games} games"


def profile(identity: Identity, played: Sequence[Board], meta: Meta) -> Profile:
    named: dict[str, list[Board]] = defaultdict(list)
    meta_avg: dict[str, float | None] = {}
    traits: Counter[str] = Counter()
    carries: Counter[str] = Counter()
    for board in played:
        name, comp = comp_of(board, meta)
        named[name].append(board)
        meta_avg[name] = comp.avg_placement if comp else None
        traits.update(
            meta.trait(t)
            for t, line in board.riot_traits.items()
            if _counted(line.tier, line.tiers)
        )
        carries.update(
            meta.unit(u.character_id) for u in board.units if len(u.items) >= 3
        )
    total = len(played)
    comps = sorted(
        (
            CompPlay(
                name,
                len(group),
                len(group) / total,
                sum(b.placement for b in group) / len(group),
                sum(b.placement <= 4 for b in group) / len(group),
                meta_avg[name],
            )
            for name, group in named.items()
        ),
        key=lambda c: (-c.games, c.avg_placement),
    )
    return Profile(
        identity,
        total,
        sum(b.placement for b in played) / total if total else 0.0,
        sum(b.placement <= 4 for b in played) / total if total else 0.0,
        sum(b.placement == 1 for b in played) / total if total else 0.0,
        tuple(b.placement for b in played[:RECENT]),
        tuple(comps),
        tuple(traits.most_common(6)),
        tuple(carries.most_common(5)),
        sum(b.level for b in played) / total if total else 0.0,
    )


@dataclass(frozen=True)
class Seat:
    display: str
    profile: Profile | None
    problem: str | None = None
    """Why the seat has no profile."""


@dataclass(frozen=True)
class Contest:
    comp: str
    players: tuple[tuple[str, float], ...]
    """Each seat whose pool holds the comp, with the comp's share of their games."""


def contests(seats: Sequence[Seat]) -> list[Contest]:
    """The comps in the pools of the lobby's players, the most contested first."""
    holders: dict[str, list[tuple[str, float]]] = defaultdict(list)
    for seat in seats:
        for comp in seat.profile.pool if seat.profile else ():
            holders[comp.name].append((seat.display, comp.share))
    found = [
        Contest(comp, tuple(sorted(players, key=lambda p: -p[1])))
        for comp, players in holders.items()
    ]
    return sorted(
        found, key=lambda c: (-len(c.players), -sum(share for _, share in c.players))
    )


@dataclass(frozen=True)
class Report:
    lobby: Lobby
    me: Seat
    opponents: tuple[Seat, ...]
    contests: tuple[Contest, ...]
    meta_label: str
    since: datetime
    games: int
    """The most ranked games read per player."""
    built_at: datetime


def scout(
    client: RiotClient,
    lobby: Lobby,
    me: str,
    meta: Meta,
    *,
    game_set: GameSet,
    games: int,
    given_ids: Mapping[str, str],
    book: IdBook,
    cache: MatchCache,
    search: Callable[[str, str], str | None] | None = None,
    log: Callable[[str], None] = print,
) -> Report:
    """Profile every player of a lobby.

    An opponent the scout cannot find, and a player whose games it cannot read, keeps a seat with
    the reason.

    `search` takes a platform and a name and returns a Riot ID, or None, or raises `SearchFailed`.
    The scout searches your own platform, so it looks for no one until `your_account` finds yours,
    and raises what that raises.
    """
    given = {name.casefold(): riot_id for name, riot_id in given_ids.items()}
    order = sorted(lobby.players, key=lambda name: name.casefold() != me.casefold())
    you = order[0]
    mine, home, on_home = your_account(
        client, you, given.get(you.casefold()), book, search
    )
    seats = []
    for display in order:
        try:
            identity = (
                mine
                if display == you
                else book.resolve(
                    client, display, given.get(display.casefold()), home, on_home
                )
            )
            if identity is None:
                seats.append(
                    Seat(
                        display,
                        None,
                        "no ranked account matches this name; pass --riot-id",
                    )
                )
                log(f"{display}: no account found")
                continue
            played = ranked_boards(client, identity, cache, game_set, games)
            seats.append(Seat(display, profile(identity, played, meta)))
            log(
                f"{display}: {identity.riot_id} on {identity.platform}, {len(played)} ranked games"
            )
        except RiotError as error:
            seats.append(
                Seat(
                    display,
                    None,
                    str(error)
                    if isinstance(error, Unsure)
                    else f"Riot's API failed: {error}",
                )
            )
            log(f"{display}: {error}")
    since = game_set.patches[0].starts
    return Report(
        lobby,
        seats[0],
        tuple(seats[1:]),
        tuple(contests(seats)),
        meta.label,
        since,
        games,
        datetime.now(UTC),
    )
