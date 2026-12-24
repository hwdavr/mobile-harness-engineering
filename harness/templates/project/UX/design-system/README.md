# {{PRODUCT}} Design System (Android & iOS)

**Status**: Starter — fill in the four layers before the first UI change
**Applies to**: Requirements, UX design, mockups, Compose and SwiftUI implementation, UI tests, visual verification, and review

---

## Purpose And Authority

These documents are the shared visual source of truth for the Android app (`android/`)
and the iOS app (`ios/`). One product, one visual language: both apps use the same
semantic tokens, typography roles, spacing scale, and component contracts, rendered with each
platform's native mechanisms.

Precedence for UI decisions:

1. Explicit user direction for the active task.
2. User-provided design or screenshot for the active task.
3. This project-wide design system (all four layers below).
4. Feature-local `design.md` decisions that extend, but do not silently contradict, it.
5. Platform defaults (Material 3 on Android, Human Interface Guidelines on iOS).

If a feature needs a new token or intentionally changes an existing pattern, document the exception in
its `design.md`, obtain user approval, and update the layer file that owns the rule and each affected app's token source in the
same delivered change. Never silently invent colors, typography, shapes, or component behavior in a
generated mockup.

## The Four Layers

Read this file first, then the layers the task touches. A UI change reads layers 1, 2 and 4 in full; one with
the keyboard or other system UI visible also reads layer 3.

| Layer | File | Holds |
|-------|------|-------|
| 1. Visual rules | [`visual-rules.md`](visual-rules.md) | Theme modes, colors, typography, spacing, shape, touch, bottom buttons, accessibility |
| 2. Components and page templates | [`components.md`](components.md) | Component registries for both apps, component contracts, page templates |
| 3. Static assets | [`assets/README.md`](assets/README.md) | Real captures of system UI, such as the software keyboard |
| 4. Business knowledge | [`business-knowledge.md`](business-knowledge.md) | Which pattern to use when, and what it must do in this product |

Each rule lives in exactly one layer; link to it instead of repeating it.

## Code Sources

| Concern | Android (`android/`) | iOS (`ios/`) |
|---------|----------------------------------------|----------------------------|
| Semantic colors | `<path>` | `<path>` |
| Theme wiring | `<path>` | `<path>` |
| Typography | `<path>` | `<path>` |
| Spacing and shapes | `<path>` | `<path>` |

The first UI slice on each platform creates these token sources from the tables in `visual-rules.md`. Once they
exist, code is the runtime source of truth and this design system is the design and workflow contract. If they
diverge, stop UI work, reconcile them explicitly, and update both rather than choosing one silently.

## Workflow Requirements

For every UI-affecting task:

1. Read this file and the layers the task touches before requirements/design work.
2. Inspect the relevant existing screens, components, and tokens on each affected platform.
3. Cite `UX/design-system/README.md` in the feature `design.md` and identify any approved exception.
4. Include the exact applicable tokens and component rules in every generated mockup prompt.
5. Before implementation, map the approved mockups back to semantic tokens and registered components.
6. During verification, run the `ui-verification` conformance review on each affected platform.
7. If code changes a reusable token or component contract, update its layer file in the same change.

## Mockup Prompt Baseline

Every AI-generated UI mockup prompt must include:

> Follow `UX/design-system/README.md` and its layer files as the visual source of truth. Reuse its exact semantic colors, typography, spacing, shapes, opacity, and component patterns. Do not invent a new accent palette, glassmorphism, gradients, or component family. Any feature-specific exception must be stated explicitly in the approved `design.md`.

## Design-System Verification Checklist

- [ ] Feature `design.md` links to `UX/design-system/README.md`.
- [ ] Mockups use exact design-system tokens with no unexplained colors.
- [ ] Each app uses the semantic tokens and its registered components instead of raw values or rebuilt equivalents.
- [ ] Light and Dark values exist for every reusable color token.
- [ ] Toolbars, overlays, sheets, typography, and spacing match the component contracts.
- [ ] Accessibility labels and test identifiers are specified and implemented on every affected platform.
- [ ] Keyboard-visible mockups use the real reference keyboard for the visual target device.
- [ ] Visual verification reports any approved exceptions and any unintended deviations.
