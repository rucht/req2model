"""SysML v2 output: render a Component as text, and check generated text.

The checks are simplified on purpose; see sysml.grammar for the supported subset.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from lark import Lark, Token
from lark.exceptions import LarkError

from req2model.schema import Component
from req2model.type_library import TYPE_LIBRARY

_PARSER = Lark(Path(__file__).with_name("sysml.grammar").read_text(), parser="lalr")


def to_sysml(component: Component, package: str = "GeneratedModel") -> str:
    lines = [
        f"package {package} {{",
        "    private import ISQ::*;",
        "    private import ScalarValues::*;",
        "",
        f"    part def {component.name} {{",
        *(f"        attribute {a.name} : {a.type};" for a in component.attributes),
        "    }",
        "}",
    ]
    return "\n".join(lines) + "\n"


@dataclass(frozen=True)
class SysmlCheck:
    syntax_error: str | None = None
    unknown_types: tuple[str, ...] = ()
    missing_attributes: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return self.syntax_error is None and not self.unknown_types and not self.missing_attributes


def check_sysml(text: str, required: Sequence[Sequence[str]] = ()) -> SysmlCheck:
    """Run the three checks on SysML text.

    required: one entry per requested attribute, each listing the accepted names
    (the first one is reported if it is missing).
    """
    try:
        tree = _PARSER.parse(text)
    except LarkError as exc:
        return SysmlCheck(syntax_error=str(exc).splitlines()[0])

    attributes: list[tuple[str, str]] = []
    for node in tree.find_data("attribute"):
        name, type_ref = (child for child in node.children if isinstance(child, Token))
        attributes.append((str(name), str(type_ref)))

    names = {name for name, _ in attributes}
    return SysmlCheck(
        unknown_types=tuple(
            type_ref
            for _, type_ref in attributes
            if type_ref.rsplit("::", 1)[-1] not in TYPE_LIBRARY
        ),
        missing_attributes=tuple(
            accepted[0] for accepted in required if not names.intersection(accepted)
        ),
    )
