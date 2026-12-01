"""Turns the raw LLM text into a validated Component."""

import json
import re
from typing import Any

from pydantic import ValidationError

from req2model.schema import Attribute, Component

_FENCED = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


class ExtractionError(ValueError):
    """The LLM output could not be turned into a Component."""


def extract_json(text: str) -> dict[str, Any]:
    """Find the JSON object in the text, with or without a markdown code fence."""
    fenced = _FENCED.search(text)
    if fenced:
        candidate = fenced.group(1)
    else:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise ExtractionError("no JSON object found")
        candidate = text[start : end + 1]
    try:
        data = json.loads(candidate)
    except json.JSONDecodeError as exc:
        raise ExtractionError(f"invalid JSON: {exc.msg}") from exc
    if not isinstance(data, dict):
        raise ExtractionError("JSON is not an object")
    return data


def _words(name: str) -> list[str]:
    words = re.split(r"[^0-9A-Za-z]+", name)
    return [w.lower() if w.isupper() else w for w in words if w]


def to_camel_case(name: str) -> str:
    words = _words(name)
    if not words:
        return ""
    first = words[0][0].lower() + words[0][1:]
    return first + "".join(w[0].upper() + w[1:] for w in words[1:])


def to_pascal_case(name: str) -> str:
    camel = to_camel_case(name)
    return camel[:1].upper() + camel[1:]


def parse_component(text: str) -> Component:
    """Extract, validate and normalise the names to the project convention."""
    data = extract_json(text)
    try:
        component = Component.model_validate(data)
    except ValidationError as exc:
        raise ExtractionError(f"schema mismatch: {exc.error_count()} error(s)") from exc
    return Component(
        name=to_pascal_case(component.name),
        attributes=[
            Attribute(name=to_camel_case(a.name), type=a.type) for a in component.attributes
        ],
    )
