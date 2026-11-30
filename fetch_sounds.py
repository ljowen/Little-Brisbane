"""Fetch the app's sound recordings from Wikimedia Commons and get them ready for the web.

Writes sounds/*.mp3 and sounds/CREDITS.md. Any original already in sounds_src/ (named as below, e.g.
sounds_src/magpie-1.ogg) is used as it is; the rest are downloaded. Needs ffmpeg and numpy. The bake workflow runs it and caches
the results (keyed on this file), so Commons is only asked again when the list here changes.

Every recording is freely licensed (public domain, CC BY or CC BY-SA); the credits name each one.
Calls have their long silences squeezed out, beds are cut into seamless loops, and everything is
made mono, levelled and encoded as MP3, which every browser can play.
"""
import json, os, subprocess, sys, tempfile, time, urllib.request, wave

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
    ("flying-foxes", "call", 40, C + "8/8e/Perrin_Park_Black_Flying_Foxes_-_2018-09-09_-_Andy_Mabbett_-_01.ogg", "Perrin Park Black Flying Foxes - 2018-09-09 - Andy Mabbett - 01.ogg", "CC BY-SA 4.0", "Andy Mabbett"),
    ("cicadas", "loop", 24, C + "d/d4/Black-Prince-Cicada-_Psaltoda-plaga.wav", "Black-Prince-Cicada- Psaltoda-plaga.wav", "CC BY-SA 4.0", "7575u"),
    ("rain", "loop", 28, C + "e/e4/RAIN-1.ogg", "RAIN-1.ogg", "CC BY-SA 4.0", "Shirleen.Kay"),
    ("thunder-1", "thunder", 9, C + "f/fa/Thunder_01.ogg", "Thunder 01.ogg", "CC BY-SA 4.0", "Amuzujoe"),
    ("thunder-2", "thunder", 12, C + "7/75/Thunder_crack_2B.ogg", "Thunder crack 2B.ogg", "CC BY-SA 4.0", "Jud McCranie"),
    ("mower", "loop", 20, C + "8/81/WWS_Lawnmower.ogg", "WWS Lawnmower.ogg", "CC BY 4.0", "Leena Ahonen (Work With Sounds)"),
    ("thunder-3", "thunder", 12, C + "1/13/Booming_Thunder_2023-10-09_2-07-34_am.ogg", "Booming Thunder 2023-10-09 2-07-34 am.ogg", "CC BY-SA 4.0", "KTerPalmers"),
]
START = {"mower": 15}                                          # seconds to skip first (the mower starting up)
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


def loop(src, dst, seconds, start=0):
    """A seamless loop: the last two seconds are crossfaded into the first two."""
    with tempfile.TemporaryDirectory() as tmp:
        w = os.path.join(tmp, "a.wav")
        ffmpeg("-ss", str(start), "-i", src, "-ac", "1", "-ar", str(RATE), "-af", "loudnorm=I=-18:TP=-2", "-t", str(seconds + 2), "-sample_fmt", "s16", w)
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
    credits = ["# Sound credits", "", "Recordings from Wikimedia Commons, trimmed, levelled and re-encoded by `fetch_sounds.py`.", ""]
    for name, kind, most, url, title, licence, author in SOUNDS:
        raw = os.path.join(RAW, name + os.path.splitext(url)[1])
        download(url, raw)
        dst = os.path.join(OUT, name + ".mp3")
        if kind == "call":                                      # squeeze out the long gaps between calls
            to_mp3(raw, dst, "silenceremove=start_periods=1:start_threshold=-42dB:stop_periods=-1:stop_duration=0.7:stop_threshold=-42dB:stop_silence=0.35,"
                             f"loudnorm=I=-16:TP=-1.5,atrim=0:{most},afade=t=in:d=0.05,areverse,afade=t=in:d=0.4,areverse")
        elif kind == "thunder":                                 # start at the crack, fade the rumble out
            to_mp3(raw, dst, f"silenceremove=start_periods=1:start_threshold=-40dB,loudnorm=I=-14:TP=-1,atrim=0:{most},areverse,afade=t=in:d=2,areverse")
        else:
            loop(raw, dst, most, START.get(name, 0))
        print(f"{dst}: {os.path.getsize(dst) // 1024} KB")
        credits.append(f"- `{name}.mp3`: [{title}](https://commons.wikimedia.org/wiki/File:{title.replace(' ', '_')}) by {author}, {licence}")
        time.sleep(4)
    open(os.path.join(OUT, "CREDITS.md"), "w").write("\n".join(credits) + "\n")


if __name__ == "__main__":
    main()
