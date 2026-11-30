"""Choose PR-changed dbt models dynamically. No team names or fixed model lists.

Output a shell-compatible space-delimited dbt selector list. Dependencies
are included by dbt's graph selection (+model+).
"""
from __future__ import annotations

import os
from pathlib import Path
import re
import subprocess
import sys
import yaml

IDENTIFIER = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")
MODEL_EXTENSIONS = {".yml", ".yaml"}
MODEL_ROOT = Path("models")


def changed_paths(base: str, head: str) -> list[str]:
    if not (re.fullmatch(r"[0-9a-f]{40}", base) and re.fullmatch(r"[0-9a-f]{40}", head)):
        raise ValueError("PR base and head SHAs must be 40 lowercase hexadecimal characters")
    process = subprocess.run(
        ["git", "diff", "--name-only", "--diff-filter=ACMRD", base, head, "--", "models/"],
        check=True, text=True, capture_output=True,
    )
    return [line for line in process.stdout.splitlines() if line.strip()]


def selectors_for_paths(paths: list[str], root: Path = Path(".")) -> list[str]:
    names: set[str] = set()
    for raw in paths:
        path = Path(raw)
        if path.is_absolute() or ".." in path.parts or not path.parts or path.parts[0] != MODEL_ROOT.name:
            raise ValueError(f"Unsafe changed dbt model path: {raw}")
        file = root / path
        if path.suffix.lower() == ".sql":
            if file.is_file():
                names.add(path.stem)
        elif path.suffix.lower() in MODEL_EXTENSIONS and file.is_file():
            data = yaml.safe_load(file.read_text(encoding="utf-8")) or {}
            if not isinstance(data, dict):
                raise ValueError(f"Invalid dbt model properties file: {raw}")
            models = data.get("models", [])
            if models is None:
                models = []
            if not isinstance(models, list):
                raise ValueError(f"Expected a models list in: {raw}")
            for model in models:
                if isinstance(model, dict) and model.get("name"):
                    names.add(model["name"])
    if any(not isinstance(name, str) or not IDENTIFIER.fullmatch(name) for name in names):
        raise ValueError("Invalid dbt model name in changed files")
    return [f"+{name}+" for name in sorted(names)]


def main() -> int:
    try:
        base = os.environ.get("PR_BASE_SHA", "")
        head = os.environ.get("PR_HEAD_SHA", "")
        if base and head:
            selectors = selectors_for_paths(changed_paths(base, head))
        else:
            selectors = []
        # No discovered models (e.g. deleted/renamed models or global config
        # changes): fall back to the entire model graph rather than skip checks.
        print(" ".join(selectors))
        return 0
    except (ValueError, OSError, subprocess.CalledProcessError, yaml.YAMLError) as exc:
        print(f"Unable to select changed dbt models: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
