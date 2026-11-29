# Implementation-plan fragment — Platform-bound change

Add to `implementation-plan.md` when the change crosses an Android or iOS device/platform boundary (runtime, device, model, locale, permission, or system service), before `## Test Strategy`.

## Platform Capability & Environment Contract

Declare, per affected platform, whether the change crosses a device/platform boundary (runtime, device, model,
locale, permission, or system service). When it does, link `platform-capability-matrix.md`; the
real instrumented boundary tests are planned in `test-plan.md`, and missing platform resources
fail loudly. The sliced lane mirrors this declaration in `feature_list.json` `platform_validation`.

- **Platform-bound**: No — <reason> / Yes — see `platform-capability-matrix.md`

