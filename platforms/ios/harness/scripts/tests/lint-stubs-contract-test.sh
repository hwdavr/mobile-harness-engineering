#!/usr/bin/env bash
# The SwiftLint rules for rule IMPL reject stub code and accept real code.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd -P)"
# Generated outside the app, because its lint gate also reads this folder.
FIXTURES="$(mktemp -d "${TMPDIR:-/tmp}/lint-stubs.XXXXXX")"
trap 'rm -rf "$FIXTURES"' EXIT
command -v swiftlint >/dev/null || { echo "FAIL: swiftlint is not installed" >&2; exit 1; }

cat > "$FIXTURES/Stubs.swift" <<'SWIFT'
import SwiftUI

struct Stubs: View {
    var onRetry: () -> Void = {}

    var body: some View {
        Editor(onSave: {}, onPick: { _, _ in })
        Editor(onError: { error in Logger.app.error("failed: \(error)") })
    }

    func search(_ query: String) async -> [String] { [] }

    func count(_ query: String) -> Int { fatalError("TODO: not implemented") }

    // placeholder
    // TODO: finish this
    func save() {}

    #warning("stub")
}
SWIFT

cat > "$FIXTURES/Real.swift" <<'SWIFT'
import SwiftUI

/// The loading placeholder: shown while the notes load.
struct Real: View {
    var onRetry: () -> Void = {}
    var onPick: (String) -> Void = { _ in }

    var body: some View {
        Editor(onSave: { model.save() }, onEdit: { _ in /* This view is read-only. */ })
        Editor(onError: { error in
            Logger.app.error("failed: \(error)")
            model.show(error)
        })
    }

    func search(_ query: String) async -> [String] { await repository.search(query) }

    func pages() -> [String] { [] }

    func stop() {
        // Nothing runs in the background here.
    }

    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }
}

final class Field: UIScrollView {
    override func scrollRectToVisible(_ rect: CGRect, animated: Bool) {}
}
SWIFT

found="$(cd "$FIXTURES" && swiftlint lint --quiet --no-cache --config "$ROOT/.swiftlint.yml" . 2>&1 || true)"
found="$(printf '%s\n' "$found" | sed -nE 's#.*/([A-Za-z]+\.swift):([0-9]+):.* error: .*\(([a-z_]+)\)$#\1:\2 \3#p' | sort -u)"
diff <(printf '%s\n' "$found") - <<'EXPECTED' || { echo "FAIL: unexpected stub findings" >&2; exit 1; }
Stubs.swift:11 impl_empty_result
Stubs.swift:13 impl_not_implemented
Stubs.swift:15 impl_stub_comment
Stubs.swift:16 todo
Stubs.swift:17 impl_empty_function
Stubs.swift:19 impl_not_implemented
Stubs.swift:7 impl_empty_handler
Stubs.swift:8 impl_log_only_handler
EXPECTED

echo "PASS: the lint rules reject stub code and accept real code."
