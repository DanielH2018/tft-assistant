import json
import os
from datetime import UTC, datetime

import httpx

from tft_assistant import patch_notes
from tft_assistant.patch_notes import parse, published


def article(slug, published_at):
    return {
        "title": slug,
        "action": {
            "type": "weblink",
            "payload": {"url": f"/en-us/news/game-updates/{slug}"},
        },
        "analytics": {"publishDate": published_at},
    }


def page(*articles):
    """A list of game updates as the site serves it: its articles as JSON in the page's data script."""
    data = {"props": {"pageProps": {"page": {"blades": [{"items": list(articles)}]}}}}
    return f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(data)}</script></html>'.encode()


def test_a_page_gives_each_patch_with_the_time_its_notes_came_out():
    html = page(
        article("teamfight-tactics-patch-19-2", "2026-12-15T19:00:00.000Z"),
        article("an-interview-with-the-team", "2026-12-14T19:00:00.000Z"),
        article("teamfight-tactics-patch-19-1", "2026-12-01T19:00:00.000Z"),
    )

    assert parse(html.decode()) == (
        ("19.1", datetime(2026, 12, 1, 19, tzinfo=UTC)),
        ("19.2", datetime(2026, 12, 15, 19, tzinfo=UTC)),
    )


def test_a_page_this_cannot_read_has_no_patches():
    assert parse("<html>a changed page</html>") == ()
    assert (
        parse('<script id="__NEXT_DATA__" type="application/json">{broken</script>')
        == ()
    )


def test_a_page_that_loads_and_lists_no_patch_says_so_and_a_page_with_one_does_not(
    tmp_path, capsys
):
    published(
        19, cache=tmp_path / "changed", fetch=lambda url: b"<html>a changed page</html>"
    )
    assert "the calendar has the set file's patches alone" in capsys.readouterr().out

    published(
        19,
        cache=tmp_path / "read",
        fetch=lambda url: page(
            article("teamfight-tactics-patch-19-1", "2026-12-01T19:00:00Z")
        ),
    )
    assert capsys.readouterr().out == ""


def test_the_page_is_fetched_when_the_copy_is_old_and_a_failed_fetch_keeps_the_copy(
    tmp_path,
):
    def down(url):
        raise httpx.ConnectError("no route")

    first = published(
        19,
        cache=tmp_path,
        fetch=lambda url: page(
            article("teamfight-tactics-patch-19-1", "2026-12-01T19:00:00Z")
        ),
    )
    old = (
        tmp_path / patch_notes._CACHE_NAME
    ).stat().st_mtime - 2 * patch_notes._MAX_AGE_SECONDS
    os.utime(tmp_path / patch_notes._CACHE_NAME, (old, old))
    kept = published(19, cache=tmp_path, fetch=down)
    emptied = published(
        19, cache=tmp_path, fetch=lambda url: b"<html>a changed page</html>"
    )
    renewed = published(
        19,
        cache=tmp_path,
        fetch=lambda url: page(
            article("teamfight-tactics-patch-19-2", "2026-12-15T19:00:00Z"),
            article("teamfight-tactics-patch-18-7", "2026-11-17T19:00:00Z"),
        ),
    )

    assert [name for name, _ in (*first, *kept, *emptied)] == ["19.1"] * 3
    assert [name for name, _ in renewed] == ["19.2"]
    assert published(19, cache=tmp_path / "never-fetched", fetch=down) == ()
