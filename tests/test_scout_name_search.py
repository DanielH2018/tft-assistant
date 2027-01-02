import httpx
import pytest

from tft_assistant.scout import name_search
from tft_assistant.scout.name_search import riot_id


def answering(response):
    requests = []

    def handler(request):
        requests.append(request)
        return response

    return httpx.MockTransport(handler), requests


def test_a_name_becomes_the_riot_id_of_the_first_game_found_for_the_set():
    found = {
        "matches": [
            {"info": {"name": "TM Player", "tag": "XYZ"}},
            {"info": {"name": "Other", "tag": "1"}},
        ]
    }
    transport, requests = answering(httpx.Response(200, json=found))

    assert riot_id("na1", "TM Player", 19, transport=transport) == "TM Player#XYZ"
    assert requests[0].url.raw_path == b"/player/stats/na1/tm%20player/190/1"


def test_no_player_or_no_games_is_no_one():
    for response in (
        httpx.Response(404, json={"status": 404, "message": "Not found"}),
        httpx.Response(200, json={"matches": []}),
    ):
        transport, _ = answering(response)
        assert riot_id("na1", "Nobody", 19, transport=transport) is None


@pytest.mark.parametrize(
    "answer",
    [
        httpx.Response(503),
        httpx.Response(200, text="<html>"),
        httpx.Response(200, json=[]),
        httpx.ConnectError("down"),
    ],
    ids=["server error", "not json", "another shape", "no network"],
)
def test_a_search_that_gives_no_answer_is_not_no_one(answer):
    def handler(request):
        if isinstance(answer, Exception):
            raise answer
        return answer

    with pytest.raises(name_search.SearchFailed):
        riot_id("na1", "Somebody", 19, transport=httpx.MockTransport(handler))
