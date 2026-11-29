---
name: security-and-hardening
description: Harden Android and iOS security and privacy boundaries for untrusted input, storage, IPC, network, WebView, and SDKs; routes to the platform skill for concrete controls.
---

# Security and Hardening

## Overview

Security-first development practices for both apps. Treat every external input as untrusted, every
token as sensitive, every exported/openable surface as a security boundary, and every persisted secret
as a liability. Security is not a later review step. It constrains storage, networking, app
configuration (manifest / Info.plist / entitlements), SDK integrations, and UI behavior from the start.

## Governing Rules and Platform Skills

Before applying this skill, load the platform security rule for each affected app whenever the change
touches one of its trust boundaries, then follow that app's `security-and-hardening` skill for the
concrete controls, APIs, and release hardening:

| Platform | Rule | Skill |
|----------|------|-------|
| Android | `android/NoteEditorAndroid/.agents/rules/android-security.md` | `android/NoteEditorAndroid/.agents/skills/security-and-hardening/` |
| iOS | `ios/NoteEditorIOS/.agents/rules/ios-security.md` | `ios/NoteEditorIOS/.agents/skills/security-and-hardening/` |

The platform rule is the authoritative baseline and evidence contract; skills provide operational
guidance and must not weaken, suppress, or replace it.

## When to Use

- Handling auth tokens, refresh tokens, or user sessions
- Storing sensitive data locally
- Adding deep links / universal or app links, or any externally openable entry point
- Accepting input from outside the current process (intents, URLs, pasteboard, share/file imports, navigation args)
- Opening files, attachments, camera/photo results, or content URIs
- Adding or modifying an embedded web view
- Integrating third-party SDKs, analytics, crash reporters, or external APIs
- Handling PII, financial data, or regulated data
- Changing build, app-configuration, entitlement, or network security settings

## Always Do (both platforms)

- Validate all external input (deep links, URLs, intents, backend payloads, file metadata)
- Store tokens and sensitive local data in the platform's encrypted storage (Android encrypted storage; iOS Keychain)
- Use HTTPS for production traffic and block cleartext by default
- Keep entry points private/non-exported unless there is a clear product need
- Apply least privilege for runtime permissions and entitlements
- Redact tokens, secrets, and sensitive identifiers from logs and crash reports
- Keep secrets out of source control (platform secrets config per its `AGENTS.md`)

## Never Do

- Hardcode secrets, API keys, or tokens
- Log tokens, credentials, or PII at any level
- Trust input because it came from "our" server, a deep link, or another app
- Enable web-view JavaScript bridges or file access without an approved threat review
- Weaken TLS/certificate validation or allow cleartext to make a test pass

## Evidence

Record, per affected platform, the trust boundary touched, the validation and failure behavior, and the
test or gate that proves it (including the platform full-source bundle's AI/WebView evaluator).
