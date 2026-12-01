import pytest

from req2model.prompt import build_prompt
from req2model.type_library import TYPE_LIBRARY


def test_prompt_ends_with_the_requirement(battery_requirement: str) -> None:
    assert build_prompt(battery_requirement).endswith(f"Requirement: {battery_requirement}")


def test_prompt_lists_every_allowed_type(battery_requirement: str) -> None:
    prompt = build_prompt(battery_requirement)
    assert all(type_ in prompt for type_ in TYPE_LIBRARY)


def test_whitespace_in_requirement_is_collapsed() -> None:
    prompt = build_prompt("  The pump shall\n have a   flow rate. ")
    assert prompt.endswith("Requirement: The pump shall have a flow rate.")


def test_braces_in_requirement_are_kept_literally() -> None:
    # str.format must not try to interpret user text as placeholders
    prompt = build_prompt("The unit shall store {mass} as text.")
    assert prompt.endswith("{mass} as text.")


@pytest.mark.parametrize("requirement", ["", "   ", "\n\t"])
def test_empty_requirement_is_rejected(requirement: str) -> None:
    with pytest.raises(ValueError):
        build_prompt(requirement)
