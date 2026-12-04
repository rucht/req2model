# Test concept

The application turns a requirement sentence into a component model (JSON, then SysML v2).
Only one step in that chain is non-deterministic: the LLM call. The test concept is built
around that fact: everything before and after the LLM is tested like normal code, the LLM
itself is measured statistically, and every generated model is checked as an artifact.

## Three dimensions

| | Static code testing | AI testing | SysML testing |
|---|---|---|---|
| Question | Is the code correct? | Is the model output good enough, and did it get worse? | Is each generated model valid? |
| What | ruff (lint, format), mypy (strict), pytest unit tests for prompt building, extraction, metrics, mock, SysML renderer and checker | 12 invented cases, each run N times; recall, precision, type accuracy, name match, parse rate | Grammar-based syntax check, types against the type library, requested attributes present |
| Nature | Deterministic | Statistical | Deterministic, per artifact |
| Runs | Every push and PR | Every push and PR (mock), nightly (real model) | Inside the evaluation, on every output |
| Blocks a merge | Yes | Mock: yes. Real model: no, report only | Syntax error: yes (zero tolerance). Types and completeness feed the AI metrics |

## How they work together

```mermaid
flowchart LR
    R[Requirement] --> P[build_prompt]
    P --> L{{LLM}}
    L --> E[extract + validate]
    E --> S[to_sysml]
    S --> M[SysML model]
    P -. unit tests .- U((static))
    E -. unit tests .- U
    S -. unit tests .- U
    L -. dataset x N runs .- A((AI eval))
    M -. syntax, types, completeness .- Y((SysML checks))
```

A failure points to its layer. A red unit test is a code bug. A red AI evaluation with green
unit tests is a quality change in prompt or model. A SysML syntax error is a renderer bug,
because the model text is produced by code, not by the LLM.

## Non-determinism without flaky tests

1. **The gate uses a seeded mock LLM.** It is mostly right and sometimes wrong (drops or
   invents attributes, picks wrong types, breaks the JSON), with error rates that go up when
   the prompt leaves out a rule. Same seed and prompt give the same answer, so the gating
   evaluation is reproducible and cannot be flaky.
2. **Rates, not single answers.** Each case runs 30 times. Thresholds apply to pass rates and
   averages, never to one output.
3. **Thresholds are measured, not guessed.** `evals/calibrate.py` repeats the evaluation with
   different seed blocks. With 30 runs the overall metrics move by at most 0.047 and a single
   case by up to 0.33. Hence: overall drops above 0.05 block, per-case drops only warn, and the
   per-case minimum pass rate is 0.50.
4. **The real model only reports.** It is slow and varies between runs, machines and versions,
   so it shows the trend nightly instead of blocking merges.

## Regression detection

`evals/baseline.json` stores the accepted quality. Every run compares against it. Softening one
prompt rule ("Use only these types" to "Prefer these types") drops type accuracy from 0.94 to
0.67 and blocks the PR, while all unit tests stay green. An intended change updates the
baseline in the same PR, so the new quality level is reviewed like code.

## Scaling to the real system

- Grow the dataset from real failures: every bug report becomes a case.
- Test each agent step on its own, then the end-to-end model.
- Run the SysML checks at runtime on every generated model, not only in CI, and replace the
  simplified grammar with the official SysML v2 pilot implementation.
- Track real-model results over time to see drift after model or prompt updates.
