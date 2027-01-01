"""A simulator with the hardware keyboard connected is refused before journeys run."""
import importlib.util
import unittest
from pathlib import Path

ADAPTER = Path(__file__).resolve().parents[3] / "platforms" / "ios" / "harness" / "platform_adapter.py"
spec = importlib.util.spec_from_file_location("ios_adapter", ADAPTER)


class HardwareKeyboardTest(unittest.TestCase):
    def test_only_a_connected_keyboard_is_refused(self):
        adapter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(adapter)
        preferences = {"DevicePreferences": {"on": {"ConnectHardwareKeyboard": True},
                                             "off": {"ConnectHardwareKeyboard": False}}}
        errors = adapter.hardware_keyboard_errors(["on", "off", "new"], preferences)
        self.assertEqual(len(errors), 1)
        self.assertIn("simulator on ", errors[0])

    def test_destination_id_names_the_simulator(self):
        adapter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(adapter)
        self.assertEqual(adapter.destination_udids("platform=iOS Simulator,id=ABC"), ["ABC"])
        self.assertEqual(adapter.destination_udids("platform=macOS"), [])

    def test_name_covers_every_installed_simulator_when_none_is_booted(self):
        adapter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(adapter)
        def listing(state):
            return {"devices": {"iOS-18": [{"name": "Phone", "udid": "old", "state": "Shutdown"}],
                                "iOS-26": [{"name": "Phone", "udid": "new", "state": state},
                                           {"name": "Other", "udid": "other", "state": "Booted"}]}}
        self.assertEqual(adapter.named_udids(listing("Shutdown"), "Phone"), ["old", "new"])
        self.assertEqual(adapter.named_udids(listing("Booted"), "Phone"), ["new"])


if __name__ == "__main__":
    unittest.main()
