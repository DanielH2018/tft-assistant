"""Walk each platform's ladder from the top and store every match its players finished."""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from tft_assistant.riot import (
    APEX_TIERS,
    CRAWLED_PLATFORMS,
    AlwaysFails,
    NotFound,
    RiotClient,
)
from tft_assistant.store import Store


MIN_PLAYERS = 1000
"""Players a crawl lists on one platform before it stops going below Master.

Late in a set Master and above hold several thousand players on each platform, and an hour's
crawl lists about 2,800 of them, so the lower tiers are never reached. In a set's first days
those tiers are empty, and this many players still play enough matches to derive comps from.
"""

MOST_FAILING = 5
"""Matches in a row that may answer 500 on every attempt before the crawl fails."""


@dataclass
class CrawlReport:
    platform: str
    players_listed: int = 0
    requests: int = 0
    matches_stored: int = 0
    seconds: float = 0.0
    finished_ladder: bool = False
    lowest_tier: str = ""
    """The tier of the last player listed, which is the lowest, because the walk runs downward."""

    def line(self) -> str:
        hours = max(self.seconds, 1.0) / 3600
        return (
            f"{self.platform}: {self.players_listed} players listed, {self.matches_stored} matches stored,"
            f" {self.requests} requests in {self.seconds / 60:.0f} min"
            f" ({self.requests / hours:.0f} requests/h, {self.matches_stored / hours:.0f} matches/h)"
            f"{'' if self.lowest_tier in ('', *APEX_TIERS) else f', down to {self.lowest_tier}'}"
            f"{'' if self.finished_ladder else ', stopped at the time budget'}"
        )


def crawl(
    client: RiotClient,
    store: Store,
    platform: str,
    *,
    since: int,
    budget_seconds: float,
    min_players: int = MIN_PLAYERS,
    clock: Callable[[], float] = time.monotonic,
) -> CrawlReport:
    """Store matches that started at or after `since`, highest tier first, until the budget ends.

    A match Riot does not find, or answers 500 for on every attempt, is left out with a line that
    says so, and the walk goes on. It asks for that match once, however many players list it. When
    `MOST_FAILING` matches in a row answer 500, with no match stored between them, the crawl fails
    with the last `AlwaysFails`, because the fault is then the match endpoint's and not a match's.

    The walk covers Master and above. It goes on below Master only while it has listed fewer
    than `min_players` players, so the lower tiers fill in when the top of the ladder is thin
    and drop out again as it fills. The store keeps the lowest tier it listed, for the page to
    say where its matches came from.
    """
    report = _walk(client, store, platform, since, budget_seconds, min_players, clock)
    if report.lowest_tier:
        store.note_floor(platform, report.lowest_tier)
    return report


def _walk(
    client: RiotClient,
    store: Store,
    platform: str,
    since: int,
    budget_seconds: float,
    min_players: int,
    clock: Callable[[], float],
) -> CrawlReport:
    report = CrawlReport(platform)
    started = clock()
    skipped: set[str] = set()
    failing = 0
    for players in client.ladder(
        platform, below_master=lambda: report.players_listed < min_players
    ):
        report.requests += 1
        for player in players:
            report.seconds = clock() - started
            if report.seconds >= budget_seconds:
                return report
            ids = client.match_ids(platform, player.puuid, since=since)
            report.players_listed += 1
            report.lowest_tier = player.tier
            report.requests += 1
            for match_id in store.missing(ids):
                if match_id in skipped:
                    continue
                report.requests += 1
                try:
                    match = client.match(platform, match_id)
                except (NotFound, AlwaysFails) as failure:
                    if isinstance(failure, AlwaysFails):
                        failing += 1
                        if failing == MOST_FAILING:
                            raise
                    skipped.add(match_id)
                    print(
                        f"{platform}: skipped match {match_id}: {failure}", flush=True
                    )
                    continue
                store.add_match(platform, match)
                report.matches_stored += 1
                failing = 0
    report.seconds = clock() - started
    report.finished_ladder = True
    return report


def crawl_platforms(
    client: RiotClient,
    store: Store,
    platforms: Sequence[str] | None,
    days_back: float,
    minutes: float,
    min_players: int,
) -> None:
    """Crawl each platform's ladder at once, every platform when none is named, and report what the store holds.

    Raises:
        ExceptionGroup: the crawl of some platforms failed, after every other one ran to its end.
    """
    since = int(time.time() - days_back * 86400)
    platforms = platforms or sorted(CRAWLED_PLATFORMS)
    with ThreadPoolExecutor(len(platforms)) as pool:
        walks = {
            platform: pool.submit(
                crawl,
                client,
                store,
                platform,
                since=since,
                budget_seconds=minutes * 60,
                min_players=min_players,
            )
            for platform in platforms
        }
    failures: dict[str, Exception] = {}
    for platform, walk in walks.items():
        try:
            print(walk.result().line())
        except Exception as failure:  # noqa: BLE001 - one platform's failure, whatever it is, hides no other's report
            failures[platform] = failure
            print(f"{platform}: the crawl failed: {failure}")
    for held in store.holdings():
        print(
            f"set {held.set_number} queue {held.queue_id}: {held.matches} matches,"
            f" {held.first:%Y-%m-%d %H:%M} to {held.last:%Y-%m-%d %H:%M} UTC"
        )
    for bucket, limits in sorted(client.limits_seen.items()):
        print(f"rate limit, {bucket}: {limits}")
    if failures:
        raise ExceptionGroup(
            f"no whole crawl of {', '.join(failures)}", list(failures.values())
        )


def crawl_and_prune(
    client: RiotClient,
    store: Store,
    platforms: Sequence[str] | None,
    days_back: float,
    minutes: float,
    min_players: int,
    keep_days: float,
) -> None:
    """Crawl as `crawl_platforms` does, then delete the matches that started more than `keep_days` ago, failed crawl or not.

    A match the crawl still looks back for is never deleted, or each crawl would fetch it again.
    """
    keep_days = max(keep_days, days_back)
    try:
        crawl_platforms(client, store, platforms, days_back, minutes, min_players)
    finally:
        gone = store.prune(datetime.now(UTC) - timedelta(days=keep_days))
        print(f"pruned {gone} matches that started more than {keep_days:g} days ago")
