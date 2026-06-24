"""check_deps 依赖校验测试。两类依赖:A=skill(造假 SKILL.md), B=python 三方包(探测解释器)。"""
import sys

import check_deps


def _make_skill(root, name, frontmatter_name=None):
    d = root / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "SKILL.md").write_text(
        f"---\nname: {frontmatter_name or name}\ndescription: x\n---\n# {name}\n",
        encoding="utf-8",
    )


# 跑测试的解释器(仓库 venv)装了 jsonschema,用它当“可用解释器”
_PY_OK = [sys.executable]
_PY_NONE = ["nonexistent_module_xyz_123"]  # 任何解释器都 import 不到 → python 不满足


def test_all_present_ok(tmp_path):
    for s in check_deps.REQUIRED + check_deps.OPTIONAL:
        _make_skill(tmp_path, s)
    res = check_deps.check([str(tmp_path)], py_candidates=_PY_OK)
    assert res["ok"] is True
    assert res["skills"]["required"]["missing"] == []
    assert res["python"]["ok"] is True
    assert res["python"]["resolved_interpreter"] == sys.executable


def test_missing_required_skill_blocks(tmp_path):
    for s in check_deps.REQUIRED:
        if s != "writing-plans":
            _make_skill(tmp_path, s)
    res = check_deps.check([str(tmp_path)], py_candidates=_PY_OK)
    assert res["ok"] is False
    assert "writing-plans" in res["skills"]["required"]["missing"]


def test_missing_python_dep_blocks(tmp_path):
    # skill 全齐,但 Python 三方依赖无可用解释器 → 整体不通过
    for s in check_deps.REQUIRED:
        _make_skill(tmp_path, s)
    res = check_deps.check([str(tmp_path)], py_modules=_PY_NONE, py_candidates=_PY_OK)
    assert res["python"]["ok"] is False
    assert res["ok"] is False


def test_optional_missing_does_not_block(tmp_path):
    for s in check_deps.REQUIRED:
        _make_skill(tmp_path, s)
    res = check_deps.check([str(tmp_path)], py_candidates=_PY_OK)
    assert res["ok"] is True
    assert set(res["skills"]["optional"]["missing"]) == set(check_deps.OPTIONAL)


def test_plugin_prefixed_name_recognized(tmp_path):
    for s in check_deps.REQUIRED:
        _make_skill(tmp_path, s.replace("-", "_"), frontmatter_name=f"superpowers:{s}")
    res = check_deps.check([str(tmp_path)], py_candidates=_PY_OK)
    assert res["skills"]["required"]["missing"] == []


def test_resolve_python_picks_first_satisfying():
    assert check_deps.resolve_python(["jsonschema"], _PY_OK) == sys.executable
    assert check_deps.resolve_python(_PY_NONE, _PY_OK) is None


def test_main_exit_codes(tmp_path):
    for s in check_deps.REQUIRED:
        _make_skill(tmp_path, s)
    # 全齐(python 用默认候选,仓库 venv 有 jsonschema)→ 0
    assert check_deps.main(["--roots", str(tmp_path)]) == 0
    # 空目录 → skill 缺失 → 1
    empty = tmp_path / "empty"; empty.mkdir()
    assert check_deps.main(["--roots", str(empty)]) == 1
    # --print-python:有可用解释器 → 0
    assert check_deps.main(["--print-python"]) == 0
