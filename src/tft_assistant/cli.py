from __future__ import annotations

import argparse
import re
import tempfile
import time
from collections import Counter
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from tft_assistant.boards import boards
from tft_assistant.build import build_site
from tft_assistant.comp_ids import CompIds
from tft_assistant.crawl import MIN_PLAYERS, crawl_and_prune, crawl_platforms
from tft_assistant import academy, academy_tables, explorer
from tft_assistant.edits import Edits
from tft_assistant.icons import mirror
from tft_assistant.paths import prune_unnamed
from tft_assistant.refresh import refresh
from tft_assistant.riot import CRAWLED_PLATFORMS, RiotClient, load_key
from tft_assistant.serve import dev_server, server
from tft_assistant.sets import GameSet, latest_set_number
from tft_assistant.static_data import StaticData
from tft_assistant.store import Selection, Store

if TYPE_CHECKING:
    from tft_assistant.comps import CompReport

MIN_BOARDS = 1000
"""A selection with fewer boards gets no snapshot: clustering that few finds noise, not comps."""

_MATCH_BOARDS = 8

MAX_MATCHES = 20_000
"""A selection with more matches is analysed from its newest 20,000, about 160,000 boards.

An unattended store grows by tens of thousands of matches a day, and a build holds every board
of a selection in memory: 13,600 matches took 790 MB on 2026-11-26. The cap keeps a build near
1 GB however long the store has run.
"""

_MECHANIC_FIELD = re.compile(r"encounter|portal|unlock|augment", re.IGNORECASE)
_PLAYER_FIELDS = {"puuid", "riotIdGameName", "riotIdTagline", "participants"}


def _keys_matching(
    node: object, pattern: re.Pattern[str], path: str = ""
) -> Iterator[str]:
    if isinstance(node, dict):
        for key, value in node.items():
            here = f"{path}.{key}" if path else key
            if pattern.search(key):
                yield here
            yield from _keys_matching(value, pattern, here)
    elif isinstance(node, list) and node:
        yield from _keys_matching(node[0], pattern, f"{path}[]")


def describe_match(match: dict[str, Any]) -> list[str]:
    """What one match payload holds, with no field that identifies a player."""
    info = match["info"]
    boards = sorted(info["participants"], key=lambda p: p["placement"])
    winner = boards[0]
    lines = [
        f"metadata fields: {sorted(set(match['metadata']) - _PLAYER_FIELDS)}",
        f"info fields: {sorted(set(info) - _PLAYER_FIELDS)}",
        *(
            f"info.{name}: {info.get(name)!r}"
            for name in sorted(info)
            if not isinstance(info[name], (list, dict))
        ),
        f"participant fields: {sorted(set(winner) - _PLAYER_FIELDS)}",
        "placement, level, last_round, units, augments, gold_left:",
        *(
            f"  {p['placement']}  {p.get('level')}  {p.get('last_round')}  {len(p['units'])}"
            f"  {len(p.get('augments') or [])}  {p.get('gold_left')}"
            for p in boards
        ),
        f"unit fields: {sorted(winner['units'][0])}",
        *(f"  unit: {unit}" for unit in winner["units"]),
        f"trait fields: {sorted(winner['traits'][0])}",
        *(f"  trait: {trait}" for trait in winner["traits"]),
        f"fields naming a set mechanic: {sorted(set(_keys_matching(match, _MECHANIC_FIELD)))}",
    ]
    return lines


def probe(client: RiotClient, platform: str) -> list[str]:
    players = [player for listed in client.ladder(platform) for player in listed]
    lines = [f"{platform} players by tier: {dict(Counter(p.tier for p in players))}"]
    since = int(time.time()) - 2 * 86400
    for player in players:
        ids = client.match_ids(platform, player.puuid, since=since, count=20)
        if ids:
            lines.append(
                f"one {player.tier} player has {len(ids)} matches in the last 2 days"
            )
            lines += describe_match(client.match(platform, ids[0]))
            break
    lines += [
        f"rate limit, {bucket}: {limits}"
        for bucket, limits in sorted(client.limits_seen.items())
    ]
    return lines


def _moment(text: str) -> datetime:
    moment = datetime.fromisoformat(text)
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def comp_lines(report: CompReport, static: StaticData, top: int) -> list[str]:
    def names(units: tuple[str, ...]) -> str:
        return ", ".join(static.units[unit].name for unit in units)

    lines = [
        f"{report.boards} boards, {len(report.comps)} comps, {report.unclassified:.1%} unclassified"
    ]
    for comp in sorted(report.comps, key=lambda comp: -comp.share)[:top]:
        trait = (
            static.traits[comp.main_trait].name
            if comp.main_trait in static.traits
            else "?"
        )
        lines.append(
            f"{comp.share:5.1%}  avg {comp.avg_placement:.2f}  top4 {comp.top4:.0%}  win {comp.win_rate:.0%}"
            f"  {trait} / {names(comp.carries) or '?'}  core: {names(comp.core)}"
        )
        lines.append(
            f"        full    {comp.full_boards} of {comp.boards} boards, avg {comp.full_avg:.2f}; the lines below read these"
        )
        lines += [
            "        flex "
            + "  |  ".join(
                f"{p.share:4.0%}  avg {p.avg_placement:.2f}  {names(p.units)}"
                for p in slot.options
            )
            for slot in comp.flex
        ]
        lines.append(
            "        traits  "
            + " · ".join(
                f"{t.units} {static.traits[t.name].name if t.name in static.traits else t.name}"
                for t in comp.traits
            )
        )
        levels = " ".join(
            f"L{level} {share:.0%}"
            for level, share in comp.tempo.levels
            if share >= 0.05
        )
        lines.append(
            f"        tempo   {levels}"
            + (
                f" · 3-star: {names(comp.tempo.three_stars)}"
                if comp.tempo.three_stars
                else ""
            )
        )
        for pick in comp.item_priority:
            without = (
                f"{pick.avg_without:.2f}" if pick.avg_without is not None else "n/a"
            )
            lines.append(
                f"        item {pick.share:4.0%}  {static.items[pick.item].name} → {static.units[pick.holder].name}"
                f"  (avg {pick.avg_with:.2f} with, {without} without)"
            )
        lines.append(
            "        take    "
            + ", ".join(
                static.items[c].name if c in static.items else c for c in comp.take
            )
        )
    return lines


def build_page(store: Store, set_number: int, out: Path) -> None:
    """Analyse each standing selection of a set that has enough boards, and write the page."""
    from tft_assistant.comps import find_comps  # here, so serve and crawl load no numpy
    from tft_assistant.snapshot import build_snapshot

    game_set = GameSet.load(set_number)
    static = academy.with_offers(game_set.roster(store), academy.offers(set_number))
    guides = academy.guides(set_number)
    tables = academy_tables.tables(set_number)
    print(f"{len(guides)} guides and {len(tables)} tables from TFT Academy")
    now, snapshots, built = datetime.now(UTC), [], {}

    def held(selection: Selection) -> int:
        return store.count(selection) * _MATCH_BOARDS

    live = game_set.live_patch(now, lambda selection: held(selection) >= MIN_BOARDS)
    started = game_set.patch_at(now)
    if started and started != live.name:
        print(
            f"Patch {started} waits: it has {held(game_set.selection(patch=started))} boards, and the page moves to it at {MIN_BOARDS}"
        )
    ids = CompIds()
    for label, patch, standing in game_set.standing_selections(now, live):
        selection = store.capped(standing, MAX_MATCHES)
        if selection is not standing:
            label += f", newest {MAX_MATCHES:,} matches"
        if selection in built:
            print(f"skipped {label}: the same matches as {built[selection]}")
            continue
        found = boards(store.matches(selection))
        if len(found) < MIN_BOARDS:
            print(
                f"skipped {label}: {len(found)} boards, and a snapshot needs {MIN_BOARDS}"
            )
            continue
        built[selection] = label
        report = find_comps(found, static)
        snapshots.append(
            build_snapshot(
                label,
                selection,
                found,
                report,
                static,
                built_at=now,
                newest_match=store.newest(selection),
                ids=ids,
                patch=patch,
                floors=store.floors(),
                guides=guides,
            )
        )
        snapshots[-1] |= explorer.write(found, snapshots[-1], out) | {"tables": tables}
        print(
            f"built {label}: {len(found)} boards, {len(snapshots[-1]['comps'])} comps"
        )
    prune_unnamed(
        out / explorer.EXPLORER_DIR,
        [out / snapshot["explorer"] for snapshot in snapshots],
    )
    print(mirror(snapshots, out))
    print(f"wrote {build_site(snapshots, out)}")


def _given_id(text: str) -> tuple[str, str]:
    name, _, riot_id = text.partition("=")
    if not name or "#" not in riot_id:
        raise argparse.ArgumentTypeError(f"{text!r} is not NAME=GAMENAME#TAG")
    return name, riot_id


def scout_lobby(
    stage: str,
    me: str,
    source: str,
    given_ids: dict[str, str],
    games: int,
    set_number: int,
    out: Path,
) -> None:
    """Find your lobby on a competetft stage, profile its players and write the report to `out`."""
    import json

    import httpx

    from tft_assistant import competetft, scout_page, tactics_tools
    from tft_assistant.build import snapshots_of
    from tft_assistant.scout import IdBook, MatchCache, Meta, scout

    lobby = competetft.lobby_of(competetft.stage_page(stage), me)
    print(
        f"{lobby.heat}, station {lobby.station}: {', '.join(lobby.players)}", flush=True
    )
    page = httpx.get(source.rstrip("/") + "/", timeout=60.0)
    page.raise_for_status()
    meta = Meta.of(json.loads(snapshots_of(page.text))[0], set_number)
    report = scout(
        RiotClient(load_key()),
        lobby,
        me,
        meta,
        game_set=GameSet.load(set_number),
        games=games,
        given_ids=given_ids,
        book=IdBook(),
        cache=MatchCache(),
        search=lambda platform, name: tactics_tools.riot_id(platform, name, set_number),
        log=lambda line: print(line, flush=True),
    )
    out.write_text(scout_page.render(report))
    print(f"wrote {out}")


def prefetch_field(
    stage: str, me: str, given_ids: dict[str, str], games: int, set_number: int
) -> None:
    """Read every player a competetft stage seats into the caches `tft scout` reads."""
    from tft_assistant import competetft, tactics_tools
    from tft_assistant.prefetch import Windows, prefetch
    from tft_assistant.scout import IdBook, MatchCache

    seated = [
        name
        for lobby in competetft.lobbies(competetft.stage_page(stage))
        for name in lobby.players
    ]
    if not seated:
        raise SystemExit(
            "the stage seats no one yet; run the pre-fetch again once its lobbies are drawn"
        )
    field = prefetch(
        RiotClient(load_key()),
        seated,
        me,
        game_set=GameSet.load(set_number),
        games=games,
        given_ids=given_ids,
        book=IdBook(),
        cache=MatchCache(),
        windows=Windows(),
        search=lambda platform, name: tactics_tools.riot_id(platform, name, set_number),
        log=lambda line: print(line, flush=True),
    )
    print(
        f"cached {len(field.found)} of {len(set(n.casefold() for n in seated))} players"
    )
    print(
        f"no account found for {len(field.missing)}; pass each one's --riot-id to the scout:"
    )
    print("\n".join(f"  {name}" for name in field.missing))
    print(
        f"a lookup or a match failed for {len(field.failed)}; run the pre-fetch again to retry them:"
    )
    print("\n".join(f"  {name}: {error}" for name, error in field.failed))


def main() -> None:
    parser = argparse.ArgumentParser(prog="tft")
    commands = parser.add_subparsers(dest="command", required=True)
    probe_args = commands.add_parser(
        "probe", help="report the rate limits and the fields of one real match"
    )
    probe_args.add_argument("--platform", default="na1")
    crawled = argparse.ArgumentParser(add_help=False)
    crawled.add_argument(
        "--platform",
        action="append",
        choices=sorted(CRAWLED_PLATFORMS),
        dest="platforms",
    )
    crawled.add_argument(
        "--days-back",
        type=float,
        default=2.0,
        help="how far back a match may have started",
    )
    crawled.add_argument(
        "--minutes", type=float, default=60.0, help="time budget per platform"
    )
    crawled.add_argument(
        "--min-players",
        type=int,
        default=MIN_PLAYERS,
        help="go below Master on a platform until this many players are listed",
    )
    built = argparse.ArgumentParser(add_help=False)
    built.add_argument(
        "--set", type=int, dest="set_number", default=latest_set_number()
    )
    built.add_argument(
        "--out",
        type=Path,
        default=Path("site"),
        help="directory that receives index.html",
    )
    commands.add_parser(
        "crawl",
        parents=[crawled],
        help="store the matches of each platform's ladder, from the top",
    )
    commands.add_parser(
        "build",
        parents=[built],
        help="analyse the standing selections and write the page",
    )
    refresh_args = commands.add_parser(
        "refresh",
        parents=[crawled, built],
        help="build the page, then crawl and build again every --minutes, until stopped",
    )
    refresh_args.add_argument(
        "--keep-days",
        type=float,
        default=30.0,
        help="after each crawl, delete matches that started longer ago",
    )
    selected = argparse.ArgumentParser(add_help=False)
    selected.add_argument(
        "--set", type=int, dest="set_number", default=latest_set_number()
    )
    selected.add_argument(
        "--patch", help="a patch from the set's calendar, such as 18.7"
    )
    selected.add_argument(
        "--since",
        type=_moment,
        help="ISO date or time, UTC unless it carries an offset",
    )
    selected.add_argument("--until", type=_moment)
    selected.add_argument(
        "--platform",
        action="append",
        choices=sorted(CRAWLED_PLATFORMS),
        dest="platforms",
    )
    comps_args = commands.add_parser(
        "comps",
        parents=[selected],
        help="derive comps from the stored ranked boards of a selection",
    )
    comps_args.add_argument(
        "--top", type=int, default=25, help="how many comps to print"
    )
    commands.add_parser(
        "item-groups",
        parents=[selected],
        help="group units by the items they hold in a selection's boards",
    )
    served = commands.add_parser(
        "serve", help="serve the built page and the edits made on it, until stopped"
    )
    served.add_argument(
        "--site",
        type=Path,
        default=Path("site"),
        help="directory that holds index.html",
    )
    served.add_argument("--port", type=int, default=8080)
    dev = commands.add_parser(
        "dev",
        help="serve the page as web/ holds it now, around a running server's snapshots, until stopped",
    )
    dev.add_argument(
        "--source",
        required=True,
        help="the address of a running `tft serve`, such as http://host:8080",
    )
    dev.add_argument("--port", type=int, default=8766)
    dev.add_argument(
        "--host",
        default="127.0.0.1",
        help="the address to listen on; the API checks nobody's identity, so name one behind a login or a firewall",
    )
    scouted = commands.add_parser(
        "scout",
        help="write a report on the players of your lobby on a competetft stage",
    )
    scouted.add_argument(
        "stage", help="the competetft.com stage page that lists the lobbies"
    )
    scouted.add_argument("--me", required=True, help="your display name on the stage")
    scouted.add_argument(
        "--source",
        required=True,
        help="a running `tft serve`, whose comps name the boards",
    )
    scouted.add_argument(
        "--riot-id",
        action="append",
        default=[],
        type=_given_id,
        metavar="NAME=GAMENAME#TAG",
        help="the Riot ID of a display name, where the guess is wrong or finds nothing; repeatable",
    )
    scouted.add_argument(
        "--games", type=int, default=30, help="the most ranked games read per player"
    )
    scouted.add_argument(
        "--set", type=int, dest="set_number", default=latest_set_number()
    )
    scouted.add_argument("--out", type=Path, default=Path("scout.html"))
    fetched = commands.add_parser(
        "prefetch",
        help="read every player of a competetft stage into the scout's cache, so a lobby scout is quick",
    )
    fetched.add_argument(
        "stage", help="the competetft.com stage page that lists the lobbies"
    )
    fetched.add_argument(
        "--me",
        required=True,
        help="your display name on the stage, which is never searched",
    )
    fetched.add_argument(
        "--riot-id",
        action="append",
        default=[],
        type=_given_id,
        metavar="NAME=GAMENAME#TAG",
        help="the Riot ID of a display name, where the search finds nothing; repeatable",
    )
    fetched.add_argument(
        "--games",
        type=int,
        default=30,
        help="the most ranked games read per player; match the scout's",
    )
    fetched.add_argument(
        "--set", type=int, dest="set_number", default=latest_set_number()
    )
    args = parser.parse_args()

    if args.command == "serve":
        print(f"serving {args.site} and the edits on port {args.port}")
        server(args.site, Edits(), args.port).serve_forever()
    elif args.command == "dev":
        with tempfile.TemporaryDirectory() as scratch:
            print(
                f"serving web/ around the snapshots of {args.source} at http://{args.host}:{args.port}"
            )
            print(
                "notes written here go to a scratch store, which is gone when this stops"
            )
            dev_server(
                args.source, Edits(Path(scratch) / "edits.db"), args.port, args.host
            ).serve_forever()
    elif args.command == "build":
        build_page(Store(), args.set_number, args.out)
    elif args.command == "crawl":
        crawl_platforms(
            RiotClient(load_key()),
            Store(),
            args.platforms,
            args.days_back,
            args.minutes,
            args.min_players,
        )
    elif args.command == "refresh":
        client, store = RiotClient(load_key()), Store()
        refresh(
            lambda: crawl_and_prune(
                client,
                store,
                args.platforms,
                args.days_back,
                args.minutes,
                args.min_players,
                args.keep_days,
            ),
            lambda: build_page(store, args.set_number, args.out),
            cycle_seconds=args.minutes * 60,
        )
    elif args.command in ("comps", "item-groups"):
        from tft_assistant.comps import (
            find_comps,
        )  # here, so serve and crawl load no numpy
        from tft_assistant.item_groups import find_item_groups

        game_set = GameSet.load(args.set_number)
        selection = game_set.selection(
            patch=args.patch,
            since=args.since,
            until=args.until,
            platforms=tuple(args.platforms or ()),
        )
        store = Store()
        static = game_set.roster(store)
        found = boards(store.matches(selection))
        if not found:
            raise SystemExit(
                f"the store holds no ranked match of set {args.set_number} from {selection.since or 'any time'} until {selection.until or 'now'}"
            )
        if args.command == "comps":
            print("\n".join(comp_lines(find_comps(found, static), static, args.top)))
        else:
            print(f"{len(found)} boards")
            for group in find_item_groups(found, static):
                print(
                    "items: "
                    + ", ".join(static.items[item].name for item in group.items)
                )
                print(
                    "    "
                    + ", ".join(
                        f"{static.units[u].name} ({static.units[u].cost})"
                        for u in group.units
                    )
                )
    elif args.command == "probe":
        print("\n".join(probe(RiotClient(load_key()), args.platform)))
    elif args.command == "scout":
        scout_lobby(
            args.stage,
            args.me,
            args.source,
            dict(args.riot_id),
            args.games,
            args.set_number,
            args.out,
        )
    elif args.command == "prefetch":
        prefetch_field(
            args.stage, args.me, dict(args.riot_id), args.games, args.set_number
        )
