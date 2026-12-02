"""Command line entry: python -m req2model "The ... shall ..." [--seed N] [--format sysml]"""

import argparse

from req2model.app import generate_component
from req2model.llm import MockLLM
from req2model.sysml import check_sysml, to_sysml


def main() -> None:
    parser = argparse.ArgumentParser(prog="req2model")
    parser.add_argument("requirement")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--format", choices=["json", "sysml"], default="json")
    args = parser.parse_args()

    component = generate_component(args.requirement, MockLLM(seed=args.seed))
    if args.format == "json":
        print(component.model_dump_json(indent=2))
        return
    text = to_sysml(component)
    print(text)
    result = check_sysml(text)
    print(f"// syntax: {'ok' if result.syntax_error is None else result.syntax_error}")
    print(f"// unknown types: {', '.join(result.unknown_types) or 'none'}")


if __name__ == "__main__":
    main()
