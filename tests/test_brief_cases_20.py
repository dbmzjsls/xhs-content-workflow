from __future__ import annotations

from app.config import ROOT_DIR
from app.evals import briefs

CASES_20_PATH = ROOT_DIR / "evals" / "brief_cases_20.yaml"


def test_twenty_chinese_brief_cases_schema_and_mock_hard_pass() -> None:
    cases = briefs.load_brief_cases(CASES_20_PATH)

    assert len(cases) == 20
    assert len({case["id"] for case in cases}) == 20

    results = briefs.evaluate_mock_hard(CASES_20_PATH)
    assert len(results) == 20
    for result in results:
        assert result["provider"] == "mock"
        assert result["candidate_count"] == 3
        assert result["recommended_candidate"] in {1, 2, 3}
        assert result["passed"] is True
        assert result["failures"] == []


def test_cli_supports_custom_twenty_brief_cases_file(capsys) -> None:
    exit_code = briefs.main(["mock-hard", "--cases", str(CASES_20_PATH)])

    assert exit_code == 0
    captured = capsys.readouterr()
    assert "zh-writing-first-rubric" in captured.out
    assert "zh-exam-week-checklist" in captured.out
