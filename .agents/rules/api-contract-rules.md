# API Contract Rules

Apply when an endpoint, request/response field or error format changes. `sharedContracts/openapi.yaml` is
authoritative: define/update the endpoint before implementing; DTOs must match it, not inferred behavior.

## Compatibility and rollout

Classify explicitly before implementation: backward compatible (new endpoint/optional field/looser
validation), compatible but risky (new non-null field with default, new enum, nullable-to-optional), or
breaking (remove/rename/type/auth/enum removal). Escalate breaking changes; confirm backend and client
rollout order.
- Optional fields decode nullable with safe, requirement-backed defaults. Confirm required/new/removed
  fields across deployed versions; tolerate missing legacy values when necessary.
- A rename is add + remove; type change is breaking and needs explicit conversion/fallback.
- Unknown enum values map to a domain UNKNOWN/fallback; never crash on unrecognized strings.
- Changed errors map in repository to domain failures before presentation.
- State force update required: Yes/No/Unknown and reason (old client breakage, auth change, critical
  security patch).

## Evidence

Run `check-api-contract.py` for affected platforms; mismatches/unresolved calls are nonpassing. Review
reported risks; source agreement does not prove backend behavior or compatibility. Use TEST Shared JSON
Scenarios and RUNTIME-EVIDENCE for shipped-client requests/decoded behavior; no inline API mock bodies.
