"""Scores one LLM answer against the expected answer of a case."""

from dataclasses import dataclass, field

from req2model.schema import Component
from req2model.sysml import check_sysml, to_sysml
from req2model.type_library import TYPE_LIBRARY


@dataclass(frozen=True)
class ExpectedAttribute:
    name: str
    type: str
    aliases: tuple[str, ...] = ()

    def matches(self, name: str) -> bool:
        return name.lower() in {n.lower() for n in (self.name, *self.aliases)}


@dataclass(frozen=True)
class Case:
    id: str
    requirement: str
    component: str
    attributes: tuple[ExpectedAttribute, ...]
    tags: tuple[str, ...] = field(default=())

    @property
    def known_limitation(self) -> bool:
        return "known-limitation" in self.tags


@dataclass(frozen=True)
class RunScore:
    parsed: bool
    name_match: bool
    recall: float
    precision: float
    type_accuracy: float
    library_conformance: float
    sysml_syntax_ok: bool = True  # generated SysML parses
    sysml_valid: bool = True  # parses, known types only, no requested attribute missing

    @property
    def passed(self) -> bool:
        return (
            self.parsed
            and self.name_match
            and min(self.recall, self.precision, self.type_accuracy, self.library_conformance)
            == 1.0
        )


FAILED_PARSE = RunScore(False, False, 0.0, 0.0, 0.0, 0.0, sysml_syntax_ok=False, sysml_valid=False)


def score_run(case: Case, output: Component | None) -> RunScore:
    """Compare one output with the case. None means the output could not be parsed."""
    if output is None:
        return FAILED_PARSE

    unmatched = list(output.attributes)
    matched = []
    for expected in case.attributes:
        hit = next((a for a in unmatched if expected.matches(a.name)), None)
        if hit is not None:
            unmatched.remove(hit)
            matched.append((expected, hit))

    returned = len(output.attributes)
    correct_types = sum(expected.type == got.type for expected, got in matched)
    in_library = sum(a.type in TYPE_LIBRARY for a in output.attributes)
    sysml = check_sysml(to_sysml(output), [(e.name, *e.aliases) for e in case.attributes])
    return RunScore(
        parsed=True,
        # Case-insensitive: RadarECU and RadarEcu name the same component.
        name_match=output.name.lower() == case.component.lower(),
        recall=len(matched) / len(case.attributes),
        precision=len(matched) / returned if returned else 0.0,
        type_accuracy=correct_types / len(matched) if matched else 0.0,
        library_conformance=in_library / returned if returned else 1.0,
        sysml_syntax_ok=sysml.syntax_error is None,
        sysml_valid=sysml.ok,
    )
