# iOS Security Code Rules

iOS mechanics for rule `SEC`. Read its common contract first; this file adds only what is specific to iOS.

- **Input and IPC**: treat custom URL schemes, Universal Links, pasteboard data, external files and URLs, and route
  arguments as untrusted input. A privileged URL action needs active user confirmation or session re-authentication.
  Keep App Group, Keychain access-group and shared-container entitlements minimal.
- **Storage**: keep secrets in an untracked `.xcconfig` mapped through `Info.plist`. Tokens and highly sensitive data
  go in the Keychain with a suitable accessibility attribute, such as
  `kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly`. Also check App Switcher previews and sharing extensions for
  disclosure.
- **Transport**: satisfy App Transport Security (ATS); never set `NSAllowsArbitraryLoads = true`. Only UI tests may use
  cleartext, behind the `-UITesting` gate and to `127.0.0.1` or `[::1]`; a missing or invalid URL falls back to an
  unreachable loopback address.
- **WKWebView**: for untrusted or inline content keep `allowsContentJavaScript = false`, unless documented as required
  and with a non-persistent data store. Never set `allowFileAccessFromFileURLs` or
  `allowUniversalAccessFromFileURLs`. Restrict navigation through `WKNavigationDelegate`, and pass no untrusted content
  to `evaluateJavaScript` or `innerHTML`.
- **Release**: audit Swift packages, entitlements and the actual release configuration.

## Gates

The full-source bundle includes `check-ai-security-rules.sh` and its negative contract test. After a
change to the Xcode project, an xcconfig, `Info.plist` or entitlements, compare the release settings with
the approved baseline in `harness/release-config.json`:

```bash
python3 ../harness/scripts/check-release-config.py --platform ios
```

After a dependency change:

```bash
python3 ../harness/scripts/check-dependencies.py --platform ios
```

Before a push:

```bash
python3 ../harness/scripts/check-secrets.py
```

Also run SwiftLint, the build and the applicable tests. WKWebView, URL handling, Keychain access and
permission or security state need a real UI or runtime boundary test.