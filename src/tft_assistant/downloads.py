"""Files from other hosts, each downloaded at most once in a while and kept between builds.

A host that is down for an hour must not stop a build that has what it needs, so a download that
fails, or that holds nothing its reader can use, leaves the last copy in use.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path

import httpx

from tft_assistant.paths import state_path, write_whole

CACHE_DIR = state_path("cache", "~/.cache/tft-assistant")


class DownloadFailed(Exception):
    """A file could not be had from its host, and no copy of it is kept."""


def download(url: str) -> bytes:
    response = httpx.get(
        url,
        timeout=60.0,
        follow_redirects=True,
        headers={"User-Agent": "tft-assistant (a personal comp reference)"},
    )
    return response.raise_for_status().content


def kept[Found](
    url: str,
    name: str,
    read: Callable[[bytes], Found | None],
    *,
    max_age: float,
    cache: Path | None = None,
    fetch: Callable[[str], bytes] = download,
) -> Found:
    """What `read` finds in the file at `url`, from a copy no older than `max_age` seconds where one can be had.

    The copy is the file `name` of the cache. `read` finds nothing, or raises ValueError, for a file
    it cannot use. Such a download does not replace a copy, and such a copy is downloaded again.

    Raises:
        DownloadFailed: neither the host nor the cache has a file that `read` can use.
    """
    copy = (cache or CACHE_DIR) / name

    def held() -> Found | None:
        try:
            return read(copy.read_bytes())
        except OSError, ValueError:
            return None

    if (
        copy.exists()
        and time.time() - copy.stat().st_mtime <= max_age
        and (found := held())
    ):
        return found
    try:
        content = fetch(url)
        found = read(content)
    except (httpx.HTTPError, OSError, ValueError) as failure:
        problem = str(failure)
    else:
        if found:
            write_whole(copy, content)
            return found
        problem = "it holds nothing this can read"
    if found := held():
        print(f"kept the cached {name}: the download failed: {problem}", flush=True)
        return found
    raise DownloadFailed(f"{name} could not be downloaded from {url}: {problem}")
