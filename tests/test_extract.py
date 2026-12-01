import pytest

from req2model.extract import (
    ExtractionError,
    extract_json,
    parse_component,
    to_camel_case,
    to_pascal_case,
)

PAYLOAD = '{"name": "Pump", "attributes": [{"name": "flowRate", "type": "VolumeFlowRateValue"}]}'


@pytest.mark.parametrize(
    "text",
    [
        PAYLOAD,
        f"```json\n{PAYLOAD}\n```",
        f"```\n{PAYLOAD}\n```",
        f"Here is the component:\n{PAYLOAD}",
        f"{PAYLOAD}\nLet me know if you need more.",
    ],
    ids=["plain", "fenced-json", "fenced", "sentence-before", "sentence-after"],
)
def test_extract_json_finds_the_object(text: str) -> None:
    assert extract_json(text)["name"] == "Pump"


@pytest.mark.parametrize(
    "text",
    [PAYLOAD[: len(PAYLOAD) // 2], "no json here", "[1, 2, 3]", ""],
    ids=["truncated", "no-braces", "array", "empty"],
)
def test_extract_json_rejects_bad_output(text: str) -> None:
    with pytest.raises(ExtractionError):
        extract_json(text)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("nominalVoltage", "nominalVoltage"),
        ("nominal_voltage", "nominalVoltage"),
        ("Nominal Voltage", "nominalVoltage"),
        ("NOMINAL_VOLTAGE", "nominalVoltage"),
        ("field-of-view", "fieldOfView"),
        ("mass", "mass"),
        ("", ""),
    ],
)
def test_to_camel_case(raw: str, expected: str) -> None:
    assert to_camel_case(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("battery pack", "BatteryPack"),
        ("batteryPack", "BatteryPack"),
        ("radar_sensor", "RadarSensor"),
    ],
)
def test_to_pascal_case(raw: str, expected: str) -> None:
    assert to_pascal_case(raw) == expected


def test_parse_component_normalises_names() -> None:
    raw = '{"name": "battery pack", "attributes": [{"name": "nominal_voltage", "type": "Real"}]}'
    component = parse_component(raw)
    assert component.name == "BatteryPack"
    assert component.attributes[0].name == "nominalVoltage"


def test_parse_component_keeps_types_unchanged() -> None:
    # Type errors are a content problem for the evaluation, not something to repair here.
    raw = '{"name": "Pump", "attributes": [{"name": "flowRate", "type": "float"}]}'
    assert parse_component(raw).attributes[0].type == "float"


@pytest.mark.parametrize(
    "raw",
    [
        '{"name": "Pump"}',
        '{"name": "", "attributes": []}',
        '{"name": "Pump", "attributes": [{"name": "flowRate"}]}',
        '{"name": "Pump", "attributes": "flowRate"}',
    ],
    ids=["no-attributes", "empty-name", "attribute-without-type", "attributes-not-a-list"],
)
def test_parse_component_rejects_schema_violations(raw: str) -> None:
    with pytest.raises(ExtractionError):
        parse_component(raw)
