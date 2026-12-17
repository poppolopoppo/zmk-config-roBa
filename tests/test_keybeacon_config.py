"""Firmware config for KeyBeacon: pinned module, central-only enable, layer names."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAYERS = [
    "BASE", "FUNCTION", "NUM", "ARROW", "MOUSE",
    "SCROLL", "SERVICE", "SNIPE", "GAMING", "ACCENTS",
]


class KeyBeaconFirmwareTests(unittest.TestCase):
    def test_module_is_pinned(self):
        west = (ROOT / "config/west.yml").read_text()
        self.assertIn("url-base: https://github.com/ykiewang", west)
        project = re.search(
            r"- name: zmk-keybeacon\n\s+remote: ykiewang\n\s+revision: (\S+)", west
        )
        self.assertIsNotNone(project)
        self.assertEqual(project.group(1), "2082ac9366de6baf30065e45351700aee4f8dfbc")
        self.assertIn("# v1.4.4", west)

    def test_central_config_enables_status_only(self):
        conf = (ROOT / "boards/shields/roBa/roBa_R.conf").read_text()
        self.assertRegex(conf, r"(?m)^CONFIG_ZMK_KEYBEACON=y$")
        self.assertRegex(conf, r"(?m)^CONFIG_ZMK_KEYBEACON_KEYMAP=n$")
        left = (ROOT / "boards/shields/roBa/roBa_L.conf").read_text()
        self.assertNotIn("CONFIG_ZMK_KEYBEACON", left)

    def test_every_layer_has_a_display_name(self):
        layers = (ROOT / "config/roBa/layers.dtsi").read_text()
        names = re.findall(r"^ZMK_LAYER\((\w+),", layers, re.M)
        self.assertEqual(names, LAYERS)


if __name__ == "__main__":
    unittest.main()
