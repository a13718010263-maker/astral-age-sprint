#!/usr/bin/env python3
"""Build the Astral Age Sprint video (60 s, vertical 1080x1920) and its
8-still judging sheet.

Pipeline (everything original, made for this entry):
  1. Synthesise an original 60 s New Age ambient track with numpy
     (pad chords, pentatonic bell arpeggio, sparkle pings, soft wind).
  2. Animate the four generated stills (assets/scene1.png .. scene4.png)
     with slow Ken Burns moves via ffmpeg zoompan, 16 s per scene,
     1 s crossfades, title cards over the imagery (never a blank frame).
  3. Encode video.mp4 (H.264 + AAC, 1080x1920, 30 fps, 60 s).
  4. Make keyframes.jpg with the exact commands from the bounty rules
     (8 stills, tile 4x2, 1004x886).

The four stills were generated for this entry with an image model from
the prompts listed in README.md; the music is synthesised here, nothing
is borrowed. Requires: Python 3 + numpy, ffmpeg + ffprobe.
Run:  python3 build.py
"""
import math
import os
import subprocess
import sys
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 44100
DUR = 60.0
W, H = 1080, 1920
FPS = 30
SCENE_LEN = 16          # seconds per scene clip (1 s fades overlap)
FADE = 1                # crossfade seconds
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

SCENES = [
    # (image, zoompan filter, titles)
    ("assets/scene1.png",
     "zoompan=z='min(zoom+0.00025,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
     ":d=480:s=1080x1920:fps=30",
     [("ASTRAL AGE", 76, "h*0.70", 2.0, 6.0),
      ("One Minute of Star Magic", 36, "h*0.70+95", 2.5, 6.0)]),
    ("assets/scene2.png",
     "zoompan=z='max(if(eq(on,0),1.12,zoom-0.00025),1.0)':x='iw/2-(iw/zoom/2)'"
     ":y='ih/2-(ih/zoom/2)':d=480:s=1080x1920:fps=30",
     []),
    ("assets/scene3.png",
     "zoompan=z=1.06:x='(iw-iw/zoom)*on/479':y='ih/2-(ih/zoom/2)'"
     ":d=480:s=1080x1920:fps=30",
     []),
    ("assets/scene4.png",
     "zoompan=z='min(zoom+0.00025,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
     ":d=480:s=1080x1920:fps=30",
     [("ASTRAL AGE", 76, "h*0.70", 5.0, 13.0),
      ("the journey begins", 36, "h*0.70+95", 5.5, 13.0)]),
]

# Chord pads: (start, end, [frequencies]) -- Cmaj9, Am9, Fmaj9, G6/9.
CHORDS = [
    (0.0, 15.0, [130.81, 164.81, 196.00, 246.94, 293.66]),
    (15.0, 30.0, [110.00, 130.81, 164.81, 196.00, 246.94]),
    (30.0, 45.0, [87.31, 110.00, 130.81, 164.81, 196.00]),
    (45.0, 60.0, [98.00, 123.47, 146.83, 164.81, 220.00]),
]
# Pentatonic bell arpeggio (C major), one note every 0.5 s.
PENTA = [523.25, 587.33, 659.25, 783.99, 880.00, 1046.50, 1318.51, 1567.98]
ARP_PATTERN = [0, 2, 4, 3, 5, 4, 2, 1, 0, 3, 5, 7, 5, 3, 2, 4]


def raised_cosine(n, fade):
    """Envelope: 0..1 attack over `fade` samples, 1, then release."""
    env = np.ones(n)
    f = min(fade, n // 2)
    if f > 0:
        ramp = 0.5 - 0.5 * np.cos(np.linspace(0, math.pi, f))
        env[:f] = ramp
        env[-f:] = ramp[::-1]
    return env


def make_music(path):
    n = int(SR * DUR)
    t = np.arange(n) / SR
    mix = np.zeros(n)

    # --- Pad: detuned sines per chord tone, slow attack/release. ---
    for start, end, freqs in CHORDS:
        s0, s1 = int(start * SR), int(end * SR)
        seg = np.zeros(s1 - s0)
        tt = np.arange(s1 - s0) / SR
        for f in freqs:
            for det in (-0.996, 1.004):
                seg += 0.16 * np.sin(2 * np.pi * f * det * tt)
            seg += 0.05 * np.sin(2 * np.pi * f * 2 * tt)
            seg += 0.02 * np.sin(2 * np.pi * f * 3 * tt)
        # 3 s attack, 3 s release (crossfades between chords).
        seg *= raised_cosine(len(seg), int(3 * SR))
        mix[s0:s1] += seg

    # --- Bell arpeggio with a simple echo. ---
    rng = np.random.default_rng(7)
    bell = np.zeros(n)
    step = 0.5
    k = 0
    while k * step < DUR - 1.0:
        f = PENTA[ARP_PATTERN[k % len(ARP_PATTERN)]]
        onset = int(k * step * SR)
        ln = int(1.2 * SR)
        tt = np.arange(ln) / SR
        note = (np.sin(2 * np.pi * f * tt)
                + 0.4 * np.sin(2 * np.pi * f * 3.01 * tt)) \
            * np.exp(-tt / 0.45)
        bell[onset:onset + ln] += 0.30 * note
        k += 1
    # Echo: 0.375 s and 0.75 s repeats.
    echo = bell.copy()
    for delay, amp in ((0.375, 0.35), (0.75, 0.12)):
        d = int(delay * SR)
        echo[d:] += amp * bell[:-d]
    mix += 0.55 * echo

    # --- Sparkle pings: seeded, deterministic. ---
    for _ in range(26):
        onset = int(rng.uniform(2.0, 58.0) * SR)
        f = float(rng.choice([1567.98, 2093.00, 2349.32, 2637.02, 3135.96]))
        ln = int(0.8 * SR)
        tt = np.arange(ln) / SR
        ping = np.sin(2 * np.pi * f * tt) * np.exp(-tt / 0.25)
        mix[onset:onset + ln] += 0.10 * ping

    # --- Soft wind: lowpassed noise with a slow swell. ---
    noise = rng.standard_normal(n)
    wind = np.zeros(n)
    a = 0.02
    for i in range(1, n):
        wind[i] = wind[i - 1] + a * (noise[i] - wind[i - 1])
    wind /= max(1e-9, np.max(np.abs(wind)))
    swell = 0.6 + 0.4 * np.sin(2 * np.pi * 0.05 * t)
    mix += 0.05 * wind * swell

    # --- Master: fades + peak normalise + gentle stereo width. ---
    mix *= raised_cosine(n, int(2 * SR))
    mix /= max(1e-9, np.max(np.abs(mix)))
    mix *= 0.85
    left = mix
    right = np.concatenate([np.zeros(352), mix[:-352]])  # ~8 ms Haas width
    stereo = np.stack([left, right], axis=1)
    pcm = (stereo * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print("wrote", path)


def run(cmd):
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True)


def drawtext_filter(text, size, y, t0, t1):
    alpha = ("if(lt(t,%s),(t-%s)/0.5,"
             "if(lt(t,%s),1,(%s-t)/0.5))" % (t0 + 0.5, t0, t1 - 0.5, t1))
    return ("drawtext=fontfile=%s:text='%s':fontsize=%d:fontcolor=white:"
            "box=1:boxcolor=black@0.35:boxborderw=20:"
            "x=(w-text_w)/2:y=%s:enable='between(t,%s,%s)':alpha='%s'"
            % (FONT, text, size, y, t0, t1, alpha))


def make_scene(i, image, zp, titles):
    vf = "scale=1620:2880," + zp
    for text, size, y, t0, t1 in titles:
        vf += "," + drawtext_filter(text, size, y, t0, t1)
    out = os.path.join(HERE, "scene%d.mp4" % i)
    run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(HERE, image),
         "-vf", vf, "-frames:v", str(FPS * SCENE_LEN),
         "-c:v", "libx264", "-preset", "medium", "-crf", "18",
         "-pix_fmt", "yuv420p", "-r", str(FPS), out])
    return out


def assemble(scene_files, audio):
    # Chain 1 s crossfades: offsets 15, 30, 45; total 61 s, trimmed to 60.
    fc = ("[0:v][1:v]xfade=transition=fade:duration=1:offset=15[x1];"
          "[x1][2:v]xfade=transition=fade:duration=1:offset=30[x2];"
          "[x2][3:v]xfade=transition=fade:duration=1:offset=45[v]")
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for f in scene_files:
        cmd += ["-i", f]
    cmd += ["-i", audio, "-filter_complex", fc,
            "-map", "[v]", "-map", "4:a", "-t", "60",
            "-c:v", "libx264", "-preset", "slow", "-crf", "18",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", os.path.join(HERE, "video.mp4")]
    run(cmd)
    print("wrote", os.path.join(HERE, "video.mp4"))


def make_keyframes():
    """The exact sheet commands from the bounty rules."""
    video = os.path.join(HERE, "video.mp4")
    d = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", video], capture_output=True, text=True,
        check=True).stdout.strip()
    for i in range(8):
        t = (i + 0.5) * float(d) / 8
        run(["ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % t, "-i", video,
             "-frames:v", "1", "-vf",
             "scale=248:441:force_original_aspect_ratio=decrease,"
             "pad=248:441:(ow-iw)/2:(oh-ih)/2:black",
             os.path.join(HERE, "still-%d.png" % i)])
    run(["ffmpeg", "-v", "error", "-y", "-i",
         os.path.join(HERE, "still-%d.png"), "-vf",
         "tile=4x2:padding=4:color=black", "-frames:v", "1", "-q:v", "3",
         os.path.join(HERE, "keyframes.jpg")])
    for i in range(8):
        os.remove(os.path.join(HERE, "still-%d.png" % i))
    print("wrote", os.path.join(HERE, "keyframes.jpg"))


def verify():
    video = os.path.join(HERE, "video.mp4")
    sheet = os.path.join(HERE, "keyframes.jpg")
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_type,codec_name,width,height",
         "-show_entries", "format=duration,size",
         "-of", "default=noprint_wrappers=1", video],
        capture_output=True, text=True, check=True).stdout
    print(probe)
    print("video.mp4 bytes:", os.path.getsize(video))
    print("keyframes.jpg bytes:", os.path.getsize(sheet))


def main():
    audio = os.path.join(HERE, "audio.wav")
    make_music(audio)
    scene_files = [make_scene(i, *scene) for i, scene in enumerate(SCENES)]
    assemble(scene_files, audio)
    make_keyframes()
    verify()
    for f in scene_files + [audio]:
        os.remove(f)
    print("done: video.mp4 + keyframes.jpg")


if __name__ == "__main__":
    main()
