"""Against a real model: needs ``make llm`` on 127.0.0.1:8081, skipped when it is not answering.

These are slow on a CPU (minutes). They check the two things only a real model can show: that
the server enforces the schema, and that what it writes survives the validator.
"""

import pytest

from scoutiq.analytics.scope import team_scope
from scoutiq.llm import client as llm_client
from scoutiq.llm import prompts, report
from scoutiq.llm.grounding import validate_line
from scoutiq.llm.schemas import section_schema

pytestmark = pytest.mark.llm


@pytest.fixture
def model():
    llm_client.use(None)  # the suite's default is a fake that is down
    client = llm_client.get_client()
    assert client.health()["ok"]
    return client


def test_the_server_enforces_the_id_enum(model):
    messages = [
        {"role": "system", "content": prompts.REPORT_SYSTEM},
        {"role": "user", "content": prompts.section_request(
            "OPPONENT: Spain. SAMPLE: 7 matches. CONFIDENCE: medium.\n\nFINDINGS\n"
            "F07 | attack | notable | Attacks down the left | 46% of their final-third entries come "
            "down their left and 34% down their right. | Double up on your right side.\n"
            "F09 | attack | strong | Creates good chances | Non-penalty xG: 1.33 per 90. | Limit the "
            "supply into the box.\n\nPLAYBOOK NOTES\n(none)", "Where they hurt you", ["F07"])}]
    with llm_client.slot():
        data = model.complete_json(messages, section_schema({"F07"}, set()))
    assert 1 <= len(data["lines"]) <= 4
    for line in data["lines"]:
        assert line["finding_ids"] and set(line["finding_ids"]) == {"F07"}  # F09 cannot be cited
        assert set(line["note_ids"]) <= {""} and 20 <= len(line["text"]) <= 280


@pytest.mark.data
def test_every_model_line_for_spain_passes_the_validator(model, euro):
    inputs = report.load_inputs(772, team_scope(772, *euro))
    events = list(report.generate(inputs, model, refresh=True))
    sections = [payload for name, payload in events if name == "section"]
    assert [s["section"] for s in sections] == [
        "how_they_play", "where_they_hurt_you", "where_to_hurt_them", "caveats"]
    assert events[-1][0] == "done" and events[-1][1]["model"]
    sources = {f.id: report.source_text(f) for f in inputs.findings}
    notes = {n.id for n in inputs.notes}
    for section in sections:
        if section["source"] != "model":
            continue
        for line in section["lines"]:
            assert validate_line(line, sources, notes, inputs.sample_matches, inputs.team_words) == [], line
    assert sections[-1]["source"] == "rule_based"  # caveats
