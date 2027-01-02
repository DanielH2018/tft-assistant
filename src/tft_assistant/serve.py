"""Serve the built page, and the edits a reader makes on it.

The page is a static file and stays one: everything outside `/api/` is a file under the site
directory. `/api/edits` reads and writes the edit store. The server checks nobody's identity,
so a deployment puts it behind a login.

An icon's name is a digest of its picture, and a board file's of its content, so a browser may
keep either for good. The page names
the icons of its own build, so a browser asks whether the page changed each time it loads it.
A browser that reads Brotli gets the copy of the page that the build compressed.

    GET /api/edits/<set>              every edit of the set: {comp id: {field: text}}
    PUT /api/edits/<set>/<comp id>    {field: text, ...}; an empty text removes the field
                                      {field: {"text": text, "seen": [text, ...]}} writes over the
                                      texts in `seen` alone; over any other, 409 with {field: text held}
    GET /api/health                   200 once the site has a page, 503 before

A probe asks `/api/health`, not the page. The page is megabytes, and a prober that reads the
first kilobytes and hangs up leaves the server writing to a closed connection.

`dev_server` is the same API over a different page: it renders the page from `web/` on every
load, around the snapshots of a running server. The page it serves asks every half second
whether `web/` changed. It swaps in a changed `style.css` in place and reloads for any other
change, so an edit shows with no reload by hand.

    GET /api/dev/stamp                {"page": digest, "style": digest} of the files under web/
    GET /api/dev/style                style.css as it is now
"""

from __future__ import annotations

import json
import re
import sys
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from os import PathLike
from pathlib import Path
from socket import socket
from socketserver import BaseServer

import httpx

from tft_assistant import web_page
from tft_assistant.web_page import (
    PAGE,
    PAGE_BROTLI,
    render_page,
    snapshots_of,
    web_stamp,
)
from tft_assistant.edits import Conflict, Edits
from tft_assistant.explorer import EXPLORER_DIR
from tft_assistant.icons import ICON_DIR

_SET_EDITS = re.compile(r"/api/edits/(\d{1,4})")
_COMP_EDITS = re.compile(r"/api/edits/(\d{1,4})/([0-9a-f]{10})")
_LARGEST_BODY = 256 * 1024
"""Room for the longest field and the texts a page has seen of it, at three bytes a character."""

_LIVE_RELOAD = """<script>
(() => {
  let seen;
  const check = () => fetch("/api/dev/stamp", { cache: "no-store" })
    .then((reply) => reply.json())
    .then(async (stamp) => {
      if (seen && stamp.page !== seen.page) return location.reload();
      if (seen && stamp.style !== seen.style) {
        const css = await fetch("/api/dev/style", { cache: "no-store" }).then((reply) => reply.text());
        document.querySelector("style").textContent = css;
      }
      seen = stamp;
    })
    .catch(() => {})
    .finally(() => setTimeout(check, 500));
  check();
})();
</script>
"""


def _sent_edit(body: bytes) -> tuple[dict[str, str], dict[str, list[str]]]:
    """The texts of a PUT by field, and the texts the page has seen for each field that says.

    A page of a release before 0.2.55 sends a text alone, and says nothing of what it has seen.

    Raises:
        ValueError: the body is not an edit.
    """
    sent = json.loads(body)
    if not isinstance(sent, dict):
        raise ValueError("send one object of field names and texts")
    texts: dict[str, str] = {}
    seen: dict[str, list[str]] = {}
    for field, value in sent.items():
        told = value if isinstance(value, dict) else {"text": value, "seen": []}
        text, known = told.get("text"), told.get("seen")
        if not isinstance(text, str):
            raise ValueError("send one object of field names and texts")
        if not isinstance(known, list) or not all(
            isinstance(one, str) for one in known
        ):
            raise ValueError("send the texts a page has seen as a list")
        texts[field] = text
        if told is value:
            seen[field] = known
    return texts, seen


class _Handler(SimpleHTTPRequestHandler):
    # A page shows some two hundred icons, and a proxy in front asks for them over one connection.
    protocol_version = "HTTP/1.1"
    # An answer goes out as its headers, then its body. Nagle's algorithm holds a small body back until
    # the reader has acknowledged the headers, which a reader may put off for 40 ms.
    disable_nagle_algorithm = True

    def __init__(
        self,
        request: socket,
        client_address: tuple[str, int],
        server: BaseServer,
        *,
        directory: str,
        edits: Edits,
    ) -> None:
        self._edits = edits
        super().__init__(request, client_address, server, directory=directory)

    def _reply(self, status: HTTPStatus, document: object = None) -> None:
        body = (
            b""
            if document is None
            else json.dumps(document, separators=(",", ":")).encode()
        )
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_response(self, code: int, message: str | None = None) -> None:
        super().send_response(code, message)
        if self.path.startswith("/api/"):
            return
        if self._asks_for_page():
            self.send_header("Vary", "Accept-Encoding")
        if code == HTTPStatus.OK and self._sends_brotli():
            self.send_header("Content-Encoding", "br")
        named_by_content = code == HTTPStatus.OK and self.path.startswith(
            (f"/{ICON_DIR}/", f"/{EXPLORER_DIR}/")
        )
        self.send_header(
            "Cache-Control",
            "public, max-age=31536000, immutable" if named_by_content else "no-cache",
        )

    def _asks_for_page(self) -> bool:
        return self.path.split("?")[0] in ("/", f"/{PAGE}")

    def _sends_brotli(self) -> bool:
        """Whether the answer is the page's Brotli copy: the browser reads it, and it is of this page.

        A build writes the copy after the page, so an older copy is of an earlier page.
        """
        read = {
            coding.split(";")[0].strip()
            for coding in self.headers.get("Accept-Encoding", "").split(",")
        }
        if not self._asks_for_page() or "br" not in read:
            return False
        page, copy = (Path(self.directory) / name for name in (PAGE, PAGE_BROTLI))
        return (
            copy.exists()
            and page.exists()
            and copy.stat().st_mtime_ns >= page.stat().st_mtime_ns
        )

    def translate_path(self, path: str) -> str:
        return (
            str(Path(self.directory) / PAGE_BROTLI)
            if self._sends_brotli()
            else super().translate_path(path)
        )

    def guess_type(self, path: str | PathLike[str]) -> str:
        return "text/html" if self._sends_brotli() else super().guess_type(path)

    def do_GET(self) -> None:
        if not self.path.startswith("/api/"):
            super().do_GET()
            return
        if self.path == "/api/health":
            built = (Path(self.directory) / PAGE).exists()
            self._reply(
                HTTPStatus.OK if built else HTTPStatus.SERVICE_UNAVAILABLE,
                {"page": built},
            )
            return
        asked = _SET_EDITS.fullmatch(self.path)
        if asked:
            self._reply(HTTPStatus.OK, self._edits.of_set(int(asked[1])))
        else:
            self._reply(
                HTTPStatus.NOT_FOUND, {"error": f"no such resource: {self.path}"}
            )

    def log_request(self, code: int | str = "-", size: int | str = "-") -> None:
        # A probe asks every few seconds, and the lines of the ones that pass would bury the others.
        if self.path != "/api/health" or code != HTTPStatus.OK:
            super().log_request(code, size)

    def _refuse_unread(self, status: HTTPStatus, error: str) -> None:
        # The next request on this connection would start inside the body nobody read.
        self.close_connection = True
        self._reply(status, {"error": error})

    def do_PUT(self) -> None:
        declared = self.headers.get("Content-Length") or ""
        if not declared.isdecimal():
            self._refuse_unread(HTTPStatus.LENGTH_REQUIRED, "send the body's length")
            return
        if int(declared) > _LARGEST_BODY:
            self._refuse_unread(
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                f"a body is {_LARGEST_BODY} bytes at most",
            )
            return
        body = self.rfile.read(int(declared))
        asked = _COMP_EDITS.fullmatch(self.path)
        if not asked:
            self._reply(
                HTTPStatus.NOT_FOUND, {"error": f"no such resource: {self.path}"}
            )
            return
        # A page of another site can send a form to this server with the reader's login, and it
        # cannot send JSON without the browser asking this server first, which answers no.
        if (
            self.headers.get("Content-Type", "").split(";")[0].strip()
            != "application/json"
        ):
            self._reply(
                HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "send application/json"}
            )
            return
        try:
            self._edits.put(int(asked[1]), asked[2], *_sent_edit(body))
        except Conflict as conflict:
            self._reply(HTTPStatus.CONFLICT, conflict.held)
            return
        except ValueError as error:
            self._reply(HTTPStatus.BAD_REQUEST, {"error": str(error)})
            return
        self._reply(HTTPStatus.NO_CONTENT)


class _DevHandler(_Handler):
    """The page from `web/` around a source server's snapshots, and the source's other files.

    The edits stay with this server, so a click while testing never writes the source's notes.
    """

    def __init__(
        self,
        request: socket,
        client_address: tuple[str, int],
        server: BaseServer,
        *,
        directory: str,
        edits: Edits,
        source: str,
    ) -> None:
        self._source = source.rstrip("/")
        super().__init__(
            request, client_address, server, directory=directory, edits=edits
        )

    def do_GET(self) -> None:
        if not self.path.startswith("/"):
            self._reply(
                HTTPStatus.BAD_REQUEST,
                {"error": "a request names a path that starts with /"},
            )
            return
        if self.path == "/api/dev/stamp":
            self._reply(HTTPStatus.OK, web_stamp())
            return
        if self.path.startswith("/api/") and self.path != "/api/dev/style":
            super().do_GET()
            return
        try:
            if self.path == "/api/dev/style":
                status, kind = HTTPStatus.OK, "text/css; charset=utf-8"
                body = (web_page.WEB_DIR / "style.css").read_bytes()
            elif self.path.split("?")[0] in ("/", "/index.html"):
                fetched = httpx.get(
                    f"{self._source}/index.html", timeout=60
                ).raise_for_status()
                status, kind = HTTPStatus.OK, "text/html; charset=utf-8"
                page = render_page(snapshots_of(fetched.text))
                end = page.rfind("</body>")
                if end < 0:
                    end = len(page)
                body = f"{page[:end]}{_LIVE_RELOAD}{page[end:]}".encode()
            else:
                fetched = httpx.get(f"{self._source}{self.path}", timeout=60)
                status, kind, body = (
                    fetched.status_code,
                    fetched.headers.get("Content-Type", ""),
                    fetched.content,
                )
        except (httpx.HTTPError, ValueError) as failure:
            status, kind = HTTPStatus.BAD_GATEWAY, "text/plain; charset=utf-8"
            body = f"{self._source} gave no page: {failure}".encode()
        self.send_response(status)
        self.send_header("Content-Type", kind or "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class _Server(ThreadingHTTPServer):
    def handle_error(
        self, request: socket | tuple[bytes, socket], client_address: tuple[str, int]
    ) -> None:
        """Say in one line that a client hung up; anything else keeps its traceback."""
        if isinstance(sys.exception(), ConnectionError):
            print(
                f"{client_address[0]} hung up before the answer was sent",
                file=sys.stderr,
            )
        else:
            super().handle_error(request, client_address)


def server(site: Path, edits: Edits, port: int) -> ThreadingHTTPServer:
    """A server of the page under `site` and of `edits`, bound to `port` and not yet serving.

    Port 0 takes any free port, and `server_address` then names it.
    """
    return _Server(("", port), partial(_Handler, directory=str(site), edits=edits))


def dev_server(
    source: str, edits: Edits, port: int, host: str = "127.0.0.1"
) -> ThreadingHTTPServer:
    """A server of the page as `web/` holds it now, around the snapshots of the server at `source`.

    It binds `host`, the loopback address unless told otherwise. The API checks nobody's
    identity, so another address belongs behind a login or a firewall. Port 0 takes any free
    port, and `server_address` then names it.
    """
    handler = partial(
        _DevHandler, directory=str(web_page.WEB_DIR), edits=edits, source=source
    )
    return _Server((host, port), handler)
