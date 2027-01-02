---
title: Risk-based AI development workflows for mobile apps
description: Choose Fast, Standard or Rigorous harness workflows based on the scope, uncertainty and risk of Android and iOS code changes.
---

# Risk-based AI development workflows for mobile apps

Not every mobile change needs the same process. The harness routes work by scope, risk and uncertainty so that routine tasks can remain lightweight while high-impact changes receive stronger planning and verification.

![Workflow routing: assess scope, risk and uncertainty, select Fast, Standard or Rigorous, then execute the checks required by that mode](assets/diagrams/risk-routing.png)

## Workflow choices

| Mode | Examples | Typical workflow |
| --- | --- | --- |
| Fast | Bounded refactor, reproducible logic bug, small visual or configuration fix | [Quick change](https://github.com/hwdavr/mobile-harness-engineering/blob/main/.agents/workflows/quick-change.md): lightweight intent and targeted gates. |
| Standard | Ordinary feature, new screen, API integration, additive database change | [Standard change](https://github.com/hwdavr/mobile-harness-engineering/blob/main/.agents/workflows/standard-change.md): approved intent, relevant requirements and design, completion checks. |
| Rigorous | Authentication, sensitive data, destructive migration, breaking contract, high uncertainty | [Harness planning](https://github.com/hwdavr/mobile-harness-engineering/blob/main/.agents/workflows/harness-planning.md) and [sliced delivery](https://github.com/hwdavr/mobile-harness-engineering/blob/main/.agents/workflows/sliced-lane-generator.md): approved plans, incremental slices, stage gates and independent evaluation. |

The [router](https://github.com/hwdavr/mobile-harness-engineering/blob/main/.agents/skills/harness-router/SKILL.md) is the authoritative source for mode selection. Approval and gate requirements depend on the actual change; unknown risk is not a reason to select a lighter path.

## Why not run every check for every change?

Code generation time alone does not measure delivery efficiency. A slower verification step may prevent later rework, but a gate without useful detection value can add unnecessary friction. Match verification depth to risk, and compare elapsed delivery time, defects, human intervention and execution cost through [evaluation](evaluations.md).

See [quality gates](quality-gates.md) for examples of verification layers.
