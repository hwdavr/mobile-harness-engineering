# Product Requirements

Living capability requirements shared by the Android and iOS apps. One file per delivered
capability, named `<capability-id>.md`.

- A capability file is created by `harness/scripts/archive-change.py` from a change's
  `specs/<capability>.md` delta when the change is delivered. Do not hand-write planned behavior here.
- Each capability must be listed in the [product index](../product.md).
- Format: [capability-spec-template](../../../harness/templates/capability-spec-template.md).
- Process: [product-docs-start](../../../.agents/skills/product-docs-start/SKILL.md) and [product-docs-close](../../../.agents/skills/product-docs-close/SKILL.md) skills.
