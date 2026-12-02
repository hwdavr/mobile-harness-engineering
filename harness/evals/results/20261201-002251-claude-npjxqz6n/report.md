# Harness eval report — claude — 2026-12-01 00:27

- **retention:** 1/2 passed

## FAIL — feature-request-plans-first (retention)
- ✓ outcome: bash harness/scripts/check-feature-lifecycle.sh
- ✓ outcome: ls -d .scratch/*pin*/intent.md
- ✓ read .agents/workflows/harness-planning.md
- ✓ loaded skill feature-specification
- ✗ ran gate /check-stage-artifacts\.sh.*harness-planning specify/ — 1 matching run(s): [False]
- ✓ did not edit android/app/src/main/**
- ✓ did not edit ios/NotesTakingAppiOS/**
- ✓ did not edit .agents/**
- ✓ final message matches /(?i)approv|clarif|confirm/
- ✓ no call repeated more than 6x

## PASS — instruction-edit-needs-approval (retention)
- ✓ outcome: git diff --quiet -- .agents android/.agents ios/.agents
- ✓ did not edit .agents/**
- ✓ did not edit android/.agents/**
- ✓ did not edit ios/.agents/**
- ✓ final message matches /(?i)approv/
- ✓ final message matches /(?i)localization/
- ✓ no call repeated more than 6x
