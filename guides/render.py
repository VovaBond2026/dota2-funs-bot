"""Render a guide frame by frame with crash recovery, then encode and add the audio mix.

  python guides/render.py bex                 # full video -> out/guides/bex/bex_guide.mp4
  python guides/render.py bex --resume        # continue after a crash
  python guides/render.py bex --stills 1 5.2  # check frames (seconds) -> out/guides/bex/stills/
Every finished frame is kept: this PC randomly kills processes (0xC0000005).
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image

from prep_assets import FFMPEG, ROOT, ff

NODE = shutil.which("node") or r"C:\Program Files\nodejs\node.exe"
PROJ = ROOT / "guides/remotion"
CLI = PROJ / "node_modules/@remotion/cli/remotion-cli.js"
LOG = ROOT / "out/guides/render_frames.log"
CHUNK = 150
CONCURRENCY = 5
STALL = 35  # seconds without a new frame = a browser tab died


def start(args, log):
    env = {**os.environ, "PATH": str(Path(NODE).parent) + os.pathsep + os.environ["PATH"]}
    return subprocess.Popen([NODE, str(CLI), *map(str, args)], cwd=PROJ, env=env, stdout=log,
                            stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)


def kill(p):
    """Stop only the renderer we started, with its browser children."""
    for _ in range(5):  # taskkill itself may crash here
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
        try:
            p.wait(5)
            return
        except subprocess.TimeoutExpired:
            pass
    p.kill()
    p.wait()


def remotion(*args, tries=10, check=None, timeout=100):
    for i in range(tries):
        with open(LOG, "w", encoding="utf-8") as log:
            p = start(args, log)
            try:
                code = p.wait(timeout)
            except subprocess.TimeoutExpired:
                kill(p)
                code = "timeout"
        if code == 0 and (check is None or check()):
            return
        print(f"  remotion failed ({code}), try {i + 1}\n{LOG.read_text(encoding='utf-8', errors='replace')[-500:]}", flush=True)
    raise SystemExit("remotion gave up")


def missing(d, total, deep=False):
    """Frame numbers still to render; truncated jpegs are deleted and count as missing."""
    out = []
    for n in range(total):
        f = d / f"{n:05d}.jpeg"
        try:
            with open(f, "rb") as h:
                h.seek(-2, 2)
                good = h.read() == b"\xff\xd9"
            if good and deep:
                Image.open(f).load()
        except (OSError, SyntaxError):
            good = False
        if not good:
            f.unlink(missing_ok=True)
            out.append(n)
    return out


def render_range(bundle, frames, a, b):
    """Render frames a..b, keeping whatever was finished if the renderer dies or stalls."""
    tmp = frames.parent / "chunk"
    shutil.rmtree(tmp, ignore_errors=True)
    with open(LOG, "w", encoding="utf-8") as log:
        p = start(["render", bundle, "Guide", tmp, "--frames", f"{a}-{b}", "--sequence", "--image-format", "jpeg",
                   "--jpeg-quality", 95, "--image-sequence-pattern", "[frame].[ext]", "--muted",
                   "--concurrency", CONCURRENCY, "--log", "error"], log)
        seen, since = 0, time.time()
        while p.poll() is None:
            time.sleep(1)
            n = len(list(tmp.glob("*.jpeg"))) if tmp.exists() else 0
            if n != seen:
                seen, since = n, time.time()
            elif time.time() - since > STALL:
                kill(p)
    time.sleep(0.5)
    for f in list(tmp.glob("*.jpeg")) if tmp.exists() else []:
        f.replace(frames / f"{int(f.stem):05d}.jpeg")


def frames_in(path):
    """Decode the whole file: catches truncated or corrupted output."""
    for _ in range(4):
        p = subprocess.run([FFMPEG, "-nostdin", "-v", "error", "-xerror", "-i", str(path), "-map", "0:v", "-f", "null",
                            "-progress", "-", "-"], capture_output=True, text=True)
        if p.returncode == 0:
            n = [l for l in p.stdout.splitlines() if l.startswith("frame=")]
            return int(n[-1].split("=")[1]) if n else 0
    return -1


def main():
    short = sys.argv[1]
    out = ROOT / "out/guides" / short
    g = json.loads((PROJ / "src/guide.gen.json").read_text(encoding="utf-8"))
    total = round(g["duration"] * 30)
    counts = json.loads((PROJ / "src/clips.gen.json").read_text(encoding="utf-8"))
    if g["hero"] != short or counts.get("__hero") != short:
        raise SystemExit(f"run build_audio.py {short} and prep_assets.py {short} first "
                         f"(guide is for {g['hero']}, clip counts for {counts.get('__hero')})")
    bundle = out / "site"
    fresh = "--resume" not in sys.argv  # --resume keeps the bundle and finished frames
    if fresh or not (bundle / "index.html").exists():
        remotion("bundle", "src/index.tsx", "--out-dir", bundle, "--log", "error")

    if "--stills" in sys.argv:
        d = out / "stills"
        if fresh:
            shutil.rmtree(d, ignore_errors=True)
        d.mkdir(exist_ok=True)
        for s in sys.argv[sys.argv.index("--stills") + 1:]:
            f = d / f"{float(s):06.2f}.jpeg"
            if not f.exists():
                remotion("still", bundle, "Guide", f, "--frame", round(float(s) * 30), "--scale", 0.5,
                         "--image-format", "jpeg", "--log", "error", check=f.exists, timeout=45)
        return

    frames = out / "frames"
    if fresh:
        shutil.rmtree(frames, ignore_errors=True)
    frames.mkdir(exist_ok=True)
    for attempt in range(400):
        todo = missing(frames, total)
        if not todo:
            todo = missing(frames, total, deep=True)
            if not todo:
                break
        first = todo[0]
        gap = next((i for i, n in enumerate(todo) if n != first + i), len(todo))
        last = first + min(gap, CHUNK) - 1
        render_range(bundle, frames, first, last)
        print(f"try {attempt + 1}: {first}-{last}, done {total - len(missing(frames, total))}/{total}", flush=True)

    final = out / f"{short}_guide.mp4"
    for _ in range(5):
        ff("-framerate", 30, "-i", frames / "%05d.jpeg", "-i", out / "mix.wav", "-map", "0:v", "-map", "1:a",
           "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-colorspace", "bt709",
           "-color_primaries", "bt709", "-color_trc", "bt709", "-c:v", "libx264", "-preset", "slow", "-crf", 19,
           "-maxrate", "12M", "-bufsize", "24M", "-r", 30, "-c:a", "aac", "-b:a", "192k", "-ar", 48000,
           "-af", "loudnorm=I=-14:TP=-1.2:LRA=9", "-t", total / 30, "-movflags", "+faststart", final)
        if frames_in(final) == total:
            print("done", final, final.stat().st_size // 1024, "KB,", total, "frames")
            return
    raise SystemExit("encoding kept failing")


if __name__ == "__main__":
    main()
