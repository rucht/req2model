"""Types the model is allowed to use.

The names come from the SysML v2 standard library: quantity value types from
the ISQ package and primitive types from ScalarValues.
"""

TYPE_LIBRARY: frozenset[str] = frozenset(
    {
        # ISQ quantity values
        "AngularMeasureValue",
        "DurationValue",
        "ElectricChargeValue",
        "ElectricCurrentValue",
        "ElectricPotentialDifferenceValue",
        "EnergyValue",
        "FrequencyValue",
        "LengthValue",
        "MassValue",
        "PowerValue",
        "PressureValue",
        "SpeedValue",
        "ThermodynamicTemperatureValue",
        "TorqueValue",
        "VolumeFlowRateValue",
        # ScalarValues
        "Boolean",
        "Integer",
        "Real",
        "String",
    }
)
