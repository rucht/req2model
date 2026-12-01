import pytest

from req2model.extract import ExtractionError, parse_component
from req2model.llm import VOCABULARY, ErrorRates, MockLLM
from req2model.prompt import build_prompt
from req2model.type_library import TYPE_LIBRARY

NO_ERRORS = ErrorRates(0, 0, 0, 0, 0, 0)
BATTERY_ATTRIBUTES = [
    ("capacity", "ElectricChargeValue"),
    ("nominalVoltage", "ElectricPotentialDifferenceValue"),
    ("mass", "MassValue"),
]


def test_vocabulary_only_uses_library_types() -> None:
    assert {type_ for _, type_ in VOCABULARY.values()} <= TYPE_LIBRARY


def test_without_errors_the_answer_is_exact(battery_requirement: str) -> None:
    raw = MockLLM(rates=NO_ERRORS).complete(build_prompt(battery_requirement))
    component = parse_component(raw)
    assert component.name == "BatteryPack"
    assert [(a.name, a.type) for a in component.attributes] == BATTERY_ATTRIBUTES


def test_same_seed_gives_same_answer(battery_requirement: str) -> None:
    prompt = build_prompt(battery_requirement)
    assert MockLLM(seed=3).complete(prompt) == MockLLM(seed=3).complete(prompt)


def test_different_seeds_give_different_answers(battery_requirement: str) -> None:
    prompt = build_prompt(battery_requirement)
    answers = {MockLLM(seed=s).complete(prompt) for s in range(30)}
    assert len(answers) > 1


def test_truncated_answer_cannot_be_parsed(battery_requirement: str) -> None:
    llm = MockLLM(rates=ErrorRates(0, 0, 0, 0, 0, broken_json=1.0))
    with pytest.raises(ExtractionError):
        parse_component(llm.complete(build_prompt(battery_requirement)))


def test_removing_the_type_rule_causes_more_type_errors(battery_requirement: str) -> None:
    good = build_prompt(battery_requirement)
    weak = good.replace("- Use only these types", "- Prefer these types")

    def type_errors(prompt: str) -> int:
        count = 0
        for seed in range(100):
            try:
                component = parse_component(MockLLM(seed=seed).complete(prompt))
            except ExtractionError:
                continue  # unparseable answers are counted elsewhere
            count += sum(
                dict(BATTERY_ATTRIBUTES).get(a.name) not in (None, a.type)
                for a in component.attributes
            )
        return count

    assert type_errors(weak) > 2 * type_errors(good)
