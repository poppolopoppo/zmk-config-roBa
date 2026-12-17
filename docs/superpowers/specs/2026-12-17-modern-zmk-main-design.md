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

- Pin ZMK to a recent `main` commit running Zephyr 4.1, and pin Zephyr and all
  external modules to exact revisions.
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
- Do not leave floating branches/SHAs in our manifest, module pins, or CI
  workflows/actions.
- Do not introduce a second accent mechanism alongside `zmk-unicode`.
- Do not break the split roles or the trackball on the right/central half.

## Constraints and compatibility decisions

- Target board becomes `xiao_ble//zmk` in `build.yaml` for all three targets;
  shields stay out-of-tree as `roBa_L`, `roBa_R`, and `settings_reset`.
- **ZMK pin:** `4dd95d7840eb3d5a3f59bb29fbf1ab054715ef85` (main,
  2026-10-09). This is deliberately inside KeyBeacon `v1.4.4`'s verified
  known-good range. No newer upstream KeyBeacon release exists as of this
  design (main HEAD equals `v1.4.4`), and KeyBeacon's CMake check probes
  symbols rather than comparing the SHA range; staying inside the verified
  range avoids an unvalidated out-of-range build.
- **Zephyr pin:** explicitly override the imported Zephyr project in
  `config/west.yml` to the exact commit of `v4.1.0+zmk-fixes` referenced by
  the pinned ZMK manifest (expected `10ba6d0cb38bc3d258775d27982f707599320085`;
  verify the resolved SHA during implementation and use that full SHA with
  the trimmed import allowlist/blocklist used by urob/zmk-config).
- **Module pins** (exact commits, paths matching urob/zmk-config so
  keymap-drawer can find headers):
  - `zmk-helpers`: `7bcba18fc8df27303eb92a435d33ea870cc51f98`
    (path `modules/zmk/helpers`)
  - `zmk-auto-layer`: `b50d514219c5ad61198f9a8be137c59d0674b11c`
    (path `modules/zmk/auto-layer`)
  - `zmk-unicode`: `a1ee16236de5f912a57cd4fe619b0d63b94ea9e5`
    (path `modules/zmk/unicode`)
  - `zmk-tri-state`: `c08969627245adeddbcdb6dfc1a4c167c04160e2`
    (path `modules/zmk/tri-state`)
  If a module pin does not build against ZMK `4dd95d7`, move only that module
  to a nearby exact commit that does; keep ZMK inside KeyBeacon's verified
  range.
- **KeyBeacon pin:** exact commit
  `2082ac9366de6baf30065e45351700aee4f8dfbc` (`v1.4.4`), pinned by SHA and
  commented with the tag. Build it early in CI. Keep KeyBeacon config
  central-only: `CONFIG_ZMK_KEYBEACON=y`, `CONFIG_ZMK_KEYBEACON_KEYMAP=n` on
  `roBa_R` only. Never drop KeyBeacon or use
  `CONFIG_ZMK_KEYBEACON_ALLOW_INCOMPATIBLE_ZMK` without explicit user
  approval. Update `tests/test_keybeacon_config.py` to assert the exact SHA.
- **CI refs:** pin the reusable build workflow to the same ZMK SHA as the
  manifest; pin keymap-drawer action to its `v0.23.0` commit and pass
  `install_version: "0.23.0"`; pin all test-workflow actions to exact SHAs.
- Our tests assert exact revisions for our manifest projects (ZMK, Zephyr,
  four modules, KeyBeacon) and no floating branches in our manifest/workflows.

## Firmware and trackball design

### Official PMW3610 driver

- Remove `zmk-pmw3610-driver` from `config/west.yml` and all
  `CONFIG_PMW3610_*` options from `roBa_R.conf`. Delete the old `&trackball {
  automouse-layer = <4>; scroll-layers = <5>; ... }` block from
  `config/roBa.keymap`.
- Use Zephyr's `pixart,pmw3610` binding in `roBa_R.overlay`:
  - replace `irq-gpios` with
    `motion-gpios = <&gpio0 2 (GPIO_ACTIVE_LOW | GPIO_PULL_UP)>`; remove
    `snipe-layers`; preserve SPI pinctrl/CS/frequency,
  - include `<zephyr/dt-bindings/input/input-event-codes.h>` and
    `<input/processors.dtsi>` explicitly where `INPUT_REL_X/Y` and
    processors are used,
  - `zephyr,axis-x = <INPUT_REL_X>`, `zephyr,axis-y = <INPUT_REL_Y>`,
  - `res-cpi = <800>`, `smart-mode;`, `invert-y;`. The old kumamuk driver
    with `ORIENTATION_180` and no `INVERT_X/Y` mapped `x = raw_x`,
    `y = -raw_y`; official driver defaults to `x = raw_x`, `y = raw_y`, so
    only `invert-y` reproduces the current orientation (verify on hardware),
  - keep `CONFIG_SPI=y`, `CONFIG_INPUT=y`, `CONFIG_ZMK_POINTING=y`; add
    `CONFIG_INPUT_PMW3610=y` explicitly only if Zephyr does not auto-enable it.
- Remove driver automation properties; configure the input listener with
  layer override children in the keymap/overlay.

### Equivalent input-processor behavior

- **Base movement:** normal cursor movement plus `zip_temp_layer 4 700` for
  AutoMouse layer 4 with 700 ms timeout. The old driver's movement threshold
  of 2 has no direct stock-processor equivalent; accept AutoMouse starting on
  any reported motion, or add a tiny threshold processor only if physical
  testing shows it is needed.
- **Layer 5 (`SCROLL`):** override child `layers = <5>` **without
  `process-next;`** so the base temp-layer chain is skipped and scrolling
  never activates AutoMouse layer 4 (matches old `input_mode == MOVE` only
  behavior). Processors: `zip_xy_to_scroll_mapper`, `zip_scroll_scaler 1 16`
  (approximates old `SCROLL_TICK=16`, tune after flashing),
  `zip_scroll_transform (INPUT_TRANSFORM_Y_INVERT)` to preserve the old wheel
  sign. Do not include an X scroll transform: the old driver mapped
  `HWHEEL = +sign(raw_x)` and `WHEEL = +sign(raw_y)`; the new chain with
  driver `(raw_x, -raw_y)` already matches X and needs Y inverted to match.
  The old code emitted one axis at a time with a strict `>16` threshold; note
  the remainder scaler can emit both axes independently and tune after
  hardware testing.
- **Layer 7 (`SNIPE`):** override child `layers = <7>` **without
  `process-next;`**; `zip_xy_scaler 3 8` approximates 800 CPI × 3/8 = 300
  CPI, matching the old effective snipe CPI (1200 / 4).
- Keep `MOUSE` and `SNIPE` button bindings and `SCROLL` MB4/MB5 bindings.
- Overlapping-layer semantics: ZMK layer overrides use "any active layer",
  unlike the old `highest_layer_active()` check; order override children
  deliberately (define `scroller` before `sniper`) and document that holding
  SCROLL/SNIPE together favors the first matching override.
- The Zephyr driver's built-in low-power timing replaces the old
  `RUN_DOWNSHIFT_TIME_MS`/`REST1_SAMPLE_TIME_MS` tuning; document this and
  keep `smart-mode`.

### Keymap structure and modules

- Split `config/roBa.keymap` into readable includes (e.g.
  `config/roBa/behaviors.dtsi`, `combos.dtsi`, `macros.dtsi`, `layers.dtsi`,
  `accents.dtsi`) using `zmk-helpers` macros (`ZMK_LAYER`, `ZMK_COMBO`,
  `ZMK_HOLD_TAP`, `ZMK_TAP_DANCE`, key labels). `ZMK_LAYER` uses
  `display-name`; KeyBeacon reads layer names via `zmk_keymap_layer_name`
  (verify `display-name` support in the pinned module/KeyBeacon build).
- Preserve all layer indices and labels:
  0 `BASE`, 1 `FUNCTION`, 2 `NUM`, 3 `ARROW`, 4 `MOUSE`, 5 `SCROLL`,
  6 `SERVICE`, 7 `SNIPE`, 8 `GAMING`, 9 `ACCENTS`; every layer has 43
  bindings including row 3 (all `&trans` on ACCENTS).
- Preserve every existing combo's keys, timeout (`40 ms`), layer list (all vs
  layers 0/2), and `require-prior-idle-ms` (100/175) exactly. Use
  `ZMK_COMBO` with explicit timeout/prior-idle/layer arguments, or keep raw
  combo DT nodes if that preserves values more clearly; add tests for combo
  config.
- Preserve `lt_to_layer_0` / `lt_to_layer_0_space` behavior (its `&to 0` tap
  path resets active layers and was inherited from the original RoBa config);
  add a comment documenting this and do not change its semantics in this
  migration.
- **Smart NUM:** implement exactly as nested behaviors:
  - `ZMK_HOLD_TAP(smart_num, bindings = <&mo>, <&num_dance>; ...)` with
    hold `&mo 2`, tap `&num_dance`;
  - `ZMK_TAP_DANCE(num_dance, bindings = <&num_word 2>, <&sl 2>;
    tapping-term-ms = <200>;)`;
  - override `&num_word` so `continue-list` includes every NUM-layer key
    that should keep the layer alive (all digits plus symbols such as
    `MINUS PLUS SLASH ASTERISK PERIOD EQUAL CARET AMPERSAND TILDE
    LEFT_PARENTHESIS RIGHT_PARENTHESIS UNDERSCORE EXCLAMATION AT_SIGN HASH
    DOLLAR PERCENT GRAVE LEFT_BRACKET RIGHT_BRACKET LEFT_BRACE RIGHT_BRACE
    BACKSLASH PIPE BACKSPACE DELETE`) and keep/configure `ignore-numbers` as
    appropriate. The previous tap on `&mo 2` was a no-op; hold behavior stays
    identical. Add tests/build smoke for hold, tap, double-tap, and sticky
    interaction.
- **Alt-Tab swapper:** add `zmk-tri-state` behavior `&swapper` at ARROW
  position 15 (currently `&trans`; on BASE that key is `&mc_screenshot`, so
  holding ARROW+that key becomes Alt-Tab; screenshot remains available
  without holding ARROW). Pin exact config:
  `bindings = <&kt LALT>, <&kp TAB>, <&kt LALT>; ignored-key-positions = <6
  15>;` (position 6 is ARROW's `LS(TAB)` for reverse-tab),
  `ignored-layers = <3>; end-on-layer-deactivation = <3>; timeout-ms = <1000>;`
  — verify forward/reverse tab and release behavior on hardware.
- Keep the runtime host-OS selector (`src/behavior_host_os.c`) and its C
  tests for Linux/Windows shortcuts (redo, screenshot, task manager,
  taskbar). Remove only the accent wrapping/dispatch from the keymap.
- Clean dead/unused definitions (`hm_l`, `mc_find`, `mc_save`,
  `mc_save_esc`, `mc_seln`, unused accent wrappers) unless a new binding
  uses them; keep all actually bound behaviors.

### Full `zmk-unicode` accent migration

- Delete all `ac_*_linux`, `ac_*_windows`, `ac_*_l/u` wrappers and mod-morph
  behaviors for accents; ACCENTS layer keys bind `&uc 0xCP_LOWER 0xCP_UPPER`
  directly with uppercase handled by Shift automatically. `CP2 = 0` means
  Shift produces the same glyph (not "no uppercase"); document this in the
  keymap/comments. All proposed characters are BMP.
- Keep existing ACCENTS positions for all currently bound characters and bind
  the orphan `ë/Ë`/`ü/Ü` plus French extras in free slots. Concrete ACCENTS
  layout (row 3 all `&trans`);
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
- Configure `&uc` default mode to Linux (`UC_MODE_LINUX`, Ctrl+Shift+U) and
  Windows default to **WinCompose** (`UC_MODE_WIN_COMPOSE`, the module
  author's recommended mode), with SERVICE-layer bindings to switch
  explicitly to `UC_SET_LINUX`, `UC_SET_LINUX_ALT`, `UC_SET_WIN_COMPOSE`,
  `UC_SET_WIN_ALT` (HexNumpad fallback), `UC_SET_MACOS`, `UC_SET_EMACS`.
  Place those six explicit mode keys on free SERVICE positions: 17 Linux,
  18 Linux-alt, 20 Windows WinCompose, 21 Windows HexNumpad, 29 macOS, 30
  Emacs; document them in README/AGENTS.
- **Host-OS toggle → Unicode mode sync:** extend `roba,behavior-host-os`
  binding schema with optional `unicode-behavior` phandle (pointing at `&uc`)
  and integer `linux-unicode-mode`/`windows-unicode-mode` properties
  (defaults `UC_MODE_LINUX` and `UC_MODE_WIN_COMPOSE`). In
  `src/behavior_host_os.c`, capture the unicode behavior device name from the
  phandle at build time (same `DEVICE_DT_NAME` pattern as `os-select`'s
  `bindings`) and on every successful OS mode change invoke a binding via
  `zmk_behavior_invoke_binding` with `param1 = UC_SELECT_INPUT_MODE`
  (`0xffffff`) and `param2 = selected mode`. Update the binding YAML, keymap
  node properties, and C harness tests for this path. Explicit SERVICE mode
  keys override the mode until the next host toggle.
- Update root README/AGENTS docs with the new host setup: Linux IBus/Ctrl+
  Shift+U (`UC_MODE_LINUX`) and Linux-alt fallback; Windows **WinCompose**
  recommendation/install (and HexNumpad registry fallback: `reg add "HKCU\
  Control Panel\Input Method" -v EnableHexNumpad -t REG_SZ -d 1`, reboot);
  state that Compose/Alt-code sequences are no longer used.

## CI, tests, docs, and host widget

- Update `build.yaml` board targets to `xiao_ble//zmk`; keep all three targets
  (`roBa_R`, `roBa_L`, `settings_reset`). Pin `build.yml` reusable workflow to
  the chosen ZMK SHA, add concurrency cancellation, and confirm CI logs show
  official `input_pmw3610` and KeyBeacon in `roBa_R` (and no KeyBeacon in
  `roBa_L`/settings_reset).
- Fix `draw.yml` path triggers (`boards/shields/roBa/roBa.dtsi`,
  `config/roBa.json`, `config/roBa/**`), pin keymap-drawer action to the
  `v0.23.0` commit, pass `install_version: "0.23.0"`, add concurrency, and
  update `keymap-drawer/config.yaml`:
  `zmk_additional_includes: ["modules/zmk/helpers/include",
  "modules/zmk/unicode/include", "modules/zmk/unicode/dts",
  "modules/zmk/auto-layer/dts"]` plus any config include dir needed for
  split keymap files; update `raw_binding_map` to replace `&ac_*` entries with
  `&uc` glyph mappings, mode keys, smart-num/tap-dance, and swapper labels.
- Add `.github/workflows/test.yml` (Python 3.11; install PyYAML, daemon
  `pytest`/package deps; shellcheck/bash -n; native plugin CMake build with
  Ubuntu Qt6/KF6 dev packages required or explicitly documented skip if
  unavailable; pin actions to SHAs) running `python3 -m unittest discover -s
  tests` and daemon `pytest`; fail on test errors.
- Rewrite tests for the new architecture (parse preprocessed/included keymap
  or shared source loader instead of brittle 8-space regexes):
  - C harness tests for host-OS behavior + unicode mode sync invocation,
  - manifest/workflow pin assertions for our projects (exact SHAs; ZMK,
    Zephyr, modules, KeyBeacon; workflow SHA; keymap-drawer version),
  - board target `xiao_ble//zmk` and KeyBeacon central-only config,
  - official PMW3610 overlay properties (`motion-gpios`, no old `irq-gpios`/
    `snipe-layers`, no old `&trackball` block) and layer override config
    (`scroller` no process-next, `sniper` no process-next, scaler/transform/
    temp-layer values),
  - `&uc` codepoints, row counts 43 per layer, layer display-names/labels,
    combo timeout/idle/layer preservation, SERVICE mode keys,
  - draw workflow paths and config includes; KeyBeacon tests use exact SHA
    and new layer-node/display-name structure.
  Keep `tests/test_keybeacon_config.py` updated accordingly.
- Host widget fixes: make `uninstall.sh` remove both KeyBeacon and Easy
  Effects Profile applets/plugin when installed; pin Python dependency
  versions to the currently verified set; document/verify in CI. Keep daemon
  protocol/property behavior compatible.
- Hygiene and docs:
  - add root MIT `LICENSE` matching existing SPDX headers (or document if
    user prefers another license),
  - expand `.gitignore` (`.venv/`, build outputs, caches, `.uf2`),
  - remove `boards/shields/roBa/roBa.keymap`, remove UTF-8 BOM from
    `roBa.zmk.yml`, update `requires` to the correct new ZMK board identifier
    (verify `xiao_ble` vs variant requirement), remove stale `right_encoder`
    from `config/roBa.json` if keymap-drawer still renders correctly,
  - update `AGENTS.md` and `README.md` to match actual bindings, modules,
    pins, build/test commands, and Unicode host setup (correct existing
    home-row/43-key/timing drift); update KeyBeacon docs only where
    behavior/config references changed.

## Verification and acceptance

- All repo unit tests and daemon tests pass locally; tests no longer assert
  removed Compose/Alt-code macros or old PMW config.
- GitHub Actions build passes for all three targets (`roBa_R`, `roBa_L`,
  `settings_reset`) on pinned ZMK `main`/Zephyr 4.1; logs confirm built-in
  PMW3610 driver and KeyBeacon are compiled where expected; no floating
  west/workflow refs in our manifest.
- Draw workflow succeeds and regenerates YAML/SVG without drift; new module
  macros/includes parse correctly.
- CI test workflow passes (including new architecture tests and shell/native
  checks).
- Manual hardware smoke test after flashing is recommended for trackball
  orientation/scroll directions/sensitivity, AutoMouse sensitivity, Unicode
  mode on Linux/Windows hosts (including WinCompose/IBus setup), KeyBeacon
  probe, smart NUM, and Alt-Tab swapper.

## Risks and mitigations

- **KeyBeacon vs ZMK main**: pin inside v1.4.4 known-good range (`4dd95d7`);
  verify build early; keep KeyBeacon never disabled. If module pins conflict
  with that ZMK commit, move modules, not ZMK outside range without user
  approval.
- **Full Unicode migration changes host behavior**: replace old Compose/Alt
  tests/docs intentionally; document IBus/WinCompose and HexNumpad fallback;
  expose explicit uc mode keys and host-toggle sync.
- **Official driver behavior differences**: orientation sign checked from
  driver math (`invert-y`), scroll sign uses Y-invert; AutoMouse threshold and
  scroll tick approximations need hardware tuning. Keep override children
  without `process-next` so scrolling/sniping never activates AutoMouse layer.
- **zmk-helpers parsing/KeyBeacon labels**: configure draw includes/raw maps
  and verify display-name parsing; preserve combo parameters explicitly.
- **Zephyr 4.1 HWMv2 board/variant and module API changes**: update board
  target/shield metadata; fix compile errors against pinned APIs.

## Left to the builder

Exact final scroll scaler tuning after hardware test, exact WinCompose vs
HexNumpad host preference if user's Windows setup changes, exact `test.yml`
apt package names/Qt plugin CI invocation, and exact `ZMK_COMBO` vs raw-DT
choice for preserving combo config verbatim.
