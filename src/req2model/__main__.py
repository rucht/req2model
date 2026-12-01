"""Command line entry: python -m req2model "The ... shall ..." [--seed N]"""

import argparse

from req2model.app import generate_component
from req2model.llm import MockLLM


def main() -> None:
    parser = argparse.ArgumentParser(prog="req2model")
    parser.add_argument("requirement")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    component = generate_component(args.requirement, MockLLM(seed=args.seed))
    print(component.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
