from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def _parse_frontmatter(text):
    """极简 frontmatter 解析:取首个 --- 与下一个 --- 之间的 key: value。"""
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end == -1:
        return None
    keys = {}
    for line in text[3:end].strip().splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            keys[k.strip()] = v.strip()
    return keys


def _skill_files():
    # 扁平化布局:每个 skill 一个根目录(core-orchestrator/、jenkins-release/ ...)
    return list(REPO.glob("*/SKILL.md"))


def test_skill_files_exist():
    assert _skill_files(), "至少应有一个 SKILL.md"


def test_every_skill_has_name_and_description():
    for skill in _skill_files():
        fm = _parse_frontmatter(skill.read_text(encoding="utf-8"))
        assert fm is not None, f"{skill} 缺少 frontmatter"
        assert fm.get("name"), f"{skill} frontmatter 缺少 name"
        assert fm.get("description"), f"{skill} frontmatter 缺少 description"
