# PAD-OSK — Developer Notes

For people who want to change the code, report a bug or port it. User-facing installation and features are in [README.md](README.md).

> 中文版：[DEVELOPMENT.zh-CN.md](DEVELOPMENT.zh-CN.md)
>
> This document describes: package version `1.1.2`, `metadata.json` `version: 13`, `shell-version: 46–50`.

---

## 1. What this is, and what it is not

PAD-OSK is a **GNOME Shell extension**: it draws a PC-layout on-screen keyboard inside the compositor and injects real key events with `Clutter.VirtualInputDevice`.

It is **not tied to a device**: there is no device name, DTS name or vendor check in the code. Any device running GNOME 46–50 Wayland can install it; we have only measured two (an arm64 tablet and an amd64 desktop).

It **does not parasitise the system keyboard**: it does not patch `keyboard.js`, does not replace the system OSK layout, and does not take over Fcitx5's candidate window. The keyboard, the settings card and the emoji layer are all drawn here.

It **does one thing**: provide a keyboard when typing is needed, one that never steals focus and does reach Electron. Not an input method, not a clipboard manager, not a system-wide gesture layer.

### Not this

- Not an input method. Chinese comes from IBus/Fcitx5 on the system; this extension only sends `Super+Space`.
- Not an accessibility replacement. The system on-screen keyboard still exists, and GDM's login screen uses it (extensions do not load there).
- Not portable across desktops. Plasma, Sway and Xfce do not work; see the next section.

---

## 2. Why it has to be a shell extension

This is where the design starts. Understand both constraints before changing anything.

**Constraint one: mutter refuses third-party injection.** It offers no `zwp_virtual_keyboard_v1` and no `wlr-layer-shell`. A virtual keyboard living at the application layer has no working injection path.

**Constraint two: an ordinary window steals focus the moment it is tapped.** If the keyboard were a GTK window, tapping it would blur the target field, the caret would vanish and the text would land somewhere else. That is the dead end every "external on-screen keyboard" hits on Wayland.

A shell extension sidesteps both:

- `Clutter.VirtualInputDevice` produces input events inside the compositor process, equivalent to a real keyboard; every client receives them.
- The UI is a shell chrome actor, not a window, so it **can never take focus**.

The side benefit: Chromium/Electron (Chrome, QQ, VS Code) never implement `zwp_text_input_v3`, but they do receive real key events, so they type normally.

---

## 3. Requirements and compatibility

| Item | Requirement |
| --- | --- |
| Desktop | GNOME Shell 46 / 47 / 48 / 49 / 50 |
| Session | Wayland (X11 untested and not promised) |
| Distribution | Ubuntu 24.04 (GNOME 46) through 26.04 (GNOME 50); any distribution with GNOME works the same way |
| Architecture | `Architecture: all`; one package for arm64 and amd64 |
| Depends | `gnome-shell (>= 46)`, `libglib2.0-bin`; recommended `ibus` + `ibus-libpinyin` for Chinese |

`metadata.json` lists `shell-version` as `["46","47","48","49","50"]`, and `DEBIAN/control` depends on `>= 46` — the two must agree. Widening it is not a one-line change; see section 10.

---

## 4. Repository layout

```
scripts/pad-osk-ext/        the extension (the whole directory installs to
                            /usr/share/gnome-shell/extensions/pad-osk@local/)
  extension.js              entry point, ~2.8 KB: imports impl.js on demand, see 6.1
  impl.js                   everything else, one file, ~360 KB
  metadata.json             uuid / version / shell-version / version-name
  sounds/v100|v75|v50|v25/  key-click audio, 90 wav per level, see 7.11
  icons/coolapk.png         brand icon on the About page
  locale/                   msgfmt output, generated at build time, not committed
scripts/pad-osk-toggle.sh   command-line switch, writes the state file (installed as /usr/bin/pad-osk)
scripts/pad-osk.desktop     launcher in the application grid
po/zh_CN.po                 Simplified Chinese translation (English msgids are the source)
tools/gen-key-sounds.py     generates every wav under sounds/, see 7.12
tools/check-i18n.py         checks that every T() in the code has a msgid
packaging/build-deb.sh      build script, produces dist/pad-osk_<ver>_<arch>.deb
packaging/README.md         packaging details and troubleshooting
docs/                       website sources (index / tech / dev)
                            Note: docs/ and WEBSITE.md are excluded by .gitignore;
                            they live and ship with the server, not the repo.
```

There is **no build step** for the extension: the shell loads both `.js` files directly. That is deliberate — any transpile/bundle step would slow down "change a line, see the result".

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

`build-deb.sh` does five things: checks that both version numbers agree, copies the source tree (every `*.js`, no per-file list), compiles `po/*.po` into `locale/<lang>/LC_MESSAGES/` with `msgfmt`, fixes permissions (`DEBIAN` must be 0755 or `dpkg-deb` refuses to build), and calls `dpkg-deb --build --root-owner-group`.

### 5.2 The development loop

**Changing `impl.js` does not need a restart.** The entry point is a loader that imports `impl.js` with a timestamped query (see 6.1), so either of these re-reads the file and runs the new code in about a second:

```sh
# 1. settings card → About → Hot reload
# 2. or from a terminal
gnome-extensions disable pad-osk@local && gnome-extensions enable pad-osk@local
```

Pushing to a development device:

```sh
scp scripts/pad-osk-ext/impl.js user@tablet:/tmp/impl.js
ssh user@tablet 'sudo cp /tmp/impl.js /usr/share/gnome-shell/extensions/pad-osk@local/impl.js
                 gnome-extensions disable pad-osk@local
                 gnome-extensions enable pad-osk@local'
```

**Three kinds of change that hot reload cannot cover; they need a new session (log out or reboot):**

| Change | Why |
| --- | --- |
| a new msgid in `po/*.po` | gettext reads the catalogue into memory at shell start; there is no reload API |
| `metadata.json` | the shell caches extension metadata at start |
| `extension.js` itself | the loader is the module being cached |

Replacing `sounds/*.wav` needs no restart: playback opens the file by path each time.

You can also symlink instead of installing repeatedly (but two copies with the same uuid shadow each other, so do not also keep one under `/usr/share`):

```sh
ln -sfn "$PWD/scripts/pad-osk-ext" \
  ~/.local/share/gnome-shell/extensions/pad-osk@local
```

### 5.3 Logs

```sh
journalctl --user -f -o cat /usr/bin/gnome-shell | grep pad-osk
```

`enable()` prints whether gettext is ready, whether the system keyboard was turned off and whether the Quick Settings toggle was attached; `_reflow()` prints the measured panel width and its percentage of the screen — useful for sizing without screenshots.

---

## 6. Architecture

### 6.1 Two files: loader and impl

```
extension.js  (what GNOME loads, ~2.8 KB)
  └── enable() → await import('impl.js?v=<timestamp>') → impl.create(this) → impl.enable()
```

**Why the split.** GNOME caches a loaded extension's module in the ESM registry for the whole session, so after editing `extension.js`, `gnome-extensions disable/enable` does not re-read it — measured: with the on-disk log string changed to `v99`, the toggle still printed `v15`.

**Why the split makes hot reload work.** GJS keys its module cache by **full URI, query string included**. Giving `impl.js` a changing `?v=` yields a fresh module every time; that is the whole mechanism (measured: `?v=1` and `?v=2` in one process produce two different codebases).

**Loader caveats:**

- `enable()` starts an async import; GNOME marks the extension enabled without waiting. A failed load lands in the log as `impl load failed` instead of being thrown at the shell.
- `disable()` can happen while the import is still in flight, so `_loadImpl()` re-checks `_alive` after the `await`.
- If the query-string import fails (an older GJS refusing a query on a file URI), it falls back to a plain `import()`: hot reload stops working, the keyboard does not.
- The About page's Hot reload button calls `loader.reload()`: `impl.disable()`, then a fresh import with a new timestamp. No ExtensionManager round trip.

### 6.2 Lifecycle

The order inside `impl.enable()` matters; do not shuffle it:

1. Bind gettext (the instance method first, the module export as fallback) and read the version from `metadata.json`'s `version-name`
2. Get the Clutter seat and create a `KEYBOARD_DEVICE`; return early if that fails (without injection there is no point drawing anything)
3. Turn off the a11y system on-screen keyboard, remembering the old value
4. Initialise state (modifiers, repeat, button reference arrays)
5. `_migrateConfig()`: move an old config directory to `~/.config/pad-osk` once
6. `_loadConfig()`, restoring size/theme/opacity/radius/background/emoji mode/sound/volume/custom sound
7. Build actors: container (BinLayout) → panel (BoxLayout) → grip → settings card → emoji layer → key rows
8. `addTopChrome(container)` with **no arguments at all**
9. Attach the settings card to `Main.uiGroup` (why: 7.6)
10. Connect signals: allocation, panel drag, monitors-changed
11. Watch the state file, start the modal-dialog poll
12. Import the Quick Settings module asynchronously and attach the toggle

`disable()` must tear all of it down **in reverse**: destroy the indicator, remove every timeout/monitor, detach the card, `removeChrome` + destroy the container, clear every reference, reset the module-level `THEME/OPACITY/RADIUS/BACKGROUND_URI`, restore the a11y setting, `_vdev = null`.

Module-level state (`THEME`, `OPACITY`, `RADIUS`, `BACKGROUND_URI`, `APP_VERSION`) survives between instances; `disable()` failing to reset it poisons the next `enable()`.

### 6.3 Actor tree

```
Main.uiGroup
├── (top chrome) this._container        BinLayout, fills the work area
│   └── this._box                       the panel: radius, backdrop, opacity live here
│       ├── grip                        ⚙ / ⌄ / ✕
│       ├── this._settings              settings page content (inside the card)
│       ├── this._emojiPanel            emoji layer (mutually exclusive with key rows)
│       └── this._rowsBox               the key rows
└── this._settingsCard                  settings card, separate floating actor
```

The card is not inside `_container` because a top-chrome container's input region is only as large as its children's preferred size — drawn outside it, the card cannot be tapped. On `uiGroup` it can.

### 6.4 One touch, end to end

```
TOUCH_BEGIN
  → St.Button's internal click gesture
  → the button-press / touch-event callbacks from _attachRepeat
  → _repeatStart(fire, btn)        remember the action, arm a 620 ms delay
      ├─ delay expires → _repeatTick() → _emit(keysym) → vdev.notify_keyval(PRESSED/RELEASED) → client
      └─ lift → _repeatEnd()
            ├─ nothing sent yet and the lift is still inside the key → send once (a tap)
            └─ _repeatCancel()        clear the timer, disconnect the stage handler

TOUCH_UPDATE outside the key → stage capture → _repeatCancel()  this press is void
TOUCH_END / TOUCH_CANCEL → stage capture → _repeatEnd()         backstop
```

`_emit()` is the single exit for every character: press the sticky modifiers in order (Ctrl/Alt/Super/Shift), send the target keysym, release them in reverse, clear the modifier state, update visuals, play the key sound.

---

## 7. Implementation notes

### 7.1 Layout data and sizing

The keyboard is plain data (`LAYOUT`, five rows); each key is a descriptor:

```js
ch('a')                 // character key: base + shifted, default minW 64, kind 'key'
act('Tab', XK.Tab, 96)  // action key: fixed keysym, kind 'act'
md('Shift', 'shift')    // modifier: participates in the sticky state machine, kind 'mod'
```

`kind` is not just a style selector — it also decides the key's sound class (see 7.11).

Key widths are **pixel min-widths** (64 / 82 / 88 / 96 / 100 / 108 / 120 / 136 / 340), not character counts and not a grid. `px(value, scale)` always rounds to whole pixels — St blurs glyphs at fractional positions.

Five size steps (`SIZE_STEPS`):

| name | scale | target share of screen width |
| --- | --- | --- |
| xsmall | 0.60 | 45% |
| small | 0.72 | 55% |
| medium (default) | 0.85 | 66% |
| large | 0.99 | 76% |
| xlarge | 1.08 | 85% |

The real scale is not one of those constants; it is derived from the monitor width:

```
scale = clamp(fraction × monitor.width / REFERENCE_PANEL_WIDTH)
REFERENCE_PANEL_WIDTH = 1310   // panel width at scale 1.00
```

After that one **measured correction** (`_fitWidth`): if the width the panel actually received is more than 2% off target, adjust proportionally once. Because key widths are integers some widths are unreachable (54% → 56%, skipping 55%), so the correction remembers the best value, probes the midpoint between the two candidates (at most twice) and stops — otherwise it oscillates between 54% and 56% forever.

### 7.2 Injection and Shift/Caps semantics

`Clutter.VirtualInputDevice.notify_keyval(time_us, keyval, state)` has three traps:

1. **It does not apply the shift level.** Passing the keysym for `!` types `1`. Shifted glyphs must be sent as "base keysym + a real Shift press".
2. **Time is microseconds.** `Clutter.get_current_event_time()` returns milliseconds; multiply by 1000. A wrong unit shows up as occasional lost or reordered keys, which is hard to trace.
3. **The three-argument signature already exists in 46.** No version branch needed.

Uppercase goes through `Clutter.unicode_to_keysym()` with `upper = caps XOR shift`; symbols use `base + useShift`.

### 7.3 Sticky modifiers

A touchscreen cannot hold a key, so Ctrl/Alt/Super/Shift are **sticky**: one tap arms, the next key clears.

- Caps is **latched**: tap to keep on, tap again to release.
- Shift affects exactly one key.
- Modifier state changes restyle in place (`_updateVisuals()`); they never rebuild the buttons — rebuilding between press and release moves the release onto a different actor and types a stray character.

### 7.4 Hold-to-repeat

```js
REPEAT_DELAY_MS    = 620   // delay, so a normal tap is unaffected
REPEAT_INTERVAL_MS = 125   // ~8/s to start
REPEAT_FAST_MS     = 60    // ~17/s after ten repeats
REPEATABLE = {BackSpace, Left, Up, Right, Down}   // only these action keys repeat
```

Design points:

- **Send nothing on press; send when the delay expires.** The old version sent on press, so sliding off the key could not take it back — that was the root of the first bug.
- **Tap compensation.** Lift inside the delay, still inside the key → send once. Lift outside → nothing.
- **Letters and symbols always repeat** (through `_emitChar`, ignoring `REPEATABLE`); Esc/Tab/Enter/Del are deliberately single-shot.
- **Two-level backstop.** A key can miss its own release (finger slides off, a gesture eats the event), so a stage-level `captured-event` handler ends the repeat on `TOUCH_END/TOUCH_CANCEL/BUTTON_RELEASE`, and cancels the whole press on an out-of-bounds `TOUCH_UPDATE`.
- **Start de-duplication.** One touch delivers both `touch-event` and a synthesised `button-press`; `if (this._repeatFire) return;` stops the second from resetting the timer forever.

**Conflict with the system OSK (the root of a real device bug):** the a11y on-screen keyboard is invisible but still occupies the same input strip at the bottom of the screen and steals the touch sequence. Our key then receives `TOUCH_CANCEL`, `_repeatCancel()` runs, and repeat "randomly stops". The fix is to set `org.gnome.desktop.a11y.applications screen-keyboard-enabled` to false in `enable()` and restore the old value in `disable()`.

### 7.5 Placement, dragging, multiple monitors

- Position the panel with a `BinLayout` container plus `set_translation()`, **never** `set_position()` on a fixed layout.
- The whole panel drags: `captured-event` checks whether the press landed on a key or button (`_pressLandsOnControl`); if not, it starts a drag.
- First placement must not happen during the grip-only intermediate state (it measures 263×66 then), so `_placeIfNeeded()` waits until the key rows exist.
- On `monitors-changed`, `_refitForMonitor()` recomputes the scale from the new width and re-anchors; on rotation `_reanchorToMonitor(prev)` keeps the relative position instead of throwing the keyboard off-screen.
- Collapsed (`⌄`) leaves only the grip, so the width is not the keyboard width: `_reflow` logs `collapsed` and skips `_fitWidth`.

### 7.6 The settings card

The card is a **separate floating actor** on `Main.uiGroup`, outside the keyboard container.

- On open it picks above or below the keyboard depending on free space; if there is not enough room it shrinks and scrolls.
- Rows are **MIUIX-style groups**: icon, title/subtitle, current value, chevron; tapping expands a detail area. This is a self-drawn implementation; no MIUI components or assets are used.
- Expansion goes through `_toggleSection(key)` and only one section is open at a time (`_syncSectionValues()` keeps the value on the right of each row correct — the sound row shows something like "Crisp 100%").
- The card itself drags (`_onSettingsCardDrag`); drag and scroll gestures are told apart with `_scrollSwallowRelease` so a scroll does not fling the card away.
- Every open resets the offset (`_cardOffsetX/Y = 0`): dragging only lasts for that one visit.
- **Vertical space in a section is expensive**: the card shows one screenful, and more than two rows inside a section tends to fall below the fold. The volume row therefore uses a one-step-smaller chip (`sizeBtnCompactStyle`).

### 7.7 Palettes and the custom picker

- Four preset themes (Graphite / Light / Warm / High contrast), each defining `panel/key/mod/act/on/shift/grip/accent` and so on.
- The custom palette has five roles: `panel`, `key`, `mod`, `act`, `on`.
- The picker is an HSV disc, a brightness bar and a hex field; the hex field has a self-drawn keypad because the on-screen keyboard may be behind the settings card.
- All styling is recomputed in `_applyScale()` for the current scale; changing one colour repaints everything.
- Transparency is the **whole actor's opacity** (0–255), not alpha per key — "the whole panel fades" is one step and needs no per-key bookkeeping.

### 7.8 Background images

- Directory: `~/.config/pad-osk/backgrounds/`, created on start.
- The chooser prefers the XDG portal and falls back to `zenity`; `_yieldForPicker()` hides the keyboard first (otherwise the keyboard covers the chooser) and `_restoreAfterPicker()` brings it back.
- "None" only hides the image; the path is remembered and can be switched back on (`background_enabled` and `background` are stored separately).
- Deleting is two-step: the first tap arms, a second tap within five seconds deletes (`_pendingDelete` + timeout).

### 7.9 Emoji layer

- The data is 3 pages × 32 hard-coded emoji (`EMOJI_PAGES`), not the system emoji picker.
- Two delivery modes: `keysym` (inject the Unicode keysym) and `paste` (write the clipboard, then Ctrl+V). Default is `paste`, because some toolkits mishandle high keysyms.
- The emoji layer and the key rows are mutually exclusive; the panel width is unchanged and the bottom function row stays usable.

### 7.10 Chinese input

The extension **is not** an input method. Chinese is handled by IBus/Fcitx5 on the system; the extension only provides the `IME` key, which sends `Super+Space` (GNOME's "switch input source").

That chord is sent as a complete key sequence rather than through the sticky-modifier path, so it cannot leave Super armed and poison the next key.

### 7.11 Key-click sound

A tablet has no vibration motor, so sound is the only tactile substitute. The whole design goal is "do not sound like a machine gun".

**Playback**

```js
global.display.get_sound_player().play_from_file(file, 'pad-osk key', null);
```

That is mutter's `Meta.SoundPlayer`: no extra process, no focus change, follows the system volume, mixes with everything else.

**Five characters**

| Name | Internal id | Source | Character |
| --- | --- | --- | --- |
| Crisp | `crisp` | historic blue sample | bright, very short |
| Round | `round` | historic brown sample | mid, slightly longer |
| Deep | `deep` | historic red sample | lower, fuller, longer |
| Wood | `wood` | synthesised (damped 520/1180 Hz resonance + attack noise) | mid-low "tok" |
| Beep | `beep` | synthesised (0.9 kHz triangle) | clean short blip |

Plus `off` and `custom` (your own wav/mp3). The old `blue/brown/red` names are still accepted as aliases, so existing configs keep working.

**Per-class takes**

Within one pack, three key classes sound different:

| Class | Detected by | Treatment |
| --- | --- | --- |
| big | keysym is BackSpace / Return / space / Tab | pitch ×0.86, duller, **+2.5 dB** |
| mod | `_playClick(null, 'mod')`, passed explicitly | pitch ×1.12, brighter, **−3 dB** |
| ordinary | everything else | unchanged |

**No machine gun**: each class has six takes, picked at random and **never the same twice in a row**. Takes differ by ±2% pitch, ±5% brightness and ±1 dB level.

**Four volume levels**

`Meta.SoundPlayer.play_from_file()` **has no volume argument** (`SoundPlayer` only exposes `play_from_file` and `play_from_theme`), so the level is baked into the files:

```
sounds/v100/  v75/  v50/  v25/     90 wav per level (5 packs × 3 classes × 6 takes)
```

File naming:

```
<id>.wav            take 0 for ordinary keys (also the reference take)
<id>_1..5.wav       the remaining ordinary takes
<id>_big_0..5.wav   big keys
<id>_mod_0..5.wav   modifiers
```

A missing class directory falls back to the reference take, so a pack with a single `<id>.wav` still works.

**Throttle**: 45 ms (`CLICK_MIN_GAP_US`), about 22 per second, so a held repeat does not smear into noise.

**Custom sound**

- The file is copied into `~/.config/pad-osk/sounds/` so it survives the original being moved
- Validation: `.wav` / `.mp3` only, ≤ 5 MB, ≤ 3 s; a rejection is shown at the end of the row for five seconds
- WAV length is parsed exactly (`fmt ` / `data` chunks); MP3 is estimated from the frame header bitrate (constant-bitrate assumption — a VBR file may be misjudged, and only ever as "too long")
- One file serves every key: no takes, no big/modifier distinction
- **The volume levels do not apply** (they are baked into the built-in packs), so the volume row is hidden while a custom sound is selected

### 7.12 Generating the audio

All 360 wav files under `sounds/` come from [`tools/gen-key-sounds.py`](tools/gen-key-sounds.py); do not hand-edit them:

```sh
python3 tools/gen-key-sounds.py
```

What it does, and why:

| Step | Reason |
| --- | --- |
| 2.5 ms fade-out plus 2 ms of true silence | the historic brown/red samples were cut at full amplitude, so every click ended in a pop |
| per-pack level targets (crisp .080 / round .082 / deep .088 / wood .078 / beep .072) | the originals sat 3.1 dB apart, so switching packs jumped in volume |
| six takes per class (pitch/brightness/level jitter) | one repeated sample is what makes a keyboard sound synthetic |
| big keys +2.5 dB, modifiers −3 dB | on a real board space and enter are heavier than letters, modifiers lighter |
| four volume directories | `play_from_file()` has no volume argument |

The script prints RMS, zero-crossing rate, length and trailing silence per class per level, and checks for clipping — those are the numbers to check a change against.

### 7.13 Quick Settings and cross-process visibility

- The toggle class is registered with `GObject.registerClass` using a **GType name with a per-evaluation suffix** (`PadOskToggle<timestamp><random>`). Reason: hot reload re-evaluates `impl.js`, and a fixed GType name throws `Type name ... is already registered` on the second registration. That exception is swallowed by `enable()`'s try/catch, and the symptom is a **silently missing Quick Settings toggle** while the keyboard keeps working — which really did happen once.
- It is attached with `Main.panel.statusArea.quickSettings.addExternalIndicator()` (semi-public; see section 10).
- `notify::checked` must guard against an echo loop: a programmatic `checked` write re-emits the signal, and `_syncingToggle` swallows it. Without that the keyboard writes "off" into its own state file and never comes back.
- Cross-process visibility uses the state file `~/.config/pad-osk/visible`, containing only `"1"` or `"0"`. `scripts/pad-osk-toggle.sh` writes it and the extension watches it with `Gio.FileMonitor`, so `pad-osk on/off` from a terminal takes effect immediately with no IPC with the shell.

### 7.14 Internationalisation

- Every user-facing string is written in English (as the msgid) and rendered through `T()`.
- `T()` uses `this._ext.gettext` (the Extension instance method), which binds the text domain to this extension's uuid and its `locale/` directory when the instance is created.
- **Do not use `GLib.bindtextdomain()`**: GJS does not expose it — the call throws, and even with a correct `.mo` every string silently stays English.
- Packaging compiles `po/*.po` with `msgfmt --check`; a missing `msgfmt` fails the build on purpose, so a package can never ship untranslated.
- After touching `po`, run `python3 tools/check-i18n.py`: it compares every `T('...')` in the code with the msgids and lists what is missing.
- **The gettext catalogue is read into memory at shell start and there is no reload API.** After adding a msgid, hot reload still shows English; a new session is required. That is not a bug.

---

## 8. Configuration files

### 8.1 `~/.config/pad-osk/position.kf`

GLib KeyFile (kf style), three groups:

```ini
[position]
x=120
y=980

[layout]
size=medium
theme=light
opacity=0.6
radius=16
emoji_mode=paste
sound=crisp
sound_volume=100
sound_file=/home/user/.config/pad-osk/sounds/my-click.wav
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
| `layout.theme` | theme name or `custom` | unknown names fall back to the default |
| `layout.opacity` | 0.5–1.0 | whole-panel opacity |
| `layout.radius` | 0–40 | radius base, everything else derives from it |
| `layout.emoji_mode` | `paste` / `keysym` | emoji delivery |
| `layout.sound` | `off` / `crisp` / `round` / `deep` / `wood` / `beep` / `custom` | key sound; `blue`/`brown`/`red` are accepted aliases |
| `layout.sound_volume` | `100` / `75` / `50` / `25` | level for the built-in packs; anything else falls back to 100 |
| `layout.sound_file` | absolute path | custom sound; falls back to `crisp` if the file is gone |
| `layout.background` | absolute path | backdrop, kept even when disabled |
| `layout.background_enabled` | `0` / `1` | whether the backdrop is shown |
| `layout.scale_*` | numbers | manual scale overrides; when present they win over the screen-width derivation |
| `custom.*` | `#rrggbb` | the five custom colours |

**Implementation note**: `_saveConfig()` always re-reads the file with `_loadConfig()` first, so the `scale_*` and `custom` values it does not manage survive a rewrite. Also do not call `remove_key()` on a freshly created KeyFile — a missing key throws and aborts the whole save.

### 8.2 `~/.config/pad-osk/visible`

One byte of text, `"1"` shown or `"0"` hidden. The extension reads it at start and follows changes with `Gio.FileMonitor`.

### 8.3 Migration

`_migrateConfig()` runs once early in `enable()`: it copies the old directory (historic package name) into `~/.config/pad-osk`, keeping position, size, palette and the visibility state.

---

## 9. Debugging

### 9.1 Tools

```sh
# follow the log
journalctl --user -f -o cat /usr/bin/gnome-shell | grep -i pad-osk

# syntax check (both files are ES modules; node is a fine parser)
node --check scripts/pad-osk-ext/impl.js
node --check scripts/pad-osk-ext/extension.js

# validate metadata
python3 -m json.tool scripts/pad-osk-ext/metadata.json

# translation coverage
python3 tools/check-i18n.py

# regenerate the audio
python3 tools/gen-key-sounds.py
```

GNOME ships Looking Glass (`Alt+F2` → `lg`): the `Errors` page shows stacks, and the `Evaluator` page lets you poke `Main.layoutManager` and `global.display` faster than adding logs.

### 9.2 Symptom → cause

| Symptom | Usually | Fix |
| --- | --- | --- |
| Keyboard drawn but typing does nothing | `_vdev` is null, no seat | look for `no Clutter seat`; confirm a Wayland session |
| `!` types `1` | a shifted glyph sent directly as a keysym | base keysym + real Shift, see 7.2 |
| Keys occasionally lost or reordered | timestamp unit is wrong (ms as µs) | multiply by 1000 |
| Hold-to-repeat stops midway | the system OSK steals the touch | confirm a11y `screen-keyboard-enabled` was set false |
| One character types two | a button was rebuilt between press and release | restyle in place (`_styledKeys`), never rebuild the actor |
| The settings card cannot be tapped | it was put into the top-chrome container | attach it to `Main.uiGroup` |
| The toggle flips itself back | `notify::checked` echo | swallow it with `_syncingToggle` |
| **Quick Settings toggle missing**, keyboard fine | a duplicate GType registration (`already registered`) | check `QS_GEN` still exists; `enable()` swallows the error, so read the log |
| Chinese shows as English | gettext not bound, or the catalogue is stale | use `_ext.gettext`; a new msgid needs a new session |
| **One new word stays English, the rest are fine** | the gettext catalogue is cached from start-up | restart the session; the code is fine |
| Editing `impl.js` changes nothing | the old module is still in use | About → Hot reload, or `gnome-extensions disable/enable pad-osk@local` |
| `impl load failed` after a reload | a syntax error in `impl.js`, or the import failed | `node --check` first; the loader falls back to a plain import |
| A replaced wav is not heard | wrong volume directory | confirm the file exists under `sounds/v<level>/` |
| A custom sound will not apply | it is out of limits | the row shows the reason: format, size or length |

---

## 10. Cross-version compatibility (46–50)

Verified facts:

- `clutter_virtual_input_device_notify_keyval()` already takes three arguments (`device, time_us, keyval, state`) in mutter 46.0, identical to 50. **No version branch needed.**
- `Clutter.get_current_event_time()` returns milliseconds on every target version.

Known API risks, most dangerous first:

1. **Dynamic `import()` with a query string** — the basis of hot reload. GJS caches by full URI (measured working on 50.1), but this is a language feature used in an unusual place. If an older version refuses a query on a file URI, the loader falls back to a plain import: **hot reload stops, the keyboard keeps working**. 46–49 have **not been verified on hardware**.
2. **`Main.panel.statusArea.quickSettings.addExternalIndicator()`** — semi-public. It is not part of GNOME's stable extension API, but has been used from 45 through 50; if it changes, the Quick Settings toggle disappears while the keyboard itself is unaffected.
3. **`Main.layoutManager.addTopChrome()`** — public, but with a trap: GNOME 50 rejects the `affectsInputRegion` argument, and a rejected argument still leaves the actor half-configured and breaks the session. **Pass no arguments.**
4. **Heavy use of `St` CSS properties** (`border-radius`, `background-image`, and so on). St implements its own subset of CSS and has tightened the syntax across releases; re-check the visuals on every major upgrade.
5. **`Clutter.VirtualInputDevice`** — public and stable, the foundation of the whole approach, and the one capability that must not be lost.

Version policy: `shell-version` lists all of 46–50, but every GNOME major release needs a pass on real hardware; do not assume "it did not change, so it still works".

---

## 11. Packaging and releasing

### 11.1 Build

```sh
sh packaging/build-deb.sh
# → dist/pad-osk_<version>_all.deb
```

- **The version must agree in two places**: `Version:` in `packaging/pad-osk/DEBIAN/control` and `version-name` in `metadata.json`. `build-deb.sh` compares them and fails the build when they differ. `metadata.json` also has an integer `version` (the extension's own version, bumped on every release) which GNOME uses to notice an update.
- The About page reads its version from `metadata.json`'s `version-name`; it is no longer hard-coded.
- Install paths: extension `/usr/share/gnome-shell/extensions/pad-osk@local/`, command `/usr/bin/pad-osk`, launcher `/usr/share/applications/pad-osk.desktop`.
- `postinst` enables the extension and prompts for a re-login; `postrm` cleans up (user configuration is kept).
- Permissions: `DEBIAN` 0755, `.js`/`.json` 644, scripts 755, `icons/` and `sounds/` recursively `a+rX` (otherwise the shell cannot open the icons or the audio).
- Translations: `msgfmt --check` compiles each `po/*.po`; any failure fails the build.
- The source tree is copied with `cp "$ROOT"/scripts/pad-osk-ext/*.js`, so a new `.js` file needs no script change.

### 11.2 Release checklist

1. Bump `Version` in `control` and `version-name` in `metadata.json` (and the integer `version` by one)
2. If the audio changed, run `python3 tools/gen-key-sounds.py`
3. Run `python3 tools/check-i18n.py` and confirm zero missing
4. Update `README.md` features/limitations and `docs/tech.html`
5. `sh packaging/build-deb.sh`, install locally, confirm it enables, types and that every setting works
6. Write release notes (`docs/releases/<ver>.md`) with the `sha256`
7. Push to Gitee (`origin`) and GitHub (`github`), tag the release
8. Upload the website assets (the whole `docs/` directory)

The site/repo sync helper is `scripts/sync-github.sh`; it only does a dry-run check — **do not use its `--push`** (it moves the `v1.0` tag). Push manually after reviewing.

---

## 12. Contributing

### 12.1 Reporting bugs

Please include:

- GNOME version, distribution, session type (`echo $XDG_SESSION_TYPE`)
- Reproduction steps, as specific as possible ("hold ⌫ for three seconds, then it stops" beats "repeat is broken")
- The relevant slice of `journalctl --user -b -o cat /usr/bin/gnome-shell | grep pad-osk`
- For visual issues, a screenshot plus the resolution and scale

### 12.2 Changing code

- Match the existing style: four spaces, single quotes, trailing semicolons, `const` first.
- Comments explain **why**, not **what**. Almost every non-obvious line here exists because of a specific bug; if the reason is not written down, the next person will "optimise" it back.
- Do not do heavy work in `enable()` (reading large files, synchronous network, creating many actors and measuring immediately).
- When adding a setting, handle all of it: default value, `_loadConfig`, `_saveConfig`, the settings-card row, the repaint in `_applyScale`, a new msgid in `po/zh_CN.po`, and a `tools/check-i18n.py` run.
- When adding audio or image assets, check that `build-deb.sh` carries them (`icons/` and `sounds/` are copied as whole directories).
- Be extra careful with `extension.js` (the loader): it cannot hot-reload itself, so one mistake there costs a full session restart.

### 12.3 Pre-submit checklist

- [ ] `node --check` passes for both files
- [ ] `metadata.json` is valid JSON and its `version-name` matches `control`
- [ ] `python3 tools/check-i18n.py` reports nothing missing
- [ ] One hot reload, with no errors in the log
- [ ] Letters, digits and shifted symbols each type correctly
- [ ] Holding ⌫ and the arrow keys repeats without interruption
- [ ] Space/enter/backspace sound clearly heavier than letters; Shift/Ctrl have a sound at all
- [ ] The settings card opens and every row takes effect immediately
- [ ] Hiding and showing the keyboard (Quick Settings and `pad-osk off/on`)
- [ ] The Chinese input method can be switched in

### 12.4 Commit messages

Chinese or English, but say what changed and why. This project uses these trailers:

```
Assisted-by: LLM
Co-Authored-By: DeepSeek V4.1 flash <noreply@deepseek.com>
```

**Do not carry them into a release body.** The commit log is a development
record; a release page is user-facing, so its text is only about what changed
and what to do about it.

---

## 13. Known limitations

- **Wayland only**: X11 sessions are untested.
- **The GDM login screen does not load extensions**, so it uses the system on-screen keyboard.
- **Chinese depends on a system input method**: without IBus/Fcitx5 only English can be typed.
- **Emoji in `paste` mode overwrites the clipboard** (that is the default).
- **Not verified on GNOME 46–49 hardware**: the code is aligned with the 46 API, but no device has been measured; the query-string import that hot reload relies on is likewise unverified on older versions (a failure falls back to a plain load).
- **The Quick Settings toggle depends on a semi-public API**: if `addExternalIndicator` changes, the toggle disappears while the keyboard keeps working.
- **A custom sound is a single sample**: no takes, no big/modifier distinction.
- **A custom sound ignores the volume levels**: the four levels are baked into the built-in packs, so a user file plays at its own level.
- **Hot reload does not cover translations**: a new msgid needs a new session.
- **The audio assets take about 1.8 MB**: four levels × five packs × three classes × six takes. Halving that means two levels, or three takes per class.

---

## 14. Licence and credits

MITNC-1.0 (MIT + NO CLAUDE), see [LICENSE](LICENSE).

The implementation was informed by the structure of GNOME Shell's own `keyboard.js` and by public GJS/Clutter documentation; the layout and interaction follow ordinary PC keyboards and mobile input methods. The settings card's visual style is a **MIUIX-inspired self-drawn implementation** and contains no third-party components or assets.

---

Maintainer: [@HOSHINO61](https://github.com/HOSHINO61) · Project site: <https://osk.mybailu.cn/>
