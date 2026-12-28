"""Shared helpers for the repository tools."""
import hashlib
import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = {
    "semantic": "dataset",
    "guided-analytics": "workflow",
    "action": "action",
    "knowledge": "knowledge",
    "entrypoints": "entrypoint",
}
PLACEHOLDER = "TO_SET"


def skill_dirs(root=ROOT):
    for folder in FOLDERS:
        base = root / folder
        if base.is_dir():
            yield from sorted(d for d in base.iterdir() if d.is_dir())


def read_skill(path):
    """Return (header, body) of a SKILL.md file."""
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not match:
        raise ValueError("no YAML header between --- lines")
    return yaml.safe_load(match.group(1)), match.group(2)


def load_yaml(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def open_values(folder):
    """Lines that still hold TO_SET, as file:line strings."""
    found = []
    for f in sorted(folder.rglob("*")):
        if f.is_file():
            for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                if PLACEHOLDER in line:
                    found.append(f"{f.relative_to(folder)}:{n}")
    return found


def digest(folder):
    """One fingerprint for a folder's file names and contents."""
    h = hashlib.sha256()
    for f in sorted(p for p in folder.rglob("*") if p.is_file()):
        h.update(f.relative_to(folder).as_posix().encode() + b"\0")
        h.update(f.read_bytes() + b"\0")
    return h.hexdigest()
