# zmk-config-roBa

<p align="center"><img src="keymap-drawer/roBa.svg" alt="RoBa keymap"></p>

RoBa (`pOpPolLoPpoBa`) is a DIY split ergonomic keyboard built from two Seeed
XIAO BLE (nRF52840) boards, with an EC11 encoder on the left half and a PMW3610
optical trackball on the right/central half. This repository contains the
shield, ZMK keymap, custom host-OS behavior, pinned firmware workspace,
keymap-drawer configuration, tests, and the Linux/KDE KeyBeacon widget stack.

## Firmware stack

| Component | Pinned revision |
| --- | --- |
| ZMK (`main`, Zephyr 4.1) | `4dd95d7840eb3d5a3f59bb29fbf1ab054715ef85` |
| Zephyr (`v4.1.0+zmk-fixes`) | `10ba6d0cb38bc3d258775d27982f707599320085` |
| `zmk-helpers` | `7bcba18fc8df27303eb92a435d33ea870cc51f98` |
| `zmk-unicode` | `a1ee16236de5f912a57cd4fe619b0d63b94ea9e5` |
| `zmk-tri-state` | `c08969627245adeddbcdb6dfc1a4c167c04160e2` |
| `nanopb` | `7307ce399b81ddcb3c3a5dc862c52d4754328d38` |
| `zmk-keybeacon` (`v1.4.4`) | `2082ac9366de6baf30065e45351700aee4f8dfbc` |

The ZMK pin is inside KeyBeacon `v1.4.4`'s verified known-good `main` range.
`config/west.yml` overrides Zephyr explicitly and trims unused Zephyr imports;
it has no floating branch refs. GitHub workflows and the keymap-drawer action
are pinned to commits as well. Update the pins together, rebuild in CI, and
verify the KeyBeacon firmware on the right half before moving outside the
known-good window.

The trackball uses Zephyr's built-in `pixart,pmw3610` input driver (no external
PMW driver module). `roBa_R.overlay` configures `res-cpi = <800>`, `invert-x`
and `smart-mode`, and swaps `zephyr,axis-x`/`axis-y` because RoBa's sensor
mounting maps horizontal motion to the sensor Y axis. ZMK input-processors
implement the trackball modes:

- base: movement + `&zip_temp_layer 4 700` (AutoMouse layer 4, 700 ms;
  requires 300 ms without a keystroke before activating so trackball jitter
  cannot trigger mouse buttons during fast typing; stays active for MOUSE
  buttons 18/19/20 and 30/32 plus modifier positions 22/33/34/35/36, so
  `GUI`/Shift/Ctrl/Alt + mouse click works; any other key exits);
- layer 5 (`SCROLL`): `&zip_xy_to_scroll_mapper`, `&zip_scroll_scaler 1 16`,
  `&zip_scroll_transform (INPUT_TRANSFORM_Y_INVERT)`;
- layer 7 (`SNIPE`): `&zip_xy_scaler 3 8` (≈300 CPI equivalent from 800 CPI).

The SCROLL/SNIPE listener overrides intentionally omit `process-next` so
scrolling/sniping does not re-activate AutoMouse layer 4. Tune the scaler
values after a hardware smoke test if needed.

Sensor-timing migration exception: `main` used the external PMW3610 driver
with 125 Hz software polling, 3264 ms RUN downshift and 20 ms REST1 sampling.
The Zephyr built-in driver is interrupt-driven with its own fixed register
initialization (~128 ms RUN downshift, ~40 ms REST1). AutoMouse timeout (700 ms)
matches `main`, but these sensor timing internals are not equivalent; validate
wake-up/latency on hardware.

## Keymap

All 10 layer indices and names are stable (KeyBeacon and the trackball
processor layers refer to 4/5/7):

| # | Layer | Access / purpose |
| --- | --- | --- |
| 0 | `BASE` | QWERTY, layer access, screenshot/macros, scroll hold on `I`, modifier holds (`J` RCtrl, `L` RAlt, `Z` LShift, `/` RShift) |
| 1 | `FUNCTION` | F1–F13 (hold `ENTER`) |
| 2 | `NUM` | Numpad + symbols; thumb smart-NUM: hold = layer 2, single tap = no-op, double-tap = toggle persistent layer 2 |
| 3 | `ARROW` | Navigation/editor shortcuts; hold `SPACE`; position 27 (base `:`) is an Alt-Tab swapper |
| 4 | `MOUSE` | AutoMouse mouse buttons (700 ms timeout; J/K/L = MB1/MB3/MB2, M/`.` = MB4/MB5; Space/Enter and other thumb keys stay normal and exit AutoMouse); vertical chord `U`+`J` toggles persistent MOUSE on/off |
| 5 | `SCROLL` | Trackball scroll (hold `I`; vertical chord `I`+`K` toggles it on/off; thumb Backspace/Enter stay normal) |
| 6 | `SERVICE` | Media/Bluetooth/tasks/bootloader, host-OS toggle, Unicode mode keys |
| 7 | `SNIPE` | Slow/precise trackball aim + mouse buttons (hold `DEL`; thumb Backspace/Enter stay normal) |
| 8 | `GAMING` | WASD/plain-key gaming layer (combo Q+W+O+P toggles) |
| 9 | `ACCENTS` | Direct `zmk-unicode` accents and French extras (hold `:`/`;`) |

The keymap is split into `config/roBa.keymap` (entry) plus
`config/roBa/behaviors.dtsi`, `combos.dtsi`, and `layers.dtsi`, using
`zmk-helpers` macros. Timings follow `main` except for the new mappings:
layer-taps use standard `&lt` (tap-preferred, 200 ms term, quick-tap 150,
prior-idle 100); `I` uses a tap-preferred 175 ms scroll hold-tap without
quick-tap so fast typing cannot resolve `i` as a held SCROLL layer. The old
`lt_to_layer_0` trick was dropped because `&to 0` on tap cleared other active
layers (including toggled NUM). Smart-NUM uses `hold-preferred` so holding the
thumb engages NUM immediately regardless of release order, matching the 0.3
`&mo 2` hold. Single tap is intentionally a no-op; double-tap toggles
persistent NUM on/off so multiple NUM characters can be chained at speed. The
old `&num_word` path was removed because the full NUM overlay remapped
following letters before auto-layer deactivated.

Layer toggles: vertical same-column chord `U`+`J` toggles the persistent
`MOUSE` layer (4) on/off; `I`+`K` toggles `SCROLL` (5) on/off. Both chords
are active on `BASE`, `MOUSE` (including AutoMouse) and `SCROLL`, so they
work while either persistent layer is active.

Emergency recovery: pressing **`LCTRL` + `LEFT_WIN` + `LEFT_ALT`** together
(positions 34/35/36) sends `&to 0` and forces `BASE`, clearing even locked
persistent layers.

### ZMK Studio saved keymap

ZMK Studio is enabled and unlocked. Runtime keymap changes are stored in
settings and can survive a reflash, overriding the compiled stock keymap.
If keys/layers behave differently from this configuration after flashing,
inspect or restore the stock keymap in Studio before changing firmware; avoid
a settings reset until that check is done.

### ACCENTS layer (`zmk-unicode`)

The custom OS-specific accent macros/mod-morphs were replaced by direct
`&uc CP_LOWER CP_UPPER` bindings. `CP2 = 0` means Shift produces the same
glyph. All current characters are BMP:

- Row 0: `Q â/Â`, `W è/È`, `E é/É`, `R ê/Ê`, `T €`, `Y ²/³` (Shift gives
  `³`), `U ù/Ù`, `I î/Î`, `O ô/Ô`, `P œ/Œ`
- Row 1: `A à/À`, `S ë/Ë`, `D ü/Ü`, `F ÿ/Ÿ`, `G æ/Æ`, pos15 `«`, pos16 `»`,
  `H û/Û`, `J ’`, `K ï/Ï`
- Row 2: `C ç/Ç`; all other ACCENTS positions and row 3 are transparent.

Configure the host's Unicode input before using ACCENTS:

- **Linux default — IBus (`Ctrl+Shift+U`)**: works in GTK/IBus apps; install
  and run IBus on desktops without it. `SERVICE` pos 18 selects Linux-alt.
- **Windows default — WinCompose**: install
  [WinCompose](https://github.com/samhocevar/wincompose); it is the recommended
  mode. Windows HexNumpad is available at `SERVICE` pos 21 as a no-software
  fallback: run as administrator
  `reg add "HKCU\Control Panel\Input Method" -v EnableHexNumpad -t REG_SZ -d 1`
  and reboot.
- `SERVICE` mode keys: pos 17 Linux, 18 Linux-alt, 20 WinCompose, 21 HexNumpad,
  29 macOS, 30 Emacs. `SERVICE+T` toggles the runtime host OS for shortcuts
  and synchronizes the `&uc` mode (Linux ↔ Windows WinCompose). Explicit mode
  keys override until the next `SERVICE+T` toggle. Linux is selected at boot;
  the selection is not persisted to flash.

## Runtime host shortcuts

`SERVICE+T` toggles Linux/Windows globally for the custom `src/behavior_host_os.c`
behavior (central half only):

| Binding | Linux (KDE) | Windows |
| --- | --- | --- |
| ARROW-layer Redo | Ctrl+Shift+Z | Ctrl+Y |
| SERVICE + Q | Meta+Esc (System Monitor) | Ctrl+Shift+Esc (Task Manager) |
| SERVICE taskbar gestures (positions 22–27) | Meta+1–6 | Meta+Shift+1–6 |
| Base screenshot key (position 15) | Meta+Shift+PrintScreen (region capture) | Meta+Shift+S |

ARROW-layer encoder switches browser tabs (`Ctrl+PageDown`/`Ctrl+PageUp`).
Hold Shift with ARROW+Copy/Paste for terminal `Ctrl+Shift+C`/`Ctrl+Shift+V`;
SERVICE+K opens clipboard history (`Meta+V`). `SERVICE+T` also updates the
Unicode input mode as above.

## Build, flash, and test

`build.yaml` builds three targets on `xiao_ble//zmk`: `roBa_R` (central, with
`studio-rpc-usb-uart`), `roBa_L`, and `settings_reset`. GitHub Actions:
`.github/workflows/build.yml` builds firmware, `draw.yml` regenerates
`keymap-drawer/roBa.svg`/`roBa.yaml`, and `test.yml` runs repository and daemon
tests, shell syntax checks, and a native Qt/KF6 plugin build.

Flash order for KeyBeacon: flash the right/central half first, then the left
half. Put a half in bootloader mode (double-press reset), mount `XIAO-SENSE`,
and copy the matching `*.uf2` from CI artifacts as `zmk.uf2`.

Local checks:

```sh
python3 -m unittest discover -s tests -v
# daemon (from a venv with host/keybeacon-widget/daemon installed):
pytest -q host/keybeacon-widget/daemon/tests
```

## Desktop widget (Linux/KDE)

KeyBeacon exposes the active layer, modifiers, per-half battery and host link
over BLE to a KDE Plasma panel widget. Firmware side: `config/west.yml` and
`boards/shields/roBa/roBa_R.conf`. Host daemon/widget/installer/multi-machine
notes: [host/keybeacon-widget/README.md](host/keybeacon-widget/README.md).
