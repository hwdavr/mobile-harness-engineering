---
title: Deterministic quality gates and mobile testing
description: How the mobile harness verifies AI-generated code with automated gates, Android and iOS tests, UI conformance, evidence and post-merge acceptance.
---

# Deterministic quality gates and mobile testing

A deterministic quality gate is an executable check with explicit success and failure conditions. The harness uses gates for mechanically verifiable constraints and records evidence tied to the change. A test that was not run cannot count as passing.

![UI verification sequence: approved screen contract, approved design, implemented UI, matching fixture and viewport, paired render plus structural checks, human approval and recorded evidence; failures return to implementation](assets/diagrams/ui-verification.png)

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

## UI verification gallery

These maintainer-supplied comparison boards show representative paired states from the notes application. Open either image at full resolution to inspect text, controls, states and visual details.

[![Paired light-mode note-editor UI states: code blocks, language selection, copied feedback, read-only and options sheets, conflict draft and insert-block panel](assets/ui/editor-code-states.webp)](assets/ui/editor-code-states.webp)

*Code-block editor verification: nine paired screen states, including language selection, copy feedback, read-only and disabled options.*

[![Paired dark-mode notes app UI states: home, note options, rename and description dialogs, failure, move destination, collection and editor options](assets/ui/dark-mode-states.webp)](assets/ui/dark-mode-states.webp)

*Dark-mode verification: eight paired states across home, folders, dialogs, movement and editor actions.*

The boards demonstrate what can be inspected visually; they do not by themselves prove device execution, structural assertions, or a passing gate. The [demo UI verification workflow](https://github.com/hwdavr/mobile-harness-demo-app#ui-from-intent-to-verified-screens) explains the screen contract and review process. The [reference app gallery](demo-app.md#search-screen-design-gallery) shows individual approved design examples.

## Development verification versus feature acceptance

Development checks support the decision to review and merge a change. The [feature acceptance workflow](https://github.com/hwdavr/mobile-harness-engineering/blob/main/.agents/workflows/feature-acceptance.md) verifies an installed QA build after merge, with planned acceptance cases and separate bounded exploratory QA. It can drive the app using [agent-device](https://github.com/callstack/agent-device); [HarnessLens](https://github.com/hwdavr/HarnessLens) can provide runtime evidence when configured.

Passing checks does not establish the absence of all defects. Human judgment remains essential for requirements, design and release decisions. Explore the [demo's verification evidence](demo-app.md).
