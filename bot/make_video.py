"""Turn a clip candidate into a ready vertical video.

Usage:
  python bot/make_video.py --index 0 --hook "Текст хука"
  python bot/make_video.py --index 0 --hook "..." --srt path/to/subs.srt
Reads candidates from out/candidates.json (written by fetch_clips.py).
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from media import OUT, ROOT, download_clip, render_vertical  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidates", default=os.path.join(ROOT, "out", "candidates.json"))
    ap.add_argument("--index", type=int, default=0)
    ap.add_argument("--hook", required=True)
    ap.add_argument("--srt")
    args = ap.parse_args()

    with open(args.candidates, encoding="utf-8") as f:
        clip = json.load(f)[args.index]

    login = clip["url"].split("twitch.tv/")[1].split("/")[0].lower()
    with open(os.path.join(ROOT, "config", "streamers.json"), encoding="utf-8") as f:
        streamers = {s["login"]: s for s in json.load(f)["streamers"]}
    cam = streamers.get(login, {}).get("cam")

    print(f"Clip: [{clip['streamer']}] {clip['title']} ({clip['views']} views), "
          f"layout: {'split' if cam else 'blurred'}")
    src = download_clip(clip["url"], clip["id"])
    out = os.path.join(OUT, f"{clip['id']}.mp4")
    render_vertical(src, out, args.hook, credit=f"twitch.tv/{login}", srt=args.srt, cam=cam)
    print(f"Done: {out}")


if __name__ == "__main__":
    main()
