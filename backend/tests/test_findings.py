"""Offline: the findings engine, report and baseline maths on hand-built profiles."""

import pytest

from scoutiq.analytics.baseline import from_team_rows
from scoutiq.analytics.charts import format_formation
from scoutiq.analytics.players import position_group, rate
from scoutiq.analytics.profile import confidence
from scoutiq.analytics.team import METRICS
from scoutiq.findings.engine import evaluate
from scoutiq.findings.report import NOTHING, build_report
from scoutiq.findings.rules import ABSOLUTE_RULES, CATEGORIES, EXCLUSIVE_PAIRS, Z_RULES

MEAN, SD = 50.0, 10.0
ABSOLUTE_IDS = {"F04", "F05", "F07", "F17", "F18", "F19"}


def make_profile(z=None, values=None, valid=True, matches=7, null=()):
    """Every metric sits on the competition mean unless ``z`` (z-scores) or ``values`` say otherwise."""
    z, values = z or {}, values or {}
    metrics = []
    for m in METRICS:
        key = m["key"]
        value = values.get(key, MEAN + SD * z.get(key, 0.0))
        if key in null:
            value = None
        row = {**m, "value": value, "mean": None, "sd": None, "z": None, "rank": None, "of": None}
        if valid:
            row |= {"mean": MEAN, "sd": SD, "rank": 5, "of": 24,
                    "z": None if value is None else (value - MEAN) / SD}
        metrics.append(row)
    return {
        "team": {"id": 1, "name": "Testers"},
        "sample": {"matches": matches, "minutes": matches * 96.0, "match_ids": list(range(matches)),
                   "confidence": confidence(matches), "max_period": 4},
        "baseline": {"valid": valid, "n_teams": 24 if valid else 0,
                     "reason": None if valid else "No league average here."},
        "metrics": metrics, "record": {"goals": 9, "goals_against": 4},
    }


def formations(*starts):
    return {"formations": [{"formation": f, "starts": n} for f, n in starts], "shifts": []}


def player(name, npxg, xa, mins=400.0):
    return {"display_name": name, "mins": mins, "totals": {"npxg": npxg, "xa": xa}}


def ids(findings):
    return [f.id for f in findings]


# --- z-rules ----------------------------------------------------------------------------------


def test_nothing_fires_on_an_average_team():
    assert evaluate(make_profile()) == []


@pytest.mark.parametrize("rule", Z_RULES, ids=lambda r: r.id)
def test_z_rule_fires_at_its_threshold_and_not_below(rule):
    at = evaluate(make_profile(z={rule.metric: 1.0 * rule.direction}))
    assert rule.id in ids(at)
    finding = next(f for f in at if f.id == rule.id)
    assert finding.severity == "notable" and finding.metric_keys == [rule.metric]
    assert finding.category == rule.category and finding.category in CATEGORIES
    assert finding.evidence == {"chart": rule.chart, "params": dict(rule.params), "tab": rule.tab}
    assert len(finding.title) <= 60 and finding.confidence == "medium"
    assert "{" not in finding.implication and "{" not in finding.detail

    assert rule.id not in ids(evaluate(make_profile(z={rule.metric: 0.99 * rule.direction})))
    assert rule.id not in ids(evaluate(make_profile(z={rule.metric: -1.0 * rule.direction})))


def test_severity_is_strong_from_z_one_and_a_half():
    assert evaluate(make_profile(z={"field_tilt": 1.49}))[0].severity == "notable"
    assert evaluate(make_profile(z={"field_tilt": 1.5}))[0].severity == "strong"
    assert evaluate(make_profile(z={"field_tilt": -1.5}))[0].severity == "strong"


def test_implications_quote_the_profile_numbers():
    (f09,) = evaluate(make_profile(z={"npxg_p90": 1.2}))
    assert f09.id == "F09" and "62.00 npxG per 90 (rank 5 of 24)" in f09.implication
    (f14,) = evaluate(make_profile(z={"sp_xga_p90": 1.0}))
    assert f14.id == "F14" and "60.00 set-piece xG per 90" in f14.implication
    assert f14.evidence["params"] == {"side": "against", "set_piece": True}


def test_null_metrics_never_fire():
    every_metric = {m["key"] for m in METRICS}
    profile = make_profile(z=dict.fromkeys(every_metric, 3.0), null=every_metric)
    assert evaluate(profile) == []
    # one null metric silences only its own rules
    found = ids(evaluate(make_profile(z={"ppda": -2, "field_tilt": 2}, null={"ppda"})))
    assert found == ["F15"]


def test_invalid_baseline_leaves_only_absolute_rules():
    extreme = {m["key"]: 3.0 for m in METRICS}
    quiet = {"goal_kick_long_pct": 50.0, "entries_left_pct": 33.0, "entries_right_pct": 33.0}
    assert evaluate(make_profile(z=extreme, valid=False, values=quiet)) == []
    profile = make_profile(valid=False, values={"goal_kick_long_pct": 80.0, "entries_left_pct": 50.0,
                                                "entries_right_pct": 30.0, "ppda": 2.0, "npxg_p90": 9.0})
    squad = [player("Nine", 3.0, 1.0), player("Ten", 1.0, 1.0)]
    found = ids(evaluate(profile, formations(("4-3-3", 5)), squad))
    assert sorted(found) == ["F04", "F07", "F17", "F19"]
    assert set(found) <= ABSOLUTE_IDS == set(ABSOLUTE_RULES)


# --- absolute rules ---------------------------------------------------------------------------


def test_goal_kick_thresholds():
    def fired(value):
        return ids(evaluate(make_profile(values={"goal_kick_long_pct": value})))

    assert fired(65.0) == ["F04"] and fired(64.9) == []
    assert fired(30.0) == ["F05"] and fired(30.1) == []
    (f05,) = evaluate(make_profile(values={"goal_kick_long_pct": 22.0}))
    assert f05.implication == "Their goal kicks are pressable: 78% go short."
    assert f05.section == "where_to_hurt_them"


def test_entry_side_flips_for_the_coach():
    def f07(left, right):
        found = evaluate(make_profile(values={"entries_left_pct": left, "entries_right_pct": right}))
        return found[0] if found else None

    left = f07(46.0, 34.0)
    assert left.id == "F07" and left.title == "Attacks down the left"
    assert left.implication == "Double up on your right side."  # their left is your right
    right = f07(38.0, 48.0)
    assert right.title == "Attacks down the right" and right.implication == "Double up on your left side."
    assert f07(45.0, 35.0).severity == "notable" and f07(55.0, 35.0).severity == "strong"
    assert f07(44.9, 35.0) is None and f07(35.0, 44.9) is None


def test_shape_rules():
    def shape(*starts):
        return evaluate(make_profile(), formations(*starts))

    (f17,) = shape(("4-2-3-1", 3))
    assert (f17.id, f17.title) == ("F17", "Settled in 4-2-3-1")
    assert f17.implication == "Started 4-2-3-1 in all 3 matches."
    assert shape(("4-2-3-1", 2)) == []  # too few matches to call it settled
    (f18,) = shape(("4-2-3-1", 5), ("4-3-3", 2))
    assert f18.id == "F18"
    assert f18.implication == "Used 2 starting formations in 7 matches: 4-2-3-1 (5), 4-3-3 (2)."
    assert evaluate(make_profile(), None) == [] and evaluate(make_profile(), formations()) == []


def test_key_player_rule():
    def f19(*players):
        found = evaluate(make_profile(), None, list(players))
        return found[0] if found else None

    others = [player("Ten", 2.0, 1.25), player("Six", 2.0, 1.25)]  # 6.5 between them
    hit = f19(player("Nine", 2.5, 1.0), *others)  # 3.5 of 10.0
    assert hit.id == "F19" and hit.title == "Threat runs through Nine" and hit.severity == "notable"
    assert hit.implication.startswith("35% of their npxG plus xA comes from Nine")
    assert f19(player("Nine", 2.4, 1.0), player("Ten", 2.0, 1.3), player("Six", 2.0, 1.3)) is None  # 34%
    assert f19(player("Nine", 2.5, 1.0, mins=179.0), *others) is None
    assert f19(player("Nine", 5.0, 1.5), *others).severity == "strong"  # 50%
    assert f19() is None and f19(player("Nobody", 0.0, 0.0)) is None
    assert len(f19(player("A" * 80, 5.0, 1.0)).title) <= 60


# --- contradictions and ordering --------------------------------------------------------------


def test_exclusive_pairs_never_co_fire():
    z_metrics = {r.metric for r in Z_RULES}
    cases = [(make_profile(z=dict.fromkeys(z_metrics, z)), None) for z in (-3.0, -1.0, 0.0, 1.0, 3.0)]
    cases += [(make_profile(values={"goal_kick_long_pct": pct}), None)
              for pct in (0.0, 30.0, 47.5, 65.0, 100.0)]
    cases += [(make_profile(), formations(("4-4-2", 4))),
              (make_profile(), formations(("4-4-2", 4), ("3-5-2", 3)))]
    for profile, shape in cases:
        found = ids(evaluate(profile, shape))
        assert len(found) == len(set(found))  # no ID twice
        for a, b in EXCLUSIVE_PAIRS:
            assert not {a, b} <= set(found), (a, b)
    # the extreme profiles really do exercise both sides of every z pair
    assert {"F01", "F10", "F12", "F16"} <= set(ids(evaluate(cases[0][0])))
    assert {"F02", "F09", "F11", "F15"} <= set(ids(evaluate(cases[4][0])))


def test_sorting_strong_first_then_z_then_id():
    profile = make_profile(z={"ppda": -1.2, "field_tilt": 2.0, "npxg_p90": 1.6, "crosses_p90": 1.2},
                           values={"goal_kick_long_pct": 80.0})
    found = evaluate(profile, formations(("4-4-2", 7)))
    # strong: F15 (z 2.0), F09 (1.6), F04 (absolute, no z); notable: F01 and F08 tie on |z|, F17 last
    assert ids(found) == ["F15", "F09", "F04", "F01", "F08", "F17"]


def test_confidence_is_copied_from_the_sample():
    assert [confidence(n) for n in (1, 3, 4, 7, 8, 38)] == ["low", "low", "medium", "medium", "high", "high"]
    (f,) = evaluate(make_profile(z={"field_tilt": 1.0}, matches=2))
    assert f.confidence == "low"


# --- report -----------------------------------------------------------------------------------


def test_report_arranges_implications_and_adds_no_claims():
    profile = make_profile(z={"ppda": -1.2, "npxga_p90": 1.3, "sp_xg_p90": 1.1},
                           values={"goal_kick_long_pct": 20.0})
    squad = [player("Nine", 4.0, 1.0), player("Ten", 1.0, 1.0)]
    findings = evaluate(profile, formations(("4-4-2", 7)), squad)
    report = build_report(profile, findings)
    assert [s["key"] for s in report["sections"]] == [
        "how_they_play", "where_they_hurt_you", "where_to_hurt_them", "caveats"]
    by_key = {s["key"]: s["lines"] for s in report["sections"]}

    def finding_ids(key):
        return {i for line in by_key[key] for i in line["finding_ids"]}

    assert finding_ids("how_they_play") == {"F01", "F17"}
    assert finding_ids("where_they_hurt_you") == {"F13", "F19"}
    assert finding_ids("where_to_hurt_them") == {"F11", "F05"}
    implications = {f.id: f.implication for f in findings}
    used = []
    for key in ("how_they_play", "where_they_hurt_you", "where_to_hurt_them"):
        for line in by_key[key]:
            (finding_id,) = line["finding_ids"]
            assert line["text"] == implications[finding_id]
            used.append(finding_id)
    assert sorted(used) == sorted(implications)  # every finding appears exactly once
    assert "7 matches" in by_key["caveats"][0]["text"] and "medium" in by_key["caveats"][0]["text"]


def test_report_without_findings_and_without_baseline():
    profile = make_profile(valid=False, matches=1)
    report = build_report(profile, [])
    by_key = {s["key"]: s["lines"] for s in report["sections"]}
    for key in ("how_they_play", "where_they_hurt_you", "where_to_hurt_them"):
        assert by_key[key] == [{"text": NOTHING, "finding_ids": []}]
    caveats = " ".join(line["text"] for line in by_key["caveats"])
    assert "1 match " in caveats and "low" in caveats and "No league average here." in caveats


# --- small pure helpers -----------------------------------------------------------------------


def test_baseline_statistics():
    rows = [{"ppda": float(v), "matches": 3} for v in (8, 10, 12, 14, 16, 18, 20, 22)]
    b = from_team_rows(rows)
    assert b.valid and b.n_teams == 8 and b.mean("ppda") == 15.0
    assert b.sd("ppda") == pytest.approx(4.5826, abs=1e-4)  # population sd
    assert b.z("ppda", 15.0) == 0 and b.z("ppda", 19.5826) == pytest.approx(1.0, abs=1e-4)
    assert (b.rank("ppda", 22.0), b.rank("ppda", 8.0), b.rank("ppda", 15.0), b.of("ppda")) == (1, 8, 5, 8)
    assert b.z("ppda", None) is None and b.z("npxg_p90", 1.0) is None  # no data for that metric
    flat = from_team_rows([{"ppda": 10.0}] * 8)
    assert flat.z("ppda", 12.0) is None  # sd of zero
    small = from_team_rows(rows[:7])
    assert not small.valid and "7 teams" in small.reason
    assert small.z("ppda", 10.0) is None and small.rank("ppda", 10.0) is None and small.mean("ppda") is None


@pytest.mark.parametrize(("position", "group"), [
    ("Goalkeeper", "GK"), ("Left Center Back", "CB"), ("Center Back", "CB"), ("Right Back", "FB"),
    ("Left Wing Back", "FB"), ("Center Defensive Midfield", "CM"), ("Right Center Midfield", "CM"),
    ("Center Attacking Midfield", "AMW"), ("Left Wing", "AMW"), ("Right Midfield", "AMW"),
    ("Left Center Forward", "ST"), ("Center Forward", "ST"), ("Secondary Striker", "ST"),
    ("Substitute", None), (None, None),
])
def test_position_groups(position, group):
    assert position_group(position) == group


def test_attribute_ratings():
    measures = ("npxg_p90", "xa_p90", "prog_actions_p90", "pressures_p90", "ball_wins_p90")
    peers = [dict.fromkeys(measures, float(i)) | {"pass_completion": 60.0 + i} for i in range(1, 41)]
    assert set(rate(peers[-1], peers).values()) == {20}
    assert set(rate(peers[0], peers).values()) == {1}
    assert rate(peers[19], peers)["threat"] == 10
    # ties share the lowest place: goalkeepers who all have zero npxG are not rated 20 for threat
    keepers = [dict.fromkeys(measures, 0.0) | {"pass_completion": None} for _ in range(10)]
    rated = rate(keepers[0], keepers)
    assert rated["threat"] == 2 and rated["retention"] is None


def test_format_formation():
    assert format_formation(4231) == "4-2-3-1" and format_formation(41212) == "4-1-2-1-2"
    assert format_formation(None) is None
