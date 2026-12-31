---
trigger: always_on
---

# Testing Strategy Rules — Android

Follow common TEST; off-device means JVM.

| Layer | Location and framework |
|---|---|
| Unit | `app/src/test/`, BaseViewModelTest for ViewModel tests, `*Test.kt` |
| Integration | `app/src/test/`, BaseViewModelIntegrationTest for ViewModel integration, `*IntegrationTest.kt` |
| Shipped app/network boundary | `app/src/androidTest/`, real app and Retrofit/OkHttp with deterministic loopback |
| On-device UI | `app/src/androidTest/`, instrumented runner and Compose |

No Android test classes merely for ephemeral exploratory QA. Compose screens and components are excluded from
coverage. Repeat `--min-file` for each new ViewModel or use case:

```bash
./gradlew :app:koverXmlReportDebug
bash harness/scripts/check-coverage.sh app/build/reports/kover/reportDebug.xml --min-file <path>=90
```
