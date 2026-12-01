"""Runs every case N times and checks the results against thresholds.

    python -m evals.run [--runs 30] [--output reports/eval.json] [--summary FILE]

Exit code 1 if a threshold is missed, so CI can block on it.
"""

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import mean

import yaml

from evals.metrics import Case, ExpectedAttribute, RunScore, score_run
from req2model.app import generate_component
from req2model.extract import ExtractionError
from req2model.llm import LLMClient, MockLLM

DATASET = Path(__file__).with_name("dataset.yaml")


@dataclass(frozen=True)
class Thresholds:
    parse_rate: float = 0.95
    recall: float = 0.90
    precision: float = 0.90
    type_accuracy: float = 0.90
    case_pass_rate: float = 0.50


@dataclass(frozen=True)
class CaseResult:
    case: Case
    scores: list[RunScore]

    @property
    def pass_rate(self) -> float:
        return mean(s.passed for s in self.scores)

    def metric(self, name: str) -> float:
        return mean(float(getattr(s, name)) for s in self.scores)


def load_dataset(path: Path = DATASET) -> list[Case]:
    raw = yaml.safe_load(path.read_text())
    return [
        Case(
            id=item["id"],
            requirement=" ".join(item["requirement"].split()),
            component=item["component"],
            attributes=tuple(
                ExpectedAttribute(a["name"], a["type"], tuple(a.get("aliases", [])))
                for a in item["attributes"]
            ),
            tags=tuple(item.get("tags", [])),
        )
        for item in raw
    ]


def evaluate(cases: list[Case], llms: list[LLMClient]) -> list[CaseResult]:
    results = []
    for case in cases:
        scores = []
        for llm in llms:
            try:
                output = generate_component(case.requirement, llm)
            except ExtractionError:
                output = None
            scores.append(score_run(case, output))
        results.append(CaseResult(case, scores))
    return results


def overall(results: list[CaseResult]) -> dict[str, float]:
    scores = [s for r in results for s in r.scores]
    return {
        "parse_rate": mean(s.parsed for s in scores),
        "recall": mean(s.recall for s in scores),
        "precision": mean(s.precision for s in scores),
        "type_accuracy": mean(s.type_accuracy for s in scores),
    }


def check(results: list[CaseResult], limits: Thresholds) -> list[str]:
    """Return one message per missed threshold; empty means the gate passes."""
    failures = [
        f"overall {name} {value:.2f} < {getattr(limits, name):.2f}"
        for name, value in overall(results).items()
        if value < getattr(limits, name)
    ]
    failures += [
        f"case {r.case.id}: pass rate {r.pass_rate:.2f} < {limits.case_pass_rate:.2f}"
        for r in results
        if not r.case.known_limitation and r.pass_rate < limits.case_pass_rate
    ]
    return failures


def summary(results: list[CaseResult], failures: list[str]) -> str:
    lines = [
        "| case | pass rate | parsed | recall | precision | type acc. | name match | note |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        note = "known limitation, not gated" if r.case.known_limitation else ""
        lines.append(
            f"| {r.case.id} | {r.pass_rate:.2f} | {r.metric('parsed'):.2f} "
            f"| {r.metric('recall'):.2f} "
            f"| {r.metric('precision'):.2f} | {r.metric('type_accuracy'):.2f} "
            f"| {r.metric('name_match'):.2f} | {note} |"
        )
    totals = ", ".join(f"{k} {v:.2f}" for k, v in overall(results).items())
    lines += [
        "",
        f"**Overall:** {totals}",
        "",
        "Pass rate = share of runs that were fully correct. Other columns are averages over all"
        " runs; a run that could not be parsed counts as 0 in every column.",
        "",
    ]
    if failures:
        lines += ["**Result: FAILED**", *[f"- {f}" for f in failures]]
    else:
        lines.append("**Result: passed**")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(prog="evals.run")
    parser.add_argument("--runs", type=int, default=30)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--summary", type=Path, help="append the markdown summary to this file")
    args = parser.parse_args()

    llms: list[LLMClient] = [MockLLM(seed=s) for s in range(args.runs)]
    results = evaluate(load_dataset(), llms)
    failures = check(results, Thresholds())
    text = summary(results, failures)
    print(text)

    if args.summary:
        with args.summary.open("a") as f:
            f.write(text + "\n")
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "overall": overall(results),
            "cases": {
                r.case.id: {"pass_rate": r.pass_rate, "scores": [asdict(s) for s in r.scores]}
                for r in results
            },
            "failures": failures,
        }
        args.output.write_text(json.dumps(data, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
