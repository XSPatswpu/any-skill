#!/usr/bin/env python3
"""校验 workspaces/<WORK-*>/state.json 是否符合 flow-state schema 及跨字段规则。

用法:
    python3 validate_state.py <path-to-state.json>
退出码:0 通过;1 校验失败;2 用法错误。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schema" / "flow-state.schema.json"

# current_stage 中属于 gate 的取值;用于跨字段一致性校验(Task 3 使用)。
GATE_STAGES = {"spec_gate", "plan_gate", "ready_gate", "e2e_gate"}


def load_json(path):
    """读取并解析 JSON 文件。"""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def validate(state, schema):
    """校验单个 state 对象,返回错误消息列表;空列表表示通过。"""
    errors = []
    validator = Draft202012Validator(schema)
    for err in sorted(validator.iter_errors(state), key=lambda e: list(e.path)):
        loc = "/".join(str(p) for p in err.path) or "(root)"
        errors.append(f"{loc}: {err.message}")
    # 跨字段规则:gate 阶段与 current_gate 必须一致
    stage = state.get("current_stage")
    gate = state.get("current_gate")
    if stage in GATE_STAGES and gate != stage:
        errors.append(
            f"current_gate: 处于 gate 阶段 '{stage}' 时 current_gate 必须等于 '{stage}'(实际:{gate!r})"
        )
    if stage not in GATE_STAGES and gate is not None:
        errors.append(
            f"current_gate: 非 gate 阶段 '{stage}' 时 current_gate 必须为 null(实际:{gate!r})"
        )
    return errors


def main(argv):
    """CLI 入口。"""
    if len(argv) != 2:
        print("用法: validate_state.py <path-to-state.json>", file=sys.stderr)
        return 2
    schema = load_json(SCHEMA_PATH)
    state = load_json(argv[1])
    errors = validate(state, schema)
    if errors:
        print(f"❌ {argv[1]} 校验失败({len(errors)} 项):")
        for msg in errors:
            print(f"  - {msg}")
        return 1
    print(f"✅ {argv[1]} 校验通过")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
