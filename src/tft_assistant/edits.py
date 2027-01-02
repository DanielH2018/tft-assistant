"""What a person writes about a comp, kept apart from what the analysis derives.

An edit belongs to one comp of one set and one field of it. The analysis never reads this
store: the page merges the edits into a snapshot in the browser, so an edit shows without a
rebuild. Unlike the match store, nothing here comes back from an API, so a deployment backs
this file up.
"""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Mapping, Sequence
from pathlib import Path

from tft_assistant.paths import state_path

DEFAULT_PATH = state_path("keep/edits.db", "~/.local/share/tft-assistant/edits.db")

FIELDS = {
    "name": 60,
    "notes": 4000,
    "plan": 6000,
    "categories": 200,
    "board": 1000,
    "boards": 24000,
    "augments": 2000,
}
"""Each field a comp's edit may hold, with the longest text it takes.

`augments` is the ids of the augments the reader recommends for the comp, with commas between.
`boards` is the planner boards saved for the comp. The page keeps the boards attached to no
comp under the id `0000000000`, which the store treats as any other id."""

_SCHEMA = """
CREATE TABLE IF NOT EXISTS edits (
    set_number INTEGER NOT NULL,
    comp_id TEXT NOT NULL,
    field TEXT NOT NULL,
    value TEXT NOT NULL,
    PRIMARY KEY (set_number, comp_id, field)
);
"""


class Conflict(Exception):
    """The store holds a text that the writer has not seen, so nothing was written."""

    def __init__(self, held: dict[str, str]) -> None:
        super().__init__(f"the store holds other text in {sorted(held)}")
        self.held = held
        """What the store holds of each field the writer sent."""


class Edits:
    def __init__(self, path: Path | str = DEFAULT_PATH) -> None:
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.executescript(_SCHEMA)
        self._lock = threading.Lock()

    def of_set(self, set_number: int) -> dict[str, dict[str, str]]:
        """Every edit of a set: comp id, then field, then the text."""
        with self._lock:
            rows = self._db.execute(
                "SELECT comp_id, field, value FROM edits WHERE set_number = ? ORDER BY comp_id, field",
                [set_number],
            ).fetchall()
        found: dict[str, dict[str, str]] = {}
        for comp_id, field, value in rows:
            found.setdefault(comp_id, {})[field] = value
        return found

    def put(
        self,
        set_number: int,
        comp_id: str,
        fields: Mapping[str, str],
        seen: Mapping[str, Sequence[str]] | None = None,
    ) -> None:
        """Set fields of one comp's edit, all of them or none. An empty text removes its field.

        `seen` is, for a field, the texts the writer knows the store may hold. The field is written
        only over one of them, compared and written in one transaction. A field `seen` lacks is
        written over any text. An edit the store already holds in every field is no conflict, but one
        field that holds its new text is: another writer may have written it with other fields.

        Raises:
            ValueError: a field is not one of `FIELDS`, or its text is longer than it takes.
            Conflict: the store holds a text the writer has not seen.
        """
        for field, text in fields.items():
            if field not in FIELDS:
                raise ValueError(
                    f"an edit has no field {field!r}; it has {sorted(FIELDS)}"
                )
            if len(text) > FIELDS[field]:
                raise ValueError(
                    f"{field} takes {FIELDS[field]} characters, and this text has {len(text)}"
                )
        seen = seen or {}
        with self._lock, self._db:
            self._db.execute("BEGIN IMMEDIATE")
            rows = self._db.execute(
                "SELECT field, value FROM edits WHERE set_number = ? AND comp_id = ?",
                [set_number, comp_id],
            )
            stored = dict(rows.fetchall())
            held = {field: stored.get(field, "") for field in fields}
            if held != dict(fields) and any(
                held[field] not in seen[field] for field in fields if field in seen
            ):
                raise Conflict(held)
            for field, text in fields.items():
                if text:
                    self._db.execute(
                        "INSERT OR REPLACE INTO edits VALUES (?, ?, ?, ?)",
                        [set_number, comp_id, field, text],
                    )
                else:
                    self._db.execute(
                        "DELETE FROM edits WHERE set_number = ? AND comp_id = ? AND field = ?",
                        [set_number, comp_id, field],
                    )
