---
title: Mobile Harness Engineering
description: Learn how an AI coding-agent harness makes Android and iOS development verifiable with risk-based workflows, rules, deterministic quality gates and testing.
---

# Mobile Harness Engineering

Mobile harness engineering is the practice of building a reusable engineering layer around AI coding agents to make mobile application delivery more reliable, verifiable and maintainable. This open-source framework applies that approach to native Android and iOS projects, working alongside agents such as Codex and Claude Code.

Instead of treating generated code as the finished result, the harness connects approved developer intent to implementation, automated checks, evidence and human approval. The goal is reliable delivery, not simply faster generation.

## How the harness works

1. **Route by risk** — choose a lightweight or more rigorous workflow according to the change.
2. **Define intent** — capture the required behavior and acceptance criteria, with approval where appropriate.
3. **Implement with context** — load relevant rules and skills and reuse existing components.
4. **Verify** — run applicable build, test, lint, architecture and runtime checks and record results.
5. **Improve** — feed regressions and recurring problems back into the shared harness.

Passing the defined gates is evidence of those checks, not a guarantee that a change is defect-free.

![Delivery workflow: route by risk, approve intent, implement with context, run gates, review and feed findings back](assets/diagrams/delivery-flow.png)

## See the real app

[![Approved iOS search failure design beside the rendered failure state from the demo](assets/ui/compare-ios-home-search-failed.png)](assets/ui/compare-ios-home-search-failed.png)

*Reference notes app, iOS search failure: approved design (left), rendered application (right). See the [UI verification gallery](quality-gates.md#ui-verification-gallery) and [demo app](demo-app.md).*

## Explore the framework

| Learn about | What you will find |
| --- | --- |
| [Getting started](getting-started.md) | Try the demo or integrate the harness into a project. |
| [Architecture](architecture.md) | Rules, skills, scripts, platform adapters and agent roles. |
| [Risk-based workflows](risk-based-workflows.md) | Fast, Standard and Rigorous delivery modes. |
| [Quality gates and mobile testing](quality-gates.md) | Deterministic checks, UI verification and feature acceptance. |
| [Continuous improvement and evaluation](evaluations.md) | Contract tests, behavioral evals and failure-driven improvements. |
| [Reference implementation](demo-app.md) | A native notes app that consumes the shared harness. |

## Source and license

The framework is maintained in the [Mobile Harness Engineering repository](https://github.com/hwdavr/mobile-harness-engineering) under the [Apache License 2.0](https://github.com/hwdavr/mobile-harness-engineering/blob/main/LICENSE), unless otherwise noted. The linked demo and other repositories have their own terms.
