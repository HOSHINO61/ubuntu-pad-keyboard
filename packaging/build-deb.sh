#!/bin/sh
# Assemble the .deb for PAD-OSK.
#
# Run from the project root on a Debian/Ubuntu host (needs dpkg-deb).
# Produces dist/pad-osk_<ver>_<arch>.deb from the files already in this
# repo, so the package can never drift from the source tree.
set -e

ROOT=$(cd "$(dirname "$0")/.." && pwd)
PKG=pad-osk
STAGE="$ROOT/packaging/$PKG"
DIST="$ROOT/dist"

VER=$(sed -n 's/^Version: *//p' "$STAGE/DEBIAN/control" | head -1)
ARCH=$(sed -n 's/^Architecture: *//p' "$STAGE/DEBIAN/control" | head -1)
[ -n "$VER" ] || { echo "cannot read Version from control" >&2; exit 1; }
[ -n "$ARCH" ] || { echo "cannot read Architecture from control" >&2; exit 1; }

# One version, two files: the About page and GNOME show metadata.json, apt and
# the store page show control.  Refuse to build when they disagree, rather than
# shipping a package whose version number contradicts its own About page.
META_VER=$(sed -n 's/.*"version-name": *"\([^"]*\)".*/\1/p' \
    "$ROOT/scripts/pad-osk-ext/metadata.json" | head -1)
if [ -n "$META_VER" ] && [ "$META_VER" != "$VER" ]; then
    echo "error: control says $VER but metadata.json version-name says $META_VER" >&2
    exit 1
fi
echo "=== version $VER (metadata agrees) ==="
DEB="$DIST/${PKG}_${VER}_${ARCH}.deb"

echo "=== staging $PKG $VER ==="
rm -rf "$STAGE/usr" "$DIST"
mkdir -p \
    "$STAGE/usr/share/gnome-shell/extensions/pad-osk@local" \
    "$STAGE/usr/bin" \
    "$STAGE/usr/share/applications" \
    "$DIST"

cp "$ROOT"/scripts/pad-osk-ext/*.js \
   "$ROOT/scripts/pad-osk-ext/metadata.json" \
   "$STAGE/usr/share/gnome-shell/extensions/pad-osk@local/"

# Brand marks the extension shows as pictures (the Coolapk tile in the about
# card).  Missing is not fatal: the row falls back to the drawn info icon.
if [ -d "$ROOT/scripts/pad-osk-ext/icons" ]; then
    cp -r "$ROOT/scripts/pad-osk-ext/icons" \
       "$STAGE/usr/share/gnome-shell/extensions/pad-osk@local/"
fi

# Key-click sounds: the keyboard plays these through the shell's sound player.
if [ -d "$ROOT/scripts/pad-osk-ext/sounds" ]; then
    cp -r "$ROOT/scripts/pad-osk-ext/sounds" \
       "$STAGE/usr/share/gnome-shell/extensions/pad-osk@local/"
fi

cp "$ROOT/scripts/pad-osk-toggle.sh" \
   "$STAGE/usr/bin/pad-osk"

cp "$ROOT/scripts/pad-osk.desktop" \
   "$STAGE/usr/share/applications/pad-osk.desktop"

# Translations: compile po/<lang>.po into
# usr/share/gnome-shell/extensions/<uuid>/locale/<lang>/LC_MESSAGES/<uuid>.mo,
# which is where the extension's bindtextdomain() looks.  Needs msgfmt (gettext).
EXT_LOCALE="$STAGE/usr/share/gnome-shell/extensions/pad-osk@local/locale"
if [ -d "$ROOT/po" ]; then
    command -v msgfmt >/dev/null 2>&1 || {
        echo "error: msgfmt not found (install gettext)" >&2
        exit 1
    }
    mkdir -p "$EXT_LOCALE"
    for po in "$ROOT"/po/*.po; do
        [ -e "$po" ] || continue
        lang=$(basename "$po" .po)
        mkdir -p "$EXT_LOCALE/$lang/LC_MESSAGES"
        msgfmt --check -o "$EXT_LOCALE/$lang/LC_MESSAGES/pad-osk@local.mo" "$po"
        echo "locale: $lang"
    done
fi

# dpkg-deb preserves the tree's modes, so set them explicitly.
# The DEBIAN directory itself must be 0755: a tree that came in from Windows or
# from a FAT/exFAT volume arrives as 0707, and dpkg-deb refuses to build.
chmod 755 "$STAGE/DEBIAN"
chmod 755 "$STAGE/usr/bin/pad-osk"
chmod 755 "$STAGE/DEBIAN/postinst" "$STAGE/DEBIAN/postrm"
chmod 644 "$STAGE/usr/share/applications/pad-osk.desktop"
chmod 644 "$STAGE/usr/share/gnome-shell/extensions/pad-osk@local/"*.js \
          "$STAGE/usr/share/gnome-shell/extensions/pad-osk@local/"*.json
find "$STAGE/usr/share/gnome-shell/extensions/pad-osk@local/locale" \
     -name '*.mo' -exec chmod 644 {} + 2>/dev/null || true
# Icons come in with cp -r, which keeps whatever modes the source tree has; a
# directory that is not world-readable would make the shell icon lookup fail.
if [ -d "$STAGE/usr/share/gnome-shell/extensions/pad-osk@local/icons" ]; then
    chmod -R a+rX "$STAGE/usr/share/gnome-shell/extensions/pad-osk@local/icons"
fi
# Same for the click sounds: the shell must be able to open the .wav files.
if [ -d "$STAGE/usr/share/gnome-shell/extensions/pad-osk@local/sounds" ]; then
    chmod -R a+rX "$STAGE/usr/share/gnome-shell/extensions/pad-osk@local/sounds"
fi

echo "=== tree ==="
find "$STAGE" -path "$STAGE/DEBIAN" -prune -o -print | sed "s|$STAGE|.|" | sort

# The maintainer scripts carry the version literally (debhelper would do this
# via #VERSION#; we substitute by hand to avoid a debhelper dependency).
sed -i "s/@VERSION@/$VER/g" "$STAGE/DEBIAN/postinst"

echo "=== build $DEB ==="
dpkg-deb --build --root-owner-group "$STAGE" "$DEB"

echo "=== result ==="
ls -l "$DEB"
dpkg-deb --info "$DEB"
echo
dpkg-deb --contents "$DEB"
