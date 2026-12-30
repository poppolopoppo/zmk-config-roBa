# RoBa ZMK Config — Agent Reference

This repository is the ZMK firmware configuration for **RoBa**
(`pOpPolLoPpoBa`), a DIY split ergonomic keyboard with an EC11 encoder on the
left and a PMW3610 optical trackball on the right/central half. It includes the
shield, keymap, custom host-OS behavior, pinned Zephyr/ZMK workspace, tests,
keymap-drawer outputs, and a Linux/KDE KeyBeacon widget stack.

## Hardware and split roles

| Half | MCU | Role | Peripherals |
| --- | --- | --- | --- |
| Right (`roBa_R`) | Seeed XIAO BLE nRF52840 | Central | PMW3610 trackball on SPI0, ZMK Studio RPC, KeyBeacon |
| Left (`roBa_L`) | Seeed XIAO BLE nRF52840 | Peripheral | EC11 rotary encoder |

- Matrix: 4×11, diode `col2row`, GPIO `ACTIVE_HIGH | PULL_DOWN`, 43 physical
  keys (`10 + 12 + 12 + 9`).
- Left cols: `xiao_d 10,9,8,7`, `gpio0 10,9`; right cols: `xiao_d 10,9,8,7`,
  `gpio0 10` (transform `col-offset = <6>`).
- Rows: `xiao_d 1,2,3,6`. Matrix debounce: ZMK defaults `press 5 ms`,
  `release 5 ms` (scan period default 1 ms), matching `main`.
- Left encoder: EC11 on `xiao_d 5` (A), `xiao_d 0` (B), 12 steps.
- Trackball: Zephyr built-in `pixart,pmw3610` on SPI0; SCK `gpio0.5`, shared
  MOSI/MISO `gpio0.4`, CS `gpio0.9`, motion `gpio0.2`, 2 MHz. Overlay config:
  `zephyr,axis-x = <INPUT_REL_Y>`, `zephyr,axis-y = <INPUT_REL_X>` (sensor
  axes are swapped to match RoBa's mounting), `res-cpi = <800>`, `invert-x;`,
  `smart-mode;`. No external PMW3610 driver module is used.

## Pinned stack

| Project | Revision | Notes |
| --- | --- | --- |
| `zmkfirmware/zmk` | `4dd95d7840eb3d5a3f59bb29fbf1ab054715ef85` | `main`, Zephyr 4.1; inside KeyBeacon v1.4.4 known-good range |
| `zephyr` | `10ba6d0cb38bc3d258775d27982f707599320085` | `v4.1.0+zmk-fixes`, explicit override + trimmed imports |
| `zmk-helpers` | `7bcba18fc8df27303eb92a435d33ea870cc51f98` | path `modules/zmk/helpers` |
| `zmk-unicode` | `a1ee16236de5f912a57cd4fe619b0d63b94ea9e5` | path `modules/zmk/unicode` |
| `zmk-tri-state` | `c08969627245adeddbcdb6dfc1a4c167c04160e2` | path `modules/zmk/tri-state` |
| `nanopb` | `7307ce399b81ddcb3c3a5dc862c52d4754328d38` | required by ZMK Studio, Zephyr optional submanifest |
| `zmk-keybeacon` | `2082ac9366de6baf30065e45351700aee4f8dfbc` | `v1.4.4`, central-only |

`build.yaml` targets `xiao_ble//zmk` for `roBa_R`, `roBa_L`, `settings_reset`.
CI pins reusable build workflow to the ZMK SHA, draw workflow to keymap-drawer
`v0.23.0` commit `a44809b8...`, and `test.yml` checks tests/shell/native build.
Keep revisions exact (40-hex SHAs for west projects); never track floating
branches. Do not enable `CONFIG_ZMK_KEYBEACON_ALLOW_INCOMPATIBLE_ZMK` or drop
KeyBeacon without explicit user approval.

## File map

| File | Purpose |
| --- | --- |
| `config/roBa.keymap` | Keymap entry: includes ZMK/module headers + local includes |
| `config/roBa/behaviors.dtsi` | Property overrides, macros, OS-select wrappers, hold-taps, smart NUM, swapper, host-OS node |
| `config/roBa/combos.dtsi` | 11 combos via `ZMK_COMBO` (main-baseline combos 40 ms, vertical toggle combos 40 ms, emergency recovery 50 ms; prior-idle 0/100/175/250) |
| `config/roBa/layers.dtsi` | 10 layers via `ZMK_LAYER` (`display-name`), 43 bindings each |
| `config/roBa.json` | Physical layout for keymap-drawer |
| `config/west.yml` | Pinned west manifest |
| `src/behavior_host_os.c` | Custom central behaviors: OS shortcut dispatch + Unicode mode sync |
| `dts/bindings/behaviors/roba,behavior-*.yaml` | Devicetree schemas for custom behaviors |
| `include/dt-bindings/roba/host-os.h` | `ROBA_OS_LINUX/WINDOWS/TOGGLE` constants |
| `boards/shields/roBa/roBa.dtsi` | Matrix, physical layout/transform, encoder, disabled trackball/listener defaults |
| `boards/shields/roBa/roBa_L.overlay`, `roBa_R.overlay` | Left 6 cols + encoder; right 5 cols + official PMW3610 + input processors |
| `boards/shields/roBa/roBa_L.conf`, `roBa_R.conf` | Per-half Kconfig (right: pointing/SPI/input/PMW3610, Studio, KeyBeacon; left: encoder/battery) |
| `boards/shields/roBa/Kconfig.*` | Shield detection and split roles |
| `boards/shields/roBa/roBa.zmk.yml` | Shield metadata (`requires: [xiao_ble]`) |
| `tests/test_host_os.py` | Manifest/overlay/keymap/combos/trackball/workflow tests + native C harness |
| `tests/test_keybeacon_config.py` | KeyBeacon pin, central-only config, layer names |
| `host/keybeacon-widget/` | Python BLE daemon, native Qt plugin, KeyBeacon + Easy Effects Profile plasmoids, installers/tests |
| `.github/workflows/` | `build.yml` firmware CI, `draw.yml` keymap drawing, `test.yml` tests/native check |
| `keymap-drawer/config.yaml` | Parse includes + raw binding map + draw styling |
| `keymap-drawer/roBa.yaml`, `roBa.svg` | Generated keymap YAML/SVG (CI regenerates; keep in sync) |
| `docs/superpowers/` | Design/plan records |

## Keymap architecture (layer indices are stable!)

| # | Layer | Access / behavior |
| --- | --- | --- |
| 0 | `BASE` | QWERTY; layer-taps; `J` hold RCtrl, `L` hold RAlt, `Z` hold LShift, `/` hold RShift; `I` hold scroll layer 5; `mc_screenshot` at pos 15; NUM thumb pos 38 = `&smart_num 2 0`; COLON/SEMICOLON hold ACCENTS; DEL hold SNIPE |
| 1 | `FUNCTION` | F1–F13 (ENTER layer-tap) |
| 2 | `NUM` | Numpad + symbol keys; smart-NUM: hold = layer 2, single tap = no-op, double-tap = toggle persistent layer 2 |
| 3 | `ARROW` | Navigation/editor shortcuts; SPACE layer-tap; pos 27 (base `:`) = `&swapper` Alt-Tab |
| 4 | `MOUSE` | AutoMouse buttons MB1–MB5 (18/19/20 J/K/L = MB1/MB3/MB2; 30/32 M/`.` = MB4/MB5; 40/41 Backspace/Enter stay normal); activated by `zip_temp_layer 4 700` or persistent toggle `U`+`J` (6+18) |
| 5 | `SCROLL` | Trackball scroll override (`zip_xy_to_scroll_mapper`, scaler 1/16, Y-invert); hold `I` or toggle with `I`+`K` (7+19); thumb Backspace/Enter stay normal |
| 6 | `SERVICE` | Media, Bluetooth, tasks, bootloader, host OS and Unicode modes |
| 7 | `SNIPE` | Trackball precisions override (`zip_xy_scaler 3 8`) + mouse buttons J/K/L, M/. (thumb Backspace/Enter stay normal) |
| 8 | `GAMING` | Plain WASD/number layer; combo Q+W+O+P toggles |
| 9 | `ACCENTS` | Direct `&uc CP_LOWER CP_UPPER` accents; see below |

- Layer-taps (`COLON`/`SEMICOLON` -> 9, `SPACE` -> 3, `DEL` -> 7, `ENTER` -> 1)
  use standard `&lt` matching `main`: tap-preferred, 200 ms term, quick-tap
  150, prior-idle 100; `&sl`/`&sk` release-after 2000 ms. The inherited
  `lt_to_layer_0` (`&to 0` then key) was removed: original kumamuk config used
  it only for Japanese IME HENKAN/MUHENKAN thumb keys, and `&to 0` on tap
  would clear toggled/held layers here.
- `hm_r`: tapping-term 280, balanced, quick-tap 175, prior-idle 175,
  hold-trigger left-hand positions (0–4, 10–15, 22–27, 34–39) + on-release.
  `hm_shift_l/r`: 175ms term (matching `main`).
- Combos: `tab` (11,12), `shift_tab` (12,13), `double_quotation` (20,21, all
  layers), `mb1` (18,19, all), `mb2` (19,20, all), `eq` (24,25, layers 0/2,
  timeout 40, prior-idle 0), `ctrl_alt_del` (34,42, all, timeout 40),
  `gaming` (0,1,8,9, all, timeout 40) all match `main`;
  new vertical same-column `mouse_toggle` (6,18 = U+J, layers 0/4/5,
  timeout 40, prior-idle 250, `&tog 4`) and `scroll_toggle` (7,19 = I+K,
  layers 0/4/5, timeout 40, prior-idle 250, `&tog 5`). A finger cannot roll
  across two keys in its own column, so normal fast typing cannot trigger
  them; older horizontal U+I / I+O chords were prone to fast-roll misfires.
  Main prior-idle 175 (100 for mb1/mb2). Both toggle chords are active on
  BASE, MOUSE (including AutoMouse) and SCROLL so either persistent layer can
  be switched off and they work together.
- Emergency recovery combo `recovery`: `&to 0` on positions 34/35/36
  (`LCTRL`+`LEFT_WIN`+`LEFT_ALT`), all layers, timeout 50 ms, prior-idle 0;
  forces BASE and clears locked persistent layers.
- ZMK Studio is enabled/unlocked; saved runtime keymap can persist across a
  reflash and shadow compiled bindings. If observed behavior differs from
  source, inspect/restore the stock keymap in Studio first (do not reset
  settings as a first step).
- `host_os` behavior (binding cell 1): `ROBA_OS_LINUX/WINDOWS/TOGGLE`;
  central-only `windows_mode`, resets to Linux. Node properties
  `unicode-behavior = <&uc>`, `linux-unicode-mode = <UC_MODE_LINUX>`,
  `windows-unicode-mode = <UC_MODE_WIN_COMPOSE>`. Each successful mode change
  invokes `&uc` with `param1=0xffffff`, `param2=mode` to sync Unicode input.
- `SERVICE` key positions: 4 host toggle; 17 Linux, 18 Linux-alt, 20
  WinCompose, 21 HexNumpad, 29 macOS, 30 Emacs Unicode modes; 22–27 tasks;
  19 clipboard history; 28 PAUSE_BREAK; 33 BT_CLR; 42 BT_CLR_ALL.
- ACCENTS (`zmk-unicode`): all 43 bindings; row0 Q–P include `â è é ê € ²/³
  ù î ô œ`; row1 A–K include `à ë ü ÿ æ` + pos15 `«`, pos16 `»`, `û`, `’`,
  `ï`; row2 C `ç/Ç`; rest transparent. `CP2=0` means Shift gives same glyph.
  Default `&uc` mode Linux; `SERVICE+T` selects WinCompose on Windows.
  Host setup: Linux IBus Ctrl+Shift+U (`UC_MODE_LINUX`), Linux-alt fallback;
  Windows WinCompose recommended, HexNumpad registry fallback.
- `smart_num`: new-mapping behavior `ZMK_HOLD_TAP` hold `&mo 2`, tap
  `&num_dance` (`ZMK_TAP_DANCE` tap `&none`, double-tap `&tog 2`,
  tapping-term 350 ms), **`flavor = "hold-preferred"`**. Hold = NUM with no
  `require-prior-idle-ms` and no quick-tap (works immediately mid-typing and
  tap-then-hold stays momentary), single tap = no-op, double-tap = toggle
  persistent NUM on/off so multiple NUM characters can be chained at speed (a
  one-shot `&sl 2` released after the first character). `hold-preferred` is
  required: ZMK 0.3 used plain `&mo 2`, whereas a balanced hold-tap only holds
  if the symbol key is released before the thumb, so fast holds that lift the
  thumb first resolved as a tap and replayed the symbol on BASE. Single tap
  stays a no-op so accidental taps cannot activate the full NUM overlay via
  `&num_word`; `zmk-auto-layer` is not used.
- `lt_scroll`: tap-preferred, 175 ms term, no quick-tap, `&mo`/`&kp`.
  Hold `I` momentarily enables SCROLL; tap-preferred ensures fast typing
  rolls off `i` always resolve as the letter (a balanced flavor could resolve
  `i` as a held SCROLL layer when the next key was released first).
- `swapper`: `ZMK_TRI_STATE` bindings `&kt LALT`, `&kp TAB`, `&kt LALT`;
  ARROW pos 27 (base `:`), ignored-key-positions `<6 27>`, ignored-layers
  `<3>`, end-on-layer-deactivation `<3>`, timeout 1000 ms. Position 15
  (encoder key) is `&trans` on ARROW again; base `&mc_screenshot` stays.

## Trackball input processors

`roBa_R.overlay`:
- base `input-processors = <&zip_temp_layer 4 700>;` (700 ms matches `main`);
  `&zip_temp_layer` sets `require-prior-idle-ms = <300>` and
  `excluded-positions = <18 19 20 22 30 32 33 34 35 36>`. The prior-idle
  guard prevents trackball jitter during fast typing from activating layer 4
  and remapping J/K/L/M/. to mouse buttons (cursor movement itself still works
  immediately). Excluded positions keep MOUSE mouse buttons active (18/19/20
  J/K/L; 30/32 M/`.`) and prevent modifier positions 22/33 (Z/`/` shift holds)
  and 34/35/36 (LCTRL/LEFT_WIN/LEFT_ALT) from deactivating AutoMouse (needed
  for GUI+mouse move/resize). SPACE/BACKSPACE/ENTER (positions 39/40/41) stay
  normal keys and deactivate the temporary layer. SCROLL and SNIPE also leave
  thumb positions 40/41 transparent.
- Sensor-timing migration exception: `main`'s external PMW3610 driver used
  125 Hz software polling, 3264 ms RUN downshift and 20 ms REST1 sampling;
  the built-in Zephyr driver is interrupt-driven with fixed register init
  (~128 ms RUN downshift, ~40 ms REST1). AutoMouse timeout matches (700 ms);
  validate wake-up/latency on hardware.
- `scroller` child: `layers = <5>; input-processors = <&zip_xy_to_scroll_mapper
  &zip_scroll_scaler 1 16 &zip_scroll_transform (INPUT_TRANSFORM_Y_INVERT)>;`
- `sniper` child: `layers = <7>; input-processors = <&zip_xy_scaler 3 8>;`
- No `process-next;` on either override: base temp-layer chain is skipped while
  scrolling/sniping so AutoMouse never activates there. Keep `scroller` before
  `sniper`. Layer matches use "any active layer" in ZMK main.
- `roBa_R.conf` keeps `CONFIG_INPUT_PMW3610=y` and no old `CONFIG_PMW3610_*`
  custom driver options. Macro timing uses ZMK defaults (15/30 ms), matching
  the original non-accent macros; old `CONFIG_ZMK_MACRO_DEFAULT_*` overrides
  were removed. Tune scaler values after hardware test only.

## KeyBeacon host stack

`host/keybeacon-widget/`:
- `daemon/keybeacon_daemon`: `discovery.py` BlueZ object scan; `kbp.py` KBP
  decoders AA1–AA4; `link.py` BlueZ D-Bus GATT attach + reconnect; `service.py`
  session D-Bus `org.bek.KeyBeacon`; `__main__.py` daemon/`--probe`.
- `native/desktop.cpp`: shared `KeyBeacon` D-Bus singleton + `EasyEffects`
  config watcher; `plasmoid/org.bek.keybeacon` and
  `plasmoid/org.bek.eeprofile`; installers/uninstaller (uninstall removes both
  applets and shared plugin).
- daemon dependencies pinned in `daemon/pyproject.toml`: bleak 3.1.0,
  dbus-fast 5.2.0, pytest 9.2.0.

## Build/verification commands

```sh
python3 -m unittest discover -s tests -v
bash -n host/keybeacon-widget/install.sh host/keybeacon-widget/uninstall.sh host/keybeacon-widget/install-widgets.sh
cd host/keybeacon-widget/daemon && .venv/bin/pytest -q   # or pytest tests
cmake -S host/keybeacon-widget/native -B /tmp/kb-native -DCMAKE_BUILD_TYPE=Release
cmake --build /tmp/kb-native --parallel
```

CI: `build.yml` builds `roBa_R`, `roBa_L`, `settings_reset` on `xiao_ble//zmk`;
`draw.yml` regenerates keymap-drawer outputs; `test.yml` runs repo tests,
daemon pytest, shell checks, and native Qt/KF6 build. After changes to the
keymap/config, keep `keymap-drawer/roBa.yaml`/`roBa.svg` synchronized via the
draw workflow or local keymap-drawer.

## Guidelines for agents

1. Keep layer indices/names and 43 bindings per layer unless asked; KeyBeacon
   and trackball processors depend on 4/5/7.
2. Update `keymap-drawer/config.yaml` includes/raw maps when adding bindings;
   update tests (`tests/test_*.py`) and docs (`README.md`, this file) for
   behavior changes.
3. Preserve exact dependency pins and KeyBeacon central-only config; do not
   add floating west/workflow refs.
4. Preserve comments/style in `.conf` files and `roBa_R.overlay`.
5. For `zmk-helpers`, remember `ZMK_LAYER`/`ZMK_HOLD_TAP` macros expand full
   `/ { ... }` nodes: call them at top level (not inside `/ { ... }` unless
   intentionally nesting) and preserve existing combo timeouts/prior-idle/layers.
6. Never flash without user confirmation; CI firmware must be green before
   claiming completion.
