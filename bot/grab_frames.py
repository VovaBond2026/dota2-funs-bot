"""Save one recent frame (clip thumbnail) per streamer to out/frames/.

Used to find where each streamer's webcam sits, so the "split" layout can crop it.
Usage: python bot/grab_frames.py
"""

import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(__file__))
from twitch import Twitch, load_dotenv  # noqa: E402
from fetch_clips import CONFIG, ROOT, iso  # noqa: E402


def main():
    load_dotenv(os.path.join(ROOT, ".env"))
    with open(CONFIG, encoding="utf-8") as f:
        cfg = json.load(f)
    tw = Twitch(os.environ.get("TWITCH_CLIENT_ID"), os.environ.get("TWITCH_CLIENT_SECRET"))
    users = tw.users([s["login"] for s in cfg["streamers"]])
    out_dir = os.path.join(ROOT, "out", "frames")
    os.makedirs(out_dir, exist_ok=True)
    now = datetime.now(timezone.utc)

    for s in cfg["streamers"]:
        user = users.get(s["login"].lower())
        if not user:
            print(f"{s['name']}: not found")
            continue
        clips = []
        for days in (14, 90, 365):
            clips = tw.clips(user["id"], iso(now - timedelta(days=days)), iso(now), first=5)
            if clips:
                break
        if not clips:
            print(f"{s['name']}: no clips in a year")
            continue
        c = clips[0]
        path = os.path.join(out_dir, f"{s['login']}.jpg")
        urllib.request.urlretrieve(c["thumbnail_url"], path)
        print(f"{s['name']}: {path}  (clip from {c['created_at'][:10]})")


if __name__ == "__main__":
    main()
