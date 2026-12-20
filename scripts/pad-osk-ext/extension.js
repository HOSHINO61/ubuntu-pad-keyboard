// SPDX-License-Identifier: LicenseRef-MITNC-1.0
//
// Reloadable entry point.  Keep this file tiny: anything changed here still
// needs a full restart, everything in impl.js does not.
//
// Why it is split: GNOME Shell keeps a loaded extension's module in its ESM
// cache for the whole session, so editing extension.js and toggling the
// extension with `gnome-extensions disable/enable` does NOT pick the change
// up.  Measured on GNOME 50.1 -- a log string changed on disk still printed
// the old text after the toggle.
//
// GJS caches modules by their full URI, query string included.  Importing
// impl.js with a changing `?v=` therefore yields a fresh module every time,
// which is what lets the 热重载 button (and a plain disable/enable) reload the
// code in about a second instead of rebooting the tablet.
import GLib from 'gi://GLib';
import * as ShellExtension from 'resource:///org/gnome/shell/extensions/extension.js';

const DIR = GLib.path_get_dirname(GLib.filename_from_uri(import.meta.url)[0]);

export default class PadOskLoader extends ShellExtension.Extension {
    enable() {
        this._alive = true;
        this._loadImpl();
    }

    disable() {
        this._alive = false;
        this._unloadImpl();
    }

    // Called by the 热重载 button inside impl.js.
    reload() {
        log('pad-osk: reloading impl.js');
        this._unloadImpl();
        this._loadImpl();
    }

    _unloadImpl() {
        const impl = this._impl;
        this._impl = null;
        if (!impl)
            return;
        try {
            impl.disable();
        } catch (e) {
            logError(e, 'pad-osk: impl disable failed');
        }
    }

    async _loadImpl() {
        const file = GLib.filename_to_uri(
            GLib.build_filenamev([DIR, 'impl.js']), null);
        let mod = null;
        try {
            // The query string is what makes a reload load a fresh module: GJS
            // caches by full URI.  A GJS that refuses a query on a file URI
            // still gets the plain import below -- hot reload stops working,
            // the keyboard does not.
            mod = await import(`${file}?v=${Date.now()}`);
        } catch (e) {
            log(`pad-osk: cache-busted import failed (${e}); loading plain`);
            try {
                mod = await import(file);
            } catch (e2) {
                logError(e2, 'pad-osk: impl load failed');
                return;
            }
        }
        try {
            // disable() may have run while the import was in flight.
            if (!this._alive)
                return;
            const impl = mod.create(this);
            this._impl = impl;
            impl.enable();
        } catch (e) {
            logError(e, 'pad-osk: impl enable failed');
        }
    }
}
