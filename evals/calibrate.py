"""Measures how much the metrics vary between independent repetitions.

    python -m evals.calibrate [--runs 30] [--repeats 20]

Each repetition uses a different block of seeds. The spread shows how much of a
metric change is noise, which is what the thresholds have to tolerate.
"""

import argparse

from evals.run import evaluate, load_dataset, overall
from req2model.llm import LLMClient, MockLLM


def main() -> None:
    parser = argparse.ArgumentParser(prog="evals.calibrate")
    parser.add_argument("--runs", type=int, default=30)
    parser.add_argument("--repeats", type=int, default=20)
    args = parser.parse_args()

    cases = load_dataset()
    totals: dict[str, list[float]] = {}
    lowest_case: dict[str, float] = {}
    for block in range(args.repeats):
        llms: list[LLMClient] = [MockLLM(seed=block * 1000 + s) for s in range(args.runs)]
        results = evaluate(cases, llms)
        for name, value in overall(results).items():
            totals.setdefault(name, []).append(value)
        for r in results:
            lowest_case[r.case.id] = min(lowest_case.get(r.case.id, 1.0), r.pass_rate)

    print(f"{args.repeats} repetitions x {args.runs} runs per case")
    for name, values in totals.items():
        print(f"  {name:14} min {min(values):.2f}  max {max(values):.2f}")
    print("  lowest case pass rate per case:")
    for case_id, value in lowest_case.items():
        print(f"    {case_id:24} {value:.2f}")


if __name__ == "__main__":
    main()
