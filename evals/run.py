"""Runs every case N times and checks the results against thresholds and a baseline.

    python -m evals.run [--llm mock|ollama] [--model NAME] [--runs 30]
                        [--baseline evals/baseline.json] [--output FILE]
                        [--summary FILE] [--write-baseline FILE] [--report-only]

Exit code 1 if a threshold is missed or quality dropped against the baseline,
so CI can block on it. With --report-only the result is shown but the exit code is 0.
"""

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import mean
from typing import Any

import yaml

from evals.metrics import Case, ExpectedAttribute, RunScore, score_run
from req2model.app import generate_component
from req2model.extract import ExtractionError
from req2model.llm import LLMClient, make_llm
from req2model.sysml import to_sysml

DATASET = Path(__file__).with_name("dataset.yaml")


@dataclass(frozen=True)
class Thresholds:
    parse_rate: float = 0.95
    recall: float = 0.90
    precision: float = 0.90
    type_accuracy: float = 0.90
    case_pass_rate: float = 0.50


@dataclass(frozen=True)
class Tolerances:
    # Two honest runs (different seed blocks) differed by at most 0.047, see evals.calibrate
    overall_drop: float = 0.05
    # Per case, noise alone can move the pass rate by up to ~0.33 with 30 runs,
    # so per-case drops only produce a warning.
    case_drop_warning: float = 0.25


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
    for number, case in enumerate(cases, start=1):
        print(f"[{number}/{len(cases)}] {case.id}", file=sys.stderr, flush=True)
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
    # SysML is rendered by code, not by the model, so a syntax error is a bug: zero tolerance.
    broken = sum(s.parsed and not s.sysml_syntax_ok for r in results for s in r.scores)
    if broken:
        failures.append(f"generated SysML has syntax errors in {broken} run(s)")
    return failures


def baseline_of(results: list[CaseResult]) -> dict[str, Any]:
    return {
        "overall": {k: round(v, 3) for k, v in overall(results).items()},
        "cases": {r.case.id: round(r.pass_rate, 3) for r in results},
    }


def compare(
    results: list[CaseResult], baseline: dict[str, Any], tol: Tolerances
) -> tuple[list[str], list[str]]:
    """Return (failures, warnings) for drops against the baseline."""
    current = baseline_of(results)
    failures = [
        f"{name} dropped from {before:.3f} to {current['overall'][name]:.3f}"
        for name, before in baseline["overall"].items()
        if before - current["overall"][name] > tol.overall_drop
    ]
    warnings = [
        f"case {case_id}: pass rate dropped from {before:.2f} to {current['cases'][case_id]:.2f}"
        for case_id, before in baseline["cases"].items()
        if case_id in current["cases"]
        and before - current["cases"][case_id] > tol.case_drop_warning
    ]
    return failures, warnings


def summary(
    results: list[CaseResult],
    failures: list[str],
    baseline: dict[str, Any] | None = None,
    warnings: list[str] | None = None,
) -> str:
    lines = [
        "| case | pass rate | parsed | recall | precision | type acc. | name match "
        "| SysML valid | note |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        note = "known limitation, not gated" if r.case.known_limitation else ""
        lines.append(
            f"| {r.case.id} | {r.pass_rate:.2f} | {r.metric('parsed'):.2f} "
            f"| {r.metric('recall'):.2f} "
            f"| {r.metric('precision'):.2f} | {r.metric('type_accuracy'):.2f} "
            f"| {r.metric('name_match'):.2f} | {r.metric('sysml_valid'):.2f} | {note} |"
        )
    lines += [
        "",
        "Pass rate = share of runs that were fully correct. Other columns are averages over all"
        " runs; a run that could not be parsed counts as 0 in every column.",
        "",
    ]
    if baseline is None:
        totals = ", ".join(f"{k} {v:.2f}" for k, v in overall(results).items())
        lines += [f"**Overall:** {totals}", ""]
    else:
        lines += ["| overall | baseline | now | change |", "|---|---|---|---|"]
        for name, now in overall(results).items():
            before = baseline["overall"][name]
            lines.append(
                f"| {name} | {before:.3f} | {now:.3f} | {round(now - before, 3) + 0:+.3f} |"
            )
        lines.append("")
    if warnings:
        lines += ["**Warnings (not blocking):**", *[f"- {w}" for w in warnings], ""]
    if failures:
        lines += ["**Result: FAILED**", *[f"- {f}" for f in failures]]
    else:
        lines.append("**Result: passed**")
    return "\n".join(lines)


def write_sample_models(cases: list[Case], folder: Path, llm: LLMClient) -> None:
    """Save one SysML model per case, for people to read."""
    folder.mkdir(parents=True, exist_ok=True)
    for case in cases:
        try:
            component = generate_component(case.requirement, llm)
        except ExtractionError:
            continue
        (folder / f"{case.id}.sysml").write_text(to_sysml(component))


def main() -> int:
    parser = argparse.ArgumentParser(prog="evals.run")
    parser.add_argument("--llm", choices=["mock", "ollama"], default="mock")
    parser.add_argument("--model", help="Ollama model name, e.g. qwen2.5:3b")
    parser.add_argument("--runs", type=int, default=30)
    parser.add_argument("--baseline", type=Path, help="compare against this baseline file")
    parser.add_argument("--write-baseline", type=Path, help="save these results as new baseline")
    parser.add_argument("--output", type=Path, help="write detailed results as JSON")
    parser.add_argument("--summary", type=Path, help="append the markdown summary to this file")
    parser.add_argument("--report-only", action="store_true", help="never fail, only report")
    args = parser.parse_args()

    llms = [make_llm(args.llm, seed, args.model) for seed in range(args.runs)]
    results = evaluate(load_dataset(), llms)
    failures = check(results, Thresholds())

    baseline: dict[str, Any] | None = None
    warnings: list[str] = []
    if args.baseline:
        baseline = json.loads(args.baseline.read_text())
        regressions, warnings = compare(results, baseline, Tolerances())
        failures += regressions

    text = summary(results, failures, baseline, warnings)
    if args.report_only:
        setup = f"{args.llm} {args.model or ''}, {args.runs} runs per case"
        text = f"_{setup}, report only._\n\n{text}"
    print(text)

    if args.summary:
        with args.summary.open("a") as f:
            f.write(text + "\n")
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        data = {
            **baseline_of(results),
            "failures": failures,
            "warnings": warnings,
            "runs": {r.case.id: [asdict(s) for s in r.scores] for r in results},
        }
        args.output.write_text(json.dumps(data, indent=2))
        write_sample_models(load_dataset(), args.output.parent / "sysml", llms[0])
    if args.write_baseline:
        args.write_baseline.write_text(json.dumps(baseline_of(results), indent=2) + "\n")
    return 1 if failures and not args.report_only else 0


if __name__ == "__main__":
    sys.exit(main())
