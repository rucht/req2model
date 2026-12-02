import pytest

from evals.metrics import Case
from evals.run import load_dataset
from req2model.schema import Attribute, Component
from req2model.sysml import check_sysml, to_sysml

BATTERY = Component(
    name="BatteryPack",
    attributes=[
        Attribute(name="capacity", type="ElectricChargeValue"),
        Attribute(name="mass", type="MassValue"),
    ],
)

EXPECTED_TEXT = """\
package GeneratedModel {
    private import ISQ::*;
    private import ScalarValues::*;

    part def BatteryPack {
        attribute capacity : ElectricChargeValue;
        attribute mass : MassValue;
    }
}
"""


def test_render_matches_expected_text() -> None:
    assert to_sysml(BATTERY) == EXPECTED_TEXT


def test_rendered_model_passes_all_checks() -> None:
    assert check_sysml(to_sysml(BATTERY), [("capacity",), ("mass",)]).ok


@pytest.mark.parametrize("case", load_dataset(), ids=lambda c: c.id)
def test_every_expected_answer_renders_to_valid_sysml(case: Case) -> None:
    component = Component(
        name=case.component,
        attributes=[Attribute(name=a.name, type=a.type) for a in case.attributes],
    )
    required = [(a.name,) for a in case.attributes]
    assert check_sysml(to_sysml(component), required).ok


# Text an agent might write by hand. Each one breaks exactly one rule.


@pytest.mark.parametrize(
    "text",
    [
        "package P { part def X { attribute a : MassValue } }",
        "package P { part def X { attribute a : MassValue; }",
        "package P { part X { attribute a : MassValue; } }",
        "package P { part def X { attribute : MassValue; } }",
        "part def X { attribute a : MassValue; }",
    ],
    ids=[
        "missing-semicolon",
        "missing-brace",
        "usage-not-definition",
        "missing-name",
        "no-package",
    ],
)
def test_syntax_errors_are_reported(text: str) -> None:
    result = check_sysml(text)
    assert result.syntax_error is not None
    assert not result.ok


def test_unknown_type_is_reported() -> None:
    result = check_sysml("package P { part def X { attribute a : float; } }")
    assert result.syntax_error is None
    assert result.unknown_types == ("float",)


def test_qualified_library_type_is_accepted() -> None:
    assert check_sysml("package P { part def X { attribute a : ISQ::MassValue; } }").ok


def test_missing_requested_attribute_is_reported() -> None:
    result = check_sysml(to_sysml(BATTERY), [("capacity",), ("nominalVoltage",)])
    assert result.missing_attributes == ("nominalVoltage",)


def test_alias_satisfies_requested_attribute() -> None:
    assert check_sysml(to_sysml(BATTERY), [("weight", "mass")]).ok


def test_comments_are_allowed() -> None:
    text = "package P {\n  // generated\n  part def X { attribute a : MassValue; }\n}"
    assert check_sysml(text).ok
