"""Turn the game's description templates into the plain text a hover card shows.

A template is the game's own markup: `@Name@` and `@Name*100@` for a value, `%i:scaleAD%` for
a stat's picture, `<br>` and `<li>` for a new line, tags that only colour the text,
and names in braces, `{{Name}}` or `{Name}`, for a text the game puts there, which are dropped. A
trait's template has one `<row>` for each breakpoint, read with that breakpoint's values.

A value is under its name or under a hash of it. A line that names a value the data does not
hold is left out: those are the counters a game fills in as it runs, such as damage dealt.

An ability is read differently. The data holds the numbers of two Set 18 abilities in 74, so a
number it lacks is written `?` and the sentence stays: what the ability does and what it grows
with is worth reading without the number.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

_STATS = {
    "scaleAD": "Attack Damage",
    "scaleAP": "Ability Power",
    "scaleAS": "Attack Speed",
    "scaleHealth": "Health",
    "scaleArmor": "Armor",
    "scaleMR": "Magic Resist",
    "scaleDR": "Durability",
    "scaleManaRegen": "Mana Regen",
    "TFTManaRegen": "Mana Regen",
    "goldCoins": "gold",
    "scaleCrit": "Crit Chance",
    "scaleCritMult": "Crit Damage",
    "scaleDA": "Damage Amp",
    "scaleSV": "Omnivamp",
    "star": "★",
}
"""What each stat picture stands for. A picture this does not name is dropped."""

_ROW = re.compile(r"<row>(.*?)</row>", re.DOTALL | re.IGNORECASE)
_VALUE = re.compile(r"@([^@*]+?)(\*100)?@")
_PICTURE = re.compile(r"%i:([A-Za-z]+)%")
_PICTURES = re.compile(r"(?:%i:[A-Za-z]+%\s*)+")
_KEYWORD = re.compile(r"\{\{[^}]*\}\}|\{[^{}\s]+\}")
_BREAK = re.compile(r"<br\s*/?>|<li>|\n|\\n", re.IGNORECASE)
UNKNOWN = "?"
_TAG = re.compile(r"</?[A-Za-z][^<>]*>|</>")
_COUNTER = re.compile(
    r"\((?:[^():]+: )?0(?:/\d+)?\)|^[^:.]+: 0(?:/\d+)?$|^Current\b[^:]*: 0\b.*"
)
"""A counter the game fills as it runs, such as "(Current Health: 0)" or "(0/7)". The data holds only its zero."""


def hashed(name: str) -> str:
    """The key the data files a value under when it hides the name: 32-bit FNV-1a of the lower-cased name."""
    value = 0x811C9DC5
    for byte in name.lower().encode():
        value = ((value ^ byte) * 0x01000193) & 0xFFFFFFFF
    return f"{{{value:08x}}}"


def _number(value: float) -> str:
    return f"{round(value, 2):.10g}"


def _by_stars(values: list[Any], scale: float) -> str:
    """A value at one, two and three stars, as one number where the stars agree."""
    stars = [_number(value * scale) for value in values[1:4]]
    return stars[0] if len(set(stars)) == 1 else "/".join(stars)


def _line(line: str, values: Mapping[str, Any], *, ability: bool = False) -> str | None:
    """One line with its values filled in, or None when the data lacks one of them.

    An ability's line is kept with `UNKNOWN` for a value the data lacks, and its stats stand in brackets.
    """
    missing = False

    def fill(match: re.Match[str]) -> str:
        nonlocal missing
        found = values.get(match[1], values.get(hashed(match[1])))
        scale = 100 if match[2] else 1
        if isinstance(found, list) and len(found) >= 4 and None not in found[1:4]:
            return _by_stars(found, scale)
        if not isinstance(found, int | float):
            missing = True
            return UNKNOWN
        return _number(found * scale)

    filled = _VALUE.sub(fill, line)
    if missing and not ability:
        return None

    # A run of pictures names its stats. A stat's name follows its picture in some templates,
    # and then the picture adds nothing.
    def stats(match: re.Match[str]) -> str:
        rest = filled[match.end() :].lstrip(" +0123456789.%").lower()
        names = [
            _STATS[picture]
            for picture in _PICTURE.findall(match[0])
            if picture in _STATS
        ]
        if ability:
            return f" ({' + '.join(names)}) " if names else " "
        return (
            " "
            + " and ".join(name for name in names if not rest.startswith(name.lower()))
            + " "
        )

    text = _TAG.sub("", _KEYWORD.sub("", _PICTURES.sub(stats, filled))).replace(
        "&nbsp;", " "
    )
    text = _COUNTER.sub("", re.sub(r"\s+", " ", text).strip())
    text = re.sub(r"\s+([:;.,)])", r"\1", text)
    # Some templates write the brackets round an ability's stats themselves.
    return re.sub(r"\(\s*(\([^()]*\))\)", r"\1", text).strip() or None


def render(template: str | None, values: Mapping[str, Any]) -> str:
    """A template as text, a line of the template to a line."""
    lines = (_line(line, values) for line in _BREAK.split(template or ""))
    return "\n".join(line for line in lines if line)


def render_trait(
    template: str | None, effects: list[dict[str, Any]]
) -> tuple[str, dict[int, str]]:
    """A trait's opening text, and the line of each breakpoint by the units it needs.

    `effects` are in the data's order, which is the order of the template's rows. Of several in a
    row at one count, such as a tier and its prismatic form, the first gives the line. A trait
    whose counts start again has a list for each of its forms, and those lines join the opening
    text. A breakpoint with no row, or whose row names a value the data lacks, has no line.
    """
    template = template or ""
    first = (effects[0].get("variables") or {}) if effects else {}
    opening = render(_ROW.sub("", template), first)
    rows = _ROW.findall(template)
    lines: list[tuple[int, str]] = []
    for row, effect in zip(rows, effects, strict=False):
        count = effect["minUnits"]
        text = render(row, {**(effect.get("variables") or {}), "MinUnits": count})
        if text and not (lines and lines[-1][0] == count):
            lines.append((count, text))
    counts = [count for count, _ in lines]
    if counts != sorted(set(counts)):
        return "\n".join(
            part for part in (opening, *(text for _, text in lines)) if part
        ), {}
    return opening, dict(lines)


def render_ability(template: str | None, variables: list[dict[str, Any]] | None) -> str:
    """An ability as text. `variables` is the data's list of a name and its values by star level."""
    values = {
        entry["name"]: entry["value"] for entry in variables or () if entry.get("name")
    }
    lines = (_line(line, values, ability=True) for line in _BREAK.split(template or ""))
    return "\n".join(line for line in lines if line)
