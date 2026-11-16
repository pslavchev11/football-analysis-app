"""Checks a model-written line against the findings (or facts) it cites.

Two rules carry the design. Numbers are checked against the sources cited **on that line**, not
against everything in the prompt: a correct number on the wrong citation would send the coach to
the wrong chart. And a capitalised word that is not a team name must appear in a cited source, so
a real squad member cannot be attached to a claim with no evidence behind it.

Known gaps, by design: spelled-out numbers ("two thirds") and invented qualitative claims ("weak
in the air") pass. The prompt rules and the feedback log are the mitigation for those.
"""

import re

ID = re.compile(r"\b[FPQ]\d{2}\b")
# A hyphenated group is one token, so a formation ("4-2-3-1") is compared whole.
NUM = re.compile(r"(?<![A-Za-z\d.,-])\d+(?:[.,]\d+)?(?:-\d+)*")
ALWAYS_ALLOWED_NUMBERS = {"90"}  # "per 90"
WORD = re.compile(r"[A-Z][\w'’-]+")
FOOTBALL_TERMS = {"PPDA", "xG", "npxG", "xA", "VAR"}  # capitalised terms that are not names
STRIP = ".,;:()\"'"
POSSESSIVE = re.compile(r"['’]s$")


def numbers_in(text: str) -> set[str]:
    text = ID.sub(" ", text)
    return {m.group(0).replace(",", ".") for m in NUM.finditer(text)}


def allowed_numbers(sources: list[str], sample_matches: int) -> set[str]:
    allowed = set(ALWAYS_ALLOWED_NUMBERS) | {str(sample_matches)}
    for s in sources:
        allowed |= numbers_in(s)
    for a in list(allowed):  # 46.5 may be quoted as 46 or 47
        if re.fullmatch(r"\d+\.\d+", a):
            v = float(a)
            allowed |= {str(int(v)), str(int(v + 0.5))}
    return allowed


def names_in(text: str) -> set[str]:
    out = set()
    for sent in re.split(r"(?<=[.!?:])\s+", text):
        for w in sent.split()[1:]:  # the sentence-initial word is capitalised anyway
            w = POSSESSIVE.sub("", w.strip(STRIP))  # "Spain's left" is about Spain
            if WORD.fullmatch(w) and not ID.fullmatch(w):
                out.add(w)
    return out


def validate_line(line: dict, sources_by_id: dict[str, str], note_ids: set[str],
                  sample_matches: int, team_words: set[str], id_key: str = "finding_ids") -> list[str]:
    """Error codes for one line; empty when it is grounded.

    ``sources_by_id`` maps a finding or fact ID to its full source text.
    """
    errs = []
    cited = line.get(id_key, [])
    if not cited:
        errs.append("no_citation")
    errs += [f"unknown_id:{i}" for i in cited if i not in sources_by_id]
    errs += [f"unknown_id:{i}" for i in line.get("note_ids", []) if i not in note_ids]
    sources = [sources_by_id[i] for i in cited if i in sources_by_id]
    bad_numbers = numbers_in(line["text"]) - allowed_numbers(sources, sample_matches)
    errs += [f"number:{n}" for n in sorted(bad_numbers)]
    source_words = {w.strip(STRIP) for s in sources for w in s.split()}
    bad_names = names_in(line["text"]) - team_words - source_words - FOOTBALL_TERMS
    errs += [f"name:{n}" for n in sorted(bad_names)]
    errs += [f"id_in_text:{i}" for i in sorted(set(ID.findall(line["text"])))]
    return errs
