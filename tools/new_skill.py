"""Start a skill from its template. Run: python tools/new_skill.py action rebook-slot"""
import re
import shutil
import sys

from common import FOLDERS, ROOT, skill_dirs


def create(kind, name, root=ROOT):
    if kind not in FOLDERS:
        raise ValueError(f"type must be one of: {', '.join(FOLDERS)}")
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name):
        raise ValueError("use lower-case words joined by hyphens")
    if name in {d.name for d in skill_dirs(root)}:
        raise ValueError(f"{name} already exists: extend it instead")
    target = root / kind / name
    shutil.copytree(root / "templates" / kind, target)
    for f in target.rglob("*"):
        if f.is_file():
            f.write_text(re.sub(r"\bNAME\b", name, f.read_text(encoding="utf-8")), encoding="utf-8")
    return target


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    try:
        print(f"created {create(sys.argv[1], sys.argv[2]).relative_to(ROOT)}")
    except ValueError as e:
        sys.exit(str(e))
