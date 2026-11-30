"""Regression coverage for promotion of newly authored inherited semantic YAML."""
from pathlib import Path
import shutil
import sys

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".ci"))
from publish_compiled_semantics import publish


def write_model(root, filename, *, inherited=False):
    path = root / "models/semantic_models/team_a" / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    config = {"meta": {"uses": {"name": "cdo.position", "version": 1}}} if inherited else {}
    path.write_text(yaml.safe_dump({"version": 2, "models": [{"name": filename[:-4], "config": config}]}))
    return path


def fixture_projects(tmp_path):
    compiled = tmp_path / "compiled"
    deployment = tmp_path / "deployment"
    write_model(compiled, "team_a_semantics.yml")
    write_model(compiled, "team_a_demo_positions_semantics.yml")
    write_model(deployment, "team_a_semantics.yml", inherited=True)
    write_model(deployment, "team_a_demo_positions_semantics.yml", inherited=True)
    sql = compiled / "models/semantic_models/team_cdo/generated/cdo_enterprise_positions.sql"
    sql.parent.mkdir(parents=True, exist_ok=True)
    sql.write_text("select 1 as position_id\n")
    return compiled, deployment


def test_publishes_new_semantic_model_not_just_hardcoded_team_files(tmp_path):
    compiled, deployment = fixture_projects(tmp_path)
    count = publish(compiled, deployment)
    assert count == 2
    for file in ["team_a_semantics.yml", "team_a_demo_positions_semantics.yml"]:
        assert "uses:" not in (deployment / "models/semantic_models/team_a" / file).read_text()
    assert (deployment / "models/semantic_models/team_cdo/generated/cdo_enterprise_positions.sql").exists()


def test_fails_when_an_authored_inheritance_file_was_not_compiled(tmp_path):
    compiled, deployment = fixture_projects(tmp_path)
    write_model(deployment, "unexpected_team_model.yml", inherited=True)
    with pytest.raises(ValueError, match="Uncompiled CDO inheritance"):
        publish(compiled, deployment)


def test_fails_when_generated_cdo_sql_is_missing(tmp_path):
    compiled, deployment = fixture_projects(tmp_path)
    (compiled / "models/semantic_models/team_cdo/generated/cdo_enterprise_positions.sql").unlink()
    with pytest.raises(ValueError, match="Generated enterprise CDO SQL"):
        publish(compiled, deployment)
