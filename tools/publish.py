"""Package skills per platform into dist/. Uploads nothing.

Run: python tools/publish.py [--platform databricks-app]
"""
import argparse
import json
import shutil
import sys

from common import ROOT, digest, read_skill, skill_dirs

QUESTIONS = ["semantic", "guided-analytics", "knowledge", "entrypoints"]
PLATFORMS = {
    "databricks-app": QUESTIONS + ["action"],
    "copilot-studio": QUESTIONS,
}


def package(platform, root=ROOT):
    out = root / "dist" / platform
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    manifest = {"platform": platform, "skills": {}}
    for d in skill_dirs(root):
        if d.parent.name not in PLATFORMS[platform]:
            continue
        target = out / d.name
        shutil.copytree(d, target, ignore=shutil.ignore_patterns("evals", "bindings"))
        binding = d / "bindings" / f"{platform}.yaml"
        if binding.is_file():
            shutil.copy(binding, target / "binding.yaml")
        version = read_skill(d / "SKILL.md")[0]["metadata"]["version"]
        manifest["skills"][d.name] = {"version": version, "sha256": digest(target)}
        if platform == "copilot-studio":
            shutil.make_archive(str(out / f"{d.name}-{version}"), "zip", target)
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main(argv=None, root=ROOT):
    parser = argparse.ArgumentParser()
    parser.add_argument("--platform", choices=sorted(PLATFORMS))
    args = parser.parse_args(argv)
    for platform in [args.platform] if args.platform else sorted(PLATFORMS):
        print(f"{platform}: {len(package(platform, root)['skills'])} skills in dist/{platform}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
