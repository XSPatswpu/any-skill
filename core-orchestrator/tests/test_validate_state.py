import json
from pathlib import Path

import validate_state

FIXTURES = Path(__file__).parent / "fixtures"
SCHEMA = json.loads(validate_state.SCHEMA_PATH.read_text(encoding="utf-8"))


def _state(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_valid_state_passes():
    assert validate_state.validate(_state("valid-state.json"), SCHEMA) == []


def test_missing_required_field_fails():
    errors = validate_state.validate(_state("invalid-missing-field.json"), SCHEMA)
    assert any("work_id" in e for e in errors)


def test_bad_stage_enum_fails():
    errors = validate_state.validate(_state("invalid-bad-stage.json"), SCHEMA)
    assert any("current_stage" in e for e in errors)


def test_gate_stage_requires_matching_current_gate():
    errors = validate_state.validate(_state("invalid-gate-mismatch.json"), SCHEMA)
    assert any("current_gate" in e for e in errors)


def test_non_gate_stage_requires_null_current_gate():
    state = _state("valid-state.json")
    state["current_stage"] = "exec"  # 非 gate 阶段
    state["current_gate"] = "e2e_gate"  # 却带着 gate,应报错
    errors = validate_state.validate(state, SCHEMA)
    assert any("current_gate" in e for e in errors)
