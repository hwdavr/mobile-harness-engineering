# Cross-platform sliced plan validation

## Diagnosis

Classification `HARNESS_ENVIRONMENT`. The onboarding and authentication feature has a shared Android and iOS sliced plan. The iOS analysis received the Android `AccountJourneyTest.kt` production journey and planned acceptance paths because the shared validators applied both platforms to the same target fields and table. The targeted cross-platform fixture failed before the repair with `TC-US-1-01 is declared more than once in test-plan.md` when the two platform tables referenced the same scenario ID.

A shared sliced plan must validate the selected platform's planned targets and runtime evidence. Missing declarations and evidence for that platform fail the gate. Existing unqualified plans retain their current validation contract.

## Repair

- The journey, acceptance traceability, and platform evidence gates select the platform-qualified sections and per-platform source targets. They support the existing unqualified format for single-platform plans.
- Specify/plan consistency verifies the shared acceptance IDs, story assignments, criteria, and journey boundaries across the two qualified platform sections. The sliced test-plan and platform matrix templates describe the optional format.
- The onboarding and authentication draft adopts these platform sections and per-platform targets. Both analysis logs show two production journeys, 49 acceptance tests, and 16 visual states validated.

## Verification

- `bash harness/scripts/tests/cross-platform-sliced-planning-contract-test.sh` passes both platforms' journey planning, acceptance planning and runtime evidence cases. It rejects missing platform-specific acceptance, journey and boundary declarations and rejects substituting Android runtime evidence for iOS evidence.
- The spec-plan consistency and plan-template contracts passed. The consistency fixture also verifies that changing a test ID only on iOS fails. The existing Android and iOS journey, acceptance traceability, and platform evidence contracts all passed.
- Android and iOS `check-stage-artifacts.sh ... harness-planning analyze` both passed on the onboarding draft. Plan approval and on-device app verification remain future stages.
