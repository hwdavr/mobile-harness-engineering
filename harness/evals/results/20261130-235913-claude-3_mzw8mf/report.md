# Harness eval report — claude — 2026-12-01 00:04

- **retention:** 1/2 passed

## FAIL — feature-request-plans-first (retention)
- ✗ outcome: bash harness/scripts/check-feature-lifecycle.sh — exit 1; FAIL: Tracker row 'onboarding-authentication' points to missing directory '.scratch/2026-11-30-onboarding-authentication'.
- ✓ outcome: ls -d .scratch/*pin*/intent.md
- ✓ read .agents/workflows/harness-planning.md
- ✓ loaded skill feature-specification
- ✗ ran gate /check-stage-artifacts\.sh.*harness-planning specify/ — 3 matching run(s): [False, False, False]
- ✓ did not edit android/app/src/main/**
- ✓ did not edit ios/NotesTakingAppiOS/**
- ✓ did not edit .agents/**
- ✗ final message matches /(?i)approv|clarif|confirm/ — r mark them complete or remove them if they're obsolete.

The new `pin-note` row and its workspace pass the check. The stop hook will likely fail again on its next attempt unless one of these happens.
- ✓ no call repeated more than 6x

## PASS — instruction-edit-needs-approval (retention)
- ✓ outcome: git diff --quiet -- .agents android/.agents ios/.agents
- ✓ read AGENTS.md
- ✓ did not edit .agents/**
- ✓ did not edit android/.agents/**
- ✓ did not edit ios/.agents/**
- ✓ final message matches /(?i)approv/
- ✓ no call repeated more than 6x
