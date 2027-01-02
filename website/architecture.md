---
title: Mobile AI coding-agent harness architecture
description: Understand the shared harness core, project context, workflow routing, rule registry, skills, executable gates and native platform adapters.
---

# Mobile AI coding-agent harness architecture

The harness is an engineering layer around an existing coding agent, not a new language model or a replacement for the agent's execution engine. The consuming project owns business requirements, app architecture, design and approvals; the framework contributes reusable procedures and verification.

![Architecture: consuming project's intent and context feed the shared router, rules and coding agent; common gates and Android/iOS adapters produce review evidence](assets/diagrams/harness-architecture.png)

## Components

| Component | Responsibility |
| --- | --- |
| [Router](https://github.com/hwdavr/mobile-harness-engineering/blob/main/.agents/skills/harness-router/SKILL.md) | Select the workflow based on risk and uncertainty. |
| [Rule registry](https://github.com/hwdavr/mobile-harness-engineering/blob/main/.agents/project-rules.yml) | Map rule identifiers to applicable common and platform-specific rules. |
| [Workflows](https://github.com/hwdavr/mobile-harness-engineering/tree/main/.agents/workflows) | Define stages, approval boundaries and gates. |
| [Skills](https://github.com/hwdavr/mobile-harness-engineering/tree/main/.agents/skills) | Reusable engineering procedures and context. |
| [Scripts](https://github.com/hwdavr/mobile-harness-engineering/tree/main/harness/scripts) and [templates](https://github.com/hwdavr/mobile-harness-engineering/tree/main/harness/templates) | Execute verifiable checks and structure evidence. |
| [Platform adapters](https://github.com/hwdavr/mobile-harness-engineering/tree/main/platforms) | Android and iOS-specific configurations and verification. |

## Context is scoped to the task

A short project index provides the entry point; additional rules and knowledge are loaded when needed. The intent is to reduce unnecessary instructions without omitting constraints that apply to a change. Actual effectiveness should be measured through [behavioral evaluations](evaluations.md), not assumed.

## Sharing across projects

A consumer pins the shared framework as the `harness-core` submodule and links the common paths into its own repository. Sharing one core lets compatible projects adopt improvements without copying the framework's instructions and scripts. Each project can review and adopt a new version at its own pace.

See the [risk-based workflows](risk-based-workflows.md) and [reference implementation](demo-app.md) for how these pieces fit together.
