"""Execution harness for the approved content evaluation protocol."""

from __future__ import annotations

import argparse
import csv
import json
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

import yaml

from app.config import ROOT_DIR
from app.services import content_pipeline

CASES_PATH = ROOT_DIR / "evals" / "experiment_cases.yaml"
RUNS_DIR = ROOT_DIR / "evaluation_runs"

CSV_HEADERS = {
    "review.csv": [
        "experiment_id", "blind_id", "artifact_id", "reviewer_id", "artifact_type",
        "fact_accuracy", "audience_function_fit", "coherence", "natural_integration",
        "style_fit", "text_readability", "composition", "copy_image_consistency",
        "reference_fit", "usability", "adopted", "reason", "review_seconds",
        "adjudicated_usability",
    ],
    "time.csv": [
        "experiment_id", "brief_id", "group", "operator_id", "activity", "started_at",
        "ended_at", "time_class", "record_class", "artifact_or_attempt_id",
    ],
    "delivery.csv": [
        "experiment_id", "brief_id", "group", "selected_artifact_id", "final_artifact_id",
        "revision_rounds", "body_edit_distance_ratio", "image_regenerations", "technical_retries",
        "active_minutes", "occupied_wait_minutes", "pure_wait_minutes", "calendar_minutes",
        "api_cost", "human_cost", "tool_cost", "currency", "copy_approved", "assets_approved",
        "export_verified", "status", "assisted_completion", "failure_reason",
    ],
}


def load_case_matrix(path: Path = CASES_PATH) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError("experiment case file must be a mapping")
    styles = data.get("styles")
    scenarios = data.get("scenarios")
    if not isinstance(styles, list) or len(styles) != 8:
        raise ValueError("experiment case file requires exactly eight styles")
    if not isinstance(scenarios, list) or len(scenarios) != 10:
        raise ValueError("experiment case file requires exactly ten scenarios")
    return data


def build_cases(path: Path = CASES_PATH) -> dict[str, list[dict[str, Any]]]:
    data = load_case_matrix(path)
    scenarios = {item["key"]: item for item in data["scenarios"]}
    formal = []
    for style_index, style in enumerate(data["styles"], start=1):
        for scenario_index, scenario in enumerate(data["scenarios"], start=1):
            formal.append({
                "id": f"F{style_index:02d}-{scenario_index:02d}",
                "brief": {
                    "topic": scenario["topic"],
                    "audience": scenario["audience"],
                    "product_function": scenario["product_function"],
                    "pain_point": scenario["pain_point"],
                    "style_preference": style,
                },
                "difficulty": scenario["difficulty"],
                "scenario_key": scenario["key"],
            })
    prepilot = []
    for index, (style, key) in enumerate(zip(data["styles"], data["prepilot_scenario_keys"]), start=1):
        scenario = scenarios[key]
        prepilot.append({
            "id": f"P{index:02d}",
            "brief": {
                "topic": scenario["topic"],
                "audience": scenario["audience"],
                "product_function": scenario["product_function"],
                "pain_point": scenario["pain_point"],
                "style_preference": style,
            },
            "difficulty": scenario["difficulty"],
            "scenario_key": key,
        })
    return {"prepilot": prepilot, "formal": formal}


def select_delivery_subset(cases: list[dict[str, Any]], seed: int) -> list[str]:
    by_style: dict[str, list[str]] = {}
    for case in cases:
        by_style.setdefault(case["brief"]["style_preference"], []).append(case["id"])
    rng = random.Random(seed)
    selected = []
    for style in sorted(by_style):
        selected.extend(sorted(rng.sample(by_style[style], 3)))
    return selected


def delivery_assignments(cases: list[dict[str, Any]], seed: int) -> list[dict[str, Any]]:
    by_id = {case["id"]: case for case in cases}
    selected = select_delivery_subset(cases, seed)
    assignments = []
    for index, brief_id in enumerate(selected):
        assignments.append({
            "brief_id": brief_id,
            "style_preference": by_id[brief_id]["brief"]["style_preference"],
            "reference_condition": "specified_reference" if index % 2 == 0 else "no_user_reference",
        })
    return assignments


def _call_metadata(provider: Any) -> dict[str, Any]:
    return dict(getattr(provider, "last_call_metadata", {}))


def evaluate_case(case: dict[str, Any], provider: content_pipeline.PipelineProvider) -> dict[str, Any]:
    brief = case["brief"]
    group_a = content_pipeline.generate_candidate_round(
        brief, provider=provider, include_attempts=True
    )
    direct = content_pipeline._strict_draft(
        provider.generate_direct(brief, content_pipeline.load_policy())
    )
    direct_hard = content_pipeline.hard_rule_check(direct)
    group_b = {
        **direct,
        "hard_report": direct_hard,
        "score_report": content_pipeline.soft_score(direct, direct_hard),
        "provider_metadata": _call_metadata(provider),
    }
    c_number = (int(case["id"][-2:]) - 1) % 3 + 1
    group_c = next(item for item in group_a["candidates"] if item["candidate"] == c_number)
    return {
        "brief_id": case["id"],
        "brief": brief,
        "difficulty": case["difficulty"],
        "group_a": group_a,
        "group_b": group_b,
        "group_c_candidate": c_number,
        "group_c": group_c,
    }


def _write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def _write_csv_templates(run_dir: Path, experiment_id: str) -> None:
    for name, headers in CSV_HEADERS.items():
        with (run_dir / name).open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=headers)
            writer.writeheader()
    (run_dir / "EXPERIMENT_ID.txt").write_text(experiment_id + "\n", encoding="utf-8")


def _write_blind_copy_package(
    run_dir: Path, records: list[dict[str, Any]], seed: int
) -> None:
    artifacts = []
    mapping = []
    for record in records:
        for candidate in record["group_a"]["candidates"]:
            artifact_id = f"{record['brief_id']}-A-{candidate['candidate']}"
            artifacts.append({
                "artifact_id": artifact_id,
                "brief_id": record["brief_id"],
                "title": candidate["title"],
                "body": candidate["body"],
                "tags": candidate["tags"],
                "first_comment": candidate["first_comment"],
            })
            mapping.append({"artifact_id": artifact_id, "group": "A"})
        artifact_id = f"{record['brief_id']}-B-1"
        artifacts.append({
            "artifact_id": artifact_id,
            "brief_id": record["brief_id"],
            "title": record["group_b"]["title"],
            "body": record["group_b"]["body"],
            "tags": record["group_b"]["tags"],
            "first_comment": record["group_b"]["first_comment"],
        })
        mapping.append({"artifact_id": artifact_id, "group": "B"})
    rng = random.Random(seed)
    rng.shuffle(artifacts)
    id_map = {item["artifact_id"]: f"COPY-{index:04d}" for index, item in enumerate(artifacts, 1)}
    blind = [{"blind_id": id_map[item.pop("artifact_id")], **item} for item in artifacts]
    private_map = [
        {"blind_id": id_map[item["artifact_id"]], **item}
        for item in mapping
    ]
    with (run_dir / "blind_copy.jsonl").open("w", encoding="utf-8") as handle:
        for item in blind:
            handle.write(json.dumps(item, ensure_ascii=False) + "\n")
    _write_json(run_dir / "blind_map.private.json", private_map)


def run_experiment(
    cohort: str,
    *,
    real_provider: bool,
    allow_paid_providers: bool,
    output_dir: Path | None = None,
) -> Path:
    if real_provider and not allow_paid_providers:
        raise PermissionError("real experiment requires --allow-paid-providers")
    matrix = load_case_matrix()
    cases = build_cases()[cohort]
    provider = (
        content_pipeline.get_pipeline_provider()
        if real_provider
        else content_pipeline.MockPipelineProvider()
    )
    if real_provider and provider.name == "mock":
        raise ValueError("real experiment requires a configured real LLM_PROVIDER")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    experiment_id = f"copy-{cohort}-{provider.name}-{stamp}"
    run_dir = output_dir or RUNS_DIR / experiment_id
    run_dir.mkdir(parents=True, exist_ok=False)
    assignments = delivery_assignments(build_cases()["formal"], int(matrix["seed"]))
    manifest = {
        "experiment_id": experiment_id,
        "case_version": matrix["version"],
        "seed": matrix["seed"],
        "cohort": cohort,
        "provider": provider.name,
        "model": provider.model,
        "case_count": len(cases),
        "delivery_assignments": assignments,
        "cost_status": "usage captured when provider returns it; monetary price table not configured",
    }
    _write_json(run_dir / "manifest.json", manifest)
    _write_json(run_dir / "briefs.json", cases)
    _write_csv_templates(run_dir, experiment_id)
    records = []
    with (run_dir / "attempts.jsonl").open("w", encoding="utf-8") as handle:
        for case in cases:
            record = evaluate_case(case, provider)
            records.append(record)
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            handle.flush()
    _write_blind_copy_package(run_dir, records, int(matrix["seed"]))
    return run_dir


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("mock-prepilot", "real-prepilot", "real-formal"))
    parser.add_argument("--allow-paid-providers", action="store_true")
    parser.add_argument("--output-dir", type=Path)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    real = args.mode.startswith("real-")
    cohort = "formal" if args.mode.endswith("formal") else "prepilot"
    run_dir = run_experiment(
        cohort,
        real_provider=real,
        allow_paid_providers=args.allow_paid_providers,
        output_dir=args.output_dir,
    )
    print(run_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
