"""Download Twitch clips and render vertical 9:16 videos with ffmpeg."""

import os
import shutil
import subprocess
import sys
import textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOWNLOADS = os.path.join(ROOT, "downloads")
OUT = os.path.join(ROOT, "out", "videos")

W, H = 1080, 1920
VIDEO_Y = 700            # top of the gameplay frame; the area above holds the hook
VIDEO_H = 608            # 16:9 frame at full width, rounded to an even height

FONT_CANDIDATES = [
    os.environ.get("BOT_FONT", ""),
    r"C:\Windows\Fonts\arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
]


def find_ffmpeg():
    exe = os.environ.get("FFMPEG") or shutil.which("ffmpeg")
    if not exe:
        winget = os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Links\ffmpeg.exe")
        if os.path.exists(winget):
            exe = winget
    if not exe:
        raise SystemExit("ffmpeg not found. Install it or set FFMPEG=path\\to\\ffmpeg.")
    return exe


def find_font():
    for f in FONT_CANDIDATES:
        if f and os.path.exists(f):
            return f
    raise SystemExit("No font with Cyrillic support found. Set BOT_FONT=path/to/font.ttf.")


def ff_path(p):
    """Escape a file path for use inside an ffmpeg filter argument."""
    p = os.path.abspath(p).replace("\\", "/")
    return p.replace(":", r"\:").replace("'", r"\'")


def download_clip(url, clip_id):
    os.makedirs(DOWNLOADS, exist_ok=True)
    target = os.path.join(DOWNLOADS, f"{clip_id}.mp4")
    if os.path.exists(target):
        return target
    subprocess.run([
        sys.executable, "-m", "yt_dlp", "-q", "--no-warnings",
        "-f", "best[ext=mp4]/best", "-o", target, url,
    ], check=True)
    return target


def wrap_hook(text, width=18, max_lines=4):
    lines = textwrap.wrap(text.strip(), width=width)[:max_lines]
    return "\n".join(lines)


# "split" layout (idea from Clips Kitty's gaming layouts): webcam band on top,
# zoomed game below. The webcam starts below TikTok's top bar (~140 px) so the
# streamer's head isn't hidden; the strip above it is a blurred copy of the clip.
SPLIT_CAM_Y = 120
SPLIT_CAM_H = 608
SPLIT_GAME_Y = SPLIT_CAM_Y + SPLIT_CAM_H
SPLIT_GAME_H = H - SPLIT_GAME_Y


def split_filters(cam, font, hook_file, credit, watermark):
    x, y, w, h = cam
    return [
        f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
        f"boxblur=25:2,eq=brightness=-0.3[bg]",
        # webcam box from the source, scaled to fill a 1080x608 band
        f"[0:v]crop=iw*{w}:ih*{h}:iw*{x}:ih*{y},"
        f"scale={W}:{SPLIT_CAM_H}:force_original_aspect_ratio=increase,"
        f"crop={W}:{SPLIT_CAM_H}[cam]",
        # centre of the game, zoomed to fill the rest of the screen
        f"[0:v]crop=ih*{W}/{SPLIT_GAME_H}:ih:(iw-ow)/2:0,"
        f"scale={W}:{SPLIT_GAME_H}[game]",
        f"[bg][cam]overlay=0:{SPLIT_CAM_Y}[a]",
        f"[a][game]overlay=0:{SPLIT_GAME_Y}[v0]",
        f"[v0]drawtext=fontfile='{font}':textfile='{ff_path(hook_file)}':"
        f"fontsize=70:fontcolor=white:borderw=5:bordercolor=black:line_spacing=10:"
        f"box=1:boxcolor=black@0.55:boxborderw=24:"
        f"x=(w-text_w)/2:y={SPLIT_GAME_Y + 60}[v1]",
        f"[v1]drawtext=fontfile='{font}':text='{credit}':fontsize=34:"
        f"fontcolor=white@0.9:borderw=3:bordercolor=black:"
        f"x=24:y={SPLIT_GAME_Y - 52}[v2]",
        f"[v2]drawtext=fontfile='{font}':text='{watermark}':fontsize=40:"
        f"fontcolor=white@0.7:borderw=3:bordercolor=black:"
        f"x=(w-text_w)/2:y=h-260[v3]",
    ]


def render_vertical(src, out_path, hook, credit, watermark="@dota2_funs",
                    srt=None, max_seconds=59, cam=None, start=0.0, teaser=None):
    """teaser = (start_s, length_s): a short piece shown first, before the clip."""
    ffmpeg = find_ffmpeg()
    font = ff_path(find_font())
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    work = os.path.join(ROOT, "out", "tmp")
    os.makedirs(work, exist_ok=True)
    hook_file = os.path.join(work, "hook.txt")
    with open(hook_file, "w", encoding="utf-8", newline="\n") as f:
        f.write(wrap_hook(hook, width=22 if cam else 18))

    if cam:
        filters = split_filters(cam, font, hook_file, credit, watermark)
    else:
        filters = blurred_filters(font, hook_file, credit, watermark)
    return _encode(ffmpeg, src, out_path, filters, srt, max_seconds, start, teaser)


def blurred_filters(font, hook_file, credit, watermark):
    return [
        # blurred, darkened full-screen background from the same clip
        f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
        f"boxblur=25:2,eq=brightness=-0.25[bg]",
        # sharp gameplay frame across the full width
        f"[0:v]scale={W}:{VIDEO_H}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
        f"pad={W}:{VIDEO_H}:(ow-iw)/2:(oh-ih)/2[fg]",
        f"[bg][fg]overlay=0:{VIDEO_Y}[v0]",
        # hook text in the top area
        f"[v0]drawtext=fontfile='{font}':textfile='{ff_path(hook_file)}':"
        f"fontsize=78:fontcolor=white:borderw=6:bordercolor=black:line_spacing=12:"
        f"x=(w-text_w)/2:y=({VIDEO_Y}-text_h)/2[v1]",
        # streamer credit under the gameplay
        f"[v1]drawtext=fontfile='{font}':text='{credit}':fontsize=40:"
        f"fontcolor=white@0.85:borderw=3:bordercolor=black:"
        f"x=(w-text_w)/2:y={VIDEO_Y + VIDEO_H + 30}[v2]",
        # channel watermark near the bottom
        f"[v2]drawtext=fontfile='{font}':text='{watermark}':fontsize=44:"
        f"fontcolor=white@0.7:borderw=3:bordercolor=black:"
        f"x=(w-text_w)/2:y=h-260[v3]",
    ]


def _with_teaser(filters, teaser_start, teaser_len, start, dur, src):
    """Prepend a short teaser (the most striking instant) before the clip itself.

    Two trimmed inputs of the same file are joined with concat; every "[0:v]" the
    layout filters use is fed from a split of the joined stream.
    """
    uses = sum(f.count("[0:v]") for f in filters)
    labels = [f"[src{i}]" for i in range(uses)]
    head = [
        "[0:v]fps=30,setsar=1[t0v];[1:v]fps=30,setsar=1[t1v];"
        "[0:a]aresample=48000[t0a];[1:a]aresample=48000[t1a];"
        "[t0v][t0a][t1v][t1a]concat=n=2:v=1:a=1[cv][ca]",
        f"[cv]split={uses}{''.join(labels)}",
        "[ca]loudnorm=I=-14:TP=-1.5:LRA=11[aout]",
    ]
    out, i = [], 0
    for f in filters:
        while "[0:v]" in f:
            f = f.replace("[0:v]", labels[i], 1)
            i += 1
        out.append(f)
    inputs = ["-ss", f"{teaser_start:.2f}", "-t", f"{teaser_len:.2f}", "-i", src,
              "-ss", f"{start:.2f}", "-t", f"{dur:.2f}", "-i", src]
    return head + out, inputs


def _encode(ffmpeg, src, out_path, filters, srt, max_seconds, start=0.0, teaser=None):
    if teaser:
        filters, inputs = _with_teaser(filters, teaser[0], teaser[1], start, max_seconds, src)
        audio = ["-map", "[aout]"]
    else:
        inputs = ["-ss", f"{start:.2f}", "-t", f"{max_seconds:.2f}", "-i", src]
        audio = ["-map", "0:a?", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11"]
    last = "v3"
    if srt and srt.lower().endswith(".ass"):
        filters.append(f"[v3]subtitles='{ff_path(srt)}'[v4]")
        last = "v4"
    elif srt:
        filters.append(
            f"[v3]subtitles='{ff_path(srt)}':force_style='FontName=Arial,Bold=1,"
            f"FontSize=16,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
            f"BorderStyle=1,Outline=3,Alignment=2,MarginV=140'[v4]"
        )
        last = "v4"

    cmd = [
        ffmpeg, "-y", "-loglevel", "error", *inputs,
        "-filter_complex", ";".join(filters),
        "-map", f"[{last}]", *audio,
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-r", "30", "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
        "-movflags", "+faststart", out_path,
    ]
    subprocess.run(cmd, check=True)
    return out_path
