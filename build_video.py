#!/usr/bin/env python3
"""Build video.mp4 for the Astral Age Sprint entry (make.fun).

Deterministic: 8 shots of 8 seconds, each a slow zoom/pan over one of the
four AI-generated stills in assets/ (each still used for two consecutive
shots with different framing, so all 8 sampled stills differ), joined with
0.75 s crossfades -> 58.75 s total. Audio is an original ambient drone
synthesised from sine layers with ffmpeg (no borrowed music).

Requires: ffmpeg / ffprobe on PATH. Run from the repository root:
    python3 build_video.py
Outputs video.mp4 (1080x1920, H.264 + AAC) in the repository root.
"""

import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
FPS = 30
SHOT_S = 8.0
FADE_S = 0.75
FRAMES = int(SHOT_S * FPS)  # 240
W, H = 1080, 1920
# Input stills are upscaled 2x so zoompan has headroom for smooth zooms.
UP_W, UP_H = 2160, 3840

# (image, zoompan z/x/y expressions). `on` is the output frame number.
SHOTS = [
    # 1. Opening wide: slow zoom in on the ridge + ringed planet.
    ("assets/shot1-ridge.webp",
     "z='1+0.12*on/239':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"),
    # 2. Same ridge, push in low on the traveller.
    ("assets/shot1-ridge.webp",
     "z='1+0.14*on/239':x='iw/2-(iw/zoom/2)':y='ih-(ih/zoom)'"),
    # 3. Star-orb: push in on the orb and constellation lines (upper area).
    ("assets/shot2-starorb.webp",
     "z='1+0.14*on/239':x='(iw-iw/zoom)*0.65':y='(ih-ih/zoom)*0.2'"),
    # 4. Star-orb: slow pull back to the full frame.
    ("assets/shot2-starorb.webp",
     "z='1.14-0.14*on/239':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"),
    # 5. Portal: slow push into the crystal archway.
    ("assets/shot3-portal.webp",
     "z='1+0.12*on/239':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"),
    # 6. Portal: slow drift down through the nebula cathedral.
    ("assets/shot3-portal.webp",
     "z='1.08':x='iw/2-(iw/zoom/2)':y='(ih-ih/zoom)*on/239'"),
    # 7. Whale: slow pull back to the wide dawn sky.
    ("assets/shot4-whale.webp",
     "z='1.14-0.14*on/239':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"),
    # 8. Finale: push in low on the traveller holding the star shard.
    ("assets/shot4-whale.webp",
     "z='1+0.14*on/239':x='iw/2-(iw/zoom/2)':y='ih-(ih/zoom)'"),
]

# Original ambient drone: layered sine tones (A2/E3/A3/C#4/E4) with slow
# tremolo, low-passed. All synthesised by ffmpeg; nothing borrowed.
DRONE_FREQS = [110.0, 164.81, 220.0, 277.18, 329.63]
DRONE_VOL = 0.16


def run(cmd, **kw):
    print("+ " + " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, **kw)


def build_shot(idx, image, zp):
    out = os.path.join(ROOT, f".shot-{idx}.mp4")
    if os.path.exists(out):
        print(f"reusing {out}", flush=True)
        return out
    vf = (
        f"scale={UP_W}:{UP_H}:force_original_aspect_ratio=increase,"
        f"crop={UP_W}:{UP_H},"
        f"zoompan={zp}:d={FRAMES}:s={W}x{H}:fps={FPS},"
        f"format=yuv420p"
    )
    run([
        "ffmpeg", "-v", "error", "-y", "-loop", "1",
        "-i", os.path.join(ROOT, image),
        "-vf", vf, "-frames:v", str(FRAMES), "-r", str(FPS),
        "-c:v", "libx264", "-crf", "18", "-preset", "medium", out,
    ])
    return out


def total_duration():
    return SHOT_S + (len(SHOTS) - 1) * (SHOT_S - FADE_S)


def main():
    seg_files = [build_shot(i, img, zp) for i, (img, zp) in enumerate(SHOTS)]

    # Crossfade chain: xfade offsets step by (SHOT_S - FADE_S).
    inputs = []
    for f in seg_files:
        inputs += ["-i", f]
    filt = ""
    last = "0:v"
    for k in range(1, len(seg_files)):
        out_label = f"x{k}"
        offset = k * (SHOT_S - FADE_S)
        filt += (f"[{last}][{k}:v]xfade=transition=fade:"
                 f"duration={FADE_S}:offset={offset}[{out_label}];")
        last = out_label
    filt = filt.rstrip(";")

    dur = total_duration()
    print(f"video duration: {dur:.2f}s", flush=True)

    # Original drone audio, synthesised, faded in/out over the video length.
    audio_inputs = []
    audio_filters = []
    for j, freq in enumerate(DRONE_FREQS):
        audio_inputs += ["-f", "lavfi",
                         "-i", f"sine=frequency={freq}:duration={dur:.2f}"]
        # Audio inputs come after the video inputs in the input list.
        ai = len(seg_files) + j
        audio_filters.append(
            f"[{ai}:a]volume={DRONE_VOL},tremolo=f={0.10 + 0.02 * j:.2f}:d=0.4[a{j}]")
    audio_filters.append(
        "".join(f"[a{j}]" for j in range(len(DRONE_FREQS))) +
        f"amix=inputs={len(DRONE_FREQS)}:normalize=0,"
        f"lowpass=f=1200,volume=0.6,"
        f"afade=t=in:st=0:d=4,afade=t=out:st={dur - 3:.2f}:d=3[aout]")

    video_out = os.path.join(ROOT, "video.mp4")
    run([
        "ffmpeg", "-v", "error", "-y",
        *inputs, *audio_inputs,
        "-filter_complex", filt + ";" + ";".join(audio_filters),
        "-map", f"[{last}]", "-map", "[aout]",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-crf", "20", "-preset", "medium",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart", video_out,
    ])

    for f in seg_files:
        os.unlink(f)

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration,size:stream=codec_type,codec_name,width,height",
         "-of", "json", video_out],
        check=True, capture_output=True, text=True)
    print(json.dumps(json.loads(probe.stdout), indent=1))


if __name__ == "__main__":
    sys.exit(main())
