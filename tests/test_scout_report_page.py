from datetime import UTC, datetime

from tft_assistant.scout.stage import Lobby
from tft_assistant.riot import Rank
from tft_assistant.scout.report import (
    Contest,
    CompPlay,
    Identity,
    Profile,
    Report,
    Seat,
)
from tft_assistant.scout.report_page import render


def seat(display, riot_id, *, guessed=False, others=()):
    identity = Identity(
        display, riot_id, "p", "na1", Rank("MASTER", "I", 120, 30, 20), guessed, others
    )
    played = CompPlay("Big <Ace>", 3, 0.75, 2.0, 1.0, 4.4)
    return Seat(
        display,
        Profile(
            identity,
            4,
            2.5,
            0.75,
            0.25,
            (1, 2, 3, 4),
            (played,),
            (("Trait", 3),),
            (("Carry", 2),),
            8.1,
        ),
    )


def test_the_page_names_every_seat_flags_a_guessed_id_and_escapes_what_players_chose():
    report = Report(
        Lobby("Heat 1", 28, ("<b>Rival</b>", "Ghost", "Self")),
        seat("Self", "Self#HOME"),
        (
            seat(
                "<b>Rival</b>",
                "Rival#NA1",
                guessed=True,
                others=("Rival#KR1 (kr, Unranked)",),
            ),
            Seat("Ghost", None, "no Riot account matches"),
        ),
        (Contest("Big <Ace>", (("<b>Rival</b>", 0.75), ("Self", 0.75))),),
        "Patch 19.1",
        datetime(2026, 12, 1, tzinfo=UTC),
        30,
        datetime(2026, 12, 9, 20, 0, tzinfo=UTC),
    )

    page = render(report)

    assert "<b>Rival</b>" not in page
    assert "&lt;b&gt;Rival&lt;/b&gt;" in page and "Big &lt;Ace&gt;" in page
    assert "guessed ID" in page and "Rival#KR1" in page
    assert "no Riot account matches" in page
    assert "Master · 120 LP (30W–20L)" in page
    assert (
        page.index("Opponents")
        < page.index("Ghost")
        < page.index("You, for comparison")
        < page.index("Self#HOME")
    )
