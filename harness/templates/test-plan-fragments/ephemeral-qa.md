# Test-plan fragment — Ephemeral exploration

Use it for `test-design` acceptance plans when `## Layer Selection` includes ephemeral exploration (a slice or bug fix writes ephemeral cases in its `summary.md`). Otherwise omit it; `Layer Selection` records why.

## Ephemeral Test Cases

Required when ephemeral exploration is included; otherwise record `Not applicable` with a
scope-specific reason. Use `exploratory-qa`/`agent-device` against the installed app. Keep
run artifacts under `.qa-artifacts/<run-id>/`; report the case outcomes and artifact links
in the change summary.

### Case overview

Keep descriptions concise in this table. Every listed ID must also have a detailed
execution procedure below; a table row alone does not define an executable case.

| ID | Requirement / question | Short description | Preconditions / temporary fixture | Expected result |
|---|---|---|---|---|
| QA-01 | <requirement or question> | <brief intent> | <starting screen, installed build/device, session-owned fixture> | <observable outcome> |
| QA-02 | <error/recovery requirement> | <brief failure/recovery intent> | <temporary error fixture and starting state> | <expected failure/recovery behavior> |

### QA-01 — Detailed execution steps

1. Start the session-owned WireMock fixture and establish the declared device-to-host route.
2. Open the actual app screen and verify the required starting state.
3. Select the mock target through the app's runtime routing control and verify its selected state.
4. Trigger the request through the real app UI; name the screen, control, or gesture.
5. Verify the fixture's distinct visible result and correlate the action with its WireMock request receipt.
6. Follow the planned restoration and cleanup procedure.

### QA-02 — Detailed execution steps

1. Prepare the declared error fixture and required app starting state.
2. Select the mock target and trigger the failing request through the real app UI.
3. Verify the expected UI/error/cache behavior and correlate the action with the error-response receipt.
4. Perform the recovery actions and verify their expected result.
5. Follow the planned restoration and cleanup procedure.

Replace these examples with concrete, ordered, numbered steps for every QA ID. Name each
screen/control/gesture and its observable checkpoint. For WireMock cases, explicitly cover
target selection, the shipped-client request trigger, the distinct UI result, and request
correlation. A routing selection or server receipt alone cannot prove the complete journey.

### Session cleanup

Declare the original routing/settings to restore, session-owned mappings to remove, and
reverse rules/server processes to remove or stop. Verify/export before cleanup and perform
cleanup even on failure. Record actual case outcomes, retries, evidence paths, and cleanup
results in the summary, keyed by QA ID. Do not put `Not run`, PASS/FAIL/INCONCLUSIVE result
rows, execution records, or collected evidence in this test plan. Ephemeral cases create no
permanent app test or CI requirement.

