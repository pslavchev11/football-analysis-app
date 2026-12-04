"""Offline: the grounding validator on the cases it was designed around."""

import pytest

from scoutiq.llm.grounding import allowed_numbers, numbers_in, validate_line

F07 = ("Attacks down the left 46% of final-third entries come down their left, 34% down the right. "
       "Double up on your right side.")
F18 = "Changes shape Used 2 starting formations in 7 matches: 4-2-3-1 (5), 4-3-3 (2)."
F19 = "Threat runs through Lamine Yamal 38% of their chance output involves Lamine Yamal."  # made up
SOURCES = {"F07": F07, "F18": F18, "F19": F19}


def check(text, finding_ids, note_ids=()):
    line = {"text": text, "finding_ids": list(finding_ids), "note_ids": list(note_ids)}
    return validate_line(line, SOURCES, {"P03"}, 7, {"Spain", "England"})


@pytest.mark.parametrize(("text", "cited", "notes", "expected"), [
    ("Spain send 46% of their entries down the left, so double up on your right side.",
     ["F07"], ["P03"], []),
    ("They moved between 4-2-3-1 and 4-3-3 over 7 matches.", ["F18"], [], []),
    ("Spain hold 60% of the ball and press with a PPDA of 9.5.", ["F07"], [], ["number:60", "number:9.5"]),
    # a right number on the wrong citation: the chip would point at the wrong chart
    ("About 38% of their threat comes through one player.", ["F07"], [], ["number:38"]),
    ("Stop Lamine Yamal and Pedri early.", ["F19"], [], ["name:Pedri"]),
    # a real squad member, but no cited finding is about him
    ("Stop Lamine Yamal early.", ["F07"], [], ["name:Lamine", "name:Yamal"]),
    ("They line up 4-4-2.", ["F18"], [], ["number:4-4-2"]),  # formations are compared whole
    ("As F07 shows, they attack the left side heavily.", ["F07"], [], ["id_in_text:F07"]),
    ("Their U21 graduates press in the 2nd phase.", ["F07"], [], ["number:2", "name:U21"]),
])
def test_validator_cases(text, cited, notes, expected):
    assert check(text, cited, notes) == expected


def test_a_line_must_cite_something_that_exists():
    assert check("They attack the left side heavily in every match.", []) == ["no_citation"]
    assert check("They attack the left side heavily in every match.", ["F99"], ["P77"]) == [
        "unknown_id:F99", "unknown_id:P77"]


def test_a_possessive_is_the_same_name():
    assert check("Most of Spain's entries come down the left, 46% of them.", ["F07"]) == []
    assert check("Limit Yamal’s touches on the ball early.", ["F19"]) == []
    assert check("Limit Pedri's touches on the ball early.", ["F19"]) == ["name:Pedri"]


def test_numbers():
    assert numbers_in("U21, F07 and P03 hold no numbers") == set()
    assert numbers_in("1,33 xG and 10,000 fans") == {"1.33", "10.000"}  # decimal commas normalised
    assert numbers_in("4-2-3-1 (5)") == {"4-2-3-1", "5"}
    # a decimal may be quoted rounded either way; "per 90" and the sample size are always allowed
    assert allowed_numbers(["46.5% of entries"], 7) == {"90", "7", "46.5", "46", "47"}


def test_fact_ids_use_the_same_validator():
    line = {"text": "Their PPDA is 11.0, against 17.7 for England.", "fact_ids": ["Q01"]}
    facts = {"Q01": "PPDA: Spain 11.0 passes, England 17.7 passes."}
    assert validate_line(line, facts, set(), 7, {"Spain", "England"}, id_key="fact_ids") == []
    line["text"] = "Their PPDA is 9.0, against 17.7 for England."
    assert validate_line(line, facts, set(), 7, {"Spain", "England"}, id_key="fact_ids") == ["number:9.0"]
