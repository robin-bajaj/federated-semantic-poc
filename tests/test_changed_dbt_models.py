"""Regression coverage for team-independent pull-request model selection."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / ".ci" / "changed_dbt_models.py"
spec = spec_from_file_location("changed_dbt_models", SCRIPT)
module = module_from_spec(spec)
spec.loader.exec_module(module)


def test_discovers_new_staging_model_and_semantic_model(tmp_path):
    sql = tmp_path / "models/staging/team_risk/stg_risk_positions.sql"
    sql.parent.mkdir(parents=True)
    sql.write_text("select 1 as id")
    semantic = tmp_path / "models/semantic_models/team_risk/risk_semantics.yml"
    semantic.parent.mkdir(parents=True)
    semantic.write_text(
        "version: 2\nmodels:\n  - name: stg_risk_positions\n    semantic_model:\n"
        "      enabled: true\n      name: risk_positions_semantics\n"
    )
    paths = [
        "models/staging/team_risk/stg_risk_positions.sql",
        "models/semantic_models/team_risk/risk_semantics.yml",
    ]
    assert module.selectors_for_paths(paths, tmp_path) == ["+stg_risk_positions+"]


def test_deduplicates_models_and_handles_multiple_teams(tmp_path):
    for team in ("team_a", "team_c", "team_credit"):
        file = tmp_path / f"models/staging/{team}/stg_{team}_positions.sql"
        file.parent.mkdir(parents=True)
        file.write_text("select 1 as id")
    paths = [
        "models/staging/team_a/stg_team_a_positions.sql",
        "models/staging/team_c/stg_team_c_positions.sql",
        "models/staging/team_credit/stg_team_credit_positions.sql",
    ]
    assert module.selectors_for_paths(paths, tmp_path) == [
        "+stg_team_a_positions+", "+stg_team_c_positions+", "+stg_team_credit_positions+",
    ]


def test_deleted_model_has_no_stale_selector(tmp_path):
    assert module.selectors_for_paths(["models/staging/team_risk/deleted.sql"], tmp_path) == []


def test_rejects_unsafe_paths_or_bad_names(tmp_path):
    with pytest.raises(ValueError, match="Unsafe"):
        module.selectors_for_paths(["models/../secrets.yml"], tmp_path)
    file = tmp_path / "models/semantic_models/team_a/schema.yml"
    file.parent.mkdir(parents=True)
    file.write_text("version: 2\nmodels:\n  - name: not-valid!\n")
    with pytest.raises(ValueError, match="Invalid dbt model name"):
        module.selectors_for_paths(["models/semantic_models/team_a/schema.yml"], tmp_path)
