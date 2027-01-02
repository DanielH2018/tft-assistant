"""TFT Academy's tables, for the odds and rewards no match and no game file gives.

Neither the match data nor the set's files hold the shop odds of a set, the experience a level
needs or what a trait pays out. TFT Academy publishes each as a table. Its tables page carries
some of them and an index of the rest, in groups, and the build reads the groups `GROUPS` names.
The index says which tables a set has, so a new set's tables need no change here.

A page names the patch its numbers are of. A page of another set than the one asked for has no
tables, so the page never shows an earlier set's odds. `academy.kept_page` keeps the copies.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from tft_assistant.academy import kept_page
from tft_assistant.downloads import download

URL = "https://tftacademy.com/tools/tables"

GROUPS = {"Game systems": "game", "Traits": "traits"}
"""The groups of the index the build reads, by the site's name, with the name the page gives each."""
_PATCH = re.compile(r'\bpatch:"((\d+)\.[^"]+)"')
_LISTED = re.compile(r", (?![^()]*\))")
"""The comma between two rewards, and not one inside a reward's brackets."""
_VOID = frozenset(
    (
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "source",
        "track",
        "wbr",
    )
)


@dataclass
class _Card:
    """A titled entry of a page that is no table: what a score or a hand of cards pays."""

    title: str
    lines: list[str] = field(default_factory=list)
    rewards: list[str] = field(default_factory=list)


@dataclass
class _Section:
    title: str = ""
    grid: list[list[tuple[str, int]]] = field(default_factory=list)
    """The rows of its table, each cell as (text, rows it spans)."""
    cards: list[_Card] = field(default_factory=list)


class _Page(HTMLParser):
    """Reads a page's sections, and the index of every table."""

    def __init__(self, html: str) -> None:
        super().__init__()
        self.sections = [_Section()]
        self.index: list[tuple[str, str, str]] = []
        """Each table of the index as (group, slug, title)."""
        self._open: list[tuple[str, dict[str, str]]] = []
        self._group = ""
        self.feed(html)

    def handle_starttag(
        self, tag: str, attributes: list[tuple[str, str | None]]
    ) -> None:
        asked = {name: value or "" for name, value in attributes}
        section = self.sections[-1]
        if tag not in _VOID:
            self._open.append((tag, asked))
        if tag == "section":
            self.sections.append(_Section())
        elif tag == "tr":
            section.grid.append([])
        elif tag in ("td", "th") and section.grid:
            section.grid[-1].append(("", int(asked.get("rowspan") or 1)))
        elif tag == "h3" and self._inside("section"):
            section.cards.append(_Card(""))
        elif asked.get("role") == "group" and section.cards:
            section.cards[-1].rewards.append(asked.get("aria-label", ""))
        elif tag == "a" and self._in_index():
            self.index.append(
                (self._group, asked.get("href", "").rsplit("/", 1)[-1], "")
            )

    def handle_endtag(self, tag: str) -> None:
        while any(name == tag for name, _ in self._open) and self._open.pop()[0] != tag:
            pass
        if tag == "section":
            self.sections.append(_Section())

    def handle_data(self, data: str) -> None:
        text = " ".join(data.split())
        if (
            not text
            or self._inside("script")
            or self._inside("style")
            or self._inside("svg")
        ):
            return
        section = self.sections[-1]
        if self._in_index():
            if self._inside("a"):
                group, slug, title = self.index[-1]
                self.index[-1] = (group, slug, f"{title} {text}".strip())
            elif self._inside("p"):
                self._group = text
        elif (
            section.grid
            and section.grid[-1]
            and (self._inside("td") or self._inside("th"))
        ):
            before, spans = section.grid[-1][-1]
            section.grid[-1][-1] = (f"{before} {text}".strip(), spans)
        elif self._inside("h2"):
            section.title = f"{section.title} {text}".strip()
        elif self._inside("h3") and section.cards:
            section.cards[-1].title = f"{section.cards[-1].title} {text}".strip()
        elif section.cards and not any(
            asked.get("role") == "group" for _, asked in self._open
        ):
            section.cards[-1].lines.append(text)

    def _in_index(self) -> bool:
        return any(
            tag == "nav" and asked.get("aria-label") == "Tables"
            for tag, asked in self._open
        )

    def _inside(self, tag: str) -> bool:
        return any(name == tag for name, _ in self._open)


def _filled(grid: list[list[tuple[str, int]]]) -> list[list[str]]:
    """The rows of a table with every cell in each row it spans, so each row reads whole."""
    rows: list[list[str]] = []
    spanning: dict[int, tuple[str, int]] = {}
    for cells in grid:
        left, row = list(cells), []
        while left or len(row) in spanning:
            text, spans = (
                spanning.pop(len(row)) if len(row) in spanning else left.pop(0)
            )
            if spans > 1:
                spanning[len(row)] = (text, spans - 1)
            row.append(text)
        rows.append(row)
    return rows


def _rewards(card: _Card) -> dict[str, Any]:
    found = []
    for label in card.rewards:
        chance, _, things = label.partition(": ")
        found.append(
            {
                "chance": "" if chance == "100%" else chance,
                "things": _LISTED.split(things),
            }
        )
    return {"rewards": found}


def _table(section: _Section) -> dict[str, Any] | None:
    """A section as columns and rows, or None when it holds no table the page can show.

    A cell is a text, a text with a note, or a list of rewards. A number that stands alone on a
    card is what the card's rewards are worth in gold.
    """
    if len(section.grid) > 1:
        # The shop's columns are headed by a coin and a cost.
        head, *rows = _filled(section.grid)
        columns = [f"{name}-cost" if name.isdigit() else name for name in head]
        return (
            {"columns": columns, "rows": rows}
            if all(len(row) == len(columns) for row in rows)
            else None
        )
    cards = [card for card in section.cards if card.rewards]
    if not cards:
        return None
    worths = [
        next((line for line in card.lines if line.isdigit()), "") for card in cards
    ]
    rows = [
        [
            {
                "text": card.title,
                "note": " ".join(line for line in card.lines if not line.isdigit()),
            },
            *([worth] if any(worths) else []),
            _rewards(card),
        ]
        for card, worth in zip(cards, worths)
    ]
    return {
        "columns": ["", *(["Worth in gold"] if any(worths) else []), "Reward"],
        "rows": rows,
    }


def parse(
    html: str, set_number: int
) -> tuple[list[tuple[str, str, str]], dict[str, dict[str, Any]]]:
    """A page's index, and its tables by title. A page of another set, or one this cannot read, has neither.

    The one table of a page that holds no title for it is under "".
    """
    patch = _PATCH.search(html)
    if not patch or int(patch[2]) != set_number:
        return [], {}
    page = _Page(html)
    tables = {
        section.title: table | {"patch": patch[1]}
        for section in page.sections
        if (table := _table(section))
    }
    return page.index, tables


def tables(
    set_number: int,
    *,
    cache: Path | None = None,
    fetch: Callable[[str], bytes] = download,
) -> list[dict[str, Any]]:
    """The set's tables as the page reads them, the ones of the tables page first, in its order."""

    def read(
        url: str, name: str
    ) -> tuple[list[tuple[str, str, str]], dict[str, dict[str, Any]]]:
        def found(
            html: str,
        ) -> tuple[list[tuple[str, str, str]], dict[str, dict[str, Any]]] | None:
            index, held = parse(html, set_number)
            return (index, held) if held else None

        return kept_page(url, name, found, cache=cache, fetch=fetch) or ([], {})

    index, shown = read(URL, "academy-tables.html")
    first, rest = [], []
    for group, slug, title in index:
        if group not in GROUPS:
            continue
        entry = {"slug": slug, "title": title, "group": GROUPS[group]}
        if title in shown:
            first.append(entry | shown[title])
        elif held := read(f"{URL}/{slug}", f"academy-table-{slug}.html")[1]:
            rest.append(entry | next(iter(held.values())))
        else:
            print(
                f"skipped TFT Academy's table {title!r}: its page has none this can read",
                flush=True,
            )
    order = list(shown)
    return sorted(first, key=lambda table: order.index(table["title"])) + rest
