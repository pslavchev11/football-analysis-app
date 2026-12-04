"""Ask the analyst: offline on a hand-built context, then the documented facts for Spain."""

import pytest

from scoutiq.analytics.scope import team_scope
from scoutiq.findings.engine import evaluate
from scoutiq.llm import ask, db, prompts
from scoutiq.llm.client import FakeClient, LLMError

from .test_findings import formations, make_profile

EMPTY = {"metric_key": "", "category": "", "other_team": ""}


def route(intent, **params):
    return {"intent": intent, **EMPTY, **params}


def player(name, npxg, xa, mins=400.0):
    return {"display_name": name, "mins": mins, "per90": {"npxg": npxg, "xa": xa},
            "totals": {"npxg": npxg * mins / 90, "xa": xa * mins / 90}}


def context(**profile_args):
    profile_args.setdefault("z", {"ppda": -2.0, "sp_xg_p90": 1.2})
    profile_args.setdefault("values", {"entries_left_pct": 46.0, "entries_right_pct": 34.0})
    profile = make_profile(**profile_args)
    shape = formations(("4-2-3-1", 5), ("4-3-3", 2))
    shape["shifts"] = [{"match_id": 1, "minute": 60, "period": 2, "from": "4-3-3", "to": "4-4-2"}]
    players = [player("Ana Winger", 0.40, 0.25), player("Bo Striker", 0.55, 0.05),
               player("Cy Sub", 0.90, 0.90, mins=30.0), player("Di Pivot", 0.02, 0.10),
               player("Ed Back", 0.01, 0.02)]
    rival = make_profile(matches=5, values={"ppda": 17.7})
    rival["team"] = {"id": 2, "name": "Rivals"}
    return ask.Context(profile, evaluate(profile, shape), players, shape, ["Rivals"],
                       lambda name: rival if name == "Rivals" else None, {"Testers", "Rivals"})


def facts(ctx, intent, **params):
    built = ask.build_facts(ctx, route(intent, **params))
    return None if built is None else [f["text"] for f in built]


# --- facts (no model) -----------------------------------------------------------------------------


def test_overview_is_the_top_findings():
    ctx = context()
    texts = facts(ctx, "overview")
    assert len(texts) == min(5, len(ctx.findings))
    assert texts[0].startswith("Presses high. PPDA: 30.0 passes against a competition average of 50.0")
    quiet = context()
    quiet.findings = []
    assert facts(quiet, "overview")[0].startswith("No finding stands out")
    built = ask.build_facts(ctx, route("overview"))
    assert [f["id"] for f in built] == [f"Q{i:02d}" for i in range(1, len(built) + 1)]


def test_findings_by_category():
    ctx = context()
    assert facts(ctx, "findings_by_category", category="pressing")[0].startswith("Presses high.")
    assert facts(ctx, "findings_by_category", category="set_pieces")[0].startswith("Dangerous from set")
    assert facts(ctx, "findings_by_category", category="defence") == [
        "No finding in the defence category for this sample."]
    assert facts(ctx, "findings_by_category") is None  # the parameter it needs was left empty


def test_metric_value_uses_the_catalogue_format():
    ctx = context()
    assert facts(ctx, "metric_value", metric_key="ppda") == [
        "PPDA: 30.0 passes. The competition average is 50.0 passes; rank 5 of 24, where 1 is the "
        "highest value."]
    assert facts(ctx, "metric_value", metric_key="entries_left_pct")[0].startswith(
        "Final-third entries left: 46%.")
    assert facts(ctx, "metric_value") is None
    no_baseline = context(valid=False, z={})
    assert facts(no_baseline, "metric_value", metric_key="ppda") == ["PPDA: 50.0 passes."]
    assert facts(context(null=("ppda",)), "metric_value", metric_key="ppda") == [
        "PPDA cannot be computed for this sample."]


def test_compare_team():
    ctx = context()
    assert facts(ctx, "compare_team", other_team="Rivals", metric_key="ppda") == [
        "PPDA: Testers 30.0 passes, Rivals 17.7 passes.", "Samples: Testers 7 matches, Rivals 5 matches."]
    six = facts(ctx, "compare_team", other_team="Rivals")
    assert len(six) == 7 and six[0].startswith("Non-penalty xG: Testers 50.00 per 90, Rivals 50.00 per 90")
    assert facts(ctx, "compare_team") is None
    assert facts(ctx, "compare_team", other_team="Nobody") is None


def test_key_players_need_the_minutes():
    texts = facts(context(), "key_players")
    assert texts == ["Ana Winger: 0.40 npxG and 0.25 xA per 90 in 400 minutes.",
                     "Bo Striker: 0.55 npxG and 0.05 xA per 90 in 400 minutes.",
                     "Di Pivot: 0.02 npxG and 0.10 xA per 90 in 400 minutes."]  # the 30-minute sub is out
    ctx = context()
    ctx.players = [player("Cy Sub", 0.9, 0.9, mins=30.0)]
    assert facts(ctx, "key_players") == ["No player has 180 minutes in this sample."]


def test_formations_and_set_pieces():
    ctx = context()
    assert facts(ctx, "formations") == [
        "Started in a 4-2-3-1 in 5 of 7 matches.", "Started in a 4-3-3 in 2 of 7 matches.",
        "Changed formation during a match 1 time."]
    texts = facts(ctx, "set_pieces")
    assert texts[0].startswith("Set-piece xG: 62.00 per 90.") and texts[1].startswith("Set-piece xG against:")
    assert texts[2].startswith("Dangerous from set pieces.") and len(texts) == 3


def test_unsupported_and_unknown_intents_have_no_facts():
    assert facts(context(), "unsupported") is None
    assert facts(context(), "weather") is None


# --- the two calls --------------------------------------------------------------------------------


def test_a_question_is_routed_queried_and_phrased():
    ctx = context()
    client = FakeClient([route("metric_value", metric_key="ppda"),
                         {"lines": [{"text": "Their PPDA is 30.0 passes, against an average of 50.0.",
                                     "fact_ids": ["Q01"], "note_ids": [""]}]}])
    result = ask.answer(ctx, "  What is   their PPDA? ", client)
    assert result == {
        "intent": "metric_value", "source": "model",
        "facts": [{"id": "Q01", "text": "PPDA: 30.0 passes. The competition average is 50.0 passes; "
                                        "rank 5 of 24, where 1 is the highest value."}],
        "lines": [{"text": "Their PPDA is 30.0 passes, against an average of 50.0.", "fact_ids": ["Q01"]}]}

    routing, phrasing = client.calls
    assert routing["messages"][0]["content"] == prompts.ROUTING_SYSTEM
    assert routing["messages"][1]["content"].endswith("QUESTION: What is their PPDA?")
    assert "ppda = PPDA" in routing["messages"][1]["content"]
    enums = routing["schema"]["properties"]
    assert enums["intent"]["enum"] == list(ask.INTENTS) and enums["other_team"]["enum"] == ["", "Rivals"]
    assert phrasing["messages"][0]["content"] == prompts.ANSWER_SYSTEM
    assert "FACTS\nQ01 | PPDA: 30.0 passes." in phrasing["messages"][1]["content"]
    assert phrasing["schema"]["properties"]["lines"]["maxItems"] == 3
    # the question is data: the system messages above are constants, so it can only be in a user turn
    kinds = [r[0] for r in db.connect().execute("SELECT kind FROM llm_log ORDER BY id")]
    assert kinds == ["ask_route", "ask"]


def test_a_missing_parameter_becomes_unsupported_without_a_second_call():
    client = FakeClient([route("metric_value")])
    result = ask.answer(context(), "What is their thing?", client)
    assert result == {"intent": "unsupported", "source": "rule_based", "facts": [],
                      "lines": [{"text": ask.UNSUPPORTED_REPLY, "fact_ids": []}]}
    assert len(client.calls) == 1


def test_routing_output_outside_the_enums_is_ignored():
    client = FakeClient([{"intent": "drop_tables", "metric_key": "nope", "other_team": 7}])
    assert ask.answer(context(), "What is the weather in Berlin?", client)["intent"] == "unsupported"


def test_failed_phrasing_returns_the_fact_sentences():
    wrong = {"lines": [{"text": "Their PPDA is 9.0 passes, which is very low.", "fact_ids": ["Q01"]}]}
    for script in ([wrong, wrong], [LLMError("timeout")]):
        client = FakeClient([route("metric_value", metric_key="ppda"), *script])
        result = ask.answer(context(), "What is their PPDA?", client)
        assert result["source"] == "rule_based" and result["intent"] == "metric_value"
        assert result["lines"] == [{"text": result["facts"][0]["text"], "fact_ids": ["Q01"]}]


def test_a_long_question_is_cut_and_a_model_that_is_down_is_an_error():
    client = FakeClient([route("unsupported")])
    ask.answer(context(), "x" * 500, client)
    assert client.calls[0]["messages"][1]["content"].endswith("QUESTION: " + "x" * 300)
    with pytest.raises(ask.ModelUnavailable, match="not running"):
        ask.answer(context(), "How do they play?", FakeClient(state="down"))
    with pytest.raises(ask.ModelUnavailable, match="loading"):
        ask.answer(context(), "How do they play?", FakeClient(state="loading"))
    with pytest.raises(LLMError):  # routing itself failed: there is nothing to fall back to
        ask.answer(context(), "How do they play?", FakeClient([LLMError("timeout")]))


# --- real Euro 2024 data --------------------------------------------------------------------------


@pytest.mark.data
def test_every_intent_produces_facts_for_spain(euro):
    ctx = ask.load_context(772, team_scope(772, *euro))
    assert ctx.team == "Spain" and "England" in ctx.other_teams and "Spain" not in ctx.other_teams
    assert len(ctx.other_teams) == 23 and {"Spain", "England", "Czech", "Republic"} <= ctx.team_words

    assert len(facts(ctx, "overview")) == min(5, len(ctx.findings))
    assert facts(ctx, "metric_value", metric_key="ppda")[0].startswith("PPDA: 11.0 passes.")
    assert facts(ctx, "compare_team", other_team="England", metric_key="ppda")[0] == (
        "PPDA: Spain 11.0 passes, England 17.7 passes.")
    assert len(facts(ctx, "compare_team", other_team="England")) == 7
    assert facts(ctx, "formations")[:2] == ["Started in a 4-2-3-1 in 5 of 7 matches.",
                                            "Started in a 4-3-3 in 2 of 7 matches."]
    players = facts(ctx, "key_players")
    assert len(players) == 3 and all("per 90 in" in p for p in players)
    assert facts(ctx, "set_pieces")[0].startswith("Set-piece xG: ")
    shape = facts(ctx, "findings_by_category", category="shape")
    assert shape and shape[0].startswith("Changes shape.")
