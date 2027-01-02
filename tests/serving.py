"""Run a server in the background of a test."""

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import ThreadingHTTPServer

STOP_SECONDS = 0.01
"""How long a server takes to notice that it is told to stop. The standard library's half a second is
most of a short test's time."""


@contextmanager
def serving(one: ThreadingHTTPServer) -> Iterator[str]:
    """The address of `one`, which answers until the block ends."""
    threading.Thread(
        target=one.serve_forever, args=(STOP_SECONDS,), daemon=True
    ).start()
    try:
        yield f"http://127.0.0.1:{one.server_address[1]}"
    finally:
        one.shutdown()
        one.server_close()
