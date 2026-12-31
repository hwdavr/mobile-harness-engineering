# Navigation Rules — iOS

Follow common NAV. Enum routes with Hashable simple arguments (String, Int, UUID/IDs); optional args
default at destination. Register `.navigationDestination(for:)` on NavigationStack/NavigationSplitView.
- Clear login path after auth; separate per-tab paths. Emit ViewModel closure/async stream or owned
  navigation state, not persistent destination flags.
- Declare/validate deep links in destination handler; test them with:

```bash
xcrun simctl openurl <selected-device> "<deeplink>"
```
