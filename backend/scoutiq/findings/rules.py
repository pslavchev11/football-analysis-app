"""The rule table. Every finding the product can state is declared here with a stable ID.

Two kinds of rule:

- z-rules compare a metric with the competition baseline and are skipped entirely when the
  baseline is invalid or the metric is null;
- absolute rules (F04, F05, F07, F17, F18, F19) have their own thresholds and fire regardless.

Pairs that would contradict each other (F01/F02, F04/F05, F09/F10, F11/F12, F15/F16) are mutually
exclusive by construction: they are opposite thresholds on the same number.
"""

from dataclasses import asdict, dataclass

NOTABLE_Z, STRONG_Z = 1.0, 1.5

CATEGORIES = ("shape", "build_up", "pressing", "territory", "attack", "defence", "set_pieces", "players")

# report sections, in report order
HOW_THEY_PLAY, HURT_YOU, HURT_THEM = "how_they_play", "where_they_hurt_you", "where_to_hurt_them"

GOAL_KICK_LONG, GOAL_KICK_SHORT = 65.0, 30.0  # % of goal kicks of 35+ yards
ENTRY_SIDE_GAP = 10.0  # percentage points between left and right final-third entries
PLAYER_SHARE, PLAYER_MIN_MINUTES = 35.0, 180.0  # % of the team's npxG + xA; minutes in the sample
SETTLED_MIN_MATCHES = 3


@dataclass
class Finding:
    id: str  # stable, e.g. "F01"
    category: str  # one of CATEGORIES
    severity: str  # "strong" or "notable"
    title: str  # <= 60 chars
    detail: str  # one sentence with the numbers
    implication: str  # one sentence telling the coach what to do
    metric_keys: list[str]
    evidence: dict  # {"chart": "<name>", "params": {...}, "tab": "<hub tab>"}
    confidence: str  # copied from sample.confidence
    section: str  # report section this belongs to
    z: float | None = None  # baseline z-score for z-rules; None for absolute rules

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class ZRule:
    id: str
    category: str
    section: str
    metric: str
    direction: int  # +1 fires at z >= 1, -1 fires at z <= -1
    title: str
    implication: str  # may use {value}, {rank}, {of}
    chart: str
    tab: str
    params: tuple[tuple[str, object], ...] = ()


@dataclass(frozen=True)
class AbsoluteRule:
    """Documentation row for a rule implemented in ``engine.py``."""
    id: str
    category: str
    section: str
    fires_when: str
    chart: str
    tab: str
    params: tuple[tuple[str, object], ...] = ()


_FOR, _AGAINST = (("side", "for"),), (("side", "against"),)

Z_RULES = [
    ZRule("F01", "pressing", HOW_THEY_PLAY, "ppda", -1, "Presses high",
          "Expect pressure on your build-up; have a longer outlet ready.", "pressure_grid", "pressing"),
    ZRule("F02", "pressing", HOW_THEY_PLAY, "ppda", +1, "Sits off",
          "You will get time on the ball in your own half; the problem is breaking the block.",
          "pressure_grid", "pressing"),
    ZRule("F03", "pressing", HOW_THEY_PLAY, "high_regains_p90", +1, "Wins the ball high",
          "Avoid risky passes across your own third.", "pressure_grid", "pressing"),
    ZRule("F06", "build_up", HOW_THEY_PLAY, "forward_pass_pct", +1, "Plays direct",
          "Protect the space behind your back line.", "pass_network", "build-up"),
    ZRule("F08", "attack", HURT_YOU, "crosses_p90", +1, "Cross-heavy",
          "Defend the box: track runners and win first contact.", "shots", "chances", _FOR),
    ZRule("F09", "attack", HURT_YOU, "npxg_p90", +1, "Creates good chances",
          "They average {value:.2f} npxG per 90 (rank {rank} of {of}); limit the supply into the box.",
          "shots", "chances", _FOR),
    ZRule("F10", "attack", HURT_YOU, "npxg_p90", -1, "Struggles to create",
          "Low chance creation; a compact block should hold.", "shots", "chances", _FOR),
    ZRule("F11", "defence", HURT_THEM, "npxga_p90", +1, "Concedes good chances",
          "They allow {value:.2f} npxG per 90; commit numbers forward.", "shots", "chances", _AGAINST),
    ZRule("F12", "defence", HURT_THEM, "npxga_p90", -1, "Hard to create against",
          "Chances will be scarce; set pieces and transitions matter more.", "shots", "chances", _AGAINST),
    ZRule("F13", "set_pieces", HURT_YOU, "sp_xg_p90", +1, "Dangerous from set pieces",
          "Avoid cheap fouls and corners.", "shots", "set pieces", _FOR + (("set_piece", True),)),
    ZRule("F14", "set_pieces", HURT_THEM, "sp_xga_p90", +1, "Vulnerable at set pieces",
          "Prepare routines; they concede {value:.2f} set-piece xG per 90.", "shots", "set pieces",
          _AGAINST + (("set_piece", True),)),
    ZRule("F15", "territory", HOW_THEY_PLAY, "field_tilt", +1, "Pins teams back",
          "Expect long spells without the ball; plan your outlets.", "entries", "overview"),
    ZRule("F16", "territory", HOW_THEY_PLAY, "field_tilt", -1, "Cedes territory",
          "They defend deep and break; guard against the counter when you commit.", "entries", "overview"),
]

ABSOLUTE_RULES = {r.id: r for r in [
    AbsoluteRule("F04", "build_up", HOW_THEY_PLAY, f"goal_kick_long_pct >= {GOAL_KICK_LONG:.0f}",
                 "entries", "build-up"),
    AbsoluteRule("F05", "build_up", HURT_THEM, f"goal_kick_long_pct <= {GOAL_KICK_SHORT:.0f}",
                 "entries", "build-up"),
    AbsoluteRule("F07", "attack", HURT_YOU,
                 f"abs(entries_left_pct - entries_right_pct) >= {ENTRY_SIDE_GAP:.0f}", "entries", "build-up"),
    AbsoluteRule("F17", "shape", HOW_THEY_PLAY,
                 f"one distinct starting formation and matches >= {SETTLED_MIN_MATCHES}",
                 "formations", "overview"),
    AbsoluteRule("F18", "shape", HOW_THEY_PLAY, "two or more distinct starting formations",
                 "formations", "overview"),
    AbsoluteRule("F19", "players", HURT_YOU,
                 f"one player has >= {PLAYER_SHARE:.0f}% of the team's npxG + xA and "
                 f">= {PLAYER_MIN_MINUTES:.0f} minutes", "shots", "players", _FOR),
]}

EXCLUSIVE_PAIRS = [("F01", "F02"), ("F04", "F05"), ("F09", "F10"), ("F11", "F12"), ("F15", "F16"),
                   ("F17", "F18")]
