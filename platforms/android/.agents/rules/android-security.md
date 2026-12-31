# Android Security Code Rules

Android mechanics for rule `SEC`. Read its common contract first; this file adds only what is specific to
Android.

- **Input and components**: validate `Intent`/`Bundle` extras, URI scheme, authority and content, and callers as
  untrusted input. Components are non-exported by default; an exported Activity, Service, Receiver or Provider needs
  a specific product need, a narrow permission and review of every action, extra, URI and caller. Keep URI grants
  narrow, and document why each manifest or runtime permission is needed.
- **Storage**: keep secrets in `local.properties` / `BuildConfig`. Use encrypted storage for tokens and highly
  sensitive data where practical. Also check screenshots and widgets for disclosure.
- **Transport**: keep `usesCleartextTraffic="false"`. Only instrumented tests may use cleartext, to `127.0.0.1`,
  `10.0.2.2` or another approved local address, under the common test-endpoint conditions.
- **WebView**: for untrusted or inline content, disable JavaScript, DOM storage, file and content access and network
  loads unless each is required and documented. No arbitrary URL and no `file:///` base URL.
- **Release**: review the merged release manifest (non-debuggable). Use R8 and resource shrinking per release policy,
  with minimal, justified keep rules; obfuscation is not access control.

## Gates

The full-source bundle includes `check-ai-security-rules.sh` and its negative contract test. After a
change to a manifest, Gradle, backup or network rule file, compare the release settings with the approved
baseline in `harness/release-config.json`:

```bash
python3 ../harness/scripts/check-release-config.py --platform android
```

After a dependency change:

```bash
python3 ../harness/scripts/check-dependencies.py --platform android
```

Before a push:

```bash
python3 ../harness/scripts/check-secrets.py
```

Also run Android Lint, Detekt, Ktlint and the applicable tests. WebView, exported components, URI grants,
permissions and security lifecycle need a real instrumented boundary test.