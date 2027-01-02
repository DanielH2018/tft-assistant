import httpx

from tft_assistant.academy_tables import URL, parse, tables

INDEX = """<nav aria-label="Tables">
<p>Game systems</p><ul><li><a href="/tools/tables/shop-odds"><span>Shop Odds</span></a></li><li><a href="/tools/tables/orbs">Orbs</a></li></ul>
<p>Augments</p><ul><li><a href="/tools/tables/dice">Dice</a></li></ul>
<p>Traits</p><ul><li><a href="/tools/tables/coals">Coals</a></li></ul></nav><nav><a href="/news">News</a></nav>"""
SHOP = """<section><h2>Shop Odds</h2><p>Words.</p><table><tr><th>Level</th><th><img src="coin.svg">1</th><th><img src="coin.svg">2</th></tr>
<tr><td>1</td><td>100%</td><td>0%</td></tr></table></section>"""
COALS = """<h1>Coals</h1><h3>Ember</h3><section><div><h3>10 Coals</h3><span><img src="coin.svg" alt="">6</span></div><p>Coal level 1</p>
<div role="group" aria-label="25%: 2x Bow, random unit (Ash, Cinder)"><span>25%</span><img alt="2x Bow">x2</div>
<div role="group" aria-label="75%: Ash &amp; Coal"><span>75%</span></div>
<div><h3>20 Coals</h3></div><div role="group" aria-label="100%: 4 gold">x4</div></section>"""


def page(*parts, patch="19.2b"):
    return f'<html><body>{"".join(parts)}<script>start({{patch:"{patch}"}})</script></body></html>'


def site(**pages):
    """A fetch of the site's pages by slug, the tables page under `main`. Any other page is down."""

    def fetch(url):
        slug = url.removeprefix(URL).strip("/") or "main"
        if slug not in pages:
            raise httpx.ConnectError("no route")
        return pages[slug].encode()

    return fetch


def test_a_table_heads_its_costs_and_repeats_a_cell_in_every_row_it_spans():
    tree = """<table><tr><th>1st</th><th>2nd</th><th>Chance</th></tr><tr><td rowspan="3">Gold</td><td rowspan="2">Silver</td><td>1%</td></tr>
    <tr><td>2%</td></tr><tr><td>Gold</td><td>3%</td></tr></table>"""

    _, found = parse(page(SHOP, f"<section><h2>Tiers</h2>{tree}</section>"), 19)

    assert found["Shop Odds"] == {
        "columns": ["Level", "1-cost", "2-cost"],
        "rows": [["1", "100%", "0%"]],
        "patch": "19.2b",
    }
    assert found["Tiers"]["rows"] == [
        ["Gold", "Silver", "1%"],
        ["Gold", "Silver", "2%"],
        ["Gold", "Gold", "3%"],
    ]


def test_a_page_of_cards_gives_a_row_for_each_with_its_worth_and_its_rewards():
    _, found = parse(page(COALS), 19)

    assert found[""] == {
        "columns": ["", "Worth in gold", "Reward"],
        "rows": [
            [
                {"text": "10 Coals", "note": "Coal level 1"},
                "6",
                {
                    "rewards": [
                        {
                            "chance": "25%",
                            "things": ["2x Bow", "random unit (Ash, Cinder)"],
                        },
                        {"chance": "75%", "things": ["Ash & Coal"]},
                    ]
                },
            ],
            [
                {"text": "20 Coals", "note": ""},
                "",
                {"rewards": [{"chance": "", "things": ["4 gold"]}]},
            ],
        ],
        "patch": "19.2b",
    }


def test_the_index_leads_to_the_games_and_the_traits_tables_and_a_table_that_cannot_be_read_is_named(
    tmp_path, capsys
):
    found = tables(
        19,
        cache=tmp_path,
        fetch=site(
            main=page(INDEX, SHOP),
            orbs="<html>changed</html>",
            coals=page(INDEX, COALS),
        ),
    )

    assert [(table["slug"], table["title"], table["group"]) for table in found] == [
        ("shop-odds", "Shop Odds", "game"),
        ("coals", "Coals", "traits"),
    ]
    assert "'Orbs'" in capsys.readouterr().out


def test_the_tables_of_another_set_are_left_out(tmp_path):
    pages = {"main": page(INDEX, SHOP), "coals": page(COALS, patch="18.9")}

    assert [
        table["slug"] for table in tables(19, cache=tmp_path, fetch=site(**pages))
    ] == ["shop-odds"]
    assert tables(20, cache=tmp_path, fetch=site(**pages)) == []
