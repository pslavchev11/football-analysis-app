"""The deterministic report: the findings arranged into a game plan.

The report makes no claims of its own. Every line in the three tactical sections is a finding's
``implication`` and names the finding it came from; the caveats section restates the sample and
baseline facts already present in the profile.
"""

from .rules import HOW_THEY_PLAY, HURT_THEM, HURT_YOU, Finding

NOTHING = "Nothing stands out from the competition average in this sample."

SECTIONS = [
    (HOW_THEY_PLAY, "How they play"),
    (HURT_YOU, "Where they hurt you"),
    (HURT_THEM, "Where to hurt them"),
    ("caveats", "Caveats"),
]


def _caveats(profile: dict) -> list[dict]:
    sample, baseline = profile["sample"], profile["baseline"]
    n = sample["matches"]
    lines = [f"Based on {n} {'match' if n == 1 else 'matches'} ({sample['minutes']:.0f} minutes of play); "
             f"confidence is {sample['confidence']}."]
    if sample["confidence"] == "low":
        lines.append("With three or fewer matches, one unusual game can create or hide a finding.")
    if sample["max_period"] == 1:
        lines.append("First halves only; the comparison is against other teams' first halves.")
    elif sample["max_period"] < 4:
        lines.append("Extra time is excluded.")
    if baseline["valid"]:
        lines.append(f"Averages cover the {baseline['n_teams']} teams with 3 or more matches in this "
                     "competition-season, this team included.")
    else:
        lines.append(f"{baseline['reason']} Only findings that need no competition average are shown.")
    return [{"text": text, "finding_ids": []} for text in lines]


def build_report(profile: dict, findings: list[Finding]) -> dict:
    sections = []
    for key, title in SECTIONS:
        if key == "caveats":
            lines = _caveats(profile)
        else:
            lines = [{"text": f.implication, "finding_ids": [f.id]} for f in findings if f.section == key]
            lines = lines or [{"text": NOTHING, "finding_ids": []}]
        sections.append({"key": key, "title": title, "lines": lines})
    return {"team": profile["team"], "sample": profile["sample"], "sections": sections}
