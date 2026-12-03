"""Write the site: one self-contained page with every snapshot embedded in it."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WEB_DIR = Path(__file__).parent / "web"

_SNAPSHOTS_OPEN = '<script id="snapshots" type="application/json">'


def web_stamp() -> dict[str, str]:
    """A digest of the page's files as they are now: `style.css` apart, `index.html` and `app.js` together.

    A browser swaps in a new style sheet without a reload, so a change to it alone need not
    reload the page.
    """

    def digest(*names: str) -> str:
        return hashlib.sha256(b"".join((WEB_DIR / name).read_bytes() for name in names)).hexdigest()[:16]

    return {"page": digest("index.html", "app.js"), "style": digest("style.css")}


def render_page(data: str) -> str:
    """The page, from the files under `web/` as they are now and the snapshots as JSON text."""
    page = (WEB_DIR / "index.html").read_text()
    for marker, content in (
        ("/*STYLE*/", (WEB_DIR / "style.css").read_text()),
        ("/*SCRIPT*/", (WEB_DIR / "app.js").read_text()),
        ("/*SNAPSHOTS*/", data),
    ):
        page = page.replace(marker, content)
    return page


def snapshots_of(page: str) -> str:
    """The snapshots' JSON text that a built page embeds, ready for `render_page`.

    The build writes `</` as `<\\/` inside the JSON, so the first `</script>` after the opening
    tag ends it.

    Raises:
        ValueError: the page holds no snapshots, so `tft build` did not write it.
    """
    start = page.find(_SNAPSHOTS_OPEN)
    if start < 0:
        raise ValueError("the page holds no snapshots, so `tft build` did not write it")
    start += len(_SNAPSHOTS_OPEN)
    return page[start : page.index("</script>", start)]


def build_site(snapshots: Sequence[dict[str, Any]], out_dir: Path) -> Path:
    """Write `index.html` under `out_dir` and return its path.

    The snapshots travel inside the page as JSON, so the page needs no server beside the file.
    """
    data = json.dumps(list(snapshots), separators=(",", ":")).replace("</", "<\\/")
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / "index.html"
    target.write_text(render_page(data))
    return target
