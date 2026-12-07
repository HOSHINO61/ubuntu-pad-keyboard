#!/usr/bin/env python3
"""Build the PAD-OSK key-click set: five characters, 18 takes each.

The base of the three "real" characters is the original sample in tools/orig/,
not a re-synthesis.  An attempt to synthesise all six from scratch was rejected
on the device: the noise-burst recipes sounded thin next to the originals, so
the timbre now stays exactly what it was and only the things that were actually
broken get fixed:

  tail      the original brown and red end on a high-amplitude sample with no
            trailing silence, which pops on every click
  level     the originals sat at RMS 2372 / 2679 / 3402, so switching between
            them jumped 3 dB; each pack now has its own target and keeps a
            deliberate gradient instead of being flattened
  repetition  one sample per key is what makes a keyboard sound synthetic, so
            each class ships TAKES takes that differ in pitch and tilt
  key class  a space bar does not sound like a letter on a real board

"wood" and "beep" are still synthesised: there is no original to derive them
from, and they were the two the device kept.

Output: scripts/pad-osk-ext/sounds/
  <pack>.wav          take 0, letters / digits / symbols
  <pack>_<1..5>.wav   more letter takes
  <pack>_big_<0..5>.wav  space, enter, backspace, tab
  <pack>_mod_<0..5>.wav  shift, ctrl, alt, super
"""

import math
import os
import random
import struct
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
ORIG = os.path.join(HERE, "orig")
OUT = os.path.join(REPO, "scripts", "pad-osk-ext", "sounds")

SR = 44100
TAKES = 6
PEAK_CEIL = 0.92
FADE_IN_MS = 0.8
FADE_OUT_MS = 2.5
PAD_TAIL_MS = 2.0

# Meta.SoundPlayer.play_from_file() has no volume argument, so a volume setting
# can only be baked into the files.  Every level is the same take at a different
# gain, written into its own directory; the extension picks the directory from
# the configured volume.
VOLUMES = (100, 75, 50, 25)

# Class shaping: pitch, filter tilt, duration scale, level offset in dB.
CLASSES = {
    "":    (1.00, 1.00, 1.00,  0.0),
    "big": (0.86, 0.78, 1.20, +2.5),
    "mod": (1.12, 1.18, 0.85, -3.0),
}

# Each pack: original file (or None) and its letter-take RMS target.  The
# gradient is on purpose: "deep" is the heaviest, "beep" the lightest.
PACKS = [
    ("crisp", "blue",  0.080),
    ("round", "brown", 0.082),
    ("deep",  "red",   0.088),
    ("wood",  None,    0.078),
    ("beep",  None,    0.072),
]


# ---- io ------------------------------------------------------------------
def read_wav(path):
    with wave.open(path, "rb") as w:
        if w.getnchannels() != 1 or w.getsampwidth() != 2:
            raise SystemExit("%s: expected mono 16-bit" % path)
        n = w.getnframes()
        raw = w.readframes(n)
    return [s / 32768.0 for s in struct.unpack("<%dh" % n, raw)]


def write_wav(path, data):
    frames = bytearray()
    for x in data:
        frames += struct.pack("<h", max(-32768, min(32767, int(round(x * 32767.0)))))
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(bytes(frames))


# ---- dsp -----------------------------------------------------------------
def noise(rng, n):
    return [rng.uniform(-1.0, 1.0) for _ in range(n)]


def onepole_lp(data, cutoff_hz):
    if cutoff_hz >= SR * 0.45:
        return list(data)
    a = 1.0 - math.exp(-2.0 * math.pi * cutoff_hz / SR)
    y = 0.0
    out = []
    for x in data:
        y += a * (x - y)
        out.append(y)
    return out


def onepole_hp(data, cutoff_hz):
    low = onepole_lp(data, cutoff_hz)
    return [x - l for x, l in zip(data, low)]


def exp_env(n, decay_s, attack_ms=0.8):
    a = max(1, int(SR * 0.001 * attack_ms))
    k = 1.0 / (SR * decay_s)
    return [min(1.0, i / a) * math.exp(-i * k) for i in range(n)]


def damped(n, freq_hz, decay_s):
    k = 1.0 / (SR * decay_s)
    w = 2.0 * math.pi * freq_hz / SR
    return [math.sin(w * i) * math.exp(-i * k) for i in range(n)]


def triangle(n, freq_hz, decay_s):
    k = 1.0 / (SR * decay_s)
    w = 2.0 * math.pi * freq_hz / SR
    return [(8.0 / (math.pi ** 2)) * (math.sin(w * i) - math.sin(3 * w * i) / 9.0)
            * math.exp(-i * k) for i in range(n)]


def mix(a, b, w=1.0):
    n = max(len(a), len(b))
    a = list(a) + [0.0] * (n - len(a))
    b = list(b) + [0.0] * (n - len(b))
    return [x + y * w for x, y in zip(a, b)]


def resample(data, factor):
    if abs(factor - 1.0) < 1e-6:
        return list(data)
    n_out = max(2, int(len(data) / factor))
    out = []
    for i in range(n_out):
        pos = i * factor
        j = int(pos)
        f = pos - j
        a = data[j] if j < len(data) else 0.0
        b = data[j + 1] if j + 1 < len(data) else 0.0
        out.append(a + (b - a) * f)
    return out


def trim_lead(data):
    peak = max(abs(x) for x in data) or 1.0
    thr = peak * 0.01
    first = next((i for i, x in enumerate(data) if abs(x) > thr), 0)
    return data[max(0, first - int(SR * 0.0015)):]


def fade(data):
    n_in = max(1, int(SR * 0.001 * FADE_IN_MS))
    n_out = max(1, int(SR * 0.001 * FADE_OUT_MS))
    out = list(data)
    for i in range(min(n_in, len(out))):
        out[i] *= 0.5 - 0.5 * math.cos(math.pi * i / n_in)
    for i in range(min(n_out, len(out))):
        out[len(out) - 1 - i] *= 0.5 - 0.5 * math.cos(math.pi * i / n_out)
    return out


def pad_tail(data):
    return list(data) + [0.0] * int(SR * 0.001 * PAD_TAIL_MS)


def rms(data):
    return math.sqrt(sum(x * x for x in data) / len(data)) if data else 0.0


def zcr(data):
    z = sum(1 for i in range(1, len(data)) if (data[i - 1] < 0) != (data[i] < 0))
    return z / max(1, len(data))


def normalise(data, target):
    r = rms(data)
    if r <= 0:
        return list(data)
    g = target / r
    peak = max(abs(x) for x in data) or 1.0
    if peak * g > PEAK_CEIL:
        g = PEAK_CEIL / peak
    return [x * g for x in data]


# ---- synthesis for the two packs with no original ------------------------
def synth_wood(rng, pitch, tilt, dur):
    n = int(SR * 0.080 * dur)
    body = damped(n, 520 * tilt * pitch, 0.020 * dur)
    body = mix(body, damped(n, 1180 * tilt * pitch, 0.012 * dur), 0.35)
    attack = onepole_hp(noise(rng, n), 1500 * tilt * pitch)
    attack = [x * e for x, e in zip(attack, exp_env(n, 0.004 * dur))]
    return mix(body, attack, 0.45)


def synth_beep(rng, pitch, tilt, dur):
    n = int(SR * 0.040 * dur)
    s = triangle(n, 900 * tilt * pitch, 0.012 * dur)
    return [x * e for x, e in zip(s, exp_env(n, 0.020 * dur, attack_ms=3.0))]


SYNTH = {"wood": synth_wood, "beep": synth_beep}


def main():
    os.makedirs(OUT, exist_ok=True)
    # Clear every previous level, including the old flat layout.
    for name in os.listdir(OUT):
        p = os.path.join(OUT, name)
        if os.path.isdir(p) and name.startswith("v"):
            for f in os.listdir(p):
                os.remove(os.path.join(p, f))
            os.rmdir(p)
        elif name.endswith(".wav"):
            os.remove(p)

    report = []
    for pack, orig, target in PACKS:
        base = trim_lead(read_wav(os.path.join(ORIG, orig + ".wav"))) if orig else None
        if orig and not base:
            raise SystemExit("missing original for " + pack)

        takes = {}
        for cls, (cpitch, ctilt, cdur, gain_db) in CLASSES.items():
            tgt = target * (10.0 ** (gain_db / 20.0))
            for k in range(TAKES):
                rng = random.Random("%s|%s|%d" % (pack, cls, k))
                p = cpitch * (1.0 + rng.uniform(-0.020, 0.020))
                t = ctilt * (1.0 + rng.uniform(-0.05, 0.05))
                d = cdur * (1.0 + rng.uniform(-0.03, 0.03))

                if base is not None:
                    # The derivative of an original: pitch and tilt only, the
                    # waveform itself is never regenerated.
                    s = resample(base, p)
                    if abs(t - 1.0) > 1e-3:
                        s = [x + (y - x) * min(1.0, abs(1.0 - t) * 2.0)
                             for x, y in zip(s, onepole_lp(s, 4000 * t))]
                else:
                    s = SYNTH[pack](rng, p, t, d)

                s = fade(s)
                s = normalise(s, tgt)
                s = [x * (10.0 ** (rng.uniform(-1.0, 1.0) / 20.0)) for x in s]
                peak = max(abs(x) for x in s) or 1.0
                if peak > PEAK_CEIL:
                    s = [x * (PEAK_CEIL / peak) for x in s]
                s = pad_tail(s)

                takes.setdefault(cls, []).append(s)
                name = pack if (cls == "" and k == 0) else (
                    "%s_%s%d" % (pack, cls + "_" if cls else "", k))
                for vol in VOLUMES:
                    d_dir = os.path.join(OUT, "v%d" % vol)
                    os.makedirs(d_dir, exist_ok=True)
                    scaled = [x * (vol / 100.0) for x in s]
                    write_wav(os.path.join(d_dir, name + ".wav"), scaled)

        report.append((pack, orig, target, takes))

    print("%-6s %-6s %-5s %4s %8s %8s %7s %8s"
          % ("pack", "base", "cls", "n", "len ms", "rms", "zcr", "dB"))
    for pack, orig, target, takes in report:
        ref = None
        for cls in ("", "big", "mod"):
            ds = takes[cls]
            r = sum(rms(x) for x in ds) / len(ds)
            if cls == "":
                ref = r
            db = 20.0 * math.log10(r / ref) if ref else 0.0
            ln = sum(len(x) for x in ds) / len(ds) / SR * 1000.0
            z = sum(zcr(x) for x in ds) / len(ds)
            print("%-6s %-6s %-5s %4d %8.1f %8.4f %7.3f %+8.2f"
                  % (pack, orig or "synth", cls or "key", len(ds), ln, r, z, db))
        print()

    total = 0
    size = 0
    for vol in VOLUMES:
        d = os.path.join(OUT, "v%d" % vol)
        fs = [f for f in os.listdir(d) if f.endswith(".wav")]
        total += len(fs)
        size += sum(os.path.getsize(os.path.join(d, f)) for f in fs)
    print("levels: %s  files: %d  size: %.0f KB  -> %s"
          % (" ".join("v%d" % v for v in VOLUMES), total, size / 1024.0, OUT))


if __name__ == "__main__":
    main()
