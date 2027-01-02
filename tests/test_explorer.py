import gzip
import json
import os
import time
from itertools import islice

from tft_assistant.boards import Board, BoardUnit, RiotTrait
from tft_assistant.explorer import EXPLORER_DIR, write
from tft_assistant.paths import prune_unnamed

SNAPSHOT = {
    "units": {name: {} for name in ("Ahri", "Zyra")},
    "items": {name: {"radiant_of": None} for name in ("Cap", "Edge", "Fae Emblem")}
    | {"Radiant Cap": {"radiant_of": "Cap"}},
    "traits": {name: {"breakpoints": [2, 3]} for name in ("Mage", "Fae")},
}


def board(placement, level, *units, tally=None):
    """A board, with Riot's tally of its traits as trait → (units, tier)."""
    fielded = tuple(
        BoardUnit(name, stars, tuple(items)) for name, stars, items in units
    )
    traits = {
        trait: RiotTrait(count, tier, 3)
        for trait, (count, tier) in (tally or {}).items()
    }
    return Board("NA1_1", placement, level, 30, fielded, traits)


def read(content):
    """The boards of a file, read as the page's script reads it: (placement, level, units, traits)."""
    raw = gzip.decompress(content)
    end = 4 + int.from_bytes(raw[:4], "little")
    header, numbers = json.loads(raw[4:end]), iter(raw[end:])

    def column(length, names=()):
        size = 2 if len(names) > 256 else 1
        found = (
            int.from_bytes(bytes(islice(numbers, size)), "little")
            for _ in range(length)
        )
        return iter([names[number] if names else number for number in found])

    def runs(lengths):
        """A column of names cut into runs of these lengths."""
        lengths = list(lengths)
        return lambda names: (
            lambda cells: [list(islice(cells, length)) for length in lengths]
        )(column(sum(lengths), names))

    count = header["boards"]
    placements, levels = list(column(count)), list(column(count))
    fielded = list(column(count))
    units = column(sum(fielded), header["units"])
    stars_and_items = list(column(sum(fielded)))
    held = iter(runs(both % 4 for both in stars_and_items)(header["items"]))
    stars = iter(both // 4 for both in stars_and_items)
    traits = runs(column(count))(header["traits"])
    assert next(numbers, None) is None
    return [
        (
            placement,
            level,
            [(next(units), next(stars), next(held)) for _ in range(size)],
            active,
        )
        for placement, level, size, active in zip(
            placements, levels, fielded, traits, strict=True
        )
    ]


def written(boards, site, snapshot=SNAPSHOT):
    return read((site / write(boards, snapshot, site)["explorer"]).read_bytes())


def test_a_board_reads_back_with_its_units_stars_items_and_active_traits(tmp_path):
    boards = [
        board(
            1,
            9,
            ("Zyra", 3, ["Edge", "Cap", "Edge"]),
            ("Ahri", 1, ["Fae Emblem"]),
            tally={"Mage": (2, 1), "Fae": (2, 1)},
        ),
        board(8, 10, ("Ahri", 2, ["Edge"]), tally={"Mage": (1, 0)}),
    ]

    assert written(boards, tmp_path) == [
        (8, 10, [("Ahri", 2, ["Edge"])], []),
        (
            1,
            9,
            [("Ahri", 1, ["Fae Emblem"]), ("Zyra", 3, ["Cap", "Edge", "Edge"])],
            [["Fae", 2], ["Mage", 2]],
        ),
    ]


def test_an_active_trait_takes_its_step_from_riots_count_and_not_from_the_units_or_the_tier(
    tmp_path,
):
    tally = {"Mage": (6, 1), "Fae": (5, 0), "Unnamed": (4, 2)}

    assert written([board(4, 8, ("Ahri", 3, []), tally=tally)], tmp_path) == [
        (4, 8, [("Ahri", 3, [])], [["Mage", 3]])
    ]


def test_a_unit_or_an_item_the_page_does_not_name_is_left_out(tmp_path):
    boards = [
        board(
            4,
            8,
            ("Dummy", 1, ["Cap"]),
            ("Ahri", 2, ["From another set", "Rare", "Cap"]),
        )
    ]

    assert written(boards, tmp_path) == [(4, 8, [("Ahri", 2, ["Cap"])], [])]


def test_a_radiant_item_counts_as_its_base(tmp_path):
    assert written([board(4, 8, ("Ahri", 2, ["Radiant Cap"]))], tmp_path) == [
        (4, 8, [("Ahri", 2, ["Cap"])], [])
    ]


def test_a_set_of_more_than_256_items_reads_back(tmp_path):
    names = [f"Item {number:03}" for number in range(300)]
    snapshot = SNAPSHOT | {"items": {name: {"radiant_of": None} for name in names}}
    boards = [board(1, 9, ("Ahri", 2, [name])) for name in names]

    assert [units[0][2] for _, _, units, _ in written(boards, tmp_path, snapshot)] == [
        [name] for name in names
    ]


def test_the_opening_tallies_count_a_board_once_for_each_thing_on_it(tmp_path):
    boards = [
        board(
            1,
            9,
            ("Zyra", 3, ["Cap", "Cap"]),
            ("Zyra", 1, ["Radiant Cap"]),
            ("Ahri", 1, []),
            tally={"Mage": (2, 1)},
        ),
        board(5, 9, ("Ahri", 2, ["Cap"])),
        board(6, 8, ("Ahri", 2, [])),
    ]

    opening = write(boards, SNAPSHOT, tmp_path)["explorer_opening"]

    # Boards, placements summed, top 4s, wins, and placements summed as distances from the level's average.
    assert opening == {
        "all": [3, 12, 1, 1, 0],
        "units": {"Ahri": [3, 12, 1, 1, 0], "Zyra": [1, 1, 1, 1, -2]},
        "items": {"Cap": [2, 6, 1, 1, 0]},
        "traits": {"2 Mage": [1, 1, 1, 1, -2]},
    }


def test_the_same_boards_are_one_file_and_a_file_no_snapshot_names_is_removed_after_a_day(
    tmp_path,
):
    def path_of(placement):
        return write([board(placement, 9, ("Zyra", 3, []))], SNAPSHOT, tmp_path)[
            "explorer"
        ]

    first, again, recent, old = path_of(1), path_of(1), path_of(2), path_of(3)
    two_days_ago = time.time() - 2 * 86400
    for path in (first, old):
        os.utime(tmp_path / path, (two_days_ago, two_days_ago))

    prune_unnamed(tmp_path / EXPLORER_DIR, [tmp_path / first])

    assert first == again != recent
    assert {f"explorer/{path.name}" for path in (tmp_path / "explorer").iterdir()} == {
        first,
        recent,
    }
