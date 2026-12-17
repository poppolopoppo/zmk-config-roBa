# Modern ZMK main / Zephyr 4.x Rewrite Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace RoBa's old ZMK v0.3 + kumamuk PMW3610 + custom Compose/Alt accent setup with a pinned ZMK main/Zephyr 4.1 stack, official Zephyr PMW3610 input-processors, advanced urob modules, direct `zmk-unicode` accents, accurate docs/tests, and CI coverage while preserving all user-facing functionality and KeyBeacon.

**Architecture:** A single worktree (`feat/modern-zmk-main`) changes the firmware manifest/build targets, trackball overlay/config, custom host-OS C behavior (now syncing `zmk-unicode` mode), keymap into zmk-helpers includes, CI workflows, host widget cleanup, tests, and docs. Keymap layer indices/labels and existing combos/bindings are preserved; ACCENTS moves from OS-specific macro/mod-morph definitions to direct `&uc` bindings.

**Tech Stack:** ZMK main `4dd95d7840eb3d5a3f59bb29fbf1ab054715ef85`, Zephyr `v4.1.0+zmk-fixes` pinned commit, `zmk-helpers`, `zmk-auto-layer`, `zmk-tri-state`, `zmk-unicode`, KeyBeacon v1.4.4, GH Actions, Ubuntu Python/CMake test job.

**Spec:** `docs/superpowers/specs/2026-12-17-modern-zmk-main-design.md`

## Global Constraints

- ZMK pin: `4dd95d7840eb3d5a3f59bb29fbf1ab054715ef85`; Zephyr exact commit of `v4.1.0+zmk-fixes` (`10ba6d0cb38bc3d258775d27982f707599320085` verify) explicitly overridden in `config/west.yml`.
- Module exact SHAs: helpers `7bcba18fc8df27303eb92a435d33ea870cc51f98`, auto-layer `b50d514219c5ad61198f9a8be137c59d0674b11c`, unicode `a1ee16236de5f912a57cd4fe619b0d63b94ea9e5`, tri-state `c08969627245adeddbcdb6dfc1a4c167c04160e2`.
- KeyBeacon pin: `2082ac9366de6baf30065e45351700aee4f8dfbc` (v1.4.4), central-only `CONFIG_ZMK_KEYBEACON=y` + `CONFIG_ZMK_KEYBEACON_KEYMAP=n`.
- Board target `xiao_ble//zmk`; keep targets `roBa_R`, `roBa_L`, `settings_reset`.
- Preserve all 10 layer indices/labels (`BASE`, `FUNCTION`, `NUM`, `ARROW`, `MOUSE`, `SCROLL`, `SERVICE`, `SNIPE`, `GAMING`, `ACCENTS`), 43 bindings per layer, existing actions/combos/timeouts/prior-idle, and `lt_to_layer_0` semantics.
- ACCENTS direct `&uc` layout per spec;`&uc` default Linux (`UC_MODE_LINUX`), Windows target `UC_MODE_WIN_COMPOSE`; SERVICE mode keys 17/18/20/21/29/30.
- No floating branches in our manifest/workflows; no `CONFIG_ZMK_KEYBEACON_ALLOW_INCOMPATIBLE_ZMK`.
- Tests must pass locally; all three firmware targets must build in CI; independent review after implementation, then fix necessary issues.

## Review Focus

- Scrolling or sniping must never re-activate AutoMouse layer 4 (`scroller`/`sniper` overrides omit `process-next`).
- Old trackball properties must not survive into DTS validation (`&trackball` block, `irq-gpios`, `snipe-layers`, old `CONFIG_PMW3610_*`).
- Existing combo timing/layer/idle semantics and KeyBeacon layer indices/labels must remain unchanged after zmk-helpers rewrite.
- Host-OS toggle must synchronize `&uc` mode and never break existing shortcut OS selection.
- Unicode accent bindings must preserve existing characters and add `ë/ü`, `ÿ/æ`, `«/»`, `’`, `²/³` Shift, with 43 entries including ACCENTS row 3.
- `test.yml` and draw workflow must actually run (no silent skip) and pins must be asserted for our manifest projects.

---

### Task 1: Pinned manifest, board targets, and workflow metadata

**Files:**
- Modify: `config/west.yml`, `build.yaml`, `.github/workflows/build.yml`, `boards/shields/roBa/roBa.zmk.yml`
- Test: `tests/test_keybeacon_config.py`

**Interfaces:**
- Consumes: pinned ZMK/module/KeyBeacon SHAs above.
- Produces: reproducible build matrix/board targets and manifest.

- [ ] Update `config/west.yml`: remove `kumamuk-git` remote/project; add `zephyrproject-rtos`/`urob`/`ykiewang` remote as needed; keep `zmk` pinned `4dd95d784...`; add explicit `zephyr` project `revision: 10ba6d0cb38bc3d258775d27982f707599320085` with `clone-depth: 1` and `import: name-allowlist/blocklist` compatible with urob; add four urob module projects with exact SHAs and `path: modules/zmk/...`; add KeyBeacon exact SHA.
- [ ] Update `build.yaml`: all targets board `xiao_ble//zmk`.
- [ ] Update `build.yml`: reusable workflow ref pinned to ZMK SHA, add `concurrency` group cancel-in-progress.
- [ ] Remove UTF-8 BOM in `roBa.zmk.yml`, set `requires: [xiao_ble]` (verify CI shield resolution; adjust if ZMK expects another identifier).
- [ ] Update `test_keybeacon_config.py` assertions to exact KeyBeacon SHA and updated layer/label structure; add manifest pin assertions. Run tests after updating code later in Task 3/4 (or let failures drive).

### Task 2: Official PMW3610 driver and input processors

**Files:**
- Modify: `boards/shields/roBa/roBa_R.overlay`, `roBa_R.conf`, `roBa_L.conf`
- Modify: keymap later in Task 4 (delete old `&trackball` block)

**Interfaces:**
- Produces: `trackball_listener` with base `zip_temp_layer 4 700`, `scroller` layer 5 (`zip_xy_to_scroll_mapper`, `zip_scroll_scaler 1 16`, `zip_scroll_transform (INPUT_TRANSFORM_Y_INVERT)`, no process-next), `sniper` layer 7 (`zip_xy_scaler 3 8`, no process-next).

- [ ] Add includes and replace trackball node in overlay: `motion-gpios`, `zephyr,axis-x/y`, `res-cpi=<800>`, `invert-y`, `smart-mode`; remove `irq-gpios`, `snipe-layers`.
- [ ] Add input-processor listener config in overlay as above with explicit `<input/processors.dtsi>`, `<zephyr/dt-bindings/input/input-event-codes.h>`, `<dt-bindings/zmk/input_transform.h>`.
- [ ] Replace `roBa_R.conf` PMW3610 Kconfig block with official `CONFIG_INPUT_PMW3610=y` if needed (keep SPI/INPUT/POINTING, KeyBeacon, Studio, battery); clean `roBa_L.conf` (remove unused pointing only if build passes).
- [ ] Update/add overlay tests in Task 5.

### Task 3: Host-OS behavior unicode sync and bindings

**Files:**
- Modify: `src/behavior_host_os.c`, `dts/bindings/behaviors/roba,behavior-host-os.yaml`
- Test: `tests/test_host_os.py`

**Interfaces:**
- `roba,behavior-host-os` properties: `unicode-behavior` phandle required; `linux-unicode-mode` int default 1; `windows-unicode-mode` int default 3.
- C behavior on OS mode change invokes unicode behavior with `param1=0xffffff`, `param2=selected mode` via `zmk_behavior_invoke_binding`.

- [ ] Extend binding YAML schema and keymap `host_os` node with `unicode-behavior = <&uc>; linux-unicode-mode = <1>; windows-unicode-mode = <3>;` (or DT default properties).
- [ ] Implement config struct/capture in `behavior_host_os.c` and invoke sync on successful `ROBA_OS_LINUX`/`WINDOWS`/`TOGGLE`; preserve existing opaque behavior and metadata.
- [ ] Update native C harness stubs/tests to assert unicode invocation params/behavior name and existing state transitions.

### Task 4: Keymap rewrite with zmk-helpers, unicode accents, smart NUM, swapper

**Files:**
- Rewrite `config/roBa.keymap` + create `config/roBa/behaviors.dtsi`, `combos.dtsi`, `layers.dtsi` (or equivalent includes)
- Modify `keymap-drawer/config.yaml`

**Interfaces:**
- Preserves all 10 layers/indices/labels, combos (exact timeout/idle/layers), macros/behaviors currently bound, `lt_to_layer_0`; removes accent macros/mod-morphs/wrappers/hm_l/dead macros.
- Adds `smart_num` hold-tap/tap-dance with `&num_word 2` and customized `&num_word continue-list`; `swapper` tri-state at ARROW pos15 with exact ignored/timeout config; SERVICE positions 17/18/20/21/29/30 `&uc UC_SET_*`; ACCENTS direct `&uc` layout.

- [ ] Build new keymap includes using `zmk-helpers` (`ZMK_LAYER`/`ZMK_COMBO`/`ZMK_HOLD_TAP`/`ZMK_TAP_DANCE`); preserve exact combos/layer ordering/sensor bindings and non-accent behavior definitions. Set `&uc { default-mode = <UC_MODE_LINUX>; }`, `&num_word { continue-list = <...>; }`.
- [ ] Replace ACCENTS bindings with direct `&uc CP1 CP2` per spec (row 3 trans), bind `ë/ü`, extras, `²/³` Shift; add comments explaining `CP2=0`.
- [ ] Replace BASE pos38 `&mo 2` with smart_num wrapper; add swapper at ARROW pos15; add SERVICE UC mode keys; keep `SERVICE+T` `&host_os ROBA_OS_TOGGLE` synced.
- [ ] Remove old `&trackball` block and dead definitions; ensure keymap-drawer config has module includes and raw binding mappings.

### Task 5: Tests, CI test workflow, draw workflow and keymap-drawer config

**Files:**
- Rewrite `tests/test_host_os.py`; modify `tests/test_keybeacon_config.py`
- Add `.github/workflows/test.yml`; modify `.github/workflows/draw.yml`, `keymap-drawer/config.yaml`

**Interfaces:**
- Tests parse included/preprocessed keymap or shared loader; assert pins, board target, official overlay/no old props, input processors no process-next, ACCENTS 43 entries/codepoints, layer names/labels/order, combo parameters, service keys, swapper/smart-num config, draw paths and config includes.
- `test.yml` installs PyYAML/pytest/daemon deps and builds native plugin with Ubuntu Qt/KF6 packages; runs repo unittest + daemon pytest + shell checks.

- [ ] Write new tests first/alongside implementation; replace old Compose/CP1252/PMW assertions.
- [ ] Update draw workflow paths, pinned action v0.23.0 commit + `install_version: "0.23.0"`, concurrency; update `keymap-drawer/config.yaml` `zmk_additional_includes`/`raw_binding_map`.
- [ ] Add `test.yml` with pinned actions and required checks.
- [ ] Run `python3 -m unittest discover -s tests` and daemon pytest; fix failures.

### Task 6: Host widget, docs, license, hygiene

**Files:**
- Modify `host/keybeacon-widget/uninstall.sh`, `host/keybeacon-widget/daemon/pyproject.toml` (pin verified deps if appropriate), `README.md`, `AGENTS.md`, `.gitignore`, `config/roBa.json`, `keymap-drawer/...`
- Add `LICENSE` (MIT)

**Interfaces:**
- Uninstall removes both `org.bek.keybeacon` and `org.bek.eeprofile` applets and shared native plugin when installed; docs reflect new ZMK/module/pin/Unicode host setup (`Compose` removed; Linux IBus, Windows WinCompose/HexNumpad); AGENTS corrected to actual bindings.

- [ ] Fix uninstall.sh eeprofile removal and add shell/doc notes; check daemon tests still pass.
- [ ] Add MIT LICENSE, expand `.gitignore`, remove `boards/shields/roBa/roBa.keymap`, remove stale `right_encoder` JSON if draw remains valid.
- [ ] Rewrite README/AGENTS sections for new architecture, layer map, build/test commands, pinned versions, Unicode modes and host setup; keep KeyBeacon docs accurate.

### Task 7: Full verification and independent review

- [ ] Run all repo tests, daemon pytest, `bash -n` scripts, `python3 -m py_compile` daemon?; commit changes in logical commits.
- [ ] Push branch and wait for GitHub build + draw + test workflows; inspect build logs for official `input_pmw3610` and KeyBeacon central-only; fix build errors (Zephyr pin, board variant, KeyBeacon compat, module macros) and iterate until green.
- [ ] Dispatch independent reviewer subagent on final branch; address findings, rerun tests/CI; report results.
