import json
from pathlib import Path
from typing import Any

import pytest

from evals.metrics import FAILED_PARSE, Case, ExpectedAttribute, RunScore, score_run
from evals.run import CaseResult, Thresholds, Tolerances, check, compare, load_dataset
from req2model.schema import Attribute, Component
from req2model.type_library import TYPE_LIBRARY

CASE = Case(
    id="drone",
    requirement="The drone shall have a payload mass and a maximum speed.",
    component="Drone",
    attributes=(
        ExpectedAttribute("payloadMass", "MassValue"),
        ExpectedAttribute("maxSpeed", "SpeedValue", aliases=("maximumSpeed",)),
    ),
)


def drone(*attributes: tuple[str, str], name: str = "Drone") -> Component:
    return Component(name=name, attributes=[Attribute(name=n, type=t) for n, t in attributes])


def test_perfect_answer_passes() -> None:
    score = score_run(CASE, drone(("payloadMass", "MassValue"), ("maxSpeed", "SpeedValue")))
    assert score.passed
    assert (score.recall, score.precision, score.type_accuracy) == (1.0, 1.0, 1.0)


def test_alias_counts_as_match() -> None:
    score = score_run(CASE, drone(("payloadMass", "MassValue"), ("maximumSpeed", "SpeedValue")))
    assert score.passed


def test_missing_attribute_lowers_recall() -> None:
    score = score_run(CASE, drone(("payloadMass", "MassValue")))
    assert score.recall == 0.5
    assert score.precision == 1.0
    assert not score.passed


def test_invented_attribute_lowers_precision() -> None:
    output = drone(("payloadMass", "MassValue"), ("maxSpeed", "SpeedValue"), ("color", "String"))
    score = score_run(CASE, output)
    assert score.recall == 1.0
    assert score.precision == pytest.approx(2 / 3)


def test_wrong_type_lowers_type_accuracy() -> None:
    score = score_run(CASE, drone(("payloadMass", "Real"), ("maxSpeed", "SpeedValue")))
    assert score.type_accuracy == 0.5
    assert score.library_conformance == 1.0  # Real is allowed, just wrong here


def test_type_outside_library_lowers_conformance() -> None:
    score = score_run(CASE, drone(("payloadMass", "float"), ("maxSpeed", "SpeedValue")))
    assert score.library_conformance == 0.5


def test_wrong_component_name_fails_the_run() -> None:
    output = drone(("payloadMass", "MassValue"), ("maxSpeed", "SpeedValue"), name="Component")
    assert not score_run(CASE, output).passed


def test_component_name_ignores_case() -> None:
    ecu = Case("ecu", "r", "RadarEcu", (ExpectedAttribute("mass", "MassValue"),))
    output = Component(name="RadarECU", attributes=[Attribute(name="mass", type="MassValue")])
    assert score_run(ecu, output).name_match


def test_component_name_with_extra_words_does_not_match() -> None:
    output = drone(("payloadMass", "MassValue"), ("maxSpeed", "SpeedValue"), name="DroneComponent")
    assert not score_run(CASE, output).name_match


def test_unparsed_output_scores_zero() -> None:
    assert score_run(CASE, None) == FAILED_PARSE


def test_known_limitation_is_not_gated() -> None:
    limited = Case("x", "r", "X", (ExpectedAttribute("a", "Real"),), tags=("known-limitation",))
    results = [CaseResult(CASE, [_perfect()] * 10), CaseResult(limited, [_perfect(name=False)])]
    assert check(results, Thresholds()) == []


def test_case_below_pass_rate_is_reported() -> None:
    scores = [_perfect()] * 4 + [_perfect(name=False)] * 6
    failures = check([CaseResult(CASE, scores)], Thresholds())
    assert failures == ["case drone: pass rate 0.40 < 0.50"]


def _perfect(name: bool = True) -> RunScore:
    return RunScore(True, name, 1.0, 1.0, 1.0, 1.0)


# The dataset is test data too: a typo in it silently changes every result.


def test_dataset_ids_are_unique() -> None:
    ids = [case.id for case in load_dataset()]
    assert len(ids) == len(set(ids))


def test_dataset_has_at_least_ten_cases() -> None:
    assert len(load_dataset()) >= 10


@pytest.mark.parametrize("case", load_dataset(), ids=lambda c: c.id)
def test_dataset_expected_types_exist_in_library(case: Case) -> None:
    assert all(a.type in TYPE_LIBRARY for a in case.attributes)


def _baseline(type_accuracy: float, case_pass_rate: float) -> dict[str, Any]:
    overall = {"parse_rate": 1.0, "recall": 1.0, "precision": 1.0, "type_accuracy": type_accuracy}
    return {"overall": overall, "cases": {"drone": case_pass_rate}}


def test_small_drop_within_tolerance_passes() -> None:
    results = [CaseResult(CASE, [_perfect()] * 10)]
    assert compare(results, _baseline(1.04, 1.0), Tolerances()) == ([], [])


def test_overall_drop_beyond_tolerance_fails() -> None:
    results = [CaseResult(CASE, [_perfect()] * 10)]
    failures, _ = compare(results, _baseline(1.10, 1.0), Tolerances())
    assert failures == ["type_accuracy dropped from 1.100 to 1.000"]


def test_case_drop_only_warns() -> None:
    results = [CaseResult(CASE, [_perfect()] * 5 + [_perfect(name=False)] * 5)]
    failures, warnings = compare(results, _baseline(1.0, 0.9), Tolerances())
    assert failures == []
    assert warnings == ["case drone: pass rate dropped from 0.90 to 0.50"]


def test_committed_baseline_matches_dataset() -> None:
    baseline = json.loads((Path("evals") / "baseline.json").read_text())
    assert set(baseline["cases"]) == {case.id for case in load_dataset()}
