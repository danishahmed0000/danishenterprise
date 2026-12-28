"""Reads the packaged CAD skills. Nothing about the process is written in code."""
import json
import re
from pathlib import Path

import yaml

PACKAGE = Path(__file__).resolve().parent.parent / "skills"


class Skills:
    def __init__(self, folder=PACKAGE):
        self.folder = Path(folder)
        self.manifest = json.loads((self.folder / "manifest.json").read_text(encoding="utf-8"))
        self.use_case = self.yaml("use-case.yaml")

    def text(self, path):
        return (self.folder / path).read_text(encoding="utf-8")

    def yaml(self, path):
        return yaml.safe_load(self.text(path))

    def body(self, skill):
        """The skill's guide without its header."""
        return re.sub(r"^---\n.*?\n---\n", "", self.text(f"{skill}/SKILL.md"), count=1, flags=re.S).strip()

    def header(self, skill):
        return yaml.safe_load(re.match(r"^---\n(.*?)\n---\n", self.text(f"{skill}/SKILL.md"), re.S).group(1))

    def version(self, skill):
        return self.manifest["skills"][skill]["version"]

    def names(self):
        return list(self.manifest["skills"])

    def open_values(self, skill):
        return sum(f.read_text(encoding="utf-8").count("TO_SET")
                   for f in (self.folder / skill).rglob("*") if f.is_file())

    @property
    def binding(self):
        return self.yaml("cad-carrier-adherence/binding.yaml")

    @property
    def rules(self):
        return self.yaml("weekly-allocation-review/rules.yaml")

    @property
    def checks(self):
        return {c["id"]: c for c in self.yaml("loss-investigation/checks.yaml")["checks"]}

    @property
    def reasons(self):
        return self.yaml("rejection-root-causes/reason-codes.yaml")["codes"]

    def policy(self, skill):
        return self.yaml(f"{skill}/policy.yaml")
