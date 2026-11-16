"""JSON schemas for constrained output, as plain dicts.

Not pydantic: ``model_json_schema()`` emits ``$defs``/``$ref``, which llama.cpp's grammar
converter handles badly and skips silently. The ID enums are rebuilt for every call from the IDs
actually present, so the grammar cannot produce a citation that does not exist.
"""


def section_schema(finding_ids, note_ids, max_lines: int = 4, id_key: str = "finding_ids") -> dict:
    # An enum cannot be empty: with no notes the only allowed item is "", stripped after parsing.
    note_items = {"type": "string", "enum": sorted(note_ids) if note_ids else [""]}
    item = {
        "type": "object", "additionalProperties": False,
        "required": ["text", id_key, "note_ids"],
        "properties": {
            "text": {"type": "string", "minLength": 20, "maxLength": 280},
            id_key: {"type": "array", "minItems": 1, "maxItems": 3,
                     "items": {"type": "string", "enum": sorted(finding_ids)}},
            "note_ids": {"type": "array", "maxItems": 2, "items": note_items},
        },
    }
    return {"type": "object", "additionalProperties": False, "required": ["lines"],
            "properties": {"lines": {"type": "array", "minItems": 1, "maxItems": max_lines, "items": item}}}


def routing_schema(intents, metric_keys, categories, team_names) -> dict:
    """One flat object; a parameter the intent does not need is the empty string."""
    def choice(values) -> dict:
        return {"type": "string", "enum": ["", *sorted(values)]}

    return {"type": "object", "additionalProperties": False,
            "required": ["intent", "metric_key", "category", "other_team"],
            "properties": {"intent": {"type": "string", "enum": list(intents)},
                           "metric_key": choice(metric_keys), "category": choice(categories),
                           "other_team": choice(team_names)}}
