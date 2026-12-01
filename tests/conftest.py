import pytest

BATTERY = (
    "The battery pack shall be characterized by its capacity, its nominal voltage and its mass."
)


@pytest.fixture
def battery_requirement() -> str:
    return BATTERY
