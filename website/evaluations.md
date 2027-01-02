---
title: Continuous improvement and harness evaluation
description: Evaluate mobile coding-agent harnesses through contract tests, behavioral evaluations, regression tasks, delivery time, defects and execution cost.
---

# Continuous improvement and harness evaluation

A reusable harness should improve from observed engineering failures. The objective is not to accumulate an ever-growing set of prompts, but to make effective constraints and verification reusable.

![Continuous improvement loop: observe failure, classify root cause, improve rule or gate, add regression evidence, evaluate and share updated harness](assets/diagrams/improvement-loop.png)

## Failure-to-improvement loop

1. Capture a real failure and identify its root cause.
2. Decide whether to improve a rule, workflow, script or test.
3. Add a regression test or evaluation task that detects the failure.
4. Validate the improvement before sharing the updated framework.

The [harness retrospective skill](https://github.com/hwdavr/mobile-harness-engineering/blob/main/.agents/skills/harness-retrospective/SKILL.md) documents the repair procedure.

## Evaluate the harness itself

- Contract tests verify the behavior of executable scripts and gates.
- [Behavioral evaluations](https://github.com/hwdavr/mobile-harness-engineering/blob/main/harness/evals/README.md) assess agent adherence to workflows, context selection, approvals and verified outcomes.
- Comparative evaluations can measure functional correctness, defects, human interventions, delivery time and execution cost under comparable conditions.

A useful experiment is to run the same task set with the same model and agent configuration, varying only the harness, and record both speed and quality. This is a suggested evaluation design, not a claim of measured superiority.

## Documented case studies

- [New-clone detection](https://github.com/hwdavr/mobile-harness-demo-app/blob/main/docs/changes/harness-retro-2026-12-12-jscpd-gate/retrospective.md): a trial found renamed clones, leading to baseline-aware detection.
- [Evidence-derived progress](https://github.com/hwdavr/mobile-harness-demo-app/blob/main/docs/changes/harness-retro-2026-11-30-stage-receipts/retrospective.md): use recorded gate receipts rather than manually maintained progress.

These examples are engineering incidents, not controlled comparative benchmarks. See the [reference implementation](demo-app.md) for the context.
