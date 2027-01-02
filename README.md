# Mobile Harness Engineering

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

**Build, verify, and maintain reliable Android and iOS applications with AI coding agents.**

Mobile Harness Engineering is a reusable engineering framework for AI-driven mobile development. It combines
intent-driven and spec-driven development, risk-based workflows, domain-specific rules, deterministic quality
gates, native mobile testing, and continuous improvement.

Instead of optimizing only for code generation speed, the harness makes the agent's work verifiable against
approved requirements, engineering policies, and actual test evidence. It works alongside coding agents such as
Codex and Claude Code rather than replacing their execution engines.

**[Documentation website](https://hwdavr.github.io/mobile-harness-engineering/)** ·
**[Working Android & iOS demo](https://github.com/hwdavr/mobile-harness-demo-app)** ·
[Getting started](#getting-started) · [Risk-based workflows](#risk-based-development) ·
[Verification](#deterministic-verification-and-mobile-testing) · [Harness evaluations](#continuous-improvement-and-evaluations)

## See the harness in action

The [Mobile Harness Demo App](https://github.com/hwdavr/mobile-harness-demo-app) is a reference implementation
of a native notes application that consumes this repository as its `harness-core` Git submodule.

| Platform | Reference implementation |
|---|---|
| Android | [NoteEditorAndroid](https://github.com/hwdavr/NoteEditorAndroid) — Kotlin, Jetpack Compose |
| iOS | [NoteEditorIOS](https://github.com/hwdavr/NoteEditorIOS) — Swift, SwiftUI |
| Shared project | [mobile-harness-demo-app](https://github.com/hwdavr/mobile-harness-demo-app) — product requirements, designs, shared API contracts, test scenarios, and delivery records |

The demo README shows the complete delivery workflow, real UI design comparisons, test strategies, quality gates,
and post-merge acceptance. It is the best place to explore a concrete implementation before adopting the harness
in your own project.

## What problem does mobile harness engineering solve?

AI coding agents can produce code quickly, but fast generation does not necessarily mean reliable delivery.
Mobile apps introduce additional challenges: native platform behavior, lifecycle, device capabilities, visual
states, navigation, network failures, and Android/iOS parity.

The framework moves repeatable engineering checks into executable gates and makes verification depth proportional
to risk.

| Challenge | Harness approach |
|---|---|
| Ambiguous requirements | Capture intent, acceptance criteria, and requirement changes before implementation when appropriate |
| Architecture drift and coding violations | Resolve applicable rules and enforce mechanically checkable constraints through scripts |
| Claims that tests passed | Record executed gate results and evidence tied to the change |
| UI implementation differs from design | Verify each affected state against approved design and structural assertions |
| Duplicate implementations | Discover existing code before implementation; check new clones afterward with configured tools |
| Mobile-specific faults | Use platform boundary tests and real-runtime evidence where required |
| Heavy workflows for small changes | Route by risk and uncertainty rather than requiring the same procedure for every task |
| Repeated engineering failures | Turn lessons into updated policies, gates, tests, or evaluation tasks |

A check that was not executed is not passing evidence. A passing gate shows that its defined conditions were met;
it does not prove the absence of every possible defect.

## Architecture

The harness is a domain-specific engineering layer around an existing coding agent. The consumer project owns
its business requirements, architecture decisions, design system, app configuration, and approval decisions.

```mermaid
flowchart TD
    A["Developer intent or product requirements"] --> B["Harness router: assess risk and scope"]
    B --> C["Fast, Standard, or Rigorous workflow"]
    C --> D["Coding agent: implement and test"]
    E["Applicable rules, skills, and project context"] --> D
    D --> F["Executable gates and verification evidence"]
    F -->|Failure| D
    F -->|Required gates pass| G["Development verified"]
    G --> H["Review / merge decision"]
    H --> I["Post-merge feature acceptance where required"]
    I --> J["Release sign-off"]
    I --> K["Findings and regression feedback"]
    K --> E
```

| Component | Responsibility |
|---|---|
| [Routing](.agents/skills/harness-router/SKILL.md) | Select the applicable workflow and development mode |
| [Rule registry](.agents/project-rules.yml) | Resolve rule IDs to common and platform-specific constraints |
| Workflows and skills | Carry reusable engineering procedures, approval boundaries, and verification requirements |
| Scripts and hooks | Execute checks, record evidence, and enforce supported workflow boundaries |
| Templates | Structure intent, plans, reviews, and summaries so gates can inspect them |
| Platform adapters | Supply app-specific facts to shared Android and iOS verification |
| [Behavioral evaluations](harness/evals/README.md) | Check agent adherence to workflows and guard against harness regressions |

Instruction and context loading are scoped to the task. The goal is to avoid loading every rule or running expensive
device checks for every change, while keeping required checks explicit.

## Risk-based development

The [harness router](.agents/skills/harness-router/SKILL.md) selects a mode using scope, risk, and uncertainty.
When risk is unclear, it chooses the higher mode. Approval and verification requirements depend on the chosen workflow.

| Mode | Typical change | Workflow |
|---|---|---|
| **Fast** | Bounded logic refactor, reproducible logic bug, visual fix, or small configuration change | [Quick change](.agents/workflows/quick-change.md): lightweight intent and targeted gates; approval for behavior and screen changes |
| **Standard** | New screen, ordinary feature, API integration, or additive database change | [Standard change](.agents/workflows/standard-change.md): approved intent, applicable requirements/design, implementation and completion checklist |
| **Rigorous** | Authentication, sensitive storage, network security, destructive migrations, breaking contracts, or high uncertainty | [Harness planning](.agents/workflows/harness-planning.md) and [sliced delivery](.agents/workflows/sliced-lane-generator.md): approved spec and plan, incremental slices, stage gates and independent evaluation |

For new products, [Product Explore](.agents/skills/product-explore/SKILL.md) helps define the goals, scope, and
roadmap before selecting a feature for delivery. Bugs with an unknown cause use the [bug-fixing skill](.agents/skills/bug-fixing/SKILL.md)
to reproduce the defect, agree on a fix plan, and verify the repair.

The objective is to reduce unnecessary process overhead without sacrificing the verification that a change needs.

## Deterministic verification and mobile testing

Development uses the lowest appropriate test layer to verify each acceptance criterion, with additional checks
at platform and runtime boundaries.

| Verification | Android | iOS |
|---|---|---|
| Build, unit and integration tests | Gradle, JVM tests | Xcode, native test targets |
| Lint and source rules | ktlint, detekt, Android Lint, architecture/source checks | SwiftLint, Swift source/AST checks |
| Coverage | Kover | Xcode test results (`.xcresult`) |
| UI conformance | Robolectric rendering and structural assertions | Swiftshot / SwiftUI previews and structural assertions |
| On-device UI and journeys | Instrumented tests on emulator or device | XCUITest on simulator |
| Platform boundaries | Runtime permissions, SDKs, lifecycle, device capabilities | Native OS behaviors, permissions, SDKs, lifecycle |

Workflow gates cover applicable acceptance traceability, spec/plan consistency, visual evidence, stage receipts,
journey registration, review and fix contracts, and lifecycle consistency. Required tools or environments that are
unavailable must not be reported as passed.

### UI design and implementation conformance

The [UX design skill](.agents/skills/ux-design/SKILL.md) defines the screen states, design references, controls,
test identifiers, accessibility, and fixture requirements. After implementation, [UI verification](.agents/skills/ui-verification/SKILL.md)
compares rendered states with the approved design, checks structure and component reuse, and records the required
review evidence.

The demo uses Robolectric for Android and Swiftshot for iOS where applicable, with real-runtime captures for states
that cannot be rendered off-device.

The following comparison boards supplied for this framework show representative paired UI states from the notes app. Click either image to inspect the full-resolution capture.

[![Paired light-mode note-editor UI states: code blocks, language selection, copied feedback, read-only and options sheets, conflict draft and insert-block panel](website/assets/ui/editor-code-states.webp)](website/assets/ui/editor-code-states.webp)

*Code-block editor verification: nine paired screen states, including language selection, copy feedback, read-only and disabled options.*

[![Paired dark-mode notes app UI states: home, note options, rename and description dialogs, failure, move destination, collection and editor options](website/assets/ui/dark-mode-states.webp)](website/assets/ui/dark-mode-states.webp)

*Dark-mode verification: eight paired states across home, folders, dialogs, movement and editor actions.*

Visual comparisons are review evidence, not a substitute for structural assertions, executed tests, or recorded approval. Explore the [demo UI verification workflow](https://github.com/hwdavr/mobile-harness-demo-app#ui-from-intent-to-verified-screens) and [documentation gallery](https://hwdavr.github.io/mobile-harness-engineering/quality-gates/#ui-verification-gallery).

### Preventing code duplication

The [tool integration guide](harness/tools/harness-tools.md) describes complementary checks:

- **Graphify** helps discover reusable functions, components, callers, and dependencies before implementation.
  Graph results are checked against source; source search is the fallback.
- **jscpd** detects newly introduced code clones against a baseline when the corresponding gate is configured.
  It also provides duplication reports and optional cross-platform comparisons.

Both tools depend on the consuming project's configuration and available tooling.

## Post-merge feature acceptance

Development verification and feature acceptance serve different purposes. The
[feature acceptance workflow](.agents/workflows/feature-acceptance.md) verifies an installed QA build of the
merged change, rather than assuming that development-time checks cover every user journey.

1. Confirm the build identity and prepare an isolated QA environment.
2. Design and approve planned acceptance cases using [test design](.agents/skills/test-design/SKILL.md).
3. Execute the plan on the installed app and collect evidence and replays using [exploratory QA](.agents/skills/exploratory-qa/SKILL.md)
   and [agent-device](https://github.com/callstack/agent-device).
4. Explore additional risk areas within a bounded budget, keeping exploratory findings separate from planned results.
5. Consolidate the verdict and clean up the test environment.

[HarnessLens](https://github.com/hwdavr/HarnessLens) can provide internal runtime state and analytics evidence alongside
black-box UI testing. WireMock integration allows configured QA sessions to exercise difficult API response scenarios.

Confirmed defects feed back into bug fixing and regression verification. Release sign-off remains a human decision.

## Continuous improvement and evaluations

The harness is designed to improve as engineering failures are discovered, not simply accumulate more prompts.

```mermaid
flowchart LR
    A["Observed failure"] --> B["Root-cause analysis"]
    B --> C["Improve rule, gate, or workflow"]
    C --> D["Regression / contract test"]
    D --> E["Evaluate improvement"]
    E --> F["Share updated harness"]
    F --> A
```

The [harness retrospective skill](.agents/skills/harness-retrospective/SKILL.md) guides these improvements.
Contract tests check the executable harness itself; [behavioral evaluations](harness/evals/README.md) assess
whether real agent sessions follow required workflows, load the appropriate context, respect approval boundaries,
and record verified outcomes. Boundary and retention evals help identify regressions or rules that may no longer
be necessary after an agent or model upgrade.

Real engineering examples from the demo:

- [Preventing duplicated code](https://github.com/hwdavr/mobile-harness-demo-app/blob/main/docs/changes/harness-retro-2026-12-12-jscpd-gate/retrospective.md):
  a trial identified five renamed clones in uncommitted Android changes, motivating a baseline-aware new-clone gate.
- [Stage progress from recorded gate receipts](https://github.com/hwdavr/mobile-harness-demo-app/blob/main/docs/changes/harness-retro-2026-11-30-stage-receipts/retrospective.md):
  replace manually maintained progress with evidence-derived status.

These are documented engineering incidents, not controlled comparative benchmarks. The value of the harness should
be evaluated using functional correctness, defects, human intervention, delivery time, and execution cost.

## Getting started

### Try the working demo

```sh
git clone --recurse-submodules https://github.com/hwdavr/mobile-harness-demo-app.git
cd mobile-harness-demo-app
```

See the prerequisites and local configuration in the [demo quick start](https://github.com/hwdavr/mobile-harness-demo-app#quick-start).
Use the demo clone command above. Start your coding agent from the consuming project root.

### Start a new project

Clone the shared framework and create a new project:

```sh
git clone https://github.com/hwdavr/mobile-harness-engineering.git
cd mobile-harness-engineering

python3 harness/scripts/init-project.py --output ../acme-tasks --name "Acme Tasks" \
  --android-package com.acme.tasks --ios-target AcmeTasks
```

Then follow **Finish the setup** in the new project's `README.md`. The initializer creates a separate project
with the shared harness submodule, project-specific configuration and starter documentation; it does not copy
the notes application's source code.

### Add it to an existing project

From your consuming project's Git repository root:

```sh
git submodule add https://github.com/hwdavr/mobile-harness-engineering.git harness-core
python3 harness-core/harness/scripts/link-project.py
```

The script links `harness/`, `.agents/`, and the apps' harness scripts to the submodule. It never replaces real
files: if existing paths conflict, it lists them and changes no links. Review those conflicts and adapt your
project-owned agent indexes, app configuration, and supported client hook settings to your repository.

Use the [demo project](https://github.com/hwdavr/mobile-harness-demo-app#use-it-in-your-own-project) as the
integration reference. The setup is designed for Android and iOS together; single-platform setup has not been
validated in the reference documentation.

## Repository layout

| Path | Contents |
|---|---|
| `harness-core/` (in consuming projects) | Pinned shared harness submodule |
| `harness/`, `.agents/` | Common scripts, templates, rules, skills and workflows |
| `platforms/android/`, `platforms/ios/` | Platform rules, skills and checks, linked into each app |
| `platforms/*/harness/app.json` | Example values only; each app keeps its own `harness/app.json` |
| `harness/evals/` | Behavioral evaluation definitions and runner documentation |
| `harness/tools/` | Optional integration registry and setup guides |

## Change the harness

Work on a branch here and open a pull request. Each project stays on its recorded version until it moves its submodule
to a newer one. Keep project names, routes and product rules out of this repository.

Scripts find the project through the links, so run them from the consuming project (`bash harness/scripts/...`),
not from `harness-core/`.

The framework does not replace engineering judgment or guarantee defect-free software. Verification depends on the
quality of the requirements, tests, policies, available environments, and project-specific configuration.

**Explore the [reference Android and iOS application](https://github.com/hwdavr/mobile-harness-demo-app) to see how
the framework is applied to real features.**

## License

Unless otherwise noted, this framework is licensed under the [Apache License, Version 2.0](LICENSE)
(SPDX: `Apache-2.0`). Existing third-party license notices and terms remain applicable. The
separately maintained demo application and other linked repositories are governed by their own
license terms.
