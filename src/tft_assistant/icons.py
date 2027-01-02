"""Copy the icons a page shows into its site, so the page's own server serves them.

Community Dragon serves an icon with an hour's cache life, so a browser asks for every icon
again each hour, from a second host. A copy in the site is named by its content: its address
changes when the picture does, and the server can tell a browser to keep it for good.

The sources serve pictures up to 256 pixels wide, and the page draws one 48 pixels wide at most. A
copy is as wide as that takes on the sharpest phones, in WebP, so the icons are a seventh of the bytes.
"""

from __future__ import annotations

import hashlib
import io
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from PIL import Image

from tft_assistant.downloads import DownloadFailed, download, kept
from tft_assistant.paths import prune_unnamed, write_whole

ICON_DIR = "icons"
_MAX_AGE_SECONDS = 7 * 24 * 3600
_LARGEST_SIDE = 3 * 48
"""The width `style.css` gives the largest icon, times the device pixels a phone draws in one of its pixels."""
_TABLES = ("units", "traits", "items", "augments")


def _small(picture: bytes) -> bytes:
    """The picture as WebP, no larger than the page can show.

    Raises:
        OSError: `picture` is not one.
    """
    image = Image.open(io.BytesIO(picture)).convert("RGBA")
    image.thumbnail((_LARGEST_SIDE, _LARGEST_SIDE), Image.Resampling.LANCZOS)
    small = io.BytesIO()
    image.save(small, "WEBP", quality=90, method=6)
    return small.getvalue()


def _cached(
    url: str, cache: Path | None, fetch: Callable[[str], bytes]
) -> bytes | None:
    """The picture at `url`, made small, downloaded at most once a week; None when there is no copy to use."""
    name = f"{ICON_DIR}/{hashlib.sha256(url.encode()).hexdigest()[:24]}.webp"
    try:
        return kept(
            url,
            name,
            bytes,
            max_age=_MAX_AGE_SECONDS,
            cache=cache,
            fetch=lambda url: _small(fetch(url)),
        )
    except DownloadFailed:
        return None


def mirror(
    snapshots: Sequence[dict[str, Any]],
    site: Path,
    *,
    fetch: Callable[[str], bytes] = download,
    cache: Path | None = None,
) -> str:
    """Write every icon the snapshots name under `site`, and point the snapshots at the copies.

    The snapshots change in place: an icon's address becomes a path relative to the page. An icon
    that cannot be had keeps its address, so the page shows it from where it came. A copy no
    build has named for a day is removed. Returns one line that says how it went.
    """
    entries = [
        entry
        for snapshot in snapshots
        for table in _TABLES
        for entry in snapshot[table].values()
    ]
    urls = sorted(
        {entry["icon"] for entry in entries if (entry["icon"] or "").startswith("http")}
    )
    with ThreadPoolExecutor(max_workers=8) as pool:
        pictures = dict(
            zip(
                urls,
                pool.map(lambda url: _cached(url, cache, fetch), urls),
                strict=True,
            )
        )

    local: dict[str, str] = {}
    for url, picture in pictures.items():
        if picture is not None:
            name = f"{hashlib.sha256(picture).hexdigest()[:20]}.webp"
            if not (site / ICON_DIR / name).exists():
                write_whole(site / ICON_DIR / name, picture)
            local[url] = f"{ICON_DIR}/{name}"
    for entry in entries:
        entry["icon"] = local.get(entry["icon"], entry["icon"])
    prune_unnamed(site / ICON_DIR, [site / path for path in local.values()])

    missed = len(urls) - len(local)
    return f"{len(local)} icons in the site" + (
        f", {missed} left at their source" if missed else ""
    )
