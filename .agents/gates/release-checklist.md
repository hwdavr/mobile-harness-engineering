# Release Checklist

## Purpose
Final checklist before declaring a feature or bug fix ready for production.

---

## Backward Compatibility

- [ ] Old app versions still work with the new backend response (if API changed)
- [ ] Old backend responses still work with the new app code (if API changed)
- [ ] No DTO fields assumed non-null that might be missing from older server versions
- [ ] Local database schema migration added if the schema changed (Android Room / iOS SwiftData)

---

## Feature Flag

- [ ] Feature flag required: yes / no
- If yes:
  - [ ] Flag is defined and tested in both on and off states
  - [ ] Flag name follows existing convention

---

## Force Update

- [ ] Force update required: yes / no / unknown
- If yes:
  - [ ] Backend team notified
  - [ ] Min version enforcement planned

---

## Staged Rollout

- [ ] Staged rollout required: yes / no
- If yes:
  - [ ] Rollout percentage defined
  - [ ] Monitoring period defined

---

## Backend Deployment Dependency

- [ ] This change depends on a backend deployment: yes / no
- If yes:
  - [ ] Backend is deployed and stable before mobile release
  - [ ] Rollback plan defined if backend reverts

---

## Monitoring

- [ ] Error rate monitoring in place for affected API endpoints
- [ ] Crash monitoring configured
- [ ] Analytics events firing correctly (verify in staging/debug)

---

## Final Build Verification

- [ ] Release scope states which platforms ship (Android, iOS, or both)
- [ ] Each shipping app's release build passes (commands in its `AGENTS.md`)
- [ ] Each shipping app's release settings match the approved list: `python3 harness/scripts/check-release-config.py --platform <android|ios>`
- [ ] No secret in the full history: `python3 harness/scripts/check-secrets.py --history`
- [ ] No blocking vulnerability in each shipping app: `python3 harness/scripts/check-dependencies.py --platform <android|ios>`
- [ ] All tests pass on each shipping app
- [ ] Coverage thresholds met
- [ ] No regressions in existing test suite
