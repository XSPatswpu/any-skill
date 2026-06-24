import json
from pathlib import Path

from jsonschema import Draft202012Validator

SCHEMA_PATH = (
    Path(__file__).resolve().parent.parent / "schema" / "flow-state.schema.json"
)


def _schema():
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def test_schema_is_valid_jsonschema():
    Draft202012Validator.check_schema(_schema())


def test_current_stage_enum_is_exactly_the_chain():
    enum = _schema()["properties"]["current_stage"]["enum"]
    assert enum == [
        "spec", "spec_gate", "plan", "plan_gate", "test_design", "exec",
        "review", "verify", "ready_gate", "deploy", "e2e_test", "e2e_gate", "done",
    ]


def test_current_gate_enum():
    enum = _schema()["properties"]["current_gate"]["enum"]
    assert enum == [None, "spec_gate", "plan_gate", "ready_gate", "e2e_gate"]
