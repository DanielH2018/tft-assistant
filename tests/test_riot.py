import httpx
import pytest

from tft_assistant import riot
from tft_assistant.riot import (
    Account,
    Rank,
    RateLimiter,
    RiotClient,
    RiotError,
    load_key,
)


class FakeTime:
    def __init__(self):
        self.now = 0.0
        self.slept = []

    def clock(self):
        return self.now

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


def client_answering(responses, fake_time):
    requests = []

    def handler(request):
        requests.append(request)
        answer = responses[min(len(requests), len(responses)) - 1]
        if isinstance(answer, Exception):
            raise answer
        return answer

    limiter = RateLimiter(fake_time.clock, fake_time.sleep)
    return RiotClient(
        "key", transport=httpx.MockTransport(handler), limiter=limiter
    ), requests


def test_limiter_waits_until_the_oldest_request_leaves_a_full_window():
    fake_time = FakeTime()
    limiter = RateLimiter(fake_time.clock, fake_time.sleep)
    limiter.learn("app", "2:10")

    limiter.acquire("app")
    fake_time.now = 3.0
    limiter.acquire("app")
    fake_time.now = 4.0
    limiter.acquire("app")

    assert fake_time.slept == [6.0]


def test_client_adopts_the_limits_a_response_reports():
    fake_time = FakeTime()
    client, _ = client_answering(
        [httpx.Response(200, json=[], headers={"X-App-Rate-Limit": "1:5"})], fake_time
    )

    client.match_ids("na1", "player", since=0)
    client.match_ids("na1", "player", since=0)

    assert client.limits_seen["americas app"] == "1:5"
    assert fake_time.slept == [5.0]


def test_client_waits_out_a_429_and_returns_the_retried_payload():
    fake_time = FakeTime()
    refused = httpx.Response(
        429, headers={"Retry-After": "7", "X-Rate-Limit-Type": "application"}
    )
    client, requests = client_answering(
        [refused, httpx.Response(200, json={"info": {}})], fake_time
    )

    assert client.match("na1", "NA1_1") == {"info": {}}
    assert fake_time.slept == [7.0]
    assert len(requests) == 2


def test_client_tries_again_after_a_network_failure():
    fake_time = FakeTime()
    client, requests = client_answering(
        [httpx.ReadTimeout("slow"), httpx.Response(200, json={"info": {}})], fake_time
    )

    assert client.match("na1", "NA1_1") == {"info": {}}
    assert fake_time.slept == [1.0]
    assert len(requests) == 2


def test_a_network_that_fails_every_attempt_is_unreachable_and_named_even_when_the_error_has_no_text():
    client, requests = client_answering([httpx.ConnectTimeout("")], FakeTime())

    with pytest.raises(
        riot.Unreachable, match=r"still failed after 6 attempts.*ConnectTimeout"
    ):
        client.match("na1", "NA1_1")
    assert len(requests) == 6


def test_a_server_that_answers_the_last_attempt_with_an_error_is_not_unreachable():
    client, _ = client_answering(
        [httpx.ConnectTimeout("")] * 5 + [httpx.Response(503)], FakeTime()
    )

    with pytest.raises(RiotError, match=r"still failed after 6 attempts$") as raised:
        client.match("na1", "NA1_1")
    assert type(raised.value) is RiotError


@pytest.mark.parametrize(
    ("status", "kind"), [(500, riot.AlwaysFails), (503, RiotError), (429, RiotError)]
)
def test_only_a_500_on_every_attempt_is_a_request_that_always_fails(status, kind):
    client, _ = client_answering([httpx.Response(status)], FakeTime())

    with pytest.raises(RiotError) as raised:
        client.match("na1", "NA1_1")
    assert type(raised.value) is kind


def test_league_routes_by_platform_and_matches_route_by_region():
    league = httpx.Response(
        200, json={"entries": [{"puuid": "p", "leaguePoints": 900}]}
    )
    client, requests = client_answering(
        [league, league, league, httpx.Response(200, json=["KR_1"])], FakeTime()
    )

    players = [player for listed in client.ladder("kr") for player in listed]
    client.match_ids("kr", players[0].puuid, since=0)

    assert [p.tier for p in players] == ["challenger", "grandmaster", "master"]
    assert [r.url.host for r in requests] == ["kr.api.riotgames.com"] * 3 + [
        "asia.api.riotgames.com"
    ]


def test_the_ladder_reads_a_lower_tier_page_by_page_and_only_while_asked_to():
    apex = httpx.Response(200, json={"entries": []})
    page = httpx.Response(200, json=[{"puuid": "d", "leaguePoints": 40}])
    empty = httpx.Response(200, json=[])
    client, requests = client_answering(
        [apex, apex, apex, page, empty, page], FakeTime()
    )
    wanted = iter([True, True, True, False])

    tiers = [
        [player.tier for player in listed]
        for listed in client.ladder("kr", below_master=lambda: next(wanted))
    ]

    assert tiers == [[], [], [], ["diamond I"], ["diamond II"]]
    assert [(r.url.path, r.url.params.get("page")) for r in requests[3:]] == [
        ("/tft/league/v1/entries/DIAMOND/I", "1"),
        ("/tft/league/v1/entries/DIAMOND/I", "2"),
        ("/tft/league/v1/entries/DIAMOND/II", "1"),
    ]


def test_a_refused_key_raises_without_retrying():
    client, requests = client_answering(
        [httpx.Response(403, json={"status": {"message": "Forbidden"}})], FakeTime()
    )

    with pytest.raises(RiotError, match="403"):
        client.match("na1", "NA1_1")
    assert len(requests) == 1


def test_load_key_reads_the_key_file_and_prefers_the_environment(tmp_path, monkeypatch):
    key_file = tmp_path / "riot.env"
    key_file.write_text("RIOT_API_KEY=from-file\n")

    monkeypatch.delenv("RIOT_API_KEY", raising=False)
    assert load_key(key_file) == "from-file"

    monkeypatch.setenv("RIOT_API_KEY", "from-environment")
    assert load_key(key_file) == "from-environment"


def test_account_returns_the_registered_spelling_or_none_when_no_account_has_the_id():
    found = httpx.Response(
        200, json={"puuid": "p", "gameName": "Ëxämplé", "tagLine": "NA1"}
    )
    missing = httpx.Response(404, json={"status": {"status_code": 404}})
    client, requests = client_answering([found, missing], FakeTime())

    assert client.account("example", "NA1") == Account("p", "Ëxämplé#NA1")
    assert client.account("nobody", "NA1") is None
    assert requests[0].url.host == "americas.api.riotgames.com"
    assert requests[0].url.path == "/riot/account/v1/accounts/by-riot-id/example/NA1"


def test_rank_reads_the_ranked_queue_entry_from_the_players_platform():
    entries = [
        {
            "queueType": "RANKED_TFT_DOUBLE_UP",
            "tier": "GOLD",
            "rank": "I",
            "leaguePoints": 5,
            "wins": 1,
            "losses": 1,
        },
        {
            "queueType": "RANKED_TFT",
            "tier": "EMERALD",
            "rank": "II",
            "leaguePoints": 27,
            "wins": 59,
            "losses": 54,
        },
    ]
    client, requests = client_answering(
        [httpx.Response(200, json=entries), httpx.Response(200, json=[])], FakeTime()
    )

    assert client.rank("br1", "p") == Rank("EMERALD", "II", 27, 59, 54)
    assert client.rank("br1", "q") is None
    assert requests[0].url.host == "br1.api.riotgames.com"


def test_a_platform_the_crawl_does_not_walk_still_routes_its_matches_by_region():
    region = httpx.Response(200, json={"puuid": "p", "game": "tft", "region": "LA1"})
    client, requests = client_answering(
        [region, httpx.Response(200, json={"info": {}})], FakeTime()
    )

    platform = client.tft_platform("p")
    client.match(platform, "LA1_1")

    assert platform == "la1"
    assert requests[1].url.host == "americas.api.riotgames.com"
