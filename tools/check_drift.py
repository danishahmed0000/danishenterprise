"""Compare a platform's exported skills with what was released.

Run: python tools/check_drift.py dist/databricks-app/manifest.json EXPORT_FOLDER
"""
import json
import sys
from pathlib import Path

from common import digest


def compare(manifest_path, export):
    skills = json.loads(Path(manifest_path).read_text(encoding="utf-8"))["skills"]
    export = Path(export)
    found = {d.name for d in export.iterdir() if d.is_dir()}
    problems = [f"{n}: missing on the platform" for n in sorted(set(skills) - found)]
    problems += [f"{n}: on the platform but never released" for n in sorted(found - set(skills))]
    problems += [f"{n}: changed on the platform" for n in sorted(found & set(skills))
                 if digest(export / n) != skills[n]["sha256"]]
    return problems


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    result = compare(sys.argv[1], sys.argv[2])
    print("\n".join(result) or "no differences")
    sys.exit(bool(result))
