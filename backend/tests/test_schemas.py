"""Offline: the constrained-output schemas stay within what the grammar converter supports."""

import json

from scoutiq.llm.schemas import routing_schema, section_schema


def test_section_schema_is_plain_and_lists_exactly_the_given_ids():
    schema = section_schema({"F09", "F07"}, {"P08", "P03"})
    assert "$ref" not in json.dumps(schema) and "$defs" not in json.dumps(schema)
    item = schema["properties"]["lines"]["items"]
    assert item["properties"]["finding_ids"]["items"]["enum"] == ["F07", "F09"]
    assert item["properties"]["note_ids"]["items"]["enum"] == ["P03", "P08"]
    assert item["required"] == ["text", "finding_ids", "note_ids"]
    assert schema["properties"]["lines"]["maxItems"] == 4


def test_no_notes_leaves_only_the_empty_string():
    item = section_schema({"F07"}, set())["properties"]["lines"]["items"]
    assert item["properties"]["note_ids"]["items"]["enum"] == [""]


def test_fact_schema_and_routing_schema():
    schema = section_schema({"Q01"}, set(), max_lines=3, id_key="fact_ids")
    assert schema["properties"]["lines"]["maxItems"] == 3
    assert "fact_ids" in schema["properties"]["lines"]["items"]["properties"]

    routing = routing_schema(["overview", "unsupported"], ["ppda"], ["pressing"], ["Spain", "England"])
    assert "$ref" not in json.dumps(routing)
    assert routing["properties"]["intent"]["enum"] == ["overview", "unsupported"]
    assert routing["properties"]["other_team"]["enum"] == ["", "England", "Spain"]
