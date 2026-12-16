"""Publish a ready-made video file (e.g. a hero guide made by hand) to Instagram + TikTok
through Buffer, and record it in state/posted.json so learn.py tracks its metrics.

  python bot/publish_file.py --video guide.mp4 --id guide-pudge-742 \
      --seo "..." --caption "..." --tags "#dota2 #pudge" [--now]
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(__file__))
from twitch import load_dotenv  # noqa: E402
from buffer import Buffer, POSTED, ROOT  # noqa: E402


def main():
    load_dotenv(os.path.join(ROOT, ".env"))
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--id", required=True, help="unique id for state/posted.json")
    ap.add_argument("--seo", default="")
    ap.add_argument("--caption", required=True)
    ap.add_argument("--tags", default="")
    ap.add_argument("--label", default="Гайд", help="goes into meta.streamer for learn.py")
    ap.add_argument("--cover-ms", type=int, default=1000)
    ap.add_argument("--now", action="store_true")
    ap.add_argument("--due", default=None, help="ISO time (UTC) to publish at, e.g. 2026-12-17T07:00:00Z")
    ap.add_argument("--services", default="instagram,tiktok")
    a = ap.parse_args()

    tags = a.tags.split()
    text = "\n\n".join(x for x in (a.seo.strip(), a.caption.strip(), " ".join(tags[:4])) if x)
    b = Buffer(os.environ.get("BUFFER_API_KEY"))
    services = a.services.split(",")
    chans = [c for c in b.channels() if c["service"].lower() in services and not c["isDisconnected"]]
    if not chans:
        raise SystemExit("No connected Instagram / TikTok channels in Buffer")
    asset = b.upload_video(a.video)

    posted = {}
    if os.path.exists(POSTED):
        with open(POSTED, encoding="utf-8") as f:
            posted = json.load(f)
    meta = {"clip_id": a.id, "streamer": a.label, "kind": "manual", "video": a.video,
            "hook": a.seo, "caption": a.caption, "seo_line": a.seo, "hashtags": tags,
            "cover_ms": a.cover_ms, "created": datetime.now(timezone.utc).isoformat()}
    entry = posted.setdefault(a.id, {"meta": meta, "posts": {}})
    for c in chans:
        post = b.create_post(c, text, asset, now=a.now, due_at=a.due, cover_ms=a.cover_ms)
        entry["posts"][c["service"].lower()] = {"post_id": post["id"], "channel_id": c["id"],
                                                "status": post["status"], "due": post.get("dueAt")}
        print(f"{c['service']}: {post['status']} {post.get('dueAt') or ''} (post {post['id']})")
        # save after every channel, so a failure on the next one never causes a repost
        with open(POSTED, "w", encoding="utf-8") as f:
            json.dump(posted, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
