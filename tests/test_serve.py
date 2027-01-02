import socket
import struct
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest

from tft_assistant import web_page
from tft_assistant.edits import Edits
from tft_assistant.serve import dev_server, server
from tft_assistant.web_page import SCHEMA

COMP = "0123456789"


@pytest.fixture
def site(tmp_path, running):
    """The address of a server over a one-file site and an edit store on disk."""
    (tmp_path / "site").mkdir()
    (tmp_path / "site" / "index.html").write_text("<p>the page</p>")
    return running(server(tmp_path / "site", Edits(tmp_path / "edits.db"), 0))


def test_the_page_is_served_beside_the_api(site):
    assert httpx.get(f"{site}/index.html").text == "<p>the page</p>"


def test_a_browser_keeps_an_icon_for_good_and_asks_again_for_the_page(site, tmp_path):
    (tmp_path / "site" / "icons").mkdir()
    (tmp_path / "site" / "icons" / "0123.webp").write_bytes(b"a picture")

    (tmp_path / "site" / "explorer").mkdir()
    (tmp_path / "site" / "explorer" / "0123.gz").write_bytes(b"boards")

    paths = ("icons/0123.webp", "explorer/0123.gz", "index.html", "icons/gone.webp")
    kept = {
        path: httpx.get(f"{site}/{path}").headers["Cache-Control"] for path in paths
    }

    assert kept == {
        "icons/0123.webp": "public, max-age=31536000, immutable",
        "explorer/0123.gz": "public, max-age=31536000, immutable",
        "index.html": "no-cache",
        "icons/gone.webp": "no-cache",
    }


def test_a_browser_that_reads_brotli_gets_the_builds_copy_of_the_page(site, tmp_path):
    page = web_page.build_site([], tmp_path / "site")

    def answer(coding):
        reply = httpx.get(site, headers={"Accept-Encoding": coding})
        assert reply.text == page.read_text()
        assert reply.headers["Content-Type"].startswith("text/html")
        return reply.headers.get("Content-Encoding"), int(
            reply.headers["Content-Length"]
        )

    assert answer("gzip, br;q=0.9") == (
        "br",
        (tmp_path / "site" / "index.html.br").stat().st_size,
    )
    assert answer("gzip") == (None, page.stat().st_size)

    page.write_text("<p>a page an older build wrote</p>")
    assert answer("br")[0] is None


def test_small_answers_on_one_connection_do_not_wait_for_each_other(site, tmp_path):
    """A body held back until its headers are acknowledged takes 40 ms, so 50 of them take two seconds."""
    (tmp_path / "site" / "icon.webp").write_bytes(b"a small picture")
    with httpx.Client() as reader:
        reader.get(f"{site}/icon.webp")
        start = time.monotonic()
        for _ in range(50):
            reader.get(f"{site}/icon.webp")
        assert time.monotonic() - start < 1


def test_the_health_answer_is_small_and_says_whether_the_site_has_a_page(
    site, tmp_path
):
    with_page = httpx.get(f"{site}/api/health")
    (tmp_path / "site" / "index.html").unlink()
    without = httpx.get(f"{site}/api/health")

    assert (with_page.status_code, with_page.json()) == (200, {"page": True})
    assert (without.status_code, without.json()) == (503, {"page": False})


def test_a_client_that_hangs_up_mid_answer_costs_one_log_line_and_no_traceback(
    site, tmp_path, capfd
):
    (tmp_path / "site" / "index.html").write_bytes(b"x" * 20_000_000)
    host, port = site.removeprefix("http://").split(":")

    with socket.create_connection((host, int(port))) as client:
        client.sendall(b"GET /index.html HTTP/1.1\r\nHost: test\r\n\r\n")
        client.recv(1024)
        client.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
    # The capture is read once, after the request's thread has ended. Read in a loop it drops a
    # line the server writes between a read and the truncation that follows it.
    for _ in range(50):
        if not any(
            "process_request_thread" in thread.name for thread in threading.enumerate()
        ):
            break
        time.sleep(0.1)
    logged = capfd.readouterr().err

    assert "hung up before the answer was sent" in logged
    assert "Traceback" not in logged
    assert httpx.get(f"{site}/api/health").status_code == 200


def told(text, *seen):
    """A field of a PUT: its new text, and the texts the page has seen of it."""
    return {"text": text, "seen": list(seen)}


def test_edits_put_on_a_comp_are_read_back_with_its_set_and_no_other(site):
    put = httpx.put(
        f"{site}/api/edits/19/{COMP}",
        json={"name": told("Reroll A", ""), "notes": told("roll at 8", "")},
    )

    assert put.status_code == 204
    assert httpx.get(f"{site}/api/edits/19").json() == {
        COMP: {"name": "Reroll A", "notes": "roll at 8"}
    }
    assert httpx.get(f"{site}/api/edits/20").json() == {}


def test_an_empty_note_removes_the_edit(site):
    edit = f"{site}/api/edits/19/{COMP}"
    httpx.put(edit, json={"notes": told("roll at 8", "")})

    httpx.put(edit, json={"notes": told("", "roll at 8")})

    assert httpx.get(f"{site}/api/edits/19").json() == {}


def test_a_put_writes_over_a_text_the_page_has_seen_or_its_own_and_over_no_other(site):
    edit = f"{site}/api/edits/19/{COMP}"
    httpx.put(edit, json={"name": told("Theirs", ""), "notes": told("roll at 8", "")})

    refused = httpx.put(
        edit, json={"name": told("Mine", ""), "notes": told("", "roll at 8")}
    )
    assert (refused.status_code, refused.json()) == (
        409,
        {"name": "Theirs", "notes": "roll at 8"},
    )
    assert httpx.get(f"{site}/api/edits/19").json() == {
        COMP: {"name": "Theirs", "notes": "roll at 8"}
    }

    assert httpx.put(edit, json={"name": told("Theirs", "")}).status_code == 204
    assert (
        httpx.put(
            edit,
            json={
                "name": told("Mine", "Older", "Theirs"),
                "notes": told("", "roll at 8"),
            },
        ).status_code
        == 204
    )
    assert httpx.get(f"{site}/api/edits/19").json() == {COMP: {"name": "Mine"}}


def test_of_the_pages_that_save_over_one_text_at_the_same_instant_one_wins(site):
    with ThreadPoolExecutor(8) as pages:
        saves = [
            pages.submit(
                httpx.put,
                f"{site}/api/edits/19/{COMP}",
                json={"name": told(f"Page {n}", "")},
            )
            for n in range(8)
        ]

    assert sorted(save.result().status_code for save in saves) == [204] + [409] * 7


@pytest.mark.parametrize(
    ("path", "sent", "status"),
    [
        (f"/api/edits/19/{COMP}", {"json": {"rank": told("S", "")}}, 400),
        (f"/api/edits/19/{COMP}", {"json": {"notes": told("x" * 4001, "")}}, 400),
        (f"/api/edits/19/{COMP}", {"json": ["notes"]}, 400),
        (f"/api/edits/19/{COMP}", {"json": {"notes": "x"}}, 400),
        (f"/api/edits/19/{COMP}", {"json": {"notes": {"text": "x", "seen": "x"}}}, 400),
        (
            f"/api/edits/19/{COMP}",
            {"content": "notes=x", "headers": {"Content-Type": "text/plain"}},
            415,
        ),
        ("/api/edits/19/not-a-comp-id", {"json": {"notes": told("x", "")}}, 404),
    ],
    ids=[
        "unknown field",
        "too long",
        "not an object",
        "no texts seen",
        "seen is no list",
        "not json",
        "not a comp id",
    ],
)
def test_a_put_the_api_cannot_take_is_refused_and_stores_nothing(
    site, path, sent, status
):
    assert httpx.put(f"{site}{path}", **sent).status_code == status
    assert httpx.get(f"{site}/api/edits/19").json() == {}


@pytest.mark.parametrize(
    ("path", "headers", "status"),
    [
        ("/api/edits/19/not-a-comp-id", {}, 404),
        (f"/api/edits/19/{COMP}", {"Content-Type": "text/plain"}, 415),
    ],
    ids=["not a comp id", "not json"],
)
def test_a_refused_put_leaves_the_reader_able_to_ask_again(site, path, headers, status):
    with httpx.Client() as reader:
        refused = reader.put(f"{site}{path}", content=b"{}", headers=headers)

        assert refused.status_code == status
        assert reader.get(f"{site}/index.html").text == "<p>the page</p>"


@pytest.mark.parametrize(
    ("length", "status"), [("many", 411), ("-1", 411), ("300000", 413)]
)
def test_a_put_whose_body_is_not_read_is_refused_and_its_connection_closed(
    site, length, status
):
    with socket.create_connection(
        ("127.0.0.1", httpx.URL(site).port), timeout=10
    ) as client:
        client.sendall(
            f"PUT /api/edits/19/{COMP} HTTP/1.1\r\nHost: test\r\nContent-Length: {length}\r\n\r\n{{}}".encode()
        )

        assert client.makefile("rb").read().startswith(f"HTTP/1.1 {status} ".encode())


def test_the_log_has_a_line_for_a_page_and_none_for_a_health_check_that_passes(
    site, tmp_path, capfd
):
    httpx.get(f"{site}/api/health")
    httpx.get(f"{site}/index.html")
    (tmp_path / "site" / "index.html").unlink()
    httpx.get(f"{site}/api/health")

    logged = capfd.readouterr().err

    assert [line.split('"', 1)[1] for line in logged.splitlines()] == [
        'GET /index.html HTTP/1.1" 200 -',
        'GET /api/health HTTP/1.1" 503 -',
    ]


@pytest.fixture
def web(tmp_path, monkeypatch):
    """A `web/` directory of three small files, which the build reads in place of the real one."""
    (tmp_path / "web" / "js").mkdir(parents=True)
    (tmp_path / "web" / "index.html").write_text(
        '<style>/*STYLE*/</style><script id="snapshots" type="application/json">/*SNAPSHOTS*/</script>'
        '<script type="importmap">/*MODULES*/</script>'
    )
    (tmp_path / "web" / "style.css").write_text("body {}")
    (tmp_path / "web" / "js" / "app.js").write_text("draw(1);")
    monkeypatch.setattr(web_page, "WEB_DIR", tmp_path / "web")
    return tmp_path / "web"


@pytest.fixture
def dev(tmp_path, web, running):
    """The address of a dev server over a source server, whose site was built from one snapshot."""
    web_page.build_site(
        [{"schema": SCHEMA, "version": "0.1", "note": "</script> stays in the data"}],
        tmp_path / "site",
    )
    (tmp_path / "site" / "icons").mkdir()
    (tmp_path / "site" / "icons" / "0123.webp").write_bytes(b"a picture")
    source = running(server(tmp_path / "site", Edits(tmp_path / "edits.db"), 0))
    return running(dev_server(source, Edits(tmp_path / "scratch.db"), 0)), source


def test_the_dev_page_shows_an_edit_to_the_page_files_on_the_next_load(dev, web):
    address, _ = dev
    before = httpx.get(f"{address}/").text
    (web / "js" / "app.js").write_text("draw(2);")

    after = httpx.get(f"{address}/").text

    assert "draw(1);" in before and "draw(2);" in after
    assert '"note":"<\\/script> stays in the data"' in after


def test_the_dev_server_shows_no_page_whose_snapshots_have_another_shape(dev, tmp_path):
    address, _ = dev
    web_page.build_site([{"schema": SCHEMA - 1, "version": "0.1"}], tmp_path / "site")

    refused = httpx.get(f"{address}/")

    assert refused.status_code == 502
    assert "release 0.1 built the page" in refused.text


def test_the_dev_server_passes_the_source_files_through(dev):
    address, _ = dev

    assert httpx.get(f"{address}/icons/0123.webp").content == b"a picture"
    assert httpx.get(f"{address}/icons/gone.webp").status_code == 404


def test_the_dev_server_refuses_a_target_that_is_not_a_path(dev):
    address, _ = dev
    with socket.create_server(("127.0.0.1", 0)) as other:
        other.settimeout(0.2)
        with socket.create_connection(
            ("127.0.0.1", httpx.URL(address).port), timeout=10
        ) as client:
            client.sendall(
                f"GET @127.0.0.1:{other.getsockname()[1]}/ HTTP/1.0\r\n\r\n".encode()
            )

            assert b" 400 " in client.makefile("rb").readline()
        with pytest.raises(TimeoutError):
            other.accept()


def test_notes_written_on_the_dev_page_never_reach_the_source(dev):
    address, source = dev

    httpx.put(f"{address}/api/edits/19/{COMP}", json={"notes": told("only a test", "")})

    assert httpx.get(f"{address}/api/edits/19").json() == {
        COMP: {"notes": "only a test"}
    }
    assert httpx.get(f"{source}/api/edits/19").json() == {}


def test_the_dev_page_asks_for_the_stamp_that_says_what_changed(dev, web):
    address, _ = dev
    page = httpx.get(f"{address}/").text
    first = httpx.get(f"{address}/api/dev/stamp").json()

    (web / "style.css").write_text("body { color: red }")
    styled = httpx.get(f"{address}/api/dev/stamp").json()
    (web / "js" / "app.js").write_text("draw(2);")
    scripted = httpx.get(f"{address}/api/dev/stamp").json()

    assert "/api/dev/stamp" in page
    assert (styled["page"], styled["style"] != first["style"]) == (first["page"], True)
    assert (scripted["style"], scripted["page"] != styled["page"]) == (
        styled["style"],
        True,
    )
    assert httpx.get(f"{address}/api/dev/style").text == "body { color: red }"


@pytest.mark.parametrize(
    ("asked", "bound"), [((), "127.0.0.1"), (("127.0.0.2",), "127.0.0.2")]
)
def test_the_dev_server_listens_on_the_loopback_address_unless_told_another(
    tmp_path, asked, bound
):
    made = dev_server("http://127.0.0.1:9", Edits(tmp_path / "scratch.db"), 0, *asked)
    try:
        assert made.server_address[0] == bound
    finally:
        made.server_close()


def test_a_source_that_does_not_answer_is_a_bad_gateway_that_names_it(
    tmp_path, web, running
):
    address = running(
        dev_server("http://127.0.0.1:9", Edits(tmp_path / "scratch.db"), 0)
    )

    reply = httpx.get(f"{address}/")

    assert reply.status_code == 502
    assert "http://127.0.0.1:9" in reply.text
