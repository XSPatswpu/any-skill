#!/usr/bin/env python3
"""core-orchestrator 依赖前置校验(两类依赖,缺一不可)。

A. Skill 依赖:编排器强依赖的 superpowers 系列 skill(思考/计划/执行/复审/验证)。
B. Python 三方依赖:本 skill 自带脚本(validate_state.py)需要的第三方包(jsonschema)——
   解析器优先用「用户已有的 venv」,没有就提示用 setup.sh 新建一个 skill 专属 venv。

本脚本**只用标准库**,因此任何机器的系统 python3 都能直接跑来做这次校验:
    python3 core-orchestrator/scripts/check_deps.py

退出码:0 两类依赖都齐全;1 有缺失(编排器据此拒绝启动流程)。
其它模式:
    --json           机器可读
    --print-python   只打印「能满足 Python 三方依赖的解释器路径」,缺失则空输出+退出码1
                     (供 setup.sh / validate.sh 复用同一套解析逻辑)
    --roots a:b      指定 skill 扫描根(os.pathsep 分隔)
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent  # .resolve() 穿透软链 → 仓库真身

# --- A. Skill 依赖 ---
REQUIRED = [
    "brainstorming",                  # spec
    "writing-plans",                  # plan
    "executing-plans",                # exec(默认)
    "test-driven-development",        # exec 地基:无失败测试不写实现
    "requesting-code-review",         # review
    "receiving-code-review",          # review 反馈处理
    "verification-before-completion", # verify / e2e
    "systematic-debugging",           # 任何 bug / 测试失败
]
OPTIONAL = [
    "subagent-driven-development",    # exec 超阈值升级
    "using-git-worktrees",            # 需要隔离工作区
    "dispatching-parallel-agents",    # 2+ 独立任务并行
]

# --- B. Python 三方依赖(import 名;与 requirements.txt 对应) ---
PY_DEPS = ["jsonschema"]


# ========== A. Skill 依赖 ==========

def default_roots():
    home = os.path.expanduser("~")
    cands = [
        os.path.join(home, ".claude", "skills"),
        os.path.join(home, ".agents", "skills"),
        os.path.join(home, ".claude", "plugins"),
        os.path.join(home, ".config", "claude", "skills"),
        os.path.join(".claude", "skills"),
    ]
    env = os.environ.get("CLAUDE_SKILL_ROOTS")
    if env:
        cands = env.split(os.pathsep) + cands
    return [c for c in cands if os.path.isdir(c)]


def _frontmatter_name(path):
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return None
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end == -1:
        return None
    for line in text[3:end].splitlines():
        s = line.strip()
        if s.startswith("name:"):
            return s.split(":", 1)[1].strip()
    return None


def installed_skill_names(roots):
    names = set()
    for root in roots:
        for dirpath, _dirnames, filenames in os.walk(root):
            if "SKILL.md" in filenames:
                name = _frontmatter_name(os.path.join(dirpath, "SKILL.md"))
                if name:
                    names.add(name)
                    names.add(name.split(":")[-1].strip())  # 去插件前缀
    return names


# ========== B. Python 三方依赖 ==========

def python_candidates(skill_dir=None):
    """按优先级给出候选解释器:显式覆盖 > skill 专属 venv > 用户当前项目 .venv >
    已激活 venv > 跑本脚本的解释器 > PATH 里的 python3。只保留真实存在的。"""
    skill_dir = str(skill_dir or SKILL_DIR)
    cands = []
    if os.environ.get("CORE_ORCH_PY"):
        cands.append(os.environ["CORE_ORCH_PY"])
    cands.append(os.path.join(skill_dir, ".venv", "bin", "python"))   # skill 专属(setup.sh 建)
    cands.append(os.path.join(os.getcwd(), ".venv", "bin", "python")) # 用户当前项目
    if os.environ.get("VIRTUAL_ENV"):
        cands.append(os.path.join(os.environ["VIRTUAL_ENV"], "bin", "python"))
    cands.append(sys.executable)
    w = shutil.which("python3")
    if w:
        cands.append(w)
    seen, out = set(), []
    for c in cands:
        if c and c not in seen and os.path.exists(c):
            out.append(c)
            seen.add(c)
    return out


def _imports_ok(py, modules):
    code = (
        "import importlib.util as u, sys;"
        "sys.exit(0 if all(u.find_spec(m) for m in %r) else 1)" % list(modules)
    )
    try:
        return subprocess.run([py, "-c", code], capture_output=True, timeout=20).returncode == 0
    except Exception:
        return False


def resolve_python(modules, candidates):
    """返回第一个能 import 全部 modules 的解释器路径;都不行则 None。"""
    for py in candidates:
        if _imports_ok(py, modules):
            return py
    return None


# ========== 汇总 ==========

def check(roots=None, py_modules=None, py_candidates=None):
    roots = roots if roots is not None else default_roots()
    py_modules = PY_DEPS if py_modules is None else py_modules

    have = installed_skill_names(roots)

    def split(group):
        return [s for s in group if s in have], [s for s in group if s not in have]

    req_present, req_missing = split(REQUIRED)
    opt_present, opt_missing = split(OPTIONAL)

    cands = py_candidates if py_candidates is not None else python_candidates()
    resolved = resolve_python(py_modules, cands) if py_modules else None
    py_ok = (not py_modules) or (resolved is not None)

    return {
        "roots": roots,
        "skills": {
            "required": {"present": req_present, "missing": req_missing},
            "optional": {"present": opt_present, "missing": opt_missing},
        },
        "python": {
            "required_modules": py_modules,
            "resolved_interpreter": resolved,
            "missing": [] if py_ok else py_modules,
            "ok": py_ok,
        },
        "ok": (not req_missing) and py_ok,
    }


def _print_human(r):
    print("core-orchestrator 依赖校验")
    print(f"  扫描根: {r['roots'] or '(无可用目录)'}")
    print("  A. Skill 依赖")
    sk = r["skills"]
    for s in sk["required"]["present"]:
        print(f"    ✓ {s}")
    for s in sk["required"]["missing"]:
        print(f"    ✗ {s}  缺失(必需)")
    for s in sk["optional"]["present"]:
        print(f"    ✓ {s} (可选)")
    for s in sk["optional"]["missing"]:
        print(f"    ! {s}  未装(可选,条件触发时再补)")
    print("  B. Python 三方依赖")
    py = r["python"]
    if py["ok"]:
        print(f"    ✓ {', '.join(py['required_modules'])}  (解释器: {py['resolved_interpreter']})")
    else:
        print(f"    ✗ {', '.join(py['missing'])}  无可用解释器 —— 跑 scripts/setup.sh 新建 venv")
    print("结论: ✅ 依赖齐全,可启动流程" if r["ok"]
          else "结论: ❌ 依赖缺失,不能启动流程(见上面 ✗)")


def main(argv=None):
    ap = argparse.ArgumentParser(description="core-orchestrator 依赖前置校验")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--print-python", action="store_true",
                    help="只打印能满足 Python 三方依赖的解释器路径")
    ap.add_argument("--roots", default=None)
    args = ap.parse_args(argv)
    roots = args.roots.split(os.pathsep) if args.roots else None

    if args.print_python:
        py = resolve_python(PY_DEPS, python_candidates())
        if py:
            print(py)
            return 0
        return 1

    result = check(roots)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        _print_human(result)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
