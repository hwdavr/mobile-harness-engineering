# Home font export retrospective

## Incident

The Home UX design export reported font-provider DNS failures under restricted network access. The initial assessment incorrectly treated that as proof that the target frame could not be exported faithfully. `.scratch/2026-12-02-home-content/summary.md` records that Inter was bundled and the target used Inter. A network-authorized strict export subsequently succeeded; `design/home-before-strict.log` records `Target: node 0:4564`.

## Classification and cause

`MODEL_OR_PLATFORM_CAPABILITY`: the initial failure was restricted network access compounded by an incorrect assessment of its effect on the target. It was not evidence that the Home frame lacked its required font. Document-wide Roboto substitution remains distinct from the successful strict target export.

## Handoff

When an export reports provider failures, inspect target font availability and retry the target with strict font policy and authorized network access before concluding it is blocked. Do not treat an unverified export as passing. No harness invariant or code change is claimed for this incident.

Separate follow-up: the Home candidate has 145 informational lint findings and the UX mechanical gates passed despite the adapter's no-new-findings requirement. This potential harness evidence gap requires its own reproduction and diagnosis; the UX stage remains incomplete.

## Verification and remaining risk

The strict target export exited 0 according to the feature summary and retained log. No application source changed. App build and runtime checks are not relevant to this retrospective. Document-wide Roboto substitution and candidate design lint remain unresolved.
