"""Promote every compiled semantic properties file, never the authored CDO DSL.

Run from the repository root after CDO compilation in a separate checkout.
The output is a deployment checkout; this function does not push any commits.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil

import yaml

SEMANTIC_DIR = Path("models/semantic_models")
CDO_SQL = SEMANTIC_DIR / "team_cdo/generated/cdo_enterprise_positions.sql"
SUFFIXES = {".yml", ".yaml"}


def assert_native_semantics(root: Path) -> None:
    """Reject CDO-specific references anywhere in dbt's model properties files."""
    for path in sorted((root / "models").rglob("*")):
        if not path.is_file() or path.suffix.lower() not in SUFFIXES:
            continue
        content = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(content, dict):
            continue
        for model in content.get("models", []) or []:
            if not isinstance(model, dict):
                continue
            meta = (model.get("config") or {}).get("meta") or {}
            if isinstance(meta, dict) and ({"uses", "include"} & meta.keys()):
                raise ValueError(f"Uncompiled CDO inheritance in {path}: {model.get('name')}")
    print(f"Deployment model properties are free of CDO inheritance metadata: {root}")


def publish(compiled_root: Path, deployment_root: Path) -> int:
    src = compiled_root / SEMANTIC_DIR
    dest = deployment_root / SEMANTIC_DIR
    if not src.is_dir() or not dest.is_dir():
        raise ValueError("Compiled and deployment semantic model directories must exist")
    if not (compiled_root / CDO_SQL).is_file():
        raise ValueError("Generated enterprise CDO SQL is missing")

    compiled = sorted(
        path for path in src.rglob("*")
        if path.is_file() and path.suffix.lower() in SUFFIXES
    )
    if not compiled:
        raise ValueError("No compiled semantic YAML files found; refusing promotion")

    # The deploy branch starts from approved main. Replace each authored YAML
    # with the compiled equivalent, including newly introduced team models.
    # All other files (staging SQL, seeds and custom dbt sources) stay untouched.
    for path in compiled:
        relative = path.relative_to(src)
        target = dest / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        print(f"Published compiled semantics: {SEMANTIC_DIR / relative}")

    target_sql = deployment_root / CDO_SQL
    target_sql.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(compiled_root / CDO_SQL, target_sql)

    # Fail closed if the deployment branch contains another authored inheritance
    # file that wasn't compiled, rather than publishing an unusable dbt project.
    assert_native_semantics(deployment_root)
    print(f"Published {len(compiled)} compiled semantic YAML file(s) and CDO SQL")
    return len(compiled)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiled-root", type=Path, required=True)
    parser.add_argument("--deployment-root", type=Path, required=True)
    args = parser.parse_args()
    publish(args.compiled_root.resolve(), args.deployment_root.resolve())


if __name__ == "__main__":
    main()
