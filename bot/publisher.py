"""Which service publishes: PUBLISHER=zernio (default) or PUBLISHER=buffer (backup).

Everything else in the bot imports publishing from here:
  publish(meta_path, now=False, draft=False, due_at=None)   a clip made by make_post.py
  publish_video(video, text, entry_id, meta, now, due_at)   any ready video file
  scheduled_counts()                                        {platform: posts waiting}
"""

import os

NAME = os.environ.get("PUBLISHER", "zernio").strip().lower() or "zernio"

if NAME == "buffer":
    from buffer import POSTED, Buffer, publish  # noqa: F401

    def scheduled_counts():
        # costs 2-4 Buffer API calls; Buffer's free plan allows ~66 a day (2000/30 days)
        b = Buffer(os.environ.get("BUFFER_API_KEY"))
        return {c["service"]: b.scheduled_count(c["id"]) for c in b.channels()
                if not c["isDisconnected"]}

    def publish_video(video, text, entry_id, meta, now=False, due_at=None, draft=False,
                      cover_ms=1000, services=("instagram", "tiktok")):
        import json
        b = Buffer(os.environ.get("BUFFER_API_KEY"))
        chans = [c for c in b.channels()
                 if c["service"].lower() in services and not c["isDisconnected"]]
        asset = b.upload_video(video)
        posted = {}
        if os.path.exists(POSTED):
            with open(POSTED, encoding="utf-8") as f:
                posted = json.load(f)
        entry = posted.setdefault(entry_id, {"meta": meta, "posts": {}})
        for c in chans:
            post = b.create_post(c, text, asset, now=now, draft=draft, due_at=due_at,
                                 cover_ms=cover_ms)
            entry["posts"][c["service"].lower()] = {
                "via": "buffer", "post_id": post["id"], "channel_id": c["id"],
                "status": post["status"], "due": post.get("dueAt")}
            print(f"{c['service']}: {post['status']} {post.get('dueAt') or ''} (post {post['id']})")
            with open(POSTED, "w", encoding="utf-8") as f:
                json.dump(posted, f, ensure_ascii=False, indent=2)
else:
    from zernio import POSTED, publish, publish_video, scheduled_counts  # noqa: F401
