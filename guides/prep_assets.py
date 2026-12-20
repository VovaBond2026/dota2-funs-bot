"""Turn fetched Valve art into light, render-friendly assets.

  python guides/prep_assets.py bex
Reads guides/heroes/<hero>/config.json ("items", "heroes", "clips") and fills
guides/remotion/public/<hero>/ (git-ignored).
"""
import json
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CDN = "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react"


def find_ffmpeg():
    """Prefer the real exe over the winget alias."""
    base = Path.home() / "AppData/Local/Microsoft/WinGet/Packages"
    hits = sorted(base.glob("Gyan.FFmpeg*/ffmpeg-*/bin/ffmpeg.exe"))
    return str(hits[-1]) if hits else shutil.which("ffmpeg")


FFMPEG = find_ffmpeg()


def ff(*args, tries=6):
    """Run ffmpeg, retrying: this PC sometimes kills processes with 0xC0000005."""
    for i in range(tries):
        p = subprocess.run([FFMPEG, "-nostdin", "-v", "error", "-y", *map(str, args)],
                           capture_output=True, text=True)
        if p.returncode == 0:
            return
        print(f"  ffmpeg failed ({p.returncode}), try {i + 1}: {p.stderr[-200:]}")
    raise SystemExit(f"ffmpeg gave up: {args}")


def fetch(url, path):
    if path.exists():
        return
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    path.write_bytes(urllib.request.urlopen(req, timeout=40).read())


def main(short):
    cfg = json.loads((ROOT / "guides/heroes" / short / "config.json").read_text(encoding="utf-8"))
    src = ROOT / "out/guides" / short / "public"
    dst = ROOT / "guides/remotion/public" / short
    for d in ("items", "heroes", "clips", "render"):
        (dst / d).mkdir(parents=True, exist_ok=True)

    for it in cfg["items"]:
        fetch(f"{CDN}/items/{it}.png", dst / "items" / f"{it}.png")
    for h in cfg["heroes"]:
        fetch(f"{CDN}/heroes/{h}.png", dst / "heroes" / f"{h}.png")
    for p in src.glob(f"{short}_*.png"):
        shutil.copy(p, dst / p.name)

    # gameplay: crop around the action (cx, cy in 0..1) into 30 fps jpeg frames.
    # Frames instead of mp4: Remotion then needs no video decoder, which crashes a lot on this PC.
    counts = {}
    for name, c in cfg["clips"].items():
        out = dst / "clips" / name
        want = int(c.get("t", 6) * 30)
        if len(list(out.glob("*.jpg"))) < want - 3:
            out.mkdir(exist_ok=True)
            w, h = c.get("w", 900), c.get("h", 1080)
            x = int(min(max(c["cx"] * 1920 - w / 2, 0), 1920 - w))
            y = int(min(max(c["cy"] * 1080 - h / 2, 0), 1080 - h))
            ff("-ss", c.get("ss", 0), "-t", c.get("t", 6), "-i", src / c["src"],
               "-vf", f"crop={w}:{h}:{x}:{y},scale=1080:-2:flags=lanczos,fps=30", "-q:v", 3, out / "%03d.jpg")
        counts[name] = len(list(out.glob("*.jpg")))
    (ROOT / "guides/remotion/src/clips.gen.json").write_text(json.dumps(counts))
    print(counts)

    # animated hero render with alpha -> webp frames (the loop is 8 s)
    if not (dst / "render" / "f_001.webp").exists():
        ff("-c:v", "libvpx-vp9", "-i", src / "render.webm", "-vf", "fps=15,scale=1000:-2",
           "-c:v", "libwebp", "-quality", 88, "-pix_fmt", "yuva420p", dst / "render" / "f_%03d.webp")
    n = len(list((dst / "render").glob("f_*.webp")))
    counts["__render"] = n  # loop length differs per hero (Bex 120 frames, PA 34)
    counts["__hero"] = short  # render.py refuses to render another hero with these counts
    (ROOT / "guides/remotion/src/clips.gen.json").write_text(json.dumps(counts))
    print("ready:", dst, "render frames:", n)


if __name__ == "__main__":
    main(sys.argv[1])
