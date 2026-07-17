import json
from pathlib import Path

DEMO_ROOT = Path(__file__).resolve().parents[2] / "demo"


def test_demo_inputs_have_matching_expected_results_and_files() -> None:
    scenarios = json.loads((DEMO_ROOT / "inputs" / "demo_cases.json").read_text(encoding="utf-8"))
    expected = json.loads(
        (DEMO_ROOT / "expected" / "expected_results.json").read_text(encoding="utf-8")
    )

    assert {scenario["id"] for scenario in scenarios} == set(expected)
    assert len(list((DEMO_ROOT / "knowledge").glob("*.txt"))) == 3
    for scenario in scenarios:
        if attachment := scenario.get("attachment"):
            assert (DEMO_ROOT / "inputs" / attachment).resolve().is_file()
        assert expected[scenario["id"]]["minimum_citations"] >= 1
