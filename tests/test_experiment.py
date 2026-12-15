from __future__ import annotations

import json

import pytest

from app.evals import experiment


def test_case_matrix_builds_frozen_prepilot_and_formal_cohorts() -> None:
    cases = experiment.build_cases()

    assert len(cases["prepilot"]) == 8
    assert len(cases["formal"]) == 80
    assert len({case["id"] for case in cases["formal"]}) == 80
    assert len({case["brief"]["style_preference"] for case in cases["formal"]}) == 8
    assert len(experiment.select_delivery_subset(cases["formal"], 20261013)) == 24
    assignments = experiment.delivery_assignments(cases["formal"], 20261013)
    assert sum(item["reference_condition"] == "specified_reference" for item in assignments) == 12
    assert sum(item["reference_condition"] == "no_user_reference" for item in assignments) == 12


def test_mock_prepilot_records_initial_attempts_and_creates_templates(tmp_path) -> None:
    output = tmp_path / "prepilot"
    run_dir = experiment.run_experiment(
        "prepilot",
        real_provider=False,
        allow_paid_providers=False,
        output_dir=output,
    )

    rows = [json.loads(line) for line in (run_dir / "attempts.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 8
    assert all(len(row["group_a"]["candidates"]) == 3 for row in rows)
    assert all(
        candidate["attempts"][0]["stage"] == "initial"
        for row in rows
        for candidate in row["group_a"]["candidates"]
    )
    assert all("hard_report" in row["group_b"] for row in rows)
    assert (run_dir / "review.csv").exists()
    assert (run_dir / "time.csv").exists()
    assert (run_dir / "delivery.csv").exists()
    assert len((run_dir / "blind_copy.jsonl").read_text(encoding="utf-8").splitlines()) == 32
    assert (run_dir / "blind_map.private.json").exists()


def test_real_experiment_requires_paid_provider_opt_in(tmp_path) -> None:
    with pytest.raises(PermissionError, match="allow-paid-providers"):
        experiment.run_experiment(
            "prepilot",
            real_provider=True,
            allow_paid_providers=False,
            output_dir=tmp_path / "blocked",
        )
