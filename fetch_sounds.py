"""Fetch the app's sound recordings (Wikimedia Commons and xeno-canto, and a stadium cheer from Pixabay) and get them ready for the web.

Writes sounds/*.mp3 and sounds/CREDITS.md. Any original already in sounds_src/ (named as below, e.g.
sounds_src/magpie-1.ogg) is used as it is; the rest are downloaded. Needs ffmpeg and numpy. The bake workflow runs it and caches
the results (keyed on this file), so Commons is only asked again when the list here changes.

Every recording is freely licensed (public domain, CC BY or CC BY-SA, and the flying foxes CC BY-NC-SA,
which allows this non-commercial site, as does the crow); the credits name each one. The raven is CC BY-NC-ND,
which allows no changes, so it is the one recording shipped exactly as downloaded ("verbatim" below); it is
already clean and about as loud as the levelled calls.
Calls have their long silences squeezed out, beds are cut into seamless loops, and everything is
made mono, levelled and encoded as MP3, which every browser can play. Calls also have the wind and hiss
behind them taken out (a high-pass and a spectral gate), so a dozen birds at once don't add up to a roar.
"""
import json, os, shutil, subprocess, sys, tempfile, time, urllib.request, wave

import numpy as np

UA = {"User-Agent": "TinyMapAudioFetcher/1.0 (hobby project)"}
C = "https://upload.wikimedia.org/wikipedia/commons/"
# name, kind, longest seconds, url, Commons title, licence, author
SOUNDS = [
    ("magpie-1", "call", 14, C + "1/19/Magpiesong.ogg", "Magpiesong.ogg", "CC BY-SA 4.0", "Meganesia"),
    ("magpie-2", "call", 8, C + "9/95/Magpie_Caroling.ogg", "Magpie Caroling.ogg", "CC BY-SA 4.0", "Hullwarren"),
    ("kookaburra-1", "call", 30, C + "c/ca/LaughingKookaburra.ogg", "LaughingKookaburra.ogg", "Public domain", "Kuco"),
    ("kookaburra-2", "call", 16, C + "5/57/Dacelo_novaeguineae_ANWC_X00520.opus", "Dacelo novaeguineae ANWC X00520.opus", "CC BY 3.0", "V. Powys (Australian National Wildlife Collection)"),
    ("kookaburra-3", "call", 30, C + "c/ca/Dacelo_novaeguineae_ANWC_X00521.opus", "Dacelo novaeguineae ANWC X00521.opus", "CC BY 3.0", "V. Powys (Australian National Wildlife Collection)"),
    ("flying-foxes", "call", 30, "https://xeno-canto.org/1072072/download", "XC1072072 Grey-headed flying foxes, Yarra Bend Park", "CC BY-NC-SA 4.0", "Romuald Mikusek"),
    ("cicadas", "loop", 24, C + "d/d4/Black-Prince-Cicada-_Psaltoda-plaga.wav", "Black-Prince-Cicada- Psaltoda-plaga.wav", "CC BY-SA 4.0", "7575u"),
    ("rain", "loop", 28, C + "e/e4/RAIN-1.ogg", "RAIN-1.ogg", "CC BY-SA 4.0", "Shirleen.Kay"),
    ("thunder-1", "thunder", 9, C + "f/fa/Thunder_01.ogg", "Thunder 01.ogg", "CC BY-SA 4.0", "Amuzujoe"),
    ("thunder-2", "thunder", 12, C + "7/75/Thunder_crack_2B.ogg", "Thunder crack 2B.ogg", "CC BY-SA 4.0", "Jud McCranie"),
    ("mower", "loop", 20, C + "8/81/WWS_Lawnmower.ogg", "WWS Lawnmower.ogg", "CC BY 4.0", "Leena Ahonen (Work With Sounds)"),
    ("crow-1", "call", 14, "https://xeno-canto.org/939646/download", "XC939646 Torresian Crow, South Stradbroke Island", "CC BY-NC-SA 4.0", "Richard White"),
    ("raven-1", "verbatim", 0, "https://xeno-canto.org/595979/download", "XC595979 Australian Raven, Sturt National Park", "CC BY-NC-ND 4.0", "Marc Anderson"),
    # Pixabay serves no direct link, so this one is committed to sounds_src/cheer.mp3 and never downloaded.
    ("cheer", "cheer", 15, "https://pixabay.com/sound-effects/people-crowd-cheering-379666/", "People crowd cheering", "Pixabay Content License", "Pixabay"),
    ("thunder-3", "thunder", 12, C + "1/13/Booming_Thunder_2023-10-09_2-07-34_am.ogg", "Booming Thunder 2023-10-09 2-07-34 am.ogg", "CC BY-SA 4.0", "KTerPalmers"),
]
# Recordings that are not on Commons: the file type of the download, and the page to credit.
EXT = {"flying-foxes": ".mp3", "crow-1": ".wav", "raven-1": ".mp3", "cheer": ".mp3"}
PAGE = {"flying-foxes": "https://xeno-canto.org/1072072", "crow-1": "https://xeno-canto.org/939646", "raven-1": "https://xeno-canto.org/595979",
        "cheer": "https://pixabay.com/sound-effects/people-crowd-cheering-379666/"}
# Calls get the background behind them gated out: its spectrum is learnt from the quietest moments, and
# anything not well above it is pulled down by DENOISE dB. The flying-fox camp is one long chorus, so
# it is treated more gently.
DENOISE = {"flying-foxes": 18}
HIGHPASS = {"flying-foxes": 1000, "crow-1": 300}   # a crow's caw goes down to about 400 Hz                              # Hz; below this in a call is wind and traffic
# Only these stretches (seconds into the original) are used, where a recording needs it. (The flying-fox
# camp is a steady chorus from end to end, so it is used whole.)
KEEP = {}
START = {"mower": 15}                                          # seconds to skip first (the mower starting up)
# Filters run on a loop before it is levelled. The cicada recording is mostly wind below 200 Hz; the
# cicadas themselves sing at about 2.5-8 kHz, so keep only that band (steeply, 36 dB/octave).
BAND = {"cicadas": "highpass=f=2000:poles=2,highpass=f=2000:poles=2,highpass=f=2000:poles=2,lowpass=f=10000:poles=2"}
OUT, RAW = "sounds", "sounds_src"                             # originals can be committed to sounds_src/ by hand
RATE = 44100


def download(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        return
    for attempt in range(10):                                   # Commons asks for patience: back off and try again
        try:
            data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90).read()
            open(path, "wb").write(data)
            return
        except Exception as e:
            print("  waiting:", e, file=sys.stderr)
            time.sleep(20 * (attempt + 1))
    raise SystemExit("could not download " + url)


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *args], check=True)


def to_mp3(src, dst, filters, kbps=80):
    ffmpeg("-i", src, "-ac", "1", "-ar", str(RATE), "-af", filters, "-b:a", f"{kbps}k", dst)


def read_wav(path):
    with wave.open(path) as f:
        return np.frombuffer(f.readframes(f.getnframes()), dtype=np.int16).astype(np.float32) / 32768


def write_wav(path, x):
    with wave.open(path, "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(RATE)
        f.writeframes(np.clip(x * 32768, -32768, 32767).astype(np.int16).tobytes())


def gate(x, reduce_db=30, over=3.0, n=2048, hop=512):
    """Spectral gate: learn the background's spectrum from the quietest frames, then turn down every
    time-frequency cell that isn't clearly above it. The mask is smoothed so it doesn't warble."""
    pad = np.concatenate([np.zeros(n), x, np.zeros(n)])
    win = np.hanning(n).astype(np.float32)
    frames = np.lib.stride_tricks.sliding_window_view(pad, n)[::hop] * win
    spec = np.fft.rfft(frames, axis=1)
    mag = np.abs(spec)
    energy = (mag ** 2).sum(axis=1)
    quiet = mag[energy <= np.percentile(energy, 15)]            # the gaps between calls: just the background
    noise = np.median(quiet, axis=0) * over                      # a cell must be ~10 dB over the background to count
    floor = 10 ** (-reduce_db / 20)
    mask = np.clip((mag - noise) / np.maximum(mag, 1e-9), 0, 1)
    k = np.ones(5) / 5                                           # smooth over ~60 ms and ~100 Hz
    mask = np.apply_along_axis(lambda m: np.convolve(m, k, "same"), 0, mask)
    mask = np.apply_along_axis(lambda m: np.convolve(m, k, "same"), 1, mask)
    mask = floor + (1 - floor) * mask
    out = np.fft.irfft(spec * mask, n=n, axis=1) * win
    y = np.zeros(len(pad))
    for i, f in enumerate(out):
        y[i * hop:i * hop + n] += f
    y /= (win ** 2).sum() / hop                                  # undo the window overlap
    return y[n:n + len(x)]


def clean_call(src, dst, name):
    """Mono, high-passed and gated, as a WAV for the next step."""
    with tempfile.TemporaryDirectory() as tmp:
        w = os.path.join(tmp, "a.wav")
        ffmpeg("-i", src, "-ac", "1", "-ar", str(RATE), "-af", "highpass=f={0}:poles=2,highpass=f={0}:poles=2".format(HIGHPASS.get(name, 500)), "-sample_fmt", "s16", w)
        x = read_wav(w)
        if name in KEEP:                                         # join the chosen stretches with short crossfades
            n, parts = int(0.08 * RATE), [x[int(a * RATE):int(b * RATE)] for a, b in KEEP[name]]
            ramp = np.linspace(0, 1, n, dtype=np.float32)
            x = parts[0]
            for p in parts[1:]:
                x = np.concatenate([x[:-n], x[-n:] * (1 - ramp) + p[:n] * ramp, p[n:]])
        write_wav(dst, gate(x, DENOISE.get(name, 30), 2.0 if name in DENOISE else 3.0))


def loop(src, dst, seconds, start=0, name=""):
    """A seamless loop: the last two seconds are crossfaded into the first two."""
    with tempfile.TemporaryDirectory() as tmp:
        w = os.path.join(tmp, "a.wav")
        ffmpeg("-ss", str(start), "-i", src, "-ac", "1", "-ar", str(RATE), "-af", ",".join(filter(None, [BAND.get(name), "loudnorm=I=-18:TP=-2"])), "-t", str(seconds + 2), "-sample_fmt", "s16", w)
        with wave.open(w) as f:
            x = np.frombuffer(f.readframes(f.getnframes()), dtype=np.int16).astype(np.float32)
        n = 2 * RATE
        body, tail = x[:-n].copy(), x[-n:]
        ramp = np.linspace(0, 1, n, dtype=np.float32)
        body[:n] = body[:n] * np.sqrt(ramp) + tail * np.sqrt(1 - ramp)   # equal-power crossfade
        y = os.path.join(tmp, "b.wav")
        with wave.open(y, "wb") as f:
            f.setnchannels(1); f.setsampwidth(2); f.setframerate(RATE)
            f.writeframes(np.clip(body, -32768, 32767).astype(np.int16).tobytes())
        ffmpeg("-i", y, "-b:a", "96k", dst)


def main():
    os.makedirs(OUT, exist_ok=True); os.makedirs(RAW, exist_ok=True)
    credits = ["# Sound credits", "", "Recordings from Wikimedia Commons, xeno-canto and Pixabay, trimmed, levelled and re-encoded by `fetch_sounds.py`.", ""]
    for name, kind, most, url, title, licence, author in SOUNDS:
        raw = os.path.join(RAW, name + EXT.get(name, os.path.splitext(url)[1]))
        download(url, raw)
        dst = os.path.join(OUT, name + ".mp3")
        if kind == "call":                                      # clean, then squeeze out the long gaps between calls
            clean = os.path.join(tempfile.gettempdir(), name + "-clean.wav")
            clean_call(raw, clean, name)
            to_mp3(clean, dst, "silenceremove=start_periods=1:start_threshold=-42dB:stop_periods=-1:stop_duration=0.7:stop_threshold=-42dB:stop_silence=0.35,"
                             f"loudnorm=I=-16:TP=-1.5,atrim=0:{most},afade=t=in:d=0.05,areverse,afade=t=in:d=0.4,areverse")
            os.remove(clean)
        elif kind == "verbatim":                                # as recorded, byte for byte: its licence allows no changes
            shutil.copyfile(raw, dst)
        elif kind == "cheer":                                   # one cheer, played whole: from its first sound to its fade
            to_mp3(raw, dst, f"silenceremove=start_periods=1:start_threshold=-50dB,loudnorm=I=-16:TP=-1.5,atrim=0:{most},areverse,afade=t=in:d=1.5,areverse")
        elif kind == "thunder":                                 # start at the crack, fade the rumble out
            to_mp3(raw, dst, f"silenceremove=start_periods=1:start_threshold=-40dB,loudnorm=I=-14:TP=-1,atrim=0:{most},areverse,afade=t=in:d=2,areverse")
        else:
            loop(raw, dst, most, START.get(name, 0), name)
        print(f"{dst}: {os.path.getsize(dst) // 1024} KB")
        page = PAGE.get(name, "https://commons.wikimedia.org/wiki/File:" + title.replace(" ", "_"))
        credits.append(f"- `{name}.mp3`: [{title}]({page}) by {author}, {licence}" + (" (unaltered)" if kind == "verbatim" else ""))
        time.sleep(4)
    open(os.path.join(OUT, "CREDITS.md"), "w").write("\n".join(credits) + "\n")


if __name__ == "__main__":
    main()
