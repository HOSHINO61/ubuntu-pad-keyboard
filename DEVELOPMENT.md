# PAD-OSK — Developer Notes

For people who want to change the code, report a bug, or port it. User-facing install and feature docs live in [README.md](README.md).

> 中文版：[DEVELOPMENT.zh-CN.md](DEVELOPMENT.zh-CN.md)

---

## 1. What this is, and what it is not

PAD-OSK is a **GNOME Shell extension**. It draws a PC-layout on-screen keyboard inside the compositor and injects real key events through `Clutter.VirtualInputDevice`.

It is **not tied to a device**: there is no model name, DTS name or vendor check anywhere in the code. Anything running GNOME 46–50 on Wayland can install it; we have only tested two machines (one arm64 tablet, one amd64 desktop).

It does **not parasitise the system keyboard**: no patching of `keyboard.js`, no rewriting the shell's OSK layout, no taking over Fcitx5's candidate window. The keyboard, the settings card and the emoji layer are all drawn here.

It does **one thing**: provide a keyboard that never steals focus and reaches Electron apps. No input method, no clipboard manager, no system-wide gestures.

### Not this

- **Not an input method.** Chinese goes through IBus/Fcitx5; this extension only sends `Super+Space`.
- **Not an accessibility replacement.** The shell's own OSK still exists, and GDM's login screen uses it (this extension does not load there).
- **Not cross-desktop.** Plasma, Sway and Xfce are out of scope, for the reasons in the next section.

---

## 2. Why it has to be a shell extension

This is the design premise. Understand these two constraints before changing anything.

**Constraint 1: mutter refuses third-party injection.** It does not offer `zwp_virtual_keyboard_v1`, and it does not implement `wlr-layer-shell`. A userspace virtual keyboard has no valid injection path.

**Constraint 2: a normal window takes focus the moment it is tapped.** If the keyboard were a GTK window, tapping it would defocus the target entry and the text would land elsewhere. That is the dead end every external on-screen keyboard hits on Wayland.

A shell extension sidesteps both:

- `Clutter.VirtualInputDevice` produces input events inside the compositor. Every client sees them, exactly like a real keyboard.
- The UI is a shell chrome actor, not a window. It **never becomes the focus**.

A useful side effect: Chromium/Electron (Chrome, QQ, VS Code) never implement `zwp_text_input_v3`, but they do receive real key events, so typing works.

---

## 3. Requirements and compatibility

| Item | Requirement |
| --- | --- |
| Desktop | GNOME Shell 46 / 47 / 48 / 49 / 50 |
| Session | Wayland (X11 untested, unsupported) |
| Distro | Ubuntu 24.04 (GNOME 46) through 26.04 (GNOME 50); any GNOME distro works the same way |
| Architecture | `Architecture: all` — one package for arm64 and amd64 |
| Depends | `gnome-shell`, `libglib2.0-bin`; recommends `ibus` + `ibus-libpinyin` for Chinese |

`metadata.json` carries `shell-version: ["46","47","48","49","50"]`. Widening that list is not a one-line change — see section 10 for the evidence.

---

## 4. Repository layout

```
scripts/pad-osk-ext/        the extension (installed as
                            /usr/share/gnome-shell/extensions/pad-osk@local/)
  extension.js              all logic, single file, ~6600 lines
  metadata.json             uuid / version / shell-version
  stylesheet.css            a little static CSS (most styling is computed in JS)
  sounds/                   key clicks: blue.wav / brown.wav / red.wav
  icons/coolapk.png         brand mark for the About page
scripts/pad-osk-toggle.sh   CLI switch that writes the state file (installed as /usr/bin/pad-osk)
scripts/pad-osk.desktop     app-grid entry
po/zh_CN.po                 Simplified Chinese (English msgids are the source)
packaging/build-deb.sh      builds dist/pad-osk_<ver>_<arch>.deb
packaging/README.md         packaging details and troubleshooting
docs/                       project site sources (index / tech / dev)
                            note: docs/ and WEBSITE.md are .gitignored —
                            they are maintained and published outside the repo
```

There is **no build step** for the extension: the shell loads `extension.js` directly, and a change takes effect after a re-login. That is deliberate — any transpile or bundle step makes "change a line and look" slower.

---

## 5. Getting started

### 5.1 Build the deb from source

On Debian/Ubuntu (or anything with `dpkg-deb`):

```sh
sudo apt install dpkg-dev gettext
git clone https://github.com/HOSHINO61/ubuntu-pad-keyboard.git
cd ubuntu-pad-keyboard
sh packaging/build-deb.sh      # → dist/pad-osk_<ver>_all.deb
sudo apt install ./dist/pad-osk_<ver>_all.deb
```

`build-deb.sh` copies the source tree, compiles `po/*.po` with `msgfmt` into `locale/<lang>/LC_MESSAGES/`, fixes permissions (`DEBIAN` must be 0755 or `dpkg-deb` refuses to build), and calls `dpkg-deb --build --root-owner-group`.

### 5.2 The development loop

**The extension cannot be hot-reloaded on Wayland.** After editing `extension.js`, log out and back in. (`Alt+F2` → `r` only exists on X11, which is not our target.)

Use a symlink instead of reinstalling every time:

```sh
ln -sfn "$PWD/scripts/pad-osk-ext" \
  ~/.local/share/gnome-shell/extensions/pad-osk@local
# Do not keep a same-uuid copy in /usr/share as well: one shadows the other
```

Then `gnome-session-quit --logout` after each change.

### 5.3 Logs

```sh
journalctl --user -f -o cat /usr/bin/gnome-shell | grep pad-osk
```

`enable()` logs the version, whether gettext bound, and whether the shell OSK was disabled. `_reflow()` logs the measured panel width and its percentage of the screen, which is how sizes are tuned without screenshots.

---

## 6. Architecture

### 6.1 Lifecycle

The order inside `enable()` matters; do not reshuffle it:

1. Bind gettext (instance method first, module export as fallback)
2. Grab the Clutter seat and create a `KEYBOARD_DEVICE`; **bail out if that fails** — without injection there is no point drawing anything
3. Turn off the a11y shell keyboard, remembering its previous value
4. Initialise state (modifiers, repeat, widget reference arrays)
5. `_migrateConfig()` — one-time move of the old config directory to `~/.config/pad-osk`
6. `_loadConfig()`, restore size/theme/opacity/radius/background/emoji mode/key sound
7. Build actors: container (BinLayout) → panel (BoxLayout) → grip → settings card → emoji layer → key rows
8. `addTopChrome(container)` — **with no arguments**
9. Attach the settings card to `Main.uiGroup` (why: 7.6)
10. Connect allocation, panel-drag and `monitors-changed`
11. Watch the state file, start the modal-dialog poll
12. Import Quick Settings asynchronously and add the toggle

`disable()` must unwind in **reverse**: destroy the indicator, remove every timeout/monitor, detach the card, `removeChrome` + destroy the container, null out every reference, reset the module-level `THEME/OPACITY/RADIUS/BACKGROUND_URI`, restore the a11y setting, `_vdev = null`.

Those module-level globals survive across instances. Not resetting them in `disable()` leaks state into the next `enable()`.

### 6.2 Actor tree

```
Main.uiGroup
├── (top chrome) this._container        BinLayout, fills the work area
│   └── this._box                       the panel: radius, backdrop, opacity live here
│       ├── grip                         ⚙ / ⌄ / ✕
│       ├── this._settings               settings page content (inside the card, below)
│       ├── this._emojiPanel             emoji layer (mutually exclusive with the rows)
│       └── this._rowsBox                key rows
└── this._settingsCard                   floating settings card
```

The card is **not** inside `_container` because a top-chrome container's input region is only as large as its children's preferred size — anything painted outside is unclickable. It has to sit on `uiGroup`.

### 6.3 One touch, end to end

```
TOUCH_BEGIN
  → St.Button's internal click gesture
  → _attachRepeat's button-press / touch-event handler
  → _repeatStart(fire, btn)          remember the action, arm a 620 ms delay
      ├─ delay fires → _repeatTick() → _emit(keysym) → vdev.notify_keyval(PRESSED/RELEASED)
      └─ release → _repeatEnd()
            ├─ never emitted and still inside the key → emit once (a short tap)
            └─ _repeatCancel()      kill timers, disconnect the stage watch

TOUCH_UPDATE outside the key → stage capture → _repeatCancel()   the press is voided
TOUCH_END / TOUCH_CANCEL     → stage capture → _repeatEnd()      backstop
```

`_emit()` is the single exit for every character: press Ctrl/Alt/Super/Shift as armed, send the keysym, release in reverse, clear the sticky state, update visuals, play the click.

---

## 7. Implementation notes

### 7.1 Layout data and sizing

The layout is plain data (`LAYOUT`, 5 rows). Every key is a descriptor:

```js
ch('a')                 // character: base + shifted, default minW 64
act('Tab', XK.Tab, 96)  // action: fixed keysym
md('Shift', 'shift')    // modifier: participates in the sticky state machine
```

Widths are **pixel min-widths** (64 / 82 / 88 / 96 / 100 / 108 / 120 / 136 / 340), not character counts or a grid. `px(value, scale)` always rounds to whole pixels — St renders fractional sizes blurry.

Five size steps (`SIZE_STEPS`):

| name | scale | target share of screen width |
| --- | --- | --- |
| xsmall | 0.60 | 45% |
| small | 0.72 | 55% |
| medium (default) | 0.85 | 66% |
| large | 0.99 | 76% |
| xlarge | 1.08 | 85% |

The real scale is derived from the monitor, not taken from that table:

```
scale = clamp(fraction × monitor.width / REFERENCE_PANEL_WIDTH)
REFERENCE_PANEL_WIDTH = 1310   // panel width at scale 1.00
```

After that there is one **measured correction** (`_fitWidth`): if the allocated width is off by more than 2%, nudge the scale once proportionally. Because key widths round to integers, some widths are unreachable (54% → 56%, skipping 55%). The correction keeps the best measurement, probes the midpoint once between the two ends (at most twice), then settles — otherwise it oscillates 54/56 forever.

### 7.2 Injection and Shift/Caps semantics

`Clutter.VirtualInputDevice.notify_keyval(time_us, keyval, state)` has three traps:

1. **It does not apply the shift level.** Passing the keysym for `!` types `1`. A shifted glyph must be sent as the base key plus a real Shift press.
2. **Time is microseconds.** `Clutter.get_current_event_time()` returns milliseconds; multiply by 1000. Getting this wrong shows up as dropped or misordered keys and is very hard to trace.
3. **The three-argument signature already existed in 46.** No version branch is needed.

Letters go through `Clutter.unicode_to_keysym()` with `upper = caps XOR shift`; symbols use `base + useShift`.

### 7.3 Sticky modifiers

A touchscreen cannot hold a key down, so Ctrl/Alt/Super/Shift are **sticky**: tap to arm, cleared after the next key.

- Caps **latches**: tap on, tap off.
- Shift affects exactly the next key.
- State changes restyle in place (`_updateVisuals()`), never rebuild. Rebuilding between press and release hands the release to a different actor, which fires an extra character.

### 7.4 Hold-to-repeat

```js
REPEAT_DELAY_MS    = 620   // lets a normal tap through
REPEAT_INTERVAL_MS = 125   // ~8/s to start
REPEAT_FAST_MS     = 60    // ~17/s past 10 repeats
REPEATABLE = {BackSpace, Left, Up, Right, Down}   // only these actions repeat
```

Design points:

- **Nothing on press; the first key waits out the delay.** The old build fired on press, so sliding off could not take it back — that was the original bug.
- **Short-tap compensation.** Releasing inside the delay still emits once, but only if the finger is still on the key.
- **Letters and symbols always repeat** (via `_emitChar`, which ignores `REPEATABLE`); Esc/Tab/Enter/Del are deliberately single-shot.
- **Two layers of backstop.** A button may never see the release (finger slides off, gesture swallows it), so a `captured-event` handler on the stage ends the repeat on `TOUCH_END/TOUCH_CANCEL/BUTTON_RELEASE`, and cancels the whole press as soon as an out-of-bounds `TOUCH_UPDATE` arrives.
- **Duplicate-start guard.** One touch delivers both a `touch-event` and an emulated `button-press`; `if (this._repeatFire) return;` stops the second from resetting the delay timer so the repeat never starts.

**The conflict with the shell OSK (root cause of a real bug):** the a11y on-screen keyboard is invisible but still owns the same strip at the bottom of the screen. It takes over the touch sequence, our key receives `TOUCH_CANCEL`, calls `_repeatCancel()`, and the repeat dies mid-way. The fix is to set `org.gnome.desktop.a11y.applications screen-keyboard-enabled` to false in `enable()` and restore the previous value in `disable()`.

### 7.5 Placement, dragging, multiple monitors

- Positioning uses a `BinLayout` container plus `set_translation()`; **never** `set_position()` with a fixed layout.
- The whole panel drags: `captured-event` checks whether the press landed on a key or button (`_pressLandsOnControl`); if not, it starts a drag.
- The first placement must not happen in the grip-only state (it measures 263×66), so `_placeIfNeeded()` waits until the rows exist.
- On `monitors-changed`, `_refitForMonitor()` recomputes the scale for the new width; on rotation `_reanchorToMonitor(prev)` keeps the relative position instead of throwing the keyboard off-screen.
- Collapsing (`⌄`) leaves only the grip. That width is not a keyboard width, so `_reflow` logs `collapsed` and skips `_fitWidth`.

### 7.6 The settings card

The card is a **floating actor on `Main.uiGroup`**, not part of the keyboard container.

- On open it picks above or below the keyboard depending on free space; if neither fits it shrinks and scrolls.
- Rows are **MIUIX-inspired group rows** (self-drawn): icon, title/subtitle, current value, chevron, expanding into a details area. Nothing is imported from MIUI.
- Only one section stays open; `_syncSectionValues()` keeps each row's right-hand value correct.
- The card itself can be dragged (`_onSettingsCardDrag`); `_scrollSwallowRelease` separates a scroll from a drag so scrolling does not fling the card away.
- Every open resets to the default position (`_cardOffsetX/Y = 0`): where it was dragged last time applies only to that time.

### 7.7 Palettes and the custom picker

- Four presets (Graphite / Light / Warm / High contrast), each defining `panel/key/mod/act/on/shift/grip/accent`.
- The custom palette has five roles: `panel`, `key`, `mod`, `act`, `on`.
- The picker is an HSV wheel, a value bar and a hex field; the hex field has its own little keypad because the settings card may cover the main keyboard.
- Every style is recomputed in `_applyScale()`, so changing one colour repaints the whole panel.
- Transparency is the **actor's opacity** (0–255), not per-key alpha. Fading the whole panel becomes one assignment instead of a per-key style sweep.

### 7.8 Background images

- Directory: `~/.config/pad-osk/backgrounds/`, created on startup.
- The picker prefers the portal/file chooser and falls back to `zenity`; `_yieldForPicker()` hides the keyboard first (the chooser would sit behind it) and `_restoreAfterPicker()` brings it back.
- "None" only hides the image; the path stays remembered so tapping again restores it (`background_enabled` is stored separately from `background`).
- Deleting is two-step: "Confirm delete" arms it, a second tap removes the file (`_pendingDelete` plus a 3-second reset).

### 7.9 Emoji layer

- Three pages × 32 hard-coded emoji (`EMOJI_PAGES`); the system emoji picker is not involved.
- Two send modes: `keysym` (inject the Unicode keysym) and `paste` (clipboard + Ctrl+V). Default is `paste`, because some apps handle high keysyms inconsistently.
- The emoji layer replaces the key rows while keeping the panel width and the bottom row usable.

### 7.10 Chinese input

The extension **is not** an input method. Chinese is handled by IBus/Fcitx5; the `IME` key just sends `Super+Space` (GNOME's "switch input source").

That chord is sent as a real key sequence, bypassing the sticky-modifier path so Super can never be left armed for the next key.

### 7.11 Key-click sound

A tablet has no vibration motor, so sound is the only haptic substitute.

```js
global.display.get_sound_player().play_from_file(file, 'pad-osk key', null);
```

- Uses mutter's `Meta.SoundPlayer`: no extra process, no focus change, respects system volume, mixes with other audio.
- Called at the end of `_emit()`, so letters, symbols, actions and repeats all click.
- Throttled to 45 ms (`CLICK_MIN_GAP_US`) ≈ 22 clicks/s, so a held key does not turn into noise.
- The three WAVs are 44.1 kHz / 16-bit / mono and tiny (4–5 KB).

### 7.12 Quick Settings and cross-process visibility

- The toggle class is registered with `GObject.registerClass` **once at module scope** (`makeQsClasses` caches `_qsClasses`). GType names are unique per process; registering on every `enable()` throws "already registered".
- It is attached with `Main.panel.statusArea.quickSettings.addExternalIndicator()` — semi-public, see section 10.
- `notify::checked` needs loop protection: programmatic writes re-emit the signal, and `_syncingToggle` swallows that echo. Without it the keyboard can write itself "off" and never come back.
- Cross-process visibility uses the state file `~/.config/pad-osk/visible`, containing only `"1"` or `"0"`. `scripts/pad-osk-toggle.sh` writes it and the extension watches it with `Gio.FileMonitor`, so `pad-osk on/off` from a terminal takes effect immediately with no IPC.

### 7.13 Internationalisation

- Every user-visible string is written in English (as the msgid) and resolved through `T()` at render time.
- `T()` uses `this.gettext` (the Extension instance method), which binds the text domain to this extension's uuid and its `locale/` directory.
- **Do not use `GLib.bindtextdomain()`**: GJS does not expose it, the call throws, and every string silently stays English even with a correct `.mo` installed.
- Packaging compiles `po/*.po` with `msgfmt --check`; a missing `msgfmt` fails the build on purpose, so no package ships untranslated.

---

## 8. Configuration files

### 8.1 `~/.config/pad-osk/position.kf`

A GLib KeyFile with two groups:

```ini
[position]
x=120
y=980

[layout]
size=medium
theme=Graphite
opacity=1
radius=8
emoji_mode=paste
sound=blue
background=/home/user/.config/pad-osk/backgrounds/wall.webp
background_enabled=1
scale_small=0.62
scale_medium=0.85
scale_large=0.99

[custom]
panel=#1b1d22
key=#2a2d34
mod=#33373f
act=#3d424c
on=#4c8dff
```

| Key | Values | Meaning |
| --- | --- | --- |
| `position.x/y` | integers | panel top-left, logical pixels |
| `layout.size` | `xsmall`…`xlarge` | five steps |
| `layout.theme` | theme name or `Custom` | unknown falls back to the default |
| `layout.opacity` | 0.5–1.0 | whole-panel alpha |
| `layout.radius` | 0–40 | base radius; the rest is derived |
| `layout.emoji_mode` | `paste` / `keysym` | how emoji are sent |
| `layout.sound` | `off` / `blue` / `brown` / `red` | key click |
| `layout.background` | absolute path | kept even when disabled |
| `layout.background_enabled` | `0` / `1` | show the backdrop |
| `layout.scale_*` | numbers | manual scale overrides, win over the monitor-derived value |
| `custom.*` | `#rrggbb` | the five custom colours |

**Implementation note:** `_saveConfig()` must read the file back first and carry over `scale_*` and `custom`; writing a fresh KeyFile would erase the user's hand tuning. Also never call `remove_key()` on a new KeyFile — a missing key throws and aborts the whole save.

### 8.2 `~/.config/pad-osk/visible`

A single-byte text file: `"1"` shown, `"0"` hidden. Read on startup to set the initial state; watched with `Gio.FileMonitor` while running.

### 8.3 Migration

`_migrateConfig()` runs once early in `enable()`: it copies the old config directory (previous package name) into `~/.config/pad-osk`, preserving position, size, palette and visibility.

---

## 9. Debugging

### 9.1 Tools

```sh
# follow the log
journalctl --user -f -o cat /usr/bin/gnome-shell | grep -i pad-osk

# syntax check (GJS is an ES module; node is a good enough parser)
node --input-type=module --check < scripts/pad-osk-ext/extension.js

# validate metadata
python3 -m json.tool scripts/pad-osk-ext/metadata.json
```

GNOME ships Looking Glass (`Alt+F2` → `lg`): the Errors tab shows stack traces, the Evaluator tab lets you poke `Main.layoutManager` and `global.display` live — usually faster than adding logs.

### 9.2 Symptom → cause

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| Keyboard draws, no keys arrive | `_vdev` is null, no seat | look for `no Clutter seat`; confirm a Wayland session |
| `!` types `1` | shifted glyph sent as a keysym | base key + real Shift, see 7.2 |
| Keys dropped or reordered | timestamp unit (ms treated as µs) | multiply by 1000 |
| Repeat dies mid-way | shell OSK stealing touches | ensure a11y `screen-keyboard-enabled` is false |
| One tap, two characters | actor rebuilt between press and release | restyle in place (`_styledKeys`), never rebuild |
| Settings card unclickable | card added inside the top-chrome container | attach to `Main.uiGroup` |
| Quick toggle flips itself back | `notify::checked` echo | guard with `_syncingToggle` |
| Everything is English | gettext not bound | use `this.gettext`, not `GLib.bindtextdomain` |
| Code changes do nothing | Wayland cannot hot-reload | log out and back in; check for a duplicate uuid |

---

## 10. Cross-version compatibility (46–50)

Verified facts:

- `clutter_virtual_input_device_notify_keyval()` already takes three arguments (`device, time_us, keyval, state`) in mutter 46.0's header, identical to 50. **No version branch is needed.**
- `Clutter.get_current_event_time()` returns milliseconds on every supported version.

Known API risks, worst first:

1. **`Main.panel.statusArea.quickSettings.addExternalIndicator()`** — semi-public. It is not part of the stable extension API, but has been in use from 45 through 50. If it changes, the toggle disappears; the keyboard itself is unaffected.
2. **`Main.layoutManager.addTopChrome()`** — public, but with a trap: GNOME 50 rejects an `affectsInputRegion` argument, and a rejected argument still leaves the actor half-configured, which wrecks the session. **Call it with no arguments at all.**
3. **Heavy reliance on `St` CSS properties** (`border-radius`, `box-shadow`, `background-image`, …). St implements its own CSS subset and has tightened the grammar across releases; re-check the visuals on every GNOME major.
4. **`Clutter.VirtualInputDevice`** — public and stable. It is the foundation of the whole approach and the one capability we cannot lose.

Version policy: `shell-version` lists 46–50, but every GNOME major still needs a real test on real hardware. Do not assume "it did not change, so it still works".

---

## 11. Packaging and releasing

### 11.1 Build

```sh
sh packaging/build-deb.sh
# → dist/pad-osk_<version>_all.deb
```

- The version comes from `packaging/pad-osk/DEBIAN/control` (`Version:`). `metadata.json` has its own integer `version` (bump it on every release); both need updating.
- Installed paths: extension in `/usr/share/gnome-shell/extensions/pad-osk@local/`, CLI `/usr/bin/pad-osk`, desktop entry `/usr/share/applications/pad-osk.desktop`.
- `postinst` enables the extension and prompts for a re-login; `postrm` cleans up (user config is kept).
- Permissions: `DEBIAN` 0755, `.js`/`.json` 644, scripts 755, `icons/` and `sounds/` recursively `a+rX` — otherwise the shell cannot open the icon or the audio.
- Translations: `msgfmt --check` compiles each `po/*.po`; any failure fails the build.

### 11.2 Release checklist

1. Bump `Version` in `control` and `version` in `metadata.json`
2. Update features/limits in `README.md` and the technical notes in `docs/tech.html`
3. `sh packaging/build-deb.sh`, install locally, confirm it enables, types, and every setting works
4. Write the release note (`docs/releases/<ver>.md`) with a `sha256`
5. Push to Gitee (`origin`) and GitHub (`github`), tag the release
6. Upload the site (`docs/` as a whole)

`scripts/sync-github.sh` is a dry-run checker for the repository mirror. **Do not use its `--push`** (it moves the `v1.0` tag); push manually after reviewing its output.

---

## 12. Contributing

### 12.1 Reporting bugs

Please include:

- GNOME version, distro, session type (`echo $XDG_SESSION_TYPE`)
- Exact reproduction steps ("hold ⌫ for three seconds, then it stops" beats "repeat is broken")
- The relevant slice of `journalctl --user -b -o cat /usr/bin/gnome-shell | grep pad-osk`
- For visual issues: a screenshot plus resolution and scaling

### 12.2 Changing code

- Match the existing style: 4 spaces, single quotes, semicolons, `const` first.
- Comments explain **why**, not **what**. Almost every non-obvious construct here exists because of a bug we hit; if the reason is not written down, the next person will "clean it up" and bring the bug back.
- Do not do heavy work in `enable()` (large file reads, synchronous network, building many actors and measuring immediately).
- A new setting must touch: the default, `_loadConfig`, `_saveConfig`, a settings row, the repaint path in `_applyScale`, and a new msgid in `po/zh_CN.po`.
- A new asset directory must be added to `build-deb.sh` (both the `cp` and the permissions) — the script does not discover new directories.

### 12.3 Pre-submit checklist

- [ ] `node --input-type=module --check` passes
- [ ] `metadata.json` is valid JSON
- [ ] After a re-login the extension enables with a clean log
- [ ] Letters, digits and shifted symbols each type correctly
- [ ] Holding ⌫ and the arrows repeats without stopping
- [ ] The settings card opens and every item applies immediately
- [ ] Hide/show works from Quick Settings and from `pad-osk off/on`
- [ ] The Chinese IME can be switched in

### 12.4 Commit messages

Chinese or English, but state what changed and why. This project uses these trailers:

```
Assisted-by: LLM
Co-Authored-By: DeepSeek V4.1 flash <noreply@deepseek.com>
```

---

## 13. Known limitations

- **Wayland only** — X11 untested.
- **No hot reload** — every code change needs a re-login.
- **GDM's login screen does not load the extension**; it uses the shell's own keyboard.
- **Chinese needs a system IME** — without IBus/Fcitx5 you get Latin only.
- **Emoji in `paste` mode overwrite the clipboard.**
- **Not yet verified on real GNOME 46–49 hardware** — the code is aligned with the 46 API, but no device has run it.
- **The Quick Settings toggle depends on a semi-public API** — if `addExternalIndicator` changes, the toggle goes away; the keyboard keeps working.

---

## 14. Licence and credits

MIT, see [LICENSE](LICENSE).

The implementation learned from GNOME Shell's own `keyboard.js` structure and from public GJS/Clutter documentation; the layout and interaction follow common PC keyboards and mobile input methods. The settings card is a **MIUIX-inspired self-drawn** design — no third-party components or assets are included.

---

Maintained by [@HOSHINO61](https://github.com/HOSHINO61) · Site: <https://osk.mybailu.cn/>
