"""Prompt text. Bump ``PROMPT_VERSION`` on every change to it: the version is part of the report
cache key, and the evaluation numbers in the README belong to one version.

The server constrains the output with a grammar built from the JSON schema but does not show the
schema to the model, so each system message ends with the shape it must produce. Without that the
model is forced into fields it was never told about and fills them with noise.

Text placed in a prompt is data. A user's question only ever goes into a user message.
"""

PROMPT_VERSION = "2026-11-b"

REPORT_SYSTEM = """You are an assistant coach writing a short opponent briefing for the head coach.
You are given FINDINGS (facts computed from match data, each with an ID) and
PLAYBOOK NOTES (general coaching advice, each with an ID).
Rules:
1. Use only facts stated in the FINDINGS. Never add a fact, a statistic, a player or a formation.
2. Copy numbers exactly as written in the finding you cite. Write numbers as digits.
3. Every line must cite at least one finding in finding_ids. Do not write IDs inside the text.
4. You may use a PLAYBOOK NOTE to suggest what to do. Cite it in note_ids. Do not present advice as a fact about the opponent.
5. One or two sentences per line. Plain football language. No hype, no hedging words, no greetings.
6. If the sample confidence is low, do not strengthen the claims.
7. Never write "possession": it is not measured. Field tilt is territory and pass share is a count of passes.
Answer with JSON only: {"lines": [{"text": "...", "finding_ids": ["F07"], "note_ids": ["P08"]}]}"""

ANSWER_SYSTEM = """You are an assistant coach answering one question from the head coach about an opponent.
You are given FACTS (computed from match data, each with an ID).
Rules:
1. Use only facts stated in the FACTS. Never add a fact, a statistic, a player or a formation.
2. Copy numbers exactly as written in the fact you cite. Write numbers as digits.
3. Every line must cite at least one fact in fact_ids. Do not write IDs inside the text.
4. Answer the question and nothing else. Do not give advice.
5. One or two sentences per line. Plain football language. No hype, no hedging words, no greetings.
6. If the sample confidence is low, do not strengthen the claims.
7. Never write "possession": it is not measured. Field tilt is territory and pass share is a count of passes.
Answer with JSON only: {"lines": [{"text": "...", "fact_ids": ["Q01"], "note_ids": []}]}"""

ROUTING_SYSTEM = """\
You classify one question from a football coach about an opponent. You do not answer it.
Choose the intent that fits, and fill only the parameters that intent needs. Leave the others "".
Intents, each with an example question:
- overview: "How do they play?"
- findings_by_category: "What stands out about their pressing?" (category: one of the listed categories)
- metric_value: "What is their PPDA?" (metric_key: the listed metric that is asked about)
- compare_team: "Compare them with England on PPDA." (other_team: required; metric_key: only if one is named)
- key_players: "Who are their most dangerous players?"
- formations: "What shape do they play?"
- set_pieces: "How good are they at set pieces?"
- unsupported: anything else, including questions that are not about this opponent.
Answer with JSON only: {"intent": "...", "metric_key": "", "category": "", "other_team": ""}"""


def header(team: str, sample: dict) -> str:
    n = sample["matches"]
    scope = " (first halves only)" if sample.get("max_period") == 1 else ""
    return (f"OPPONENT: {team}. SAMPLE: {n} {'match' if n == 1 else 'matches'}{scope}. "
            f"CONFIDENCE: {sample['confidence']}.")


def report_prefix(team: str, sample: dict, findings: list, notes: list) -> str:
    """The part every section call shares. It comes first so the server's prompt cache reuses it."""
    lines = [header(team, sample), "", "FINDINGS"]
    lines += [f"{f.id} | {f.category} | {f.severity} | {f.title} | {f.detail} | {f.implication}"
              for f in findings]
    lines += ["", "PLAYBOOK NOTES"]
    lines += [f"{n.id} | {n.title} | {n.advice}" for n in notes] or ["(none)"]
    return "\n".join(lines)


def section_request(prefix: str, title: str, allowed: list[str], max_lines: int = 4) -> str:
    return (f"{prefix}\n\nSECTION: {title}.\n"
            f"Write 1 to {max_lines} lines. You may cite only these findings: {', '.join(allowed)}.")


def answer_request(team: str, sample: dict, facts: list[dict], question: str) -> str:
    lines = [header(team, sample), "", "FACTS"]
    lines += [f"{f['id']} | {f['text']}" for f in facts]
    lines += ["", f"QUESTION: {question}", "Write 1 to 3 lines."]
    return "\n".join(lines)


def routing_request(team: str, metrics: list[dict], categories: list[str], teams: list[str],
                    question: str) -> str:
    return "\n".join([
        f"OPPONENT: {team}.",
        "METRICS: " + "; ".join(f"{m['key']} = {m['label']}" for m in metrics),
        "CATEGORIES: " + ", ".join(categories),
        "OTHER TEAMS: " + ", ".join(teams),
        "",
        f"QUESTION: {question}",
    ])


def _problem(line_no: int, code: str, cited: list[str], source: str) -> str:
    kind, _, value = code.partition(":")
    where = f"{source} {', '.join(cited)}" if cited else f"a cited {source}"
    if kind == "number":
        return f"line {line_no} uses the number {value}, which is not in {where}"
    if kind == "name":
        return f"line {line_no} uses the name {value}, which is not in {where}"
    if kind == "unknown_id":
        return f"line {line_no} cites {value}, which is not in the list"
    if kind == "id_in_text":
        return f"line {line_no} writes the ID {value} inside the text"
    if kind == "no_citation":
        return f"line {line_no} cites no {source}"
    return "the answer does not have the required shape"


def rejection(problems: list[tuple[int, str, list[str]]], source: str = "finding") -> str:
    """The retry turn: one clause per ``(line number, error code, IDs cited on that line)``."""
    clauses = [_problem(n, code, cited, source) for n, code, cited in problems]
    return f"Your previous answer was rejected: {'; '.join(clauses)}. Rewrite the whole answer."
