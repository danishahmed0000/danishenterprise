"""Check every skill. Run: python tools/validate.py [--release NAME]

Normal mode fails on broken rules and lists TO_SET values as open.
Release mode also fails on any TO_SET value and on missing or failed evals.
"""
import argparse
import re
import sys

from jsonschema import Draft202012Validator

from common import FOLDERS, ROOT, load_json, load_yaml, open_values, read_skill, skill_dirs

REQUIRED = {
    "semantic": ["access.md", "rls.md", "health.md", "discovery.md", "traps.md", "linguistics.md"],
    "action": ["policy.yaml"],
}
EVAL_KINDS = {
    "guided-analytics": {"must_answer", "must_ask", "must_refuse"},
    "action": {"must_act", "must_ask", "must_refuse"},
}
SECRET = re.compile(r"(AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{30,}"
                    r"|(password|secret|api[_-]?key)\s*[:=]\s*['\"]?[^\s'\"]{8,})", re.I)


def schema_errors(data, schema, root):
    validator = Draft202012Validator(load_json(root / "schemas" / schema))
    return [f"{'/'.join(map(str, e.path)) or 'file'}: {e.message}" for e in validator.iter_errors(data)]


def check_skill(d, names, root):
    errors, warnings = [], []
    folder = d.parent.name
    try:
        header, body = read_skill(d / "SKILL.md")
    except (OSError, ValueError) as e:
        return [f"SKILL.md: {e}"], []
    errors += [f"SKILL.md {e}" for e in schema_errors(header, "skill-header.schema.json", root)]
    meta = header.get("metadata") or {}
    if header.get("name") != d.name:
        errors.append("SKILL.md name must equal the folder name")
    if meta.get("skill-family") != FOLDERS[folder]:
        errors.append(f"skill-family must be '{FOLDERS[folder]}' in {folder}/")
    for r in meta.get("related-skills") or []:
        if r not in names:
            errors.append(f"related skill '{r}' does not exist")
    if len(body.splitlines()) > 60:
        warnings.append(f"SKILL.md body has {len(body.splitlines())} lines; aim for 60 or fewer")
    for f in REQUIRED.get(folder, []):
        if not (d / f).is_file():
            errors.append(f"{f} is missing")
    if folder == "semantic":
        files = sorted((d / "bindings").glob("*.yaml"))
        if not files:
            errors.append("bindings/ needs at least one platform file")
        for f in files:
            data = load_yaml(f)
            errors += [f"bindings/{f.name} {e}" for e in schema_errors(data, "binding.schema.json", root)]
            if data.get("platform") != f.stem:
                errors.append(f"bindings/{f.name}: platform must equal the file name")
    if folder == "action" and (d / "policy.yaml").is_file():
        policy = load_yaml(d / "policy.yaml")
        errors += [f"policy.yaml {e}" for e in schema_errors(policy, "policy.schema.json", root)]
        if policy.get("skill") != d.name:
            errors.append("policy.yaml skill must equal the folder name")
        if policy.get("version") != meta.get("version"):
            errors.append("policy.yaml and SKILL.md must have the same version")
        if re.search(r"^\s*autonomy\s*:", body, re.M) or "autonomy" in meta:
            errors.append("autonomy belongs in policy.yaml only")
    evals = d / "evals" / "evals.json"
    if not evals.is_file():
        errors.append("evals/evals.json is missing")
    else:
        data = load_json(evals)
        errors += [f"evals.json {e}" for e in schema_errors(data, "evals.schema.json", root)]
        ids = [c.get("id") for c in data.get("cases", [])]
        if len(ids) != len(set(ids)):
            errors.append("evals.json has a repeated case id")
        missing = EVAL_KINDS.get(folder, set()) - {c.get("kind") for c in data.get("cases", [])}
        if missing:
            errors.append(f"evals.json needs a case of kind: {', '.join(sorted(missing))}")
    for f in d.rglob("*"):
        if f.is_file() and SECRET.search(f.read_text(encoding="utf-8")):
            errors.append(f"{f.relative_to(d)} looks like it holds a secret")
    return errors, warnings


def similar(root):
    """Pairs of skills whose descriptions share most of their words."""
    words = {}
    for d in skill_dirs(root):
        try:
            text = read_skill(d / "SKILL.md")[0]["description"].lower()
        except (OSError, ValueError, KeyError, TypeError):
            continue
        words[d.name] = set(re.findall(r"[a-z]{4,}", text))
    names = sorted(words)
    return [(a, b) for i, a in enumerate(names) for b in names[i + 1:]
            if words[a] and words[b] and len(words[a] & words[b]) / len(words[a] | words[b]) > 0.6]


def check_use_cases(root, names):
    errors = []
    for f in sorted((root / "use-cases").glob("*.yaml")):
        data = load_yaml(f)
        errors += [f"{f.name} {e}" for e in schema_errors(data, "use-case.schema.json", root)]
        used = {n for group in (data.get("uses") or {}).values() for n in group} | {data.get("entrypoint")}
        used |= {s["skill"] for s in data.get("steps", []) if "skill" in s}
        errors += [f"{f.name}: skill '{n}' does not exist" for n in sorted(used - names)]
        if data.get("stage") == "shadow" and data.get("send_enabled"):
            errors.append(f"{f.name}: send_enabled must be false during the shadow run")
    return errors


def release_errors(d):
    errors = [f"value still to set at {v}" for v in open_values(d)]
    results = d / "evals" / "last-run.json"
    if not results.is_file():
        return errors + ["evals/last-run.json is missing: run the evals first"]
    run = load_json(results)
    if run.get("version") != read_skill(d / "SKILL.md")[0]["metadata"]["version"]:
        errors.append("evals were run on another version")
    expected = {c["id"] for c in load_json(d / "evals" / "evals.json")["cases"]}
    passed = {c["id"] for c in run.get("cases", []) if c.get("passed") is True}
    errors += [f"eval case {i} has not passed" for i in sorted(expected - passed)]
    return errors


def main(argv=None, root=ROOT):
    parser = argparse.ArgumentParser()
    parser.add_argument("--release", metavar="NAME", help="check one skill for release")
    args = parser.parse_args(argv)
    dirs = list(skill_dirs(root))
    names = {d.name for d in dirs}
    failed = False
    if len(names) != len(dirs):
        print("FAIL  two skills have the same name")
        failed = True
    if args.release and args.release not in names:
        print(f"FAIL  no skill named {args.release}")
        return 1
    for d in dirs:
        errors, warnings = check_skill(d, names, root)
        if args.release == d.name:
            errors += release_errors(d)
        print(f"{'FAIL' if errors else 'ok':5} {d.relative_to(root)}  ({len(open_values(d))} open values)")
        for e in errors:
            print(f"        error: {e}")
        for x in warnings:
            print(f"        note:  {x}")
        failed |= bool(errors)
    for e in check_use_cases(root, names):
        print(f"FAIL  use-cases/{e}")
        failed = True
    for a, b in similar(root):
        print(f"note  {a} and {b} have similar descriptions: could one be extended?")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
