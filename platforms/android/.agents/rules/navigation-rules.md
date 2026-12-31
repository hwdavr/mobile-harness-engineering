# Navigation Rules — Android

Follow common NAV. Define typed serializable routes (String, Int, Boolean, Long/IDs); optional args use
defaults in nav graph and required args are non-nullable.
- Back stack: `popUpTo(LoginRoute) { inclusive = true }` after login; `launchSingleTop` for tab switch.
- ViewModel Channel/SharedFlow effects collected in Screen (LaunchedEffect); consume by typed navigation
  action.
- Define deep links beside route; validate inputs and exercise them on the selected runtime:

```bash
adb shell am start -W -a android.intent.action.VIEW -d "<deeplink>"
```
