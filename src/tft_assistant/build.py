"""Write the site: one self-contained page with every snapshot embedded in it."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from urllib.parse import quote

import brotli

WEB_DIR = Path(__file__).parent / "web"

PAGE = "index.html"
PAGE_BROTLI = "index.html.br"
"""The page compressed as far as Brotli goes, which takes seconds: too long to do for each reader."""

_SNAPSHOTS_OPEN = '<script id="snapshots" type="application/json">'


_DATA_URL_KEEPS = " !\"$&'()*+,-./:;=>?@[\\]^_`{|}~"
"""What a script's `data:` address holds as it is. A `%`, a `#`, a `<` and a line end are encoded."""


def _modules() -> dict[str, str]:
    """The page's scripts, as the name one module imports another by → its source.

    A name is the file's path under `web/`, such as `js/app.js`.
    """
    return {file.relative_to(WEB_DIR).as_posix(): file.read_text() for file in sorted((WEB_DIR / "js").glob("*.js"))}


def _import_map() -> str:
    """The import map that carries every module inside the page.

    A page opened from a file may not import a second file, so each name maps to a `data:`
    address that holds the module. The `sourceURL` line names the file in an error's stack and in
    the browser's debugger.
    """
    imports = {
        name: "data:text/javascript;charset=utf-8," + quote(f"{source}\n//# sourceURL=web/{name}", safe=_DATA_URL_KEEPS)
        for name, source in _modules().items()
    }
    return json.dumps({"imports": imports})


def web_stamp() -> dict[str, str]:
    """A digest of the page's files as they are now: `style.css` apart, `index.html` and the modules together.

    A browser swaps in a new style sheet without a reload, so a change to it alone need not
    reload the page.
    """

    def digest(*texts: str) -> str:
        return hashlib.sha256("\0".join(texts).encode()).hexdigest()[:16]

    modules = [text for module in _modules().items() for text in module]
    return {"page": digest((WEB_DIR / "index.html").read_text(), *modules), "style": digest((WEB_DIR / "style.css").read_text())}


def render_page(data: str) -> str:
    """The page, from the files under `web/` as they are now and the snapshots as JSON text."""
    page = (WEB_DIR / "index.html").read_text()
    for marker, content in (
        ("/*STYLE*/", (WEB_DIR / "style.css").read_text()),
        ("/*MODULES*/", _import_map()),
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


def _put(target: Path, content: bytes) -> None:
    """Write a file in one step, so the server never reads half of it."""
    partial = target.with_name(f"{target.name}.partial")
    partial.write_bytes(content)
    os.replace(partial, target)


def build_site(snapshots: Sequence[dict[str, Any]], out_dir: Path) -> Path:
    """Write `index.html` under `out_dir`, and its Brotli copy, and return the page's path.

    The snapshots travel inside the page as JSON, so the page needs no server beside the file.
    The copy is the later of the two files, which is how `serve` knows that it is of this page.
    """
    data = json.dumps(list(snapshots), separators=(",", ":")).replace("</", "<\\/")
    out_dir.mkdir(parents=True, exist_ok=True)
    page = render_page(data).encode()
    compressed = brotli.compress(page, quality=11, lgwin=24)
    _put(out_dir / PAGE, page)
    _put(out_dir / PAGE_BROTLI, compressed)
    return out_dir / PAGE
