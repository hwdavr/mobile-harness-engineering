#!/usr/bin/env python3
"""Shared UI states remain checked on each platform, with platform-specific keyboards."""
import os
import importlib.util
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(os.path.abspath(__file__)).parents[1] / "check-ui-contract.py"
spec = importlib.util.spec_from_file_location("ui_contract", SCRIPT)
ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)


class SharedStatesTest(unittest.TestCase):
    def test_shared_and_platform_states_are_selected_and_validated(self):
        with tempfile.TemporaryDirectory() as directory:
            contract = Path(directory) / "UI_contract.md"
            columns = ["Platform", *ui.STATE_COLUMNS]
            def row(platform, state, controls, regions):
                return [platform, "Editor", state, "Pending", "Pending", "Pending", "Pending",
                        "390x844", regions, controls, "Pending", "fixture-" + state, "UI-01"]
            states = [row("both", "ready", "editable body; bottom toolbar", "primary-content"),
                      row("android", "android-ime", "editable body", "system-ime"),
                      row("ios", "ios-ime", "editable body", "system-ime")]
            ime_columns = ["Platform", *ui.IME_COLUMNS]
            ime = [[platform, "Editor", "editor_body", "390x844", "ready", state, "ready",
                    "resize", "screen-toolbar-dismissed", "editor_body"]
                   for platform, state in [("android", "android-ime"), ("ios", "ios-ime")]]
            def markdown(rows):
                return "\n".join("| " + " | ".join(row) + " |" for row in rows)
            contract.write_text("## Screen States\n" + markdown([columns, *states]) +
                                "\n## IME State Coverage\n" + markdown([ime_columns, *ime]) + "\n")
            for platform, expected in [("android", "android-ime"), ("ios", "ios-ime")]:
                ui.PLATFORM = platform
                selected = ui.table(contract, "Screen States", ui.STATE_COLUMNS, platform_column=True)
                self.assertEqual([r["State ID"] for r in selected], ["ready", expected])
                self.assertEqual(ui.ime_states(contract, selected)[0]["Keyboard open state"], expected)
            contract.write_text(contract.read_text().replace("| ios | Editor | editor_body", "| other | Editor | editor_body"))
            with self.assertRaisesRegex(ValueError, "Platform must"):
                ui.ime_states(contract, selected)


if __name__ == "__main__":
    unittest.main()
