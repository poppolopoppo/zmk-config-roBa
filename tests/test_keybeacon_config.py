"""Firmware config for KeyBeacon: pinned module, central-only enable, layer labels."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAYERS = {
    "default_layer": "BASE",
    "FUNCTION": "FUNCTION",
    "NUM": "NUM",
    "ARROW": "ARROW",
    "MOUSE": "MOUSE",
    "SCROLL": "SCROLL",
    "SERVICE": "SERVICE",
    "SNIPE": "SNIPE",
    "GAMING": "GAMING",
    "ACCENTS": "ACCENTS",
}


class KeyBeaconFirmwareTests(unittest.TestCase):
    def test_module_is_pinned(self):
        west = (ROOT / "config/west.yml").read_text()
        self.assertIn("url-base: https://github.com/ykiewang", west)
        project = re.search(r"- name: zmk-keybeacon\n\s+remote: ykiewang\n\s+revision: (\S+)", west)
        self.assertIsNotNone(project)
        self.assertEqual(project.group(1), "v1.4.4")

    def test_central_config_enables_status_only(self):
        conf = (ROOT / "boards/shields/roBa/roBa_R.conf").read_text()
        self.assertRegex(conf, r"(?m)^CONFIG_ZMK_KEYBEACON=y$")
        self.assertRegex(conf, r"(?m)^CONFIG_ZMK_KEYBEACON_KEYMAP=n$")
        left = (ROOT / "boards/shields/roBa/roBa_L.conf").read_text()
        self.assertNotIn("CONFIG_ZMK_KEYBEACON", left)

    def test_every_layer_has_a_label(self):
        keymap = (ROOT / "config/roBa.keymap").read_text()
        for node, label in LAYERS.items():
            body = re.search(rf"^\s{{8}}{node} \{{(.*?)^\s{{8}}\}};", keymap, re.S | re.M)
            self.assertIsNotNone(body, f"layer node {node} not found")
            self.assertIn(f'label = "{label}";', body.group(1), node)
