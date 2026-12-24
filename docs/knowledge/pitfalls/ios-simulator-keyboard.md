# iOS simulator keyboard changes what typed UI tests do

**Symptom**: after `typeKey`, the editor shows the letter but Undo stays disabled and no edit is recorded
(`testHistoryToolsAndHardwareShortcutsAndReopen`, 2026-12-22).

**Cause**: a non-English keyboard (here `zh_Hans-Pinyin` on the `iPhone 16e` simulator) was active, so the letter was an
unfinished composition. The editor deliberately does not record uncommitted input-method text. It is not an app defect.

**Check first**: `textView.textInputMode?.primaryLanguage`, and the simulator's Settings → General → Keyboard → Keyboards.

**Source of the leak**: a Pinyin UI test switched keyboards and did not switch back. It was replaced on 2026-12-22 by a unit
test that calls `setMarkedText` on the real text view, so the simulator needs only English and Emoji keyboards.

**Avoid**: test input methods with `setMarkedText`, not by switching the simulator's keyboard. The `-AppleKeyboards` launch
argument does not override the simulator's keyboard.
