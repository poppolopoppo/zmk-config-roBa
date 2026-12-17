# Modern ZMK main / Zephyr 4.x rewrite for RoBa

Date: 2026-12-17
Branch/worktree: `feat/modern-zmk-main`

## Intent and why

RoBa currently works on ZMK `v0.3-branch` with an external PMW3610 driver, a
large hand-written accent subsystem, and floating dependency branches. The
goal is a deliberate, aggressive modernization: move to pinned ZMK `main`
(Zephyr 4.x) with the official Zephyr PMW3610 driver, use advanced ZMK modules
to simplify and improve the keymap, keep every existing user-facing function
or replace it with a better equivalent, and make the repository reproducible
and testable.

The user explicitly chose the aggressive approach and accepted a **full
`zmk-unicode` migration** for accent input. Linux Compose and Windows Alt-code
accents are therefore intentionally replaced, not kept as a second system.

## Goals

- Pin ZMK to a recent `main` commit running Zephyr 4.1, and pin Zephyr,
  modules, KeyBeacon, reusable workflows, and action versions to exact
  revisions.
- Replace `zmk-pmw3610-driver` with Zephyr's built-in `pixart,pmw3610`
  driver and express scrolling, snipe scaling, and AutoMouse with ZMK
  input-processors.
- Adopt advanced modules where they add real value:
  - `zmk-helpers` for readable layer/combo/behavior definitions,
  - `zmk-auto-layer` for a smart NUM tap,
  - `zmk-tri-state` for an Alt-Tab swapper,
  - `zmk-unicode` for all accent/extra-character input.
- Rewrite the accent layer as direct `&uc CP_LOWER CP_UPPER` bindings,
  removing the 30 per-OS accent macros, mod-morphs, and OS-select wrappers.
- Keep all 10 existing layer indices, names/labels, and current bindings
  unless explicitly enhanced below; preserve KeyBeacon compatibility.
- Fix the highest-priority review findings: CI tests, draw workflow paths,
  accurate docs, dead-code cleanup, host widget uninstall/CI gaps, stale
  files, and dependency pinning.

## Non-goals

- Does not require physical flashing or retuning as part of CI; physical
  trackball/Unicode behavior can be smoke-tested after the branch is approved.
- Does not replace ZMK Studio, KeyBeacon, or the host Plasma widget.
- Does not adopt every module from the survey (`zmk-adaptive-key`,
  `zmk-leader-key`, `zmk-locales` are not used unless a concrete need emerges).

## Anti-goals

- Do not silently drop KeyBeacon or change existing layer indices/labels in a
  way that breaks the KeyBeacon widget's layer-4 AutoMouse handling.
- Do not leave floating branches/SHAs in the manifest or CI workflows.
- Do not introduce a second accent mechanism alongside `zmk-unicode`.
- Do not break the split roles or the trackball on the right/central half.

## Constraints and compatibility decisions

- Target board becomes `xiao_ble//zmk` in `build.yaml` for all three targets;
  shields stay out-of-tree as `roBa_L`, `roBa_R`, and `settings_reset`.
- Initial ZMK pin: `603bc3c75759ae59ead26d7e772f91157833a2e8` (main,
  2026-12-06). Zephyr pin: `10ba6d0cb38bc3d258775d27982f707599320085`
  (`v4.1.0+zmk-fixes`), optionally with the trimmed Zephyr import allowlist
  used by urob/zmk-config to keep CI downloads modest.
- Module pins (exact commits tested against ZMK main by urob/zmk-config):
  - `zmk-helpers`: `7bcba18fc8df27303eb92a435d33ea870cc51f98`
    (path `modules/zmk/helpers`)
  - `zmk-auto-layer`: `b50d514219c5ad61198f9a8be137c59d0674b11c`
    (path `modules/zmk/auto-layer`)
  - `zmk-unicode`: `a1ee16236de5f912a57cd4fe619b0d63b94ea9e5`
    (path `modules/zmk/unicode`)
  - `zmk-tri-state`: `c08969627245adeddbcdb6dfc1a4c167c04160e2`
    (path `modules/zmk/tri-state`)
- KeyBeacon stays at `v1.4.4` commit
  `2082ac9366de6baf30065e45351700aee4f8dfbc`; its compatibility file lists
  known-good ZMK `main` only through an earlier commit. Build it early in CI.
  Fallback hierarchy (settled as a builder call):
  1. Use the pinned ZMK `603bc3c…` + KeyBeacon `v1.4.4` if CI builds green.
  2. If KeyBeacon fails, try the newest upstream KeyBeacon release/tag (no
     fork) whose compatibility range includes the pinned ZMK, pinned by its
     exact commit SHA.
  3. If no upstream release supports the ZMK pin, select the latest ZMK
     `main` commit inside KeyBeacon's verified known-good range; keep the
     Zephyr 4.1 pin and `xiao_ble//zmk` target, and re-pin the four modules
     only to exact SHAs that build against that ZMK commit.
  4. Never drop KeyBeacon or use `CONFIG_ZMK_KEYBEACON_ALLOW_INCOMPATIBLE_ZMK`
     without explicit user approval.
- KeyBeacon config remains central-only:
  `CONFIG_ZMK_KEYBEACON=y`, `CONFIG_ZMK_KEYBEACON_KEYMAP=n` on `roBa_R` only.
- CI reusable workflow and keymap-drawer workflow/action versions are pinned
  to exact commit SHAs; the keymap-drawer Python package is pinned to a
  specific release (`0.23.x` or the latest verified release at build time).

## Firmware and trackball design

### Official PMW3610 driver

- Remove `zmk-pmw3610-driver` from `config/west.yml` and all
  `CONFIG_PMW3610_*` options from `roBa_R.conf`.
- Use Zephyr's `pixart,pmw3610` binding in `roBa_R.overlay`:
  - `motion-gpios = <&gpio0 2 (GPIO_ACTIVE_LOW | GPIO_PULL_UP)>` instead of
    `irq-gpios`, preserve SPI pinctrl/CS/frequency,
  - `zephyr,axis-x = <INPUT_REL_X>`, `zephyr,axis-y = <INPUT_REL_Y>`,
  - `res-cpi = <800>`, `smart-mode;`, `invert-y;` to reproduce the current
    effective orientation (current driver's `ORIENTATION_180` maps raw
    X as-is and negates Y; verify on hardware),
  - keep `CONFIG_SPI=y`, `CONFIG_INPUT=y`, `CONFIG_ZMK_POINTING=y` and add
    explicit PMW3610 input config only if Zephyr does not auto-enable it.
- Remove `snipe-layers`/trackball driver automation properties; configure
  the input listener in the keymap/overlay with
  `#include <input/processors.dtsi>` and `#include <dt-bindings/zmk/input_transform.h>`.

### Equivalent input-processor behavior

- Base movement: normal cursor movement, `zip_temp_layer 4 700` to preserve
  AutoMouse layer 4 with 700 ms timeout. The old driver's movement threshold
  of 2 is not directly available in stock processors; accept that AutoMouse
  now starts on any reported motion, or add a small threshold processor only
  if physical testing shows it is necessary.
- Layer 5 (`SCROLL`): override child with `layers = <5>` and
  `process-next`; processors: `zip_xy_to_scroll_mapper`,
  `zip_scroll_scaler 1 16` (approximates old `SCROLL_TICK=16`, tune after
  flashing), `zip_scroll_transform (INPUT_TRANSFORM_X_INVERT)` to preserve
  inverted horizontal scrolling.
- Layer 7 (`SNIPE`): override child with `layers = <7>` and `process-next`;
  `zip_xy_scaler 3 8` approximates 800 CPI × 3/8 = 300 CPI, matching the old
  effective snipe CPI (1200 / 4).
- Keep `MOUSE` and `SNIPE` button bindings and `SCROLL` MB4/MB5 bindings.
- The Zephyr driver's built-in low-power timing replaces the old
  `RUN_DOWNSHIFT_TIME_MS`/`REST1_SAMPLE_TIME_MS` tuning; document this and
  keep `smart-mode`.

### Keymap structure and modules

- Split `config/roBa.keymap` into readable includes (e.g.
  `config/roBa/behaviors.dtsi`, `combos.dtsi`, `macros.dtsi`, `layers.dtsi`,
  `accents.dtsi`) or equivalent sections using `zmk-helpers` macros
  (`ZMK_LAYER`, `ZMK_COMBO`, `ZMK_HOLD_TAP`, `ZMK_TAP_DANCE`, key labels).
  Update `keymap-drawer/config.yaml` with
  `zmk_additional_includes`/`zmk_preamble` so parsing still works.
- Preserve all layer indices and labels:
  0 `BASE`, 1 `FUNCTION`, 2 `NUM`, 3 `ARROW`, 4 `MOUSE`, 5 `SCROLL`,
  6 `SERVICE`, 7 `SNIPE`, 8 `GAMING`, 9 `ACCENTS`.
- Preserve `lt_to_layer_0` / `lt_to_layer_0_space` behavior (its `&to 0` tap
  path resets active layers and was inherited from the original RoBa config);
  add a comment documenting this and do not change its semantics in this
  migration.
- Enhance NUM with `zmk-auto-layer`: replace the `&mo 2` thumb binding at
  base position 38 with a hold-tap/tap-dance wrapper where hold remains
  `&mo 2`, tap enters `num_word 2`, and double-tap enters sticky layer 2.
  The previous tap action was a no-op; existing NUM layer bindings and
  indices remain unchanged.
- Add a `zmk-tri-state` Alt-Tab swapper at ARROW position 15 (currently
  `&trans`; this is the key that is `&mc_screenshot` on BASE) using
  `&kt LALT`, `&kp TAB`, `&kt LALT`, with ignored layers/positions so it
  terminates properly.
- Remove dead/unused definitions (`hm_l`, `mc_find`, `mc_save`,
  `mc_save_esc`, `mc_seln`, unused accent wrappers) unless a new binding
  uses them; keep all actually bound behaviors.
- Keep the runtime host-OS selector (`src/behavior_host_os.c`) and its C
  tests for Linux/Windows shortcuts (redo, screenshot, task manager,
  taskbar). Remove only the accent wrapping/dispatch from the keymap.

### Full `zmk-unicode` accent migration

- Delete all `ac_*_linux`, `ac_*_windows`, `ac_*_l/u` wrappers and mod-morph
  behaviors for accents; ACCENTS layer keys bind `&uc 0xCP_LOWER 0xCP_UPPER`
  directly with uppercase handled by Shift automatically.
- Keep existing ACCENTS positions for all currently bound characters and bind
  the orphan `ë/Ë`/`ü/Ü` plus French extras in free slots. Concrete ACCENTS
  layout:
  - Row 0 (unchanged positions): Q `â/Â` `0xE2/0xC2`, W `è/È`
    `0xE8/0xC8`, E `é/É` `0xE9/0xC9`, R `ê/Ê` `0xEA/0xCA`, T `€` `0x20AC/0`,
    Y `²/³` `0xB2/0xB3` (Shift enhancement), U `ù/Ù` `0xF9/0xD9`, I `î/Î`
    `0xEE/0xCE`, O `ô/Ô` `0xF4/0xD4`, P `œ/Œ` `0x153/0x152`.
  - Row 1: A `à/À` `0xE0/0xC0` (existing), S `ë/Ë` `0xEB/0xCB`,
    D `ü/Ü` `0xFC/0xDC`, F `ÿ/Ÿ` `0xFF/0x178`, G `æ/Æ` `0xE6/0xC6`,
    position 15 `«` `0xAB/0`, position 16 `»` `0xBB/0`, H `û/Û`
    `0xFB/0xDB` (existing), J `’` `0x2019/0`, K `ï/Ï` `0xEF/0xCF` (existing);
    L and `'` stay `&trans`.
  - Row 2: C `ç/Ç` `0xE7/0xC7` (existing); all other positions stay `&trans`.
- Configure `&uc` default mode to Linux (`UC_MODE_LINUX`, Ctrl+Shift+U);
  select `UC_MODE_WIN_ALT` (Windows HexNumpad) for Windows by default, with
  SERVICE-layer bindings to switch explicitly to `UC_SET_LINUX`,
  `UC_SET_LINUX_ALT`, `UC_SET_WIN_COMPOSE`, `UC_SET_WIN_ALT`, `UC_SET_MACOS`,
  `UC_SET_EMACS` as needed. Place those six explicit mode keys on free
  SERVICE positions: 17 Linux, 18 Linux-alt, 20 Windows HexNumpad, 21
  WinCompose, 29 macOS, 30 Emacs; document them in README/AGENTS.
- Extend `roba,behavior-host-os` (or add a small companion wrapper) so the
  existing `SERVICE+T` host toggle also selects the matching `zmk-unicode`
  input mode (Linux → configured Linux mode, Windows → configured Windows
  mode) via the `&uc` behavior. Document that explicit UC mode overrides last
  until the next host toggle. Update the native C harness tests for this.
- Update root README/AGENTS docs with the new host setup:
  Linux IBus/Ctrl+Shift+U (and Linux-alt fallback), Windows HexNumpad
  registry command and/or WinCompose installation (the exact mode chosen at
  runtime), and the fact that Compose/Alt-code sequences are no longer used.

## CI, tests, docs, and host widget

- Update `build.yaml` board targets to `xiao_ble//zmk`; keep three targets.
  Pin `build.yml` reusable workflow to the chosen ZMK SHA, add concurrency
  cancellation, and verify both `roBa_R` and `roBa_L` build; confirm CI logs
  show official `input_pmw3610` and KeyBeacon in `roBa_R`.
- Fix `draw.yml` path triggers (`boards/shields/roBa/roBa.dtsi`,
  `config/roBa.json`, `config/roBa/**`), pin keymap-drawer action/version,
  add concurrency, and update `keymap-drawer/config.yaml` for
  `zmk-helpers`.
- Add `.github/workflows/test.yml` running `python3 -m unittest discover -s
  tests`, daemon `pytest`, shell syntax/lint, and a native Qt/KF6 plugin
  CMake build if Ubuntu packages are available; fail on test errors.
- Rewrite `tests/test_host_os.py` for the new architecture:
  - C harness tests for host-OS behavior and unicode mode sync,
  - assertions on pinned west revisions (40-hex SHAs, no floating branches),
  - board target and KeyBeacon central-only config,
  - official PMW3610 overlay properties and input-processor layer overrides,
  - `&uc` accent codepoints/layer labels and layer count 43 per layer,
  - draw workflow paths and pinned actions.
  Keep `tests/test_keybeacon_config.py` (update only if structure requires).
- Host widget fixes: make `uninstall.sh` remove both KeyBeacon and Easy
  Effects Profile applets/plugin when installed; pin Python dependency
  versions to the currently verified set; document/verify in CI. Keep daemon
  protocol/property behavior compatible.
- Hygiene and docs:
  - add root MIT `LICENSE` matching existing SPDX headers (or document if
    user prefers another license),
  - expand `.gitignore` (`.venv/`, build outputs, caches, `.uf2`),
  - remove `boards/shields/roBa/roBa.keymap`, remove UTF-8 BOM from
    `roBa.zmk.yml`, remove stale `right_encoder` from `config/roBa.json` if
    keymap-drawer still renders correctly,
  - update `AGENTS.md` and `README.md` to match actual bindings, modules,
    pins, build/test commands, and Unicode host setup; update KeyBeacon docs
    only where behavior/config references changed.

## Verification and acceptance

- All repo unit tests and daemon tests pass locally.
- GitHub Actions build passes for `roBa_R`, `roBa_L`, and `settings_reset` on
  pinned ZMK `main`/Zephyr 4.1; logs confirm built-in PMW3610 driver and
  KeyBeacon are compiled where expected; no floating west/workflow refs.
- Draw workflow succeeds and regenerates YAML/SVG without drift; new module
  macros parse correctly.
- CI test workflow passes (including new architecture tests and shell/native
  checks where applicable).
- Manual hardware smoke test after flashing is recommended for trackball
  orientation/sensitivity, scroll scaling, AutoMouse sensitivity, Unicode
  mode on the user's Linux/Windows hosts, KeyBeacon probe, and the new
  swapper/smart-NUM behavior.

## Risks and mitigations

- **KeyBeacon vs newest ZMK main**: verify early in CI; pin to the nearest
  verified main commit if needed, never drop KeyBeacon.
- **Full Unicode migration changes host behavior**: replace old Compose/Alt
  tests/docs intentionally; document setup and provide explicit uc mode
  keys and host-toggle sync.
- **Official driver behavior differences**: orientation/scroll/AutoMouse
  values are mathematically mapped; tune values after hardware smoke test.
- **zmk-helpers parsing**: configure keymap-drawer `parse_config` and keep
  draw CI checking it.
- **Zephyr 4.1 HWMv2 board/variant and module API changes**: update board
  target and shield metadata; fix compile errors against pinned APIs.

## Left to the builder

Choose exact free ACCENTS key slots for the new characters, exact
`zmk-helpers` syntax/layout and include file names, exact initial scroll
scaler tuning values, the final Unicode default mode if HexNumpad tests
poorly on the user's Windows host, and the exact native-plugin CI package
approach if Ubuntu's Qt6/KF6 packages differ.
