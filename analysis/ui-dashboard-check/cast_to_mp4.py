#!/usr/bin/env python
"""Rasterize an asciinema v2 .cast into an MP4 (full color) via Pillow + ffmpeg.

Renders each frame to a PNG (reusing cast_to_gif's Rich-SGR renderer), then uses
the ffmpeg concat demuxer with per-frame `duration` so playback timing matches
the cast. Falls back from libx264 to mpeg4 if x264 is unavailable.

Usage: python cast_to_mp4.py <in.cast> <out.mp4>
"""
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cast_to_gif as C  # noqa: E402  (render + font already set up there)


def main():
    cast, out = sys.argv[1], sys.argv[2]
    # A third argument sets the cell font size, and so the output resolution:
    # the default 16 gives 1400x882 for a 140x42 cast, and 32 gives 2800x1764.
    # Film work wants the larger one — a shot that frames one panel of the
    # dashboard is cropping to a fifth of the frame, and at 1400 wide that
    # arrives at the delivery master as an upscale of 10-pixel glyphs.
    if len(sys.argv) > 3:
        C.set_size(int(sys.argv[3]))
    lines = [l for l in open(cast).read().splitlines() if l.strip()]
    hdr = json.loads(lines[0])
    cols, rows = hdr["width"], hdr["height"]
    events = [json.loads(l) for l in lines[1:]]

    tmp = tempfile.mkdtemp(prefix="cast2mp4_")
    frames, durs = [], []
    fi = 0
    for k, ev in enumerate(events):
        t, typ, data = ev
        if typ != "o" or not data.strip():
            continue
        img = C.render(data, cols, rows)
        # even dimensions required by yuv420p
        w, h = img.size
        if w % 2 or h % 2:
            img = img.crop((0, 0, w - (w % 2), h - (h % 2)))
        p = os.path.join(tmp, f"f{fi:04d}.png")
        img.save(p)
        frames.append(p)
        nxt = events[k + 1][0] if k + 1 < len(events) else t + 3.0
        durs.append(max(0.30, float(nxt - t)))
        fi += 1

    if not frames:
        print("no frames"); return 1

    listfile = os.path.join(tmp, "frames.txt")
    with open(listfile, "w") as f:
        for p, d in zip(frames, durs):
            f.write(f"file '{p}'\nduration {d:.3f}\n")
        f.write(f"file '{frames[-1]}'\n")  # concat demuxer needs the last file repeated

    base = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", listfile,
            "-vsync", "vfr", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    for vcodec in ("libx264", "mpeg4"):
        cmd = base + ["-c:v", vcodec, out]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode == 0:
            print(f"[ok] {out}  ({len(frames)} frames, codec={vcodec}, {sum(durs):.1f}s)")
            return 0
        print(f"[warn] {vcodec} failed: {r.stderr.strip().splitlines()[-1] if r.stderr else '?'}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
