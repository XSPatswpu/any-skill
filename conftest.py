"""把脚本目录加入 sys.path,供测试直接 import。"""
import os
import sys

_ROOT = os.path.dirname(__file__)
for _rel in ("core-orchestrator/scripts", "jenkins-release"):
    _p = os.path.join(_ROOT, _rel)
    if _p not in sys.path:
        sys.path.insert(0, _p)
