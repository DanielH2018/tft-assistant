import os

import httpx
import pytest

from tft_assistant import static_data


def unreachable(url, **_):
    raise httpx.ConnectError(f"cannot reach {url}")


@pytest.fixture
def cache(monkeypatch, tmp_path):
    monkeypatch.setattr(static_data, "CACHE_DIR", tmp_path)
    return tmp_path


def test_a_download_that_fails_keeps_the_cached_copy_however_old(cache, monkeypatch, capsys):
    cached = cache / "versions.json"
    cached.write_text('["19.1"]')
    os.utime(cached, (0, 0))
    monkeypatch.setattr(static_data.httpx, "get", unreachable)

    assert static_data.daily("https://static.test/versions.json", "versions.json") == ["19.1"]
    assert "kept the cached versions.json" in capsys.readouterr().out
    assert cached.stat().st_mtime == 0


def test_a_download_that_returns_no_json_keeps_the_cached_copy(cache, monkeypatch):
    cached = cache / "versions.json"
    cached.write_text('["19.1"]')
    os.utime(cached, (0, 0))
    monkeypatch.setattr(static_data.httpx, "get", lambda url, **_: httpx.Response(200, content=b'["19.', request=httpx.Request("GET", url)))

    assert static_data.daily("https://static.test/versions.json", "versions.json") == ["19.1"]
    assert cached.read_text() == '["19.1"]'


def test_a_download_that_fails_with_nothing_cached_raises(cache, monkeypatch):
    monkeypatch.setattr(static_data.httpx, "get", unreachable)

    with pytest.raises(httpx.ConnectError):
        static_data.daily("https://static.test/versions.json", "versions.json")
