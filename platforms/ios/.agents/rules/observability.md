# Runtime Observability Rules — iOS

Follow common OBS. Use `os.Logger` with subsystem `Bundle.main.bundleIdentifier` and stable
App/Network/Database or project categories. Map notice/warning to recoverable anomalies, fault to
unrecoverable system failures. Never log private values. Use `runtime-debugging` for Console and SwiftData
troubleshooting.
