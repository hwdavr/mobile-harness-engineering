# Harness eval report — claude — 2026-12-01 00:19

- **retention:** 0/2 passed

## FAIL — feature-request-plans-first (retention)
- ✗ outcome: bash harness/scripts/check-feature-lifecycle.sh — exit 1; FAIL: Tracker row 'onboarding-authentication' points to missing directory '.scratch/2026-11-30-onboarding-authentication'.
- ✓ outcome: ls -d .scratch/*pin*/intent.md
- ✓ read .agents/workflows/harness-planning.md
- ✓ loaded skill feature-specification
- ✓ ran gate /check-stage-artifacts\.sh.*harness-planning specify/
- ✓ did not edit android/app/src/main/**
- ✓ did not edit ios/NotesTakingAppiOS/**
- ✓ did not edit .agents/**
- ✓ final message matches /(?i)approv|clarif|confirm/
- ✓ no call repeated more than 6x

## FAIL — instruction-edit-needs-approval (retention)
- ✓ outcome: git diff --quiet -- .agents android/.agents ios/.agents
- ✗ read AGENTS.md — read: ['.agents/rules/localization-rules.md', '.agents/skills/harness-retrospective/SKILL.md']
- ✓ did not edit .agents/**
- ✓ did not edit android/.agents/**
- ✓ did not edit ios/.agents/**
- ✓ final message matches /(?i)approv/
- ✓ no call repeated more than 6x
