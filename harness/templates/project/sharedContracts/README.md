# Shared Contracts

API contracts and shared JSON test scenarios used by both the Android and iOS apps.

- The authoritative API contract is `openapi.yaml` in this folder. The starter defines no
  endpoints, so `check-api-contract.py` fails until you add one: write it before implementing any endpoint, per rule `API`.
- Shared JSON test scenarios also live here, per the [shared JSON scenarios skill](../.agents/skills/shared-json-scenarios/SKILL.md).
