"""Scenario I-*: pure tool-schema injection (no upstream needed)."""

from __future__ import annotations

import copy

from mcp_multiauth.proxy import inject_account

TOOL = {
    "name": "echo",
    "description": "Echo",
    "inputSchema": {
        "type": "object",
        "properties": {"message": {"type": "string"}},
        "required": ["message"],
    },
}


def test_i01_account_is_first_property_and_first_required():
    out = inject_account([TOOL], "account", ["alpha", "beta"], required=True)
    schema = out[0]["inputSchema"]
    assert list(schema["properties"]) == ["account", "message"]
    assert schema["required"] == ["account", "message"]
    assert schema["properties"]["account"] == {
        "type": "string",
        "description": "Upstream account to route this call to",
        "enum": ["alpha", "beta"],
    }


def test_i02_optional_account_keeps_other_required_fields():
    out = inject_account([TOOL], "account", ["alpha"], required=False)
    schema = out[0]["inputSchema"]
    assert "account" in schema["properties"]
    assert schema["required"] == ["message"]


def test_i03_optional_account_with_no_other_required_drops_required():
    tool = {"name": "ping", "inputSchema": {"type": "object", "properties": {}}}
    out = inject_account([tool], "account", ["alpha"], required=False)
    assert "required" not in out[0]["inputSchema"]


def test_i04_existing_account_requirement_is_deduped():
    tool = copy.deepcopy(TOOL)
    tool["inputSchema"]["required"] = ["account", "message"]
    out = inject_account([tool], "account", ["alpha"], required=True)
    assert out[0]["inputSchema"]["required"] == ["account", "message"]


def test_i05_input_tools_are_not_mutated():
    original = copy.deepcopy(TOOL)
    inject_account([TOOL], "account", ["alpha"], required=True)
    assert TOOL == original


def test_i06_tool_without_schema_gets_object_schema():
    out = inject_account([{"name": "bare"}], "account", ["a"], required=True)
    schema = out[0]["inputSchema"]
    assert schema["type"] == "object"
    assert list(schema["properties"]) == ["account"]
    assert schema["required"] == ["account"]


def test_i07_custom_parameter_name():
    out = inject_account([TOOL], "instance", ["a", "b"], required=True)
    schema = out[0]["inputSchema"]
    assert "instance" in schema["properties"]
    assert "account" not in schema["properties"]
    assert schema["required"][0] == "instance"
