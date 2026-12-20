"""Firmware configuration, keymap layout and native host-OS behavior tests."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
LAYER_NAMES = [
    "BASE", "FUNCTION", "NUM", "ARROW", "MOUSE",
    "SCROLL", "SERVICE", "SNIPE", "GAMING", "ACCENTS",
]


def read_keymap_source():
    parts = [(ROOT / "config/roBa.keymap").read_text()]
    for path in sorted((ROOT / "config/roBa").glob("*.dtsi")):
        parts.append(path.read_text())
    return "\n".join(parts)


def parse_layers():
    text = (ROOT / "config/roBa/layers.dtsi").read_text()
    layers = {}
    sensors = {}
    for match in re.finditer(r"ZMK_LAYER\((\w+),\n(.*?)\n\)", text, re.S):
        name, body = match.group(1), match.group(2)
        lines = [line.strip() for line in body.splitlines() if line.strip()]
        if lines and lines[-1].startswith("&inc_dec_kp"):
            sensors[name] = lines.pop()
            lines[-1] = lines[-1].rstrip(",")
        tokens = " ".join(lines).split()
        bindings = []
        for token in tokens:
            if token.startswith("&"):
                bindings.append(token)
            else:
                bindings[-1] += " " + token
        layers[name] = bindings
    return layers, sensors


class HostOsTests(unittest.TestCase):
    def test_os_shortcuts_and_encoder(self):
        source = (ROOT / "config/roBa/behaviors.dtsi").read_text()
        pairs = {
            "mc_redo": ("LC(LS(Z))", "LC(Y)"),
            "mc_task_manager": ("LG(ESC)", "LC(LS(ESC))"),
            "mc_screenshot": ("LG(LS(PRINTSCREEN))", "LG(LS(S))"),
            **{f"mc_task_{i}": (f"LG(NUMBER_{i})", f"LS(LG(NUMBER_{i}))")
               for i in range(1, 7)},
        }
        for name, keys in pairs.items():
            for host, key in zip(("linux", "windows"), keys):
                with self.subTest(name=name, host=host):
                    body = re.search(rf"{name}_{host}: {name}_{host} \{{(.*?)\n        \}};", source, re.S)[1]
                    self.assertEqual(re.findall(r"<&kp ([^>]+)>", body), [key])
            self.assertRegex(
                source,
                rf'{name}: {name} \{{\s+compatible = "roba,behavior-os-select";\s+#binding-cells = <0>;\s+bindings = <&{name}_linux>, <&{name}_windows>;',
            )
        for name, key in [("mc_clipboard_history", "LG(V)")]:
            body = re.search(rf"{name}: {name} \{{(.*?)\n        \}};", source, re.S)[1]
            self.assertEqual(re.findall(r"<&kp ([^>]+)>", body), [key])
        for name, key in [("mc_copy", "C"), ("mc_paste", "V"), ("mc_cut", "X")]:
            body = re.search(rf"{name}: {name} \{{(.*?)\n        \}};", source, re.S)[1]
            self.assertEqual(re.findall(r"<&kp ([^>]+)>", body), ["LCTRL", key, "LCTRL"])
        self.assertNotIn("mc_terminal_copy", source)
        self.assertNotIn("mc_terminal_paste", source)
        layers, sensors = parse_layers()
        self.assertEqual(sensors["ARROW"], "&inc_dec_kp LC(PAGE_DOWN) LC(PAGE_UP)")
        self.assertEqual(sensors["BASE"], "&inc_dec_kp C_VOLUME_UP C_VOLUME_DOWN")
        self.assertIn("&mc_redo", layers["ARROW"])
        self.assertIn("&mc_cut", layers["ARROW"])
        self.assertIn("&mc_copy", layers["ARROW"])
        self.assertIn("&mc_paste", layers["ARROW"])

    def test_layers_and_accents(self):
        layers, sensors = parse_layers()
        self.assertEqual(list(layers), LAYER_NAMES)
        for name, bindings in layers.items():
            self.assertEqual(len(bindings), 43, name)
        self.assertEqual(set(sensors), {"BASE", "FUNCTION", "NUM", "ARROW", "GAMING"})

        base = layers["BASE"]
        self.assertEqual(base[15], "&mc_screenshot")
        self.assertEqual(base[38], "&smart_num 2 0")
        self.assertEqual(base[7], "&lt_scroll 5 I")
        self.assertEqual(base[27], "&lt 9 COLON")
        self.assertEqual(base[28], "&lt 9 SEMICOLON")
        self.assertEqual(base[39], "&lt 3 SPACE")
        self.assertEqual(base[40], "&kp BACKSPACE")
        self.assertEqual(base[41], "&lt 1 ENTER")
        self.assertEqual(base[42], "&lt 7 DEL")
        self.assertEqual(layers["ARROW"][15], "&trans")
        self.assertEqual(layers["ARROW"][27], "&swapper")
        self.assertEqual(layers["ARROW"][28], "&kp PAGE_DOWN")

        mouse = layers["MOUSE"]
        for pos, binding in {
            18: "&mkp MB1", 19: "&mkp MB3", 20: "&mkp MB2",
            30: "&mkp MB4", 32: "&mkp MB5",
        }.items():
            self.assertEqual(mouse[pos], binding, pos)
        for pos in (39, 40, 41):
            self.assertEqual(mouse[pos], "&trans", pos)
        for layer in ("SCROLL", "SNIPE"):
            for pos in (40, 41):
                self.assertEqual(layers[layer][pos], "&trans", (layer, pos))
        self.assertEqual(layers["SNIPE"][30], "&mkp MB4")
        self.assertEqual(layers["SNIPE"][32], "&mkp MB5")

        service = layers["SERVICE"]
        self.assertEqual(service[4], "&host_os ROBA_OS_TOGGLE")
        self.assertEqual([service[i] for i in range(22, 28)],
                         [f"&mc_task_{i}" for i in range(1, 7)])
        self.assertEqual(service[17], "&uc UC_SET_LINUX")
        self.assertEqual(service[18], "&uc UC_SET_LINUX_ALT")
        self.assertEqual(service[20], "&uc UC_SET_WIN_COMPOSE")
        self.assertEqual(service[21], "&uc UC_SET_WIN_ALT")
        self.assertEqual(service[29], "&uc UC_SET_MACOS")
        self.assertEqual(service[30], "&uc UC_SET_EMACS")

        accents = layers["ACCENTS"]
        expected = {
            0: ("0xE2", "0xC2"), 1: ("0xE8", "0xC8"), 2: ("0xE9", "0xC9"),
            3: ("0xEA", "0xCA"), 4: ("0x20AC", "0"), 5: ("0xB2", "0xB3"),
            6: ("0xF9", "0xD9"), 7: ("0xEE", "0xCE"), 8: ("0xF4", "0xD4"),
            9: ("0x153", "0x152"), 10: ("0xE0", "0xC0"), 11: ("0xEB", "0xCB"),
            12: ("0xFC", "0xDC"), 13: ("0xFF", "0x178"), 14: ("0xE6", "0xC6"),
            15: ("0xAB", "0"), 16: ("0xBB", "0"), 17: ("0xFB", "0xDB"),
            18: ("0x2019", "0"), 19: ("0xEF", "0xCF"), 24: ("0xE7", "0xC7"),
        }
        for pos in range(43):
            if pos in expected:
                lo, hi = expected[pos]
                self.assertEqual(accents[pos], f"&uc {lo} {hi}", pos)
            else:
                self.assertEqual(accents[pos], "&trans", pos)
        self.assertEqual(accents[34:], ["&trans"] * 9)

        source = read_keymap_source()
        self.assertIn("flavor = \"tap-preferred\";\n    tapping-term-ms = <200>;\n    quick-tap-ms = <150>;\n    require-prior-idle-ms = <100>;\n};\n\n&sl {\n    release-after-ms = <2000>;\n    quick-release;\n};\n\n&sk {\n    release-after-ms = <2000>;\n    quick-release;", source)
        self.assertIn("&mt {\n    tapping-term-ms = <200>;\n    flavor = \"balanced\";\n    quick-tap-ms = <150>;\n    require-prior-idle-ms = <150>;", source)
        self.assertIn("hm_r: homerow-mods-right {\n            compatible = \"zmk,behavior-hold-tap\";\n            #binding-cells = <2>;\n            tapping-term-ms = <280>;\n            flavor = \"balanced\";\n            quick-tap-ms = <175>;\n            require-prior-idle-ms = <175>;", source)
        self.assertEqual(source.count("tapping-term-ms = <175>;\n            flavor = \"balanced\";\n            quick-tap-ms = <175>;\n            hold-trigger-key-positions"), 2)
        self.assertIn('lt_scroll: layer-tap-scroll {\n            compatible = "zmk,behavior-hold-tap";\n            #binding-cells = <2>;\n            tapping-term-ms = <175>;\n            flavor = "balanced";\n            bindings = <&mo>, <&kp>;\n        };', source)
        for removed in ("ac_", "hm_l", "mc_find", "mc_save:", "mc_save_esc",
                        "mc_seln", "mc_selall", "to_layer_0", "lt_to_layer_0",
                        "automouse-layer", "scroll-layers", "snipe-layers"):
            self.assertNotIn(removed, source, removed)
        self.assertIn("default-mode = <UC_MODE_LINUX>;", source)
        self.assertIn("windows-unicode-mode = <UC_MODE_WIN_COMPOSE>;", source)
        for definition in ("smart_num", "num_dance", "swapper", "host_os:"):
            self.assertIn(definition, source)
        self.assertIn("bindings = <&none>, <&tog 2>;", source)
        self.assertNotIn("bindings = <&num_word", source)
        self.assertNotIn("behaviors/num_word.dtsi", source)
        smart_num = re.search(r"ZMK_HOLD_TAP\(smart_num,\n(.*?)\n\)", source, re.S)[1]
        self.assertNotIn("require-prior-idle", smart_num)
        self.assertNotIn("quick-tap-ms", smart_num)
        self.assertIn("flavor = \"balanced\";", smart_num)
        self.assertIn("tapping-term-ms = <200>;", smart_num)
        self.assertIn("tapping-term-ms = <350>;", source)
        self.assertIn("ignored-key-positions = <6 27>;", source)
        self.assertIn("ignored-layers = <3>;", source)
        self.assertIn("end-on-layer-deactivation = <3>;", source)
        self.assertIn("timeout-ms = <1000>;", source)
        self.assertIn("&swapper", source)  # bound in layers

    def test_combos_preserved(self):
        combos = (ROOT / "config/roBa/combos.dtsi").read_text()
        expected = [
            "ZMK_COMBO(tab, &kp TAB, 11 12, 0, 40, 175)",
            "ZMK_COMBO(shift_tab, &kp LS(TAB), 12 13, 0, 40, 175)",
            "ZMK_COMBO(double_quotation, &kp DOUBLE_QUOTES, 20 21, ROBA_ALL_LAYERS, 40, 175)",
            "ZMK_COMBO(mb1, &mkp MB1, 18 19, ROBA_ALL_LAYERS, 40, 100)",
            "ZMK_COMBO(mb2, &mkp MB2, 19 20, ROBA_ALL_LAYERS, 40, 100)",
            "ZMK_COMBO(eq, &kp EQUAL, 24 25, 0 2, 40, 0)",
            "ZMK_COMBO(ctrl_alt_del, &kp LC(LA(DELETE)), 34 42, ROBA_ALL_LAYERS, 40, 175)",
            "ZMK_COMBO(gaming, &tog 8, 0 1 8 9, ROBA_ALL_LAYERS, 40, 175)",
            "ZMK_COMBO(mouse_toggle, &tog 4, 6 7, 0 4 5, 30, 250)",
            "ZMK_COMBO(scroll_toggle, &tog 5, 7 8, 0 4 5, 30, 250)",
            "ZMK_COMBO(recovery, &to 0, 34 35 36, ROBA_ALL_LAYERS, 50, 0)",
        ]
        for line in expected:
            self.assertIn(line, combos)
        self.assertEqual(len(re.findall(r"^ZMK_COMBO\(", combos, re.M)), 11)

    def test_runtime_dispatch(self):
        compiler = shutil.which("cc")
        if not compiler:
            if os.environ.get("CI"):
                self.fail("C compiler unavailable in CI")
            self.skipTest("C compiler unavailable")
        stub = r'''
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <errno.h>
#define IS_ENABLED(x) x
#define CONFIG_ZMK_BEHAVIOR_METADATA TEST_METADATA
#define ARRAY_SIZE(a) (sizeof(a)/sizeof((a)[0]))
#define BUILD_ASSERT(c, msg) _Static_assert(c, msg)
#define DT_HAS_COMPAT_STATUS_OKAY(c) 1
#define CAT_(a,b) a##b
#define CAT(a,b) CAT_(a,b)
#define INSTANCES_roba_behavior_os_select(f) f(0) f(1)
#define INSTANCES_roba_behavior_host_os(f) f(0)
#define DT_INST_FOREACH_STATUS_OKAY(f) CAT(INSTANCES_,DT_DRV_COMPAT)(f)
#define DT_INST_PROP_LEN(n,p) 2
#define DT_INST_PHANDLE_BY_IDX(n,p,i) ((i) == 0 ? "linux" : "windows")
#define DT_INST_PHANDLE(n,p) "unicode"
#define DT_INST_PROP_OR(n,p,d) (d)
#define DEVICE_DT_NAME(node) (node)
#define BEHAVIOR_DT_INST_DEFINE(n,init,pm,d,c,level,prio,a) \
 static const struct device CAT(DT_DRV_COMPAT,n) = {.data=d,.config=c,.api=a}
#define BEHAVIOR_LOCALITY_CENTRAL 0
#define ZMK_BEHAVIOR_OPAQUE 0
#define BEHAVIOR_PARAMETER_VALUE_TYPE_VALUE 1
struct device { void *data; const void *config; const void *api; };
struct zmk_behavior_binding { const char *behavior_dev; uint32_t param1, param2; };
struct zmk_behavior_binding_event { int layer; uint32_t position; int64_t timestamp; uint8_t source; };
struct behavior_parameter_value_metadata { char *display_name; int type; uint32_t value; };
struct behavior_parameter_metadata_set {
 const struct behavior_parameter_value_metadata *param1_values; size_t param1_values_len;
};
struct behavior_parameter_metadata { const struct behavior_parameter_metadata_set *sets; size_t sets_len; };
struct behavior_driver_api {
 int locality;
 int (*binding_pressed)(struct zmk_behavior_binding *, struct zmk_behavior_binding_event);
 int (*binding_released)(struct zmk_behavior_binding *, struct zmk_behavior_binding_event);
 int (*get_parameter_metadata)(const struct device *, struct behavior_parameter_metadata *);
 const struct behavior_parameter_metadata *parameter_metadata;
};
const struct device *zmk_behavior_get_binding(const char *);
int zmk_behavior_invoke_binding(const struct zmk_behavior_binding *, struct zmk_behavior_binding_event, bool);
int zmk_behavior_get_empty_param_metadata(const struct device *, struct behavior_parameter_metadata *);
'''
        harness = r'''
#include <assert.h>
#include <string.h>
#include "behavior_host_os.c"
static const struct zmk_behavior_binding *last;
static struct zmk_behavior_binding_event last_event;
static bool last_pressed;
static int result;
const struct device *zmk_behavior_get_binding(const char *name) {
 if (strcmp(name,"a") == 0) return &roba_behavior_os_select0;
 if (strcmp(name,"b") == 0) return &roba_behavior_os_select1;
 if (strcmp(name,"host") == 0) return &roba_behavior_host_os0;
 return 0;
}
int zmk_behavior_invoke_binding(const struct zmk_behavior_binding *b,
                                struct zmk_behavior_binding_event e, bool p) {
 last=b; last_event=e; last_pressed=p; return result;
}
int zmk_behavior_get_empty_param_metadata(const struct device *d, struct behavior_parameter_metadata *m) { return 0; }
int main(void) {
 struct zmk_behavior_binding a={.behavior_dev="a"}, b={.behavior_dev="b"}, mode={.behavior_dev="host"};
 struct zmk_behavior_binding_event e={.position=22,.timestamp=123,.source=1};
 assert(!windows_mode);
 result=1;
 assert(host_os_pressed(&mode,e)==-EIO && !windows_mode);
 assert(!strcmp(last->behavior_dev,"unicode") && last->param1==0xffffff && last->param2==1);
 result=0;
 assert(os_select_pressed(&a,e)==0 && !strcmp(last->behavior_dev,"linux") && last_pressed);
 assert(last_event.position==22 && last_event.timestamp==123 && last_event.source==1);
 assert(os_select_pressed(&a,e)==-EBUSY);
 mode.param1=ROBA_OS_WINDOWS;
 assert(host_os_pressed(&mode,e)==0 && windows_mode);
 assert(!strcmp(last->behavior_dev,"unicode") && last->param1==0xffffff && last->param2==3);
 assert(os_select_pressed(&b,e)==0 && !strcmp(last->behavior_dev,"windows"));
 assert(os_select_released(&a,e)==0 && !strcmp(last->behavior_dev,"linux") && !last_pressed);
 assert(os_select_released(&b,e)==0 && !strcmp(last->behavior_dev,"windows"));
 assert(os_select_released(&a,e)==-EINVAL);
 assert(host_os_released(&mode,e)==0 && windows_mode);
 mode.param1=ROBA_OS_TOGGLE;
 result=-EIO;
 assert(host_os_pressed(&mode,e)==-EIO && windows_mode);
 result=0;
 assert(host_os_pressed(&mode,e)==0 && !windows_mode);
 assert(!strcmp(last->behavior_dev,"unicode") && last->param2==1);
 assert(host_os_released(&mode,e)==0 && !windows_mode);
 assert(host_os_pressed(&mode,e)==0 && windows_mode);
 assert(last->param2==3);
 mode.param1=ROBA_OS_LINUX;
 assert(host_os_pressed(&mode,e)==0 && !windows_mode);
 assert(last->param2==1);
 assert(host_os_pressed(&mode,e)==0 && !windows_mode);
 mode.param1=99;
 assert(host_os_pressed(&mode,e)==-EINVAL && !windows_mode);
 result=-EIO;
 assert(os_select_pressed(&a,e)==-EIO);
 result=0;
 assert(os_select_pressed(&a,e)==0); /* failed presses must not latch */
 assert(os_select_released(&a,e)==0);
 assert(roba_behavior_host_os0.api==&host_os_api);
 return 0;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            (temp / "stub.h").write_text(stub)
            for header in ["zephyr/device.h", "drivers/behavior.h", "zmk/behavior.h"]:
                path = temp / header
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('#include "stub.h"\n')
            (temp / "main.c").write_text(harness)
            for metadata in [0, 1]:
                with self.subTest(metadata=metadata):
                    subprocess.run([
                        compiler, "-std=c11", "-Wall", "-Wextra", "-Werror",
                        "-Wno-unused-parameter", f"-DTEST_METADATA={metadata}",
                        f"-I{temp}", f"-I{ROOT / 'include'}", f"-I{ROOT / 'src'}",
                        str(temp / "main.c"), "-o", str(temp / "test"),
                    ], check=True)
                    subprocess.run([str(temp / "test")], check=True)

    def test_manifest_and_build_targets(self):
        west = yaml.safe_load((ROOT / "config/west.yml").read_text())
        projects = {p["name"]: p for p in west["manifest"]["projects"]}
        pins = {
            "zmk": "4dd95d7840eb3d5a3f59bb29fbf1ab054715ef85",
            "zephyr": "10ba6d0cb38bc3d258775d27982f707599320085",
            "zmk-helpers": "7bcba18fc8df27303eb92a435d33ea870cc51f98",
            "zmk-unicode": "a1ee16236de5f912a57cd4fe619b0d63b94ea9e5",
            "zmk-tri-state": "c08969627245adeddbcdb6dfc1a4c167c04160e2",
            "nanopb": "7307ce399b81ddcb3c3a5dc862c52d4754328d38",
            "zmk-keybeacon": "2082ac9366de6baf30065e45351700aee4f8dfbc",
        }
        for name, sha in pins.items():
            self.assertIn(name, projects)
            self.assertEqual(projects[name]["revision"], sha, name)
            self.assertRegex(projects[name]["revision"], r"^[0-9a-f]{40}$")
        self.assertEqual(projects["zmk-helpers"]["path"], "modules/zmk/helpers")
        self.assertEqual(projects["zmk-unicode"]["path"], "modules/zmk/unicode")
        self.assertEqual(projects["zmk-tri-state"]["path"], "modules/zmk/tri-state")
        self.assertNotIn("zmk-auto-layer", projects)
        self.assertNotIn("zmk-pmw3610-driver", projects)
        self.assertNotIn("kumamuk-git", (ROOT / "config/west.yml").read_text())

        build = yaml.safe_load((ROOT / "build.yaml").read_text())
        self.assertEqual(len(build["include"]), 3)
        self.assertEqual({e["shield"] for e in build["include"]},
                         {"roBa_R", "roBa_L", "settings_reset"})
        self.assertEqual({e["board"] for e in build["include"]}, {"xiao_ble//zmk"})

    def test_trackball_official_driver(self):
        overlay = (ROOT / "boards/shields/roBa/roBa_R.overlay").read_text()
        self.assertIn("&trackball_listener {", overlay)
        self.assertNotIn("trackball_listener: trackball_listener", overlay)
        self.assertIn('compatible = "pixart,pmw3610";', overlay)
        for required in ("motion-gpios = <&gpio0 2 (GPIO_ACTIVE_LOW | GPIO_PULL_UP)>;",
                         "zephyr,axis-x = <INPUT_REL_Y>;",
                         "zephyr,axis-y = <INPUT_REL_X>;",
                         "res-cpi = <800>;", "invert-x;", "smart-mode;"):
            self.assertIn(required, overlay)
        for removed in ("irq-gpios", "snipe-layers", "CONFIG_PMW3610"):
            self.assertNotIn(removed, overlay)
        self.assertRegex(overlay, r"input-processors = <&zip_temp_layer 4 700>;")
        self.assertRegex(overlay, r"&zip_temp_layer \{\s+excluded-positions = <18 19 20 22 30 32 33 34 35 36>;\s+\};")
        self.assertNotIn("require-prior-idle-ms", overlay)
        self.assertRegex(overlay, r"scroller: scroller \{\s+layers = <5>;\s+input-processors = <&zip_xy_to_scroll_mapper &zip_scroll_scaler 1 16 &zip_scroll_transform \(INPUT_TRANSFORM_Y_INVERT\)>;")
        self.assertRegex(overlay, r"sniper: sniper \{\s+layers = <7>;\s+input-processors = <&zip_xy_scaler 3 8>;")
        self.assertNotRegex(overlay, r"\bprocess-next\s*;")
        self.assertLess(overlay.index("scroller: scroller"), overlay.index("sniper: sniper"))
        conf = (ROOT / "boards/shields/roBa/roBa_R.conf").read_text()
        self.assertNotIn("CONFIG_PMW3610", conf)
        self.assertIn("CONFIG_INPUT_PMW3610=y", conf)
        self.assertNotIn("CONFIG_ZMK_POINTING", (ROOT / "boards/shields/roBa/roBa_L.conf").read_text())

    def test_macro_defaults(self):
        conf = (ROOT / "boards/shields/roBa/roBa_R.conf").read_text()
        self.assertNotIn("CONFIG_ZMK_MACRO_DEFAULT_WAIT_MS", conf)
        self.assertNotIn("CONFIG_ZMK_MACRO_DEFAULT_TAP_MS", conf)

    def test_matrix_debounce(self):
        dtsi = (ROOT / "boards/shields/roBa/roBa.dtsi").read_text()
        self.assertNotIn("debounce-press-ms", dtsi)
        self.assertNotIn("debounce-release-ms", dtsi)

    def test_workflows_docs_and_hygiene(self):
        build_yml = (ROOT / ".github/workflows/build.yml").read_text()
        self.assertIn("4dd95d7840eb3d5a3f59bb29fbf1ab054715ef85", build_yml)
        self.assertIn("concurrency:", build_yml)
        draw = (ROOT / ".github/workflows/draw.yml").read_text()
        self.assertIn("a44809b8cc718cbff646641f49a8f71a9368336d", draw)
        self.assertIn('install_version: "0.23.0"', draw)
        self.assertIn('"boards/shields/roBa/roBa.dtsi"', draw)
        self.assertNotIn("config/roBa.dtsi", draw)
        self.assertIn('"config/roBa/**"', draw)
        self.assertIn('"config/roBa.json"', draw)
        test_yml = (ROOT / ".github/workflows/test.yml").read_text()
        for text in ("unittest discover", "pytest", "bash -n \"$script\"", "for script in", "cmake -S host/keybeacon-widget/native",
                     "actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683",
                     "actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065",
                     "pyyaml==", "pytest=="):
            self.assertIn(text, test_yml)
        self.assertNotIn("continue-on-error", test_yml)
        drawer = yaml.safe_load((ROOT / "keymap-drawer/config.yaml").read_text())
        includes = drawer["parse_config"]["zmk_additional_includes"]
        for path in ("config", "modules/zmk/helpers/include", "modules/zmk/unicode/include",
                     "modules/zmk/unicode/dts"):
            self.assertIn(path, includes)
        self.assertNotIn("modules/zmk/auto-layer/dts", includes)
        raw = drawer["parse_config"]["raw_binding_map"]
        self.assertIn("&uc 0xE2 0xC2", raw)
        self.assertIn("&uc UC_SET_WIN_COMPOSE", raw)
        self.assertIn("&smart_num 2 0", raw)
        self.assertIn("&to 0", raw)
        self.assertIn("&swapper", raw)
        self.assertFalse(any(key.startswith("&ac_") for key in raw))
        zmk_yml = (ROOT / "boards/shields/roBa/roBa.zmk.yml").read_bytes()
        self.assertFalse(zmk_yml.startswith(b"\xef\xbb\xbf"))
        self.assertIn("requires: [xiao_ble]", zmk_yml.decode())
        self.assertFalse((ROOT / "boards/shields/roBa/roBa.keymap").exists())
        layout = yaml.safe_load((ROOT / "config/roBa.json").read_text())
        sensors = {s["identifier"] for s in layout.get("sensors", [])}
        self.assertNotIn("right_encoder", sensors)
        self.assertTrue((ROOT / "LICENSE").exists())
        gitignore = (ROOT / ".gitignore").read_text()
        for entry in (".venv/", "build/", ".pytest_cache/", "*.uf2"):
            self.assertIn(entry, gitignore)


if __name__ == "__main__":
    unittest.main()
