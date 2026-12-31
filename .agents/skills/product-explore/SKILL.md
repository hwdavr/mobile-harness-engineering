---
name: product-explore
description: Explore a new product or fresh app, define product requirements and a roadmap, or revisit product scope, priorities and significant architecture decisions before delivery.
---

# Product Explore

Help the user decide what the product should achieve and what to deliver first. Exploration
precedes delivery and can end with an approved product specification or a discussion only.

## Start with evidence

1. Identify the consuming project root. If the user wants a separate product, use the current
   product as reference and establish the new product's destination before proposing any writes.
   Invoke [product-documentation](../product-documentation/SKILL.md) to read the relevant `docs/product/product.md` if present. Identify the approved
   decisions, roadmap, delivered capabilities and ongoing work relevant to the request. Read
   relevant living requirements, ADRs and pitfalls under `docs/knowledge/`, and inspect affected
   code and contracts before asking about existing behavior. For a new app, identify which of
   these sources exist and carry over only constraints that apply to the new product.
2. Load L1 for each applicable platform using the project rule registry. Load other rules as
   decisions reveal relevant boundaries, such as `SEC`, `API` or `NAV`. For greenfield work,
   establish only the architecture foundation the MVP needs: platforms, system and data
   boundaries, and critical service or platform dependencies. In an existing product, start from
   established decisions. Cite the rule or ADR when a request conflicts with it, explain the impact,
   and propose a change only with a concrete reason. Route any rule change for separate approval.

## Explore what matters

Reuse [Facts first and Ask in rounds](../harness-router/SKILL.md#clarify) at product scope.
Start with higher impact decisions such as whose problem to solve and the first release outcome.
Settle those before asking dependent questions. Offer a recommendation, plausible alternatives,
and the trade-offs. Challenge unsupported assumptions and surface missing requirements or sequencing risks.

Use the [product specification template](../../../harness/templates/product-spec-template.md) as
a coverage aid. Explore vision, objectives, users and pain points, key journeys, functional and
quality needs, MVP and exclusions, platforms, data and services, security, privacy, performance,
accessibility, architecture, priorities, dependencies, and release milestones as relevant. Keep
confirmed decisions, proposed assumptions, and unresolved questions explicit. Stop when the user
can review a coherent scope and roadmap. Carry forward nonblocking unknowns with the decision or
milestone they affect.

## Approve and hand off

- Present the proposed document or exact changes with decision rationale and remaining questions.
  After explicit approval, record it in `docs/product/product.md` using the product-documentation skill.
  Update only approved content. Preserve existing records and use the template's empty tracker
  and capability index for a new product. If `docs/product/requirements/README.md` is absent,
  initialize it with a short explanation of the delivered capability directory. Keep planned
  behavior in the roadmap and product scope.
  Run `python3 harness/scripts/check-product-docs.py` and `bash harness/scripts/check-feature-lifecycle.sh`
  after persistence. These check documentation structure and lifecycle consistency.
- During exploration, keep app code, capability requirements, architecture rules, workspaces,
  tracker statuses and delivery evidence outside the write scope. Keep the roadmap at outcome level.
- When the user selects an item for implementation, hand the approved spec, roadmap ID, outcome,
  platforms, dependencies and relevant ADRs to [harness-router](../harness-router/SKILL.md).
  The owning delivery workflow sets feature acceptance criteria, approvals and verification.
