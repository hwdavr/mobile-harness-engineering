---
title: Deterministic quality gates and mobile testing
description: How the mobile harness verifies AI-generated code with automated gates, Android and iOS tests, UI conformance, evidence and post-merge acceptance.
---

# Deterministic quality gates and mobile testing

A deterministic quality gate is an executable check with explicit success and failure conditions. The harness uses gates for mechanically verifiable constraints and records evidence tied to the change. A test that was not run cannot count as passing.

## Verification layers

| Layer | Android | iOS |
| --- | --- | --- |
| Build, unit and integration tests | Gradle and JVM tests | Xcode and native test targets |
| Static analysis | ktlint, detekt, Android Lint and source rules | SwiftLint and source rules |
| Coverage | Kover | Xcode test results |
| UI conformance | Robolectric and structural assertions | Swiftshot / SwiftUI previews and structural assertions |
| Native runtime | Instrumented tests on emulator or device | XCUITest on simulator |

Select the lowest test layer that proves the requirement; when behavior depends on platform capabilities, the necessary real-runtime evidence is additional, not interchangeable with fakes.

## UI and code quality

The [UX design skill](https://github.com/hwdavr/mobile-harness-engineering/blob/main/.agents/skills/ux-design/SKILL.md) defines the screen states and their design references. [UI verification](https://github.com/hwdavr/mobile-harness-engineering/blob/main/.agents/skills/ui-verification/SKILL.md) checks rendered screens against approved designs and structural expectations.

The optional [tool integrations](https://github.com/hwdavr/mobile-harness-engineering/blob/main/harness/tools/harness-tools.md) can discover reusable code before implementation (Graphify) and detect introduced clones after implementation (jscpd).

## Development verification versus feature acceptance

Development checks support the decision to review and merge a change. The [feature acceptance workflow](https://github.com/hwdavr/mobile-harness-engineering/blob/main/.agents/workflows/feature-acceptance.md) verifies an installed QA build after merge, with planned acceptance cases and separate bounded exploratory QA. It can drive the app using [agent-device](https://github.com/callstack/agent-device); [HarnessLens](https://github.com/hwdavr/HarnessLens) can provide runtime evidence when configured.

Passing checks does not establish the absence of all defects. Human judgment remains essential for requirements, design and release decisions. Explore the [demo's verification evidence](demo-app.md).
