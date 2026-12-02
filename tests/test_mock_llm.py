"""Tests for the mock itself. They build their own prompts, so they do not depend
on the wording of the real prompt in req2model.prompt."""

import pytest

from req2model.extract import ExtractionError, parse_component
from req2model.llm import VOCABULARY, ErrorRates, MockLLM
from req2model.type_library import TYPE_LIBRARY

NO_ERRORS = ErrorRates(0, 0, 0, 0, 0, 0)
ALL_RULES = "Use camelCase. Include only attributes mentioned. Use only these types: ...\n"
BATTERY_ATTRIBUTES = [
    ("capacity", "ElectricChargeValue"),
    ("nominalVoltage", "ElectricPotentialDifferenceValue"),
    ("mass", "MassValue"),
]


def prompt(requirement: str, rules: str = ALL_RULES) -> str:
    return f"{rules}Requirement: {requirement}"


def test_vocabulary_only_uses_library_types() -> None:
    assert {type_ for _, type_ in VOCABULARY.values()} <= TYPE_LIBRARY


def test_without_errors_the_answer_is_exact(battery_requirement: str) -> None:
    component = parse_component(MockLLM(rates=NO_ERRORS).complete(prompt(battery_requirement)))
    assert component.name == "BatteryPack"
    assert [(a.name, a.type) for a in component.attributes] == BATTERY_ATTRIBUTES


def test_same_seed_gives_same_answer(battery_requirement: str) -> None:
    p = prompt(battery_requirement)
    assert MockLLM(seed=3).complete(p) == MockLLM(seed=3).complete(p)


def test_different_seeds_give_different_answers(battery_requirement: str) -> None:
    p = prompt(battery_requirement)
    assert len({MockLLM(seed=s).complete(p) for s in range(30)}) > 1


def test_truncated_answer_cannot_be_parsed(battery_requirement: str) -> None:
    llm = MockLLM(rates=ErrorRates(0, 0, 0, 0, 0, broken_json=1.0))
    with pytest.raises(ExtractionError):
        parse_component(llm.complete(prompt(battery_requirement)))


def test_missing_type_rule_causes_more_type_errors(battery_requirement: str) -> None:
    without_type_rule = ALL_RULES.replace("Use only these types", "Types")
    expected = dict(BATTERY_ATTRIBUTES)

    def type_errors(rules: str) -> int:
        count = 0
        for seed in range(100):
            try:
                component = parse_component(
                    MockLLM(seed=seed).complete(prompt(battery_requirement, rules))
                )
            except ExtractionError:
                continue  # unparseable answers are counted elsewhere
            count += sum(expected.get(a.name) not in (None, a.type) for a in component.attributes)
        return count

    assert type_errors(without_type_rule) > 2 * type_errors(ALL_RULES)
