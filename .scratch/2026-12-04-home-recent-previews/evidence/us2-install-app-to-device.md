# US-2 Install Evidence — 2026-12-05

The final verified Home build was installed and launched on both approved runtimes after the US-2 platform commits. Both commands exited 0.

## Android

- Device: `emulator-5554`, API 33.
- Install: `adb -s emulator-5554 install -r android/app/build/outputs/apk/debug/app-debug.apk` — exit 0 (`Success`).
- Launch: `adb -s emulator-5554 shell am start -n com.example.notesapp/.MainActivity` — exit 0.

## iOS

- Device: simulator `D3D6FFF4-004C-4541-BB09-1391776102CB`, iOS 26.5.
- Install: `xcrun simctl install D3D6FFF4-004C-4541-BB09-1391776102CB ios/Build/Build/Products/Debug-iphonesimulator/NotesTakingAppiOS.app` — exit 0.
- Launch: `xcrun simctl launch D3D6FFF4-004C-4541-BB09-1391776102CB com.example.notesapp` — exit 0; process launched.

The first default-permission device queries could not reach ADB/CoreSimulator services. Retrying with the already-authorized host access succeeded; the failures did not change app files or device state.
