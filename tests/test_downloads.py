import json
import os

import httpx
import pytest

from tft_assistant.downloads import DownloadFailed, kept

HOUR = 3600


@pytest.fixture
def versions(tmp_path):
    """Reads `versions.json`, kept for an hour in `tmp_path`, from a host that answers as it is told."""

    def read(answer):
        def fetch(url):
            if isinstance(answer, Exception):
                raise answer
            return answer

        return kept(
            "https://static.test/versions.json",
            "versions.json",
            json.loads,
            max_age=HOUR,
            cache=tmp_path,
            fetch=fetch,
        )

    return read


@pytest.fixture
def copy(tmp_path):
    return tmp_path / "versions.json"


DOWN = httpx.ConnectError("no route")


def test_a_file_is_downloaded_once_until_its_copy_is_old(versions, copy):
    assert versions(b'["19.1"]') == ["19.1"]
    assert versions(DOWN) == ["19.1"]

    os.utime(copy, (0, 0))

    assert versions(b'["19.2"]') == ["19.2"]


@pytest.mark.parametrize(
    "answer", [DOWN, b'["19.', b"[]"], ids=["down", "cut short", "nothing in it"]
)
def test_a_download_that_cannot_be_used_keeps_the_copy_however_old(
    versions, copy, capsys, answer
):
    copy.write_text('["19.1"]')
    os.utime(copy, (0, 0))

    assert versions(answer) == ["19.1"]
    assert "kept the cached versions.json" in capsys.readouterr().out
    assert (copy.read_text(), copy.stat().st_mtime) == ('["19.1"]', 0)


def test_a_copy_cut_short_is_downloaded_again(versions, copy):
    copy.write_text('["19.')

    assert versions(b'["19.1"]') == ["19.1"]
    assert copy.read_text() == '["19.1"]'


@pytest.mark.parametrize(
    "answer", [DOWN, b"<p>Be right back</p>"], ids=["down", "not json"]
)
def test_a_download_that_cannot_be_used_with_no_copy_that_can_raises_and_names_the_file(
    versions, copy, answer
):
    copy.write_text('["19.')

    with pytest.raises(DownloadFailed, match=r"versions\.json"):
        versions(answer)
