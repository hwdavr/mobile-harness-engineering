---
title: Android and iOS mobile harness reference implementation
description: Explore the native notes demo that uses Mobile Harness Engineering, with Kotlin and Jetpack Compose, Swift and SwiftUI, and documented verification evidence.
---

# Android and iOS mobile harness reference implementation

The [Mobile Harness Demo App](https://github.com/hwdavr/mobile-harness-demo-app) is a native notes application reference that consumes the shared framework as its `harness-core` Git submodule.

| Repository | What it contains |
| --- | --- |
| [mobile-harness-demo-app](https://github.com/hwdavr/mobile-harness-demo-app) | Shared requirements, designs, contracts, scenarios and delivery records. |
| [NoteEditorAndroid](https://github.com/hwdavr/NoteEditorAndroid) | Android implementation with Kotlin and Jetpack Compose. |
| [NoteEditorIOS](https://github.com/hwdavr/NoteEditorIOS) | iOS implementation with Swift and SwiftUI. |

## What to inspect

- The demo's [UI design and verification examples](https://github.com/hwdavr/mobile-harness-demo-app#ui-from-intent-to-verified-screens) show how approved screen states and rendered results are compared.
- The [quality gates](https://github.com/hwdavr/mobile-harness-demo-app#what-keeps-the-code-correct) section explains executable verification and agent constraints.
- The demo's [new-project setup](https://github.com/hwdavr/mobile-harness-demo-app#use-it-in-your-own-project) provides the integration context.
- [HarnessLens](https://github.com/hwdavr/HarnessLens) is a related runtime evidence tool.

The demo is a concrete engineering example. It does not establish that the approach removes all manual testing or guarantees correctness in every app. Start with the [installation guide](getting-started.md), then explore [quality gates](quality-gates.md) and [evaluations](evaluations.md).
