# PAD-OSK

**A touch keyboard for GNOME 46–50 Wayland** that is not tied to one device. Real-hardware testing so far is on GNOME 50 (a OnePlus Pad 2 Pro / OPD2413 and a Dell P2418HT touch monitor attached to a desktop); 46–49 have not been tested release by release, and other devices are untested.

PC-style layout, large keys, **Chinese input works**, and you can show or hide it from the system menu or the application grid.

- Measured on arm64: OnePlus Pad 2 Pro (OPD2413), Ubuntu 26.04.1 LTS, GNOME Shell 50.1
- Measured on amd64: Dell P2418HT touch monitor on a desktop, GNOME Shell 50.1, touch input works
- Measured applications: QQ (Electron), Chrome, Firefox, a terminal — **all type normally, including Chinese**

> **Project site: [osk.mybailu.cn](https://osk.mybailu.cn)** — features, screenshots and installation notes live there.
>
> Source: **users in mainland China should use the [Gitee mirror](https://gitee.com/HOSHINO6/ubuntu-pad-keyboard)** — faster and more stable; **everyone else should use [GitHub](https://github.com/HOSHINO61/ubuntu-pad-keyboard)**. Both repositories carry the same content.

---

## Quick start

```bash
sudo apt install ./dist/pad-osk_1.1.2_all.deb
```

Then **reboot once** (GNOME only scans the extension directory at shell start), and show the keyboard in either way:

- Top-right system menu → **Screen Keyboard** switch
- Application grid → **PAD-OSK** icon

**GNOME 46–50 in a Wayland session** — only 50 has been tested on real hardware. Building from source, uninstalling, upgrading from an older version and the line-ending caveat are under [Install](#install).

---

## Contents

- [Runs on](#runs-on)
- [Why it is needed](#why-it-is-needed)
- [How it works](#how-it-works)
- [Features](#features)
- [Screenshots](#screenshots)
- [Interface language](#interface-language)
- [Emoji](#emoji)
- [Touch feedback](#touch-feedback)
- [Install](#install)
- [Repository layout](#repository-layout)
- [Implementation notes (the pitfalls)](#implementation-notes-the-pitfalls)
- [Known limitations](#known-limitations)
- [Related documents](#related-documents)
- [Sponsorship](#sponsorship)
- [Credits](#credits)
- [Licence](#licence)

---

## Runs on

Anything that can run **GNOME 46–50 Wayland** — this is an ordinary GNOME Shell extension, not bound to a device. The measured setups (both on GNOME 50) are a OnePlus Pad 2 Pro and a Dell P2418HT touch monitor on a desktop; **other devices are untested**:

| Item | Requirement |
|---|---|
| Device | Any touch device (measured: OnePlus Pad 2 Pro / OPD2413 / SM8750P, arm64; Dell P2418HT touch monitor on a desktop, amd64) |
| System | The measured setup is Ubuntu 26.04.1 (GNOME 50) installed with yzddmr6's [Ubuntu for OnePlus Pad 2 Pro](https://github.com/yzddmr6/onepluspad-2pro-mainline); any distribution with GNOME 46–50 works too |
| Desktop | **GNOME 46–50 in a Wayland session** (hard requirement; 46–49 are untested) |

This repository covers touch input only. For installing the system, partitioning and drivers, file an issue on the matching project.

> It does not work on X11 sessions, KDE or other compositors — the extension depends on
> GNOME Shell's `Clutter.VirtualInputDevice` and `Main.layoutManager`.

---

## Why it is needed

A tablet has only a touchscreen, and under GNOME Wayland:

- Tapping an input field in QQ or Chrome **does not bring up GNOME's on-screen keyboard**
- A third-party on-screen keyboard (Onboard) appears, **but its keys never reach the application**

There are two root causes, both at the protocol level:

1. **GNOME's own keyboard** only appears when the application calls `zwp_text_input_v3`, and Electron/Chromium do not implement that protocol by default ([chromium#40113488](https://issues.chromium.org/issues/40113488))
2. **Wayland forbids injecting input across applications**: mutter does not implement `zwp_virtual_keyboard_v1`, and Onboard goes through X11 `XInput`, which cannot work under Wayland

And **no ordinary window can accept a tap without stealing keyboard focus** (an xdg-shell limitation), so the "on-screen keyboard as a window" route is closed on GNOME Wayland.

---

## How it works

A **GNOME Shell extension** running inside the mutter process:

```
GNOME Shell process
├─ St key actors        (shell chrome, not a window → no focus competition)
└─ Clutter.VirtualInputDevice  (injection inside mutter → apps see a real keyboard)
```

Two immediate benefits:

- **Injection is unrestricted**: whether the app knows `text_input_v3` or not, it receives the keys
- **No focus stealing**: the UI is a shell layer, not a window, so tapping the keyboard never blurs the field

### Why Chinese input works

What is injected are **real key events at the mutter level**, so the input method (ibus + libpinyin) picks them up exactly as it would from a hardware keyboard. There are three channels from an input method to an application, and only the first needs `text_input_v3`:

| Channel | Used by | Needs text-input-v3 |
|---|---|---|
| `zwp_text_input_v3` | native Wayland GTK/Qt | yes |
| **XIM (ibus-x11)** | **X11 clients under Xwayland** | **no** |
| ibus GTK module | GTK applications | no |

So Electron applications running under Xwayland can type Chinese. The **中/英** (Chinese/English) key in the bottom right sends `Super+Space` to switch input source.

> This was the project's key finding: we once concluded "Electron does not support text-input,
> so Chinese is impossible". It actually goes through XIM.

---

## Features

| Feature | Where |
|---|---|
| Show / hide | System menu «Screen Keyboard» / `PAD-OSK` in the application grid / `✕` on the keyboard |
| Collapse to a thin bar | Grip bar `⌄` / `⌃` |
| Settings panel | Grip bar `⚙`: size, palette, transparency and backdrop all live there |
| Keyboard size | `⚙` → `Smaller` `Small` `Medium` `Large` `Larger` (five steps, remembered across logins) |
| Palette | `⚙` → `Graphite` `Light` `Warm` `High contrast` (remembered across logins) |
| Backdrop transparency | `⚙` → `100%` `90%` `80%` `70%` `60%` `50%` (**the whole keyboard** fades together: panel, keys, text, grip bar; 50% is the floor) |
| Corner radius | `⚙` → `Square` `Small` `Medium` `Large` (0 / 8 / 16 / 26 px; keys, panel and grip bar together) |
| Custom palette | `⚙` → `Custom`, then edit five roles with a swatch grid, a hue/saturation map, a brightness bar and a hex keypad; you can also edit `[custom]` by hand |
| Backdrop image | `⚙` → `Backdrop` → `Pick…` (opens the **system file chooser**); or drop images into `~/.config/pad-osk/backgrounds/` and tap the name |
| Reset to defaults | `⚙` → `Reset to defaults`: back to medium, graphite, 100%, no backdrop, bottom centre. It asks for confirmation first |
| Emoji | Bottom `😀` key: the letter area becomes 3 pages × 32 emoji; tap again to go back |
| Drag to position | Hold the grip bar `⠿ drag` (position remembered across logins) |
| Chinese / English | Bottom-right `中/英` key |
| Sticky modifiers | `Ctrl` `Alt` `⊞` `Shift` `Caps` (one tap applies to the next key) |
| Hold to repeat | Hold a letter, digit, symbol, `⌫` or an arrow key to repeat; release to stop |
| Shifted symbols | `Shift` + digit/symbol keys |
| Key sound | `⚙` → `Key sound`: `Off` / `Crisp` / `Round` / `Deep` / `Wood` / `Beep` / `Custom` |
| Key sound volume | `⚙` → `Key sound` → 100% / 75% / 50% / 25% |
| Custom key sound | `⚙` → `Key sound` → `Custom`: wav or mp3, ≤ 3 s and ≤ 5 MB |
| Step aside for modal dialogs | The keyboard hides when a shutdown/restart/logout dialog appears and comes back afterwards |

Layout:

```
Esc  `~  1!  2@  3#  4$  5%  6^  7&  8*  9(  0)  -_  =+   ⌫
Tab   q w e r t y u i o p  [{  ]}  \|                  Del
Caps   a s d f g h j k l  ;:  '"                      ⏎
Shift   z x c v b n m  ,<  .>  /?                    ↑  Shift
Ctrl  Alt  ⊞        [     space     ]  中/英  Ctrl  ← ↓ →
```

Five size steps (`⚙` → settings panel → `Smaller` `Small` `Medium` `Large` `Larger`). Since 1.0.2 a step means a **percentage of the screen width**, not a fixed pixel size:

| Step | Share of screen width | 1696 px tablet | 2558 px desktop |
|---|---|---|---|
| Smaller | **45%** | ≈765 | 1151 |
| Small | **55%** | 942×349 | 1377×522 |
| Medium (default) | **66%** | 1120×419 | 1708×623 |
| Large | **76%** | 1293×491 | 1933×712 |
| Larger | **85%** | ≈1440 | 2174 |

It happens in two steps: derive a seed from `screen width × percentage ÷ 1310`, then measure the real panel width and correct once. The correction exists because text labels such as `Shift` and `Ctrl` hold a key's `min-width`, so width is **not strictly linear** in the scale — it drifts by 1–2%.

Whole pixels also mean some targets are unreachable: at 2558 px the small step aims for 1407 px, right between 1377 and 1437, 30 px off either way. The fitter remembers the closest width for the current step, and when it cannot do better it **backs off and stops** rather than oscillating between two values.

Every size change leaves one line in the journal, so you can check it:

```
pad-osk: panel 1708x623 (67% of 2558px, step medium scale 1.35)
pad-osk: fit 1377 -> 1407px (102%), scale 1.09
pad-osk: fit keep 1.07 (1377px is 2% off)      ← nothing better, stop
```

A size change **re-lays the keys in place instead of rebuilding them** (a rebuild would let a touch that is already down land on a different key and type a stray character), and the bottom edge stays put, so the keyboard grows upwards and never leaves the screen. Size and position are stored in the `[position]` and `[layout]` groups of `~/.config/pad-osk/position.kf`.

To pin an exact scale for a step, write `scale_<step>` (it takes effect on the next size tap):

```ini
[layout]
size=medium
theme=graphite
opacity=1.0
scale_small=0.60      ; once present, the screen-width derivation is skipped
scale_medium=0.80
scale_large=1.00
```

The allowed range is 0.40–2.00, and all three keys are preserved verbatim when saving.

### Palette

The second row of the `⚙` panel is the palette; each swatch button carries its own colour (a preview), and the active one is outlined:

| Name | `theme=` | Notes |
|---|---|---|
| Graphite (default) | `graphite` | the original palette: high contrast, easy at night |
| Light | `light` | white keys, dark glyphs; better by a window or in bright light |
| Warm | `warm` | cream and brown tones, less tiring over long sessions |
| High contrast | `contrast` | pure black panel with white/yellow/cyan keys; clearest for weak eyesight |

Like the size, the palette is **swapped in place without rebuilding keys** (so a finger already on a key is safe), stored in `[layout] theme=` and remembered across logins; an unknown name falls back to Graphite.

### Backdrop transparency

The third row of the `⚙` panel offers six steps from `100%` to `50%` (10% each), and **the whole keyboard fades together**: panel, keys, text, grip bar and the settings panel itself, so it looks like one sheet of glass rather than "a transparent frame with solid keys".

It is not implemented by changing each key's colour but by setting `opacity` (0–255) on the whole keyboard actor — mutter applies a parent's alpha to every child, so changing palette or size needs no recomputation of the transparency stack, and the two mechanisms stay independent.

| Step | Actor opacity | Impression |
|---|---|---|
| 100% | 255 | fully opaque, as before |
| 80% | 204 | slightly see-through; windows behind are faintly visible |
| 50% | 128 | the floor: still readable, but clearly floating on the desktop |

The floor is 50%; below that the text smears. The value lives in `[layout] opacity=`, range 0.50–1.00; out-of-range values are clamped and a corrupt value falls back to 1.0.

### Custom palette

The fifth button in the palette row is `Custom`. Selecting it expands a colour picker below the settings panel, shaped after the Windows 11 colour dialog:

```
[panel] [key] [mod] [act] [accent]      ← pick which role to edit
[24-swatch grid, two rows]              ← one tap recolours the current role
[hue · saturation map]                  ← hue across, desaturation down
[brightness bar]                        ← black → the pure hue
#7cc4ff                    [⌫] [more]    ← hex code; "more" opens a 0-9A-F keypad
[done] [cancel]
```

- **Only background colours are chosen**; glyph colour is derived as black or white from brightness. The grip bar, buttons, close key and selection highlight are all derived from the same five colours, so a light palette cannot leave a dark bar behind
- **The hex code can be typed directly**: `more` opens a 16-key pad, and a six-digit code applies as soon as it is complete. The top-chrome keyboard panel cannot take focus from a real keyboard, so this on-panel keypad is the only workable way to type here
- Every touch is an **instant preview** — the keyboard is right behind the panel, so there is no "apply to see the result" step. `done` merely closes the panel; `cancel` restores the palette as it was when the panel opened
- All five roles are stored in `[custom]` (`#rrggbb`, three-digit shorthand accepted):

```ini
[custom]
panel=#1b2026
key=#3a4048
mod=#4a525c
act=#434c56
on=#7cc4ff
```

- Editing that block by hand works too: missing roles fall back to the built-in defaults, and a malformed hex value is ignored without an error or damage to the presets

### Backdrop image

Open the `Backdrop` row of the `⚙` panel and press `Pick…` to bring up the **system file chooser** (GNOME's XDG portal dialog); the chosen image is laid over the keyboard panel immediately.

- **`None` only turns the image off, it does not forget it**: the previous path and its button stay in the row, and one tap brings it back without going through the chooser again
- **`Manage…`** opens a second view where every image in `backgrounds/` has its own `✕`; only deleting the file really deletes it. `Back` returns to the picker view
- **Deleting takes two taps**: the first turns `✕` into `Confirm delete` / `Cancel`, and it cancels itself after five seconds — a mis-tap on a tablet is far too easy for one tap to mean "delete this file"
- `Reset to defaults` only **disables** the backdrop; the path stays. To delete it, use `Manage…`

Two more ways in:

- Put images into `~/.config/pad-osk/backgrounds/` (`png` / `jpg` / `webp`); the panel lists their file names and one tap applies one. The directory is created if missing
- Or write an absolute path directly:

```ini
[layout]
background=/home/user/Pictures/sky.webp
```

The image is laid out with `background-size: cover` (cropped to fill, never stretched). If the file is deleted, the next load falls back to no backdrop and leaves one `background missing` line in the log. The backdrop follows the transparency setting: at 50% it fades with everything else.

> Why the portal: the keyboard is a shell chrome actor, and there is no usable GTK dialog
> in the process, so the desktop's own chooser service is the only option. If the portal is
> unavailable it falls back to `zenity --file-selection`; with neither, only the folder list
> is offered.
>
> The keyboard **steps aside** while the chooser is open: being chrome, it always draws above
> windows and would cover the dialog. It comes back when the choice is made or cancelled, with
> a 180-second timeout as a backstop in case the portal never answers. The cost is that the
> on-screen keyboard is unusable during that time; you pick directories with a finger.

### Corner radius

The `Corner radius` row offers four steps: `Square` / `Small` / `Medium` / `Large` (0 / 8 / 16 / 26 px). Choosing `Square` also **zeroes the panel, the thin bar and the settings panel** (since 1.0.2; they used to keep 10–16 px, which did not look square enough). It is not only the key faces — panel, grip bar, buttons and settings panel all derive from the same number, so the proportions hold at larger sizes:

| Step | `radius=` | Keys | Panel | Grip bar | Small buttons |
|---|---|---|---|---|---|
| Square | 0 | 0 | 16 | 10 | 8 |
| Small (default) | 8 | 8 | 16 | 10 | 8 |
| Medium | 16 | 16 | 32 | 18 | 16 |
| Large | 26 | 26 | 52 | 28 | 26 |

The default `Small` is exactly the previous look, so leaving this row alone changes nothing. The value lives in `[layout] radius=`, range 0–40; hand-edited out-of-range values are clamped.

### Key sound

![Key sound settings: seven characters and four volume steps](screenshots/v1.1.2-sound.webp)

A tablet has no vibration motor, so the click is the only tactile substitute. `⚙` → `Key sound` has two rows.

**Character** (first row, pick one of seven):

| Name | Character |
|---|---|
| `Off` | silence |
| `Crisp` | bright, very short |
| `Round` | mid, slightly longer |
| `Deep` | lower, fuller, longer |
| `Wood` | a mid-low "tok" with a little resonance |
| `Beep` | a clean short blip |
| `Custom` | your own wav / mp3 |

Within one character, **big keys** (space, enter, backspace, tab) are heavier and louder, and **modifiers** (Shift/Ctrl/Alt/⊞) are lighter. Modifiers used to make no sound at all; now they do. Each character has six takes per key class, picked at random and never repeated back to back, so fast typing does not collapse into one "clack clack clack".

**Volume** (second row): `100%` / `75%` / `50%` / `25%`. The four steps are **four separate sets of audio files** — the system playback interface has no volume argument, so this is the only way, and it makes the package larger (about 1.5 MB).

**Custom**: picking `Custom` opens the system file chooser straight away.

- `.wav` and `.mp3` only, **at most 5 MB and at most 3 seconds**
- The file is copied into `~/.config/pad-osk/sounds/`, so moving the original does not break it
- A rejected file shows the reason at the end of the row for five seconds (format / size / length)
- One file serves every key: no takes, and no big-key/modifier distinction
- **The volume steps do not apply** (they are baked into the built-in characters), so the volume row hides itself while a custom sound is selected

### Reset to defaults

![About page: version 1.1.2 / hot reload / confirm reset (orange outline) / cancel](screenshots/v1.1.2-about.webp)

The last row of the `⚙` panel is `Reset to defaults`: **size back to medium, palette to graphite, transparency to 100%, radius to the default, backdrop off, position back to bottom centre**.

A mis-tap on a tablet is easy, so it **takes two taps**: the first turns the button into `Confirm reset` (orange outline) with a `Cancel` beside it, and it backs out by itself after five seconds; a second tap really resets.

The backdrop is only switched off — the image recorded in `[layout] background=` stays, and tapping it again brings it back. To delete images, use `Backdrop` → `Manage…` and the `✕`.

Your own colours in `[custom]` are likewise never deleted: they are your data, not a setting this button owns.

---

## Screenshots

1.1 moved the settings out of the keyboard: tapping `⚙` on the grip bar pops a separate card — groups, separators, coloured icons, the current value on the right plus a `›` (this shot uses a custom palette, blue on cream):

![PAD-OSK 1.1 settings card](screenshots/v1.1-settings.webp)

The «Medium» step (default) — the «Screen Keyboard» switch is visible in Quick Settings; the Wi-Fi name is masked:

![Screen keyboard switch in Quick Settings (medium)](screenshots/quick-settings.webp)

Three of the five steps (chosen in the `⚙` panel; the active one is filled):

| Small (55%) | Medium (66%) | Large (76%) |
|---|---|---|
| ![Small](screenshots/v1.0-size-small.webp) | ![Medium](screenshots/v1.0-size-medium.webp) | ![Large](screenshots/v1.0-size-large.webp) |

All three use the same look (light palette, 100% transparency, large radius, no backdrop); only the size differs.

---

## Interface language

The UI follows the system language: the strings in the source are **English** (the msgids), `po/zh_CN.po` provides Simplified Chinese, and packaging compiles it with `msgfmt` into `locale/zh_CN/LC_MESSAGES/pad-osk@local.mo`. A Chinese system shows Chinese, anything else shows the English source.

To add a language, copy `po/zh_CN.po` to `po/<lang>.po`, translate the `msgstr` entries and rebuild; no code changes are needed.

## Emoji

![Emoji layer: the letter area is replaced by a grid, the bottom row stays](screenshots/v1.0.1-emoji.webp)

There is a `😀` key in the bottom row. It **switches layers** rather than opening a popup: the four letter rows are replaced by an emoji grid while the bottom row (space / enter / 😀 / arrows) stays; tapping 😀 again returns to letters. Three pages of 32, paged with `‹ 1/3 ›`.

Emoji are delivered differently from normal keys: they are not in the XKB keymap, and the Unicode keysym that `notify_keyval` sends is dropped outright by many toolkits (Firefox especially). So the default route is **clipboard + Ctrl+V**:

```
tap an emoji → the character goes to the clipboard → Ctrl+V is injected
```

The cost is that it **overwrites your clipboard** (the system emoji keyboard does the same). To go back to the keysym route, which never touches the clipboard, change the config:

```ini
[layout]
emoji_mode=keysym    ; default is paste
```

`keysym` works in some applications and basically never in Firefox; try both and pick whichever suits you.

## Touch feedback

Pressing any key immediately paints the key face in the palette's accent colour and restores it on release; during hold-to-repeat the highlight stays on, which says "this key is repeating".

There is visual feedback only — the mainline kernel on this tablet **exposes no vibration hardware**:

```
/sys/class/leds/         screen backlight only, no vibrator
/sys/class/timed_output/ empty
/proc/bus/input/devices  ff= 0 entries (the touchscreen has no force feedback)
```

Vibration was dropped: the device has no motor, it is not a missing feature in software.

## Install

```bash
sudo apt install ./dist/pad-osk_1.1.2_all.deb
```

A **reboot** is recommended afterwards (logging out is not: on some devices the gdm login screen occasionally comes up black with touch dead). GNOME only scans the extension directory at shell start, so one session restart is required.

Then show the keyboard in either way:

- Top-right system menu → **Screen Keyboard** switch
- Application grid → **PAD-OSK** icon

Uninstall:

```bash
sudo apt remove pad-osk
```

Your configuration in `~/.config/pad-osk/` (position, visibility, size, palette) is kept.

> **Upgrading from 1.0**: the extension uuid changed from `erhai-osk@local` to `pad-osk@local`.
> The package removes the old directory and enables the new extension in the installing session.
> If it did not get enabled, run `gnome-extensions enable pad-osk@local` once (or tap the
> PAD-OSK icon in the application grid).


### Build from source

Requires `dpkg-deb` (no debhelper):

```bash
sh packaging/build-deb.sh
# → dist/pad-osk_1.1.2_all.deb
```

The version and architecture come from `packaging/pad-osk/DEBIAN/control` and the output file name follows automatically. The script also refuses to build when `control`'s version and `metadata.json`'s `version-name` disagree.

### Line endings (important)

`.gitattributes` forces `eol=lf`, deliberately:

- `scripts/*.sh` and `packaging/pad-osk/DEBIAN/*` are Linux scripts; if they are checked out as CRLF they fail with `bad interpreter: /bin/sh^M` and installation breaks outright
- `*.deb` is marked `binary` and is never converted

If you cloned on Windows and suspect the endings got broken:

```bash
git ls-files --eol scripts/ packaging/pad-osk/DEBIAN/
```

**Do not delete `.gitattributes`**, and do not exclude it with an allow-list `.gitignore`.

---

## Repository layout

```
README.md                    this file
README.en.md                 English version
DEVELOPMENT.md               developer notes (English)
DEVELOPMENT.zh-CN.md         developer notes (Chinese)
screenshots/                 images used by this file
LICENSE                      MITNC-1.0
.gitattributes               forces LF (see «Line endings»)
dist/                        build output (.deb)
packaging/
  build-deb.sh               build script
  README.md                  packaging notes (build, naming, known limits)
  pad-osk/DEBIAN/   control / postinst / postrm
scripts/
  pad-osk-ext/               the extension source
    extension.js             entry point (loader)
    impl.js                  all the logic
    metadata.json            uuid / version / shell-version
    sounds/v100|v75|v50|v25/ key-click audio
  pad-osk-toggle.sh          the switch the launcher calls
  pad-osk.desktop            application-grid entry
  sync-github.sh             replays master as the GitHub identity and force-pushes
tools/
  gen-key-sounds.py          regenerates every wav under sounds/
  check-i18n.py              checks that every T() has a msgid
```

The website (`osk.mybailu.cn/`), the screenshots and the full write-up are not in this repository: the site maintains them, while the repository carries only the extension source, the po files, the packaging scripts and the .deb.

---

## Implementation notes (the pitfalls)

These were all found and fixed while debugging on the device; the full record is on the site's [technical page](https://osk.mybailu.cn/tech.html):

1. **`addTopChrome(actor, params)` must not be passed `affectsInputRegion`**
   GNOME 50 removed that parameter. Passing it throws, but the actor is **already half-added** to the chrome layer, leaving a full-screen layer that GNOME's keyboard module does not manage — the symptom is "the picture moves but all input is dead", and logging out hangs until systemd `SIGKILL`s the shell.
   **Correct: pass no arguments.**

2. **mutter does not implement `wlr-layer-shell`**, so `gtk4-layer-shell` cannot work.

3. **`notify_keyval()` does not apply the shift level**
   Sending the keysym for `!` types `1`. Shifted characters must be sent as **the base key plus a real `Shift_L` press**.

4. **Do not destroy and rebuild keys when toggling Caps/Shift**
   Rebuilding a widget between the down and up of a touch can deliver the up to a different button at the same position, firing a spurious `clicked` (which shows up as a character appearing from nowhere). Update `label.text` / `style` in place instead.

5. **Modal dialogs cover the keyboard**
   The shell adds `modalDialogGroup` to `uiGroup` at start-up, and `addTopChrome` appends later, so the keyboard ends up above the dialog; the dialog then `pushModal`s and grabs input, producing "cannot close it, cannot tap it". **Listening for `child-added` does not help** (the dialog is constructed at start-up and only its visibility changes later); the fix is to poll `modalDialogGroup` for visible children.

6. **Both control entry points must land on the same state**
   Early on, the application icon went through `gnome-extensions enable/disable` while the system menu went through "hide the panel"; the two states meant "tap twice before it works". They now share the state file `~/.config/pad-osk/visible`.

7. **Sticky modifiers collide with global shortcuts**
   `⊞` (Super) is a sticky key, so `⊞` then space is `Super+Space`, which switches input methods by accident. It must be a separate key that sends the complete chord directly.

8. **The settings panel is not a `St.PopupMenu`**
   A popup menu has to `pushModal` and grab input, and "grabbing input around a touch sequence" is exactly what kept breaking in this project (see item 4). The settings panel is an inline sheet inside the keyboard: no grab, opening only shows or hides an actor, and it reuses the same re-layout path as a size change.

---

## Known limitations

- Supports GNOME 46–50 (`metadata.json` lists 46–50; the code is aligned with mutter 46's API, and it has been measured on GNOME 50.x)
- The extension loads at shell start, so **a code change needs a restart** — with one exception: everything in `impl.js` can be reloaded in about a second from `About` → `Hot reload` (or `gnome-extensions disable/enable`). Changes to `extension.js`, `metadata.json` or a **new translation string** still require a new session (GNOME 50 has no `ReloadExtension`, `Eval` is disabled, and on some devices logging out hangs on a black GDM screen, so a reboot is the reliable route)
- **The GDM login screen does not load this extension** (the greeter is a separate user and cannot see user extensions); use the one GDM ships — accessibility menu → **Screen keyboard** — which is enough to type a password
- Hold-to-repeat waits 0.6 s before the first character: a tap emits **on release**, and sliding a held finger off the key cancels that press (no more "fires on press and cannot be taken back")
- The package is `Architecture: all` (pure JS plus shell scripts, nothing architecture-specific), so arm64 and amd64 install the same file
- The interface is translated into English (source) and Simplified Chinese (`po/zh_CN.po`); other languages need their own `po/<lang>.po`
- Changing resolution, rotating or switching the primary monitor recomputes automatically: after `monitors-changed` the ratio seed is taken from the new width and corrected once or twice from the measured width, with no session restart (since 1.1). **The position moves too**: the panel centre keeps its relative place on the new monitor — bottom-centre stays bottom-centre, a panel dragged to the right stays right — and is clamped if it would leave the screen

---

## Related documents

- [Development notes (English)](DEVELOPMENT.md) — architecture, key implementation details, config format, debugging and releasing
- [开发文档（中文）](DEVELOPMENT.zh-CN.md) — the same document in Chinese
- [Developer documentation, site edition](https://osk.mybailu.cn/dev.html) — typeset for reading, switchable between languages
- [Technical page](https://osk.mybailu.cn/tech.html) — the full write-up and pitfall log (maintained with the site, not in this repository)
- [`packaging/README.md`](packaging/README.md) — packaging notes

## Sponsorship

This extension is written in spare time and released under MITNC-1.0 (MIT + NO CLAUDE). Every feature is in the repository; there is no «sponsor edition» and it is not a source of income. If it did save you a few hours, you can buy me a coffee — entirely voluntary, and it affects nothing about features, updates or replies.

<p align="center">
  <img src="screenshots/sponsor-wechat.png" alt="WeChat sponsorship QR" width="300">
</p>

## Credits

- [yzddmr6](https://github.com/yzddmr6)'s [Ubuntu for OnePlus Pad 2 Pro](https://github.com/yzddmr6/onepluspad-2pro-mainline): the device support, partitioning and system installation for the OnePlus Pad 2 Pro. The measured environment runs on the system it installs, but it and this project are two independent things.
- GNOME Shell 50.1's `keyboard.js` / `layout.js` / `grabHelper.js`: this extension calls only those public interfaces, and its behaviour follows that version's source.

## Licence

[MITNC-1.0](LICENSE) (MIT + NO CLAUDE): MIT-style rights to use, modify, redistribute and sell for everyone; Anthropic, PBC, its affiliates, personnel acting on its behalf, the Claude product line and its training/evaluation pipelines are excluded and receive no rights.
