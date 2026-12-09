"""Builds the prompt sent to the LLM."""

from req2model.type_library import TYPE_LIBRARY

_TEMPLATE = """\
Your task is to extract a component definition from an engineering requirement.

Return only a JSON object with this structure:
{{"name": "<ComponentName>", "attributes": [{{"name": "<attributeName>", "type": "<Type>"}}]}}

Rules:
- The component name uses PascalCase, attribute names use camelCase.
- Include only attributes that the requirement mentions.
- Use only these types: {types}

Requirement: {requirement}"""


def build_prompt(requirement: str) -> str:
    requirement = " ".join(requirement.split())
    if not requirement:
        raise ValueError("requirement is empty")
    types = ", ".join(sorted(TYPE_LIBRARY))
    return _TEMPLATE.format(types=types, requirement=requirement)
