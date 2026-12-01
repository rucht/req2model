"""LLM clients. The application only depends on the LLMClient protocol."""

import json
import random
import re
from dataclasses import dataclass
from typing import Protocol

from req2model.type_library import TYPE_LIBRARY


class LLMClient(Protocol):
    def complete(self, prompt: str) -> str: ...


# What the mock "knows": requirement phrase -> (attribute name, type).
# Longer phrases are matched first, so "nominal voltage" wins over "voltage".
_VOCABULARY: dict[str, tuple[str, str]] = {
    "bandwidth": ("bandwidth", "FrequencyValue"),
    "capacity": ("capacity", "ElectricChargeValue"),
    "center frequency": ("centerFrequency", "FrequencyValue"),
    "detection range": ("detectionRange", "LengthValue"),
    "field of view": ("fieldOfView", "AngularMeasureValue"),
    "flight time": ("flightTime", "DurationValue"),
    "flow rate": ("flowRate", "VolumeFlowRateValue"),
    "length": ("length", "LengthValue"),
    "mass": ("mass", "MassValue"),
    "maximum speed": ("maxSpeed", "SpeedValue"),
    "nominal voltage": ("nominalVoltage", "ElectricPotentialDifferenceValue"),
    "number of channels": ("numberOfChannels", "Integer"),
    "operating pressure": ("operatingPressure", "PressureValue"),
    "operating temperature": ("operatingTemperature", "ThermodynamicTemperatureValue"),
    "payload mass": ("payloadMass", "MassValue"),
    "power consumption": ("powerConsumption", "PowerValue"),
    "serial number": ("serialNumber", "String"),
    "torque": ("torque", "TorqueValue"),
    "transmit power": ("transmitPower", "PowerValue"),
    "update rate": ("updateRate", "FrequencyValue"),
    "voltage": ("voltage", "ElectricPotentialDifferenceValue"),
}

_HALLUCINATIONS = [("color", "String"), ("manufacturer", "String"), ("cost", "Real")]


@dataclass(frozen=True)
class ErrorRates:
    drop_attribute: float = 0.03  # per attribute
    wrong_type: float = 0.03  # per attribute
    extra_attribute: float = 0.03  # per answer
    snake_case: float = 0.05  # per answer
    wrapped: float = 0.20  # answer inside a code fence or with a sentence before it
    broken_json: float = 0.02  # answer cut off, like hitting a token limit


class MockLLM:
    """Rule-based stand-in for an LLM: mostly right, sometimes wrong.

    The answer depends only on (seed, prompt), so a run can be repeated exactly.
    Error rates go up when the prompt leaves out a rule, the way a real model
    drifts when it is not told what is expected.
    """

    def __init__(self, seed: int = 0, rates: ErrorRates | None = None) -> None:
        self.seed = seed
        self.rates = rates or ErrorRates()

    def complete(self, prompt: str) -> str:
        rng = random.Random(f"{self.seed}:{prompt}")
        rates = self._rates_for(prompt)
        requirement = prompt.rsplit("Requirement:", 1)[-1].strip()

        attributes = []
        for name, type_ in _known_attributes(requirement):
            if rng.random() < rates.drop_attribute:
                continue
            if rng.random() < rates.wrong_type:
                type_ = rng.choice(["Real", "float", "String"])
            attributes.append({"name": name, "type": type_})
        if rng.random() < rates.extra_attribute:
            name, type_ = rng.choice(_HALLUCINATIONS)
            attributes.append({"name": name, "type": type_})
        if rng.random() < rates.snake_case:
            for attribute in attributes:
                attribute["name"] = re.sub(r"(?<!^)([A-Z])", r"_\1", attribute["name"]).lower()

        text = json.dumps({"name": _component_name(requirement), "attributes": attributes})
        if rng.random() < rates.broken_json:
            return text[: len(text) // 2]
        if rng.random() < rates.wrapped:
            return rng.choice([f"```json\n{text}\n```", f"Here is the component:\n{text}"])
        return text

    def _rates_for(self, prompt: str) -> ErrorRates:
        r = self.rates
        return ErrorRates(
            drop_attribute=r.drop_attribute,
            wrong_type=r.wrong_type if "Use only these types" in prompt else 0.30,
            extra_attribute=r.extra_attribute if "Include only attributes" in prompt else 0.30,
            snake_case=r.snake_case if "camelCase" in prompt else 0.50,
            wrapped=r.wrapped,
            broken_json=r.broken_json,
        )


def _known_attributes(requirement: str) -> list[tuple[str, str]]:
    text = requirement.lower()
    found: list[tuple[int, str, str]] = []
    for phrase in sorted(_VOCABULARY, key=len, reverse=True):
        match = re.search(rf"\b{re.escape(phrase)}\b", text)
        if match:
            found.append((match.start(), *_VOCABULARY[phrase]))
            text = text[: match.start()] + " " * len(phrase) + text[match.end() :]
    return [(name, type_) for _, name, type_ in sorted(found)]


def _component_name(requirement: str) -> str:
    match = re.match(r"\s*the\s+(.+?)\s+shall\b", requirement, re.IGNORECASE)
    words = match.group(1).split() if match else ["component"]
    return "".join(w.capitalize() for w in words)


assert all(type_ in TYPE_LIBRARY for _, type_ in _VOCABULARY.values())
