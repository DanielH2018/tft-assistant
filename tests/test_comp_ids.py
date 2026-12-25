import json

from tft_assistant.comp_ids import CompIds, Wish


def test_a_comp_keeps_its_id_when_one_unit_of_its_core_changes(tmp_path):
    ids = CompIds(tmp_path / "comp-ids.json")
    (first,) = ids.assign(19, [("A1", "A2", "A3", "A4", "A5")])

    (later,) = CompIds(tmp_path / "comp-ids.json").assign(19, [("A1", "A2", "A3", "A4", "A6")])

    assert later == first


def test_a_core_that_shares_too_little_with_any_remembered_core_is_another_comp(tmp_path):
    ids = CompIds(tmp_path / "comp-ids.json")
    (first,) = ids.assign(19, [("A1", "A2", "A3", "A4", "A5")])

    (two_swapped,) = ids.assign(19, [("A1", "A2", "A3", "A6", "A7")])
    (one_swapped_in_another_set,) = ids.assign(20, [("A1", "A2", "A3", "A4", "A6")])

    assert two_swapped != first
    assert one_swapped_in_another_set != first


def test_two_comps_of_one_analysis_never_take_one_id(tmp_path):
    ids = CompIds(tmp_path / "comp-ids.json")
    (remembered,) = ids.assign(19, [("A1", "A2", "A3", "A4", "A5")])

    exact, variant = ids.assign(19, [("A1", "A2", "A3", "A4", "A5"), ("A1", "A2", "A3", "A4", "A6")])

    assert exact == remembered
    assert variant != remembered


def test_a_comp_that_drops_out_of_one_analysis_has_its_id_when_it_returns(tmp_path):
    ids = CompIds(tmp_path / "comp-ids.json")
    (first,) = ids.assign(19, [("A1", "A2", "A3", "A4", "A5")])
    ids.assign(19, [("B1", "B2", "B3", "B4", "B5")])

    (returned,) = ids.assign(19, [("A1", "A2", "A3", "A4", "A6")])

    assert returned == first


def test_of_two_comps_that_want_one_name_the_bigger_has_it_and_a_later_list_changes_neither(tmp_path):
    ids = CompIds(tmp_path / "comp-ids.json")
    small, big = Wish("small", 10, ("Ahri", "Ahri · Ekko"), True), Wish("big", 90, ("Ahri", "Ahri · Vi"), True)

    first = ids.name(19, "19.2", [small, big])
    later = ids.name(19, "19.2", [Wish("small", 90, small.names, True), Wish("big", 10, ("Vi",), True)])
    another_patch = ids.name(19, "19.1", [small])

    assert first == later == {"big": "Ahri", "small": "Ahri · Ekko"}
    assert another_patch == {"small": "Ahri"}


def test_a_name_lasts_until_a_clear_wish_no_longer_has_it_or_a_bigger_comp_takes_it(tmp_path):
    def build(*wishes):
        return CompIds(tmp_path / "comp-ids.json").name(19, "19.2", wishes)

    assert build(Wish("a", 50, ("Ahri",), True)) == {"a": "Ahri"}
    assert build(Wish("a", 50, ("Vi", "Ahri"), True)) == {"a": "Ahri"}
    assert build(Wish("a", 50, ("Vi",), False)) == {"a": "Ahri"}
    assert build(Wish("a", 50, ("Vi",), True)) == {"a": "Vi"}
    assert build(Wish("a", 50, ("Vi", "Vi · Ekko"), True), Wish("b", 60, ("Vi",), True)) == {"a": "Vi · Ekko", "b": "Vi"}


def test_a_file_with_ids_alone_keeps_them_and_the_names_stay_out_of_the_sets_tables(tmp_path):
    """Release 0.2.57 reads each table of a set as id to core, and writes back the tables it does not know."""
    file = tmp_path / "comp-ids.json"
    file.write_text(json.dumps({"19": {"b315300599": ["A1", "A2", "A3"]}}))
    ids = CompIds(file)

    assert ids.assign(19, [("A1", "A2", "A3")]) == ["b315300599"]
    ids.name(19, "19.2", [Wish("b315300599", 50, ("Ahri",), True)])

    assert json.loads(file.read_text()) == {"19": {"b315300599": ["A1", "A2", "A3"]}, "names": {"19": {"19.2": {"b315300599": "Ahri"}}}}
