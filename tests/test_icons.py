import io
import os

import httpx
from PIL import Image

from tft_assistant.icons import mirror


def picture(colour, side=32):
    held = io.BytesIO()
    Image.new("RGBA", (side, side), colour).save(held, "PNG")
    return held.getvalue()


def snapshot_of(*urls):
    units = {
        f"U{index}": {"name": f"U{index}", "icon": url}
        for index, url in enumerate(urls)
    }
    return {
        "units": units,
        "traits": {"T": {"name": "T", "icon": None}},
        "items": {},
        "augments": {},
    }


def test_a_mirrored_icon_is_a_file_in_the_site_that_the_snapshot_points_at(tmp_path):
    snapshot = snapshot_of("https://icons.test/a.png", "https://icons.test/b.png")
    pictures = {
        "https://icons.test/a.png": picture("red", 32),
        "https://icons.test/b.png": picture("blue", 256),
    }

    line = mirror(
        [snapshot],
        tmp_path / "site",
        fetch=pictures.__getitem__,
        cache=tmp_path / "cache",
    )

    paths = [unit["icon"] for unit in snapshot["units"].values()]
    shown = [Image.open(tmp_path / "site" / path) for path in paths]
    assert [(copy.format, copy.size) for copy in shown] == [
        ("WEBP", (32, 32)),
        ("WEBP", (144, 144)),
    ]
    assert [
        max(
            "RGB",
            key=lambda band: copy.convert("RGB").getpixel((9, 9))["RGB".index(band)],
        )
        for copy in shown
    ] == ["R", "B"]
    assert snapshot["traits"]["T"]["icon"] is None
    assert line == "2 icons in the site"


def test_an_icon_that_cannot_be_downloaded_keeps_its_address(tmp_path):
    snapshot = snapshot_of(
        "https://icons.test/a.png",
        "https://icons.test/gone.png",
        "https://icons.test/no-picture.png",
    )

    def fetch(url):
        if url.endswith("gone.png"):
            raise httpx.ConnectError("no route")
        return picture("red") if url.endswith("a.png") else b"<p>Not found</p>"

    line = mirror([snapshot], tmp_path / "site", fetch=fetch, cache=tmp_path / "cache")

    assert snapshot["units"]["U1"]["icon"] == "https://icons.test/gone.png"
    assert snapshot["units"]["U2"]["icon"] == "https://icons.test/no-picture.png"
    assert snapshot["units"]["U0"]["icon"].startswith("icons/")
    assert line == "1 icons in the site, 2 left at their source"


def test_a_second_build_downloads_nothing_and_removes_an_icon_no_build_has_named_for_a_day(
    tmp_path,
):
    downloads = []

    def fetch(url):
        downloads.append(url)
        return picture("red" if url.endswith("a.png") else "blue")

    both = snapshot_of("https://icons.test/a.png", "https://icons.test/b.png")
    mirror([both], tmp_path / "site", fetch=fetch, cache=tmp_path / "cache")
    named, dropped = (
        tmp_path / "site" / unit["icon"] for unit in both["units"].values()
    )

    one = snapshot_of("https://icons.test/a.png")
    mirror([one], tmp_path / "site", fetch=fetch, cache=tmp_path / "cache")

    assert sorted(downloads) == ["https://icons.test/a.png", "https://icons.test/b.png"]
    assert named.exists() and dropped.exists()

    for path in (named, dropped):
        os.utime(path, (0, 0))
    mirror(
        [snapshot_of("https://icons.test/a.png")],
        tmp_path / "site",
        fetch=fetch,
        cache=tmp_path / "cache",
    )

    assert named.exists() and not dropped.exists()
    assert len(downloads) == 2
