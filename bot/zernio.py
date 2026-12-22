"""Zernio API client (formerly Late): upload a video and post it to TikTok and an
Instagram Reel. Main publisher since 2026-12-17 (Buffer's free API quota ran out).

  python bot/zernio.py accounts                 # check the key, list connected accounts
  python bot/zernio.py publish out/queue/<id>.json [--now]
  python bot/zernio.py status                   # every Zernio post of the bot

Docs: https://docs.zernio.com (API v2). Free for the first 2 connected accounts,
unlimited posts, 60 requests/min; TikTok max 15 videos/day per account.
Scheduling is done here (config/post_slots.json), not by a Zernio queue, so the bot
never needs an API call just to know what is queued.
"""

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(__file__))
from twitch import load_dotenv  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://api.zernio.com/v2"
POSTED = os.path.join(ROOT, "state", "posted.json")
SLOTS = os.path.join(ROOT, "config", "post_slots.json")
KYIV = timezone(timedelta(hours=2))

# Zernio post / destination status -> the bot's own status words (shared with Buffer)
STATUS = {"published": "sent", "partial": "sent", "scheduled": "scheduled",
          "pending": "scheduled", "draft": "draft", "publishing": "sending",
          "processing": "sending", "uploading": "sending", "failed": "error",
          "cancelled": "error"}


class Zernio:
    def __init__(self, key):
        if not key:
            raise SystemExit("ZERNIO_API_KEY is not set (.env / GitHub secret)")
        self.key = key

    def call(self, method, path, body=None, query=None, idem=None):
        url = API + path
        if query:
            url += "?" + urllib.parse.urlencode(query)
        headers = {"Authorization": f"Bearer {self.key}", "Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        if idem:
            headers["Idempotency-Key"] = idem
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                raw = r.read()
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"Zernio HTTP {e.code} {method} {path}: {e.read()[:400]!r}")
        return json.loads(raw) if raw else {}

    def accounts(self):
        res = self.call("GET", "/accounts", query={"status": "connected", "limit": 100})
        return res.get("data", res if isinstance(res, list) else [])

    def upload_video(self, path):
        """Presigned upload; returns the public URL to put into mediaItems."""
        name = os.path.basename(path)
        up = self.call("POST", "/media/uploads", {
            "filename": name, "contentType": "video/mp4", "size": os.path.getsize(path)},
            idem=str(uuid.uuid4()))
        up = up.get("data", up)
        with open(path, "rb") as f:
            req = urllib.request.Request(up["uploadUrl"], data=f.read(), method="PUT",
                                         headers={"Content-Type": "video/mp4"})
        try:
            with urllib.request.urlopen(req, timeout=600):
                pass
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"Zernio upload PUT failed HTTP {e.code}: {e.read()[:300]!r}")
        done = self.call("POST", f"/media/uploads/{up['id']}/complete")
        done = done.get("data", done)
        return done.get("url") or up["url"]

    def create_post(self, account, text, media_url, now=False, due_at=None, cover_ms=1000,
                    trial=None, draft=False, idem=None):
        platform = account["platform"].lower()
        if platform == "tiktok":
            opts = {"privacyLevel": "PUBLIC_TO_EVERYONE", "allowComment": True,
                    "allowDuet": True, "allowStitch": True,
                    "contentPreviewConfirmed": True, "expressConsentGiven": True,
                    "videoCoverTimestampMs": int(cover_ms)}
            if os.environ.get("MADE_WITH_AI") == "1":
                opts["videoMadeWithAi"] = True  # TikTok AI-generated content label
        elif platform == "instagram":
            opts = {"shareToFeed": True, "thumbOffset": int(cover_ms)}
            if trial is None:
                trial = os.environ.get("IG_TRIAL_REELS", "1") == "1"
            if trial:
                # Trial Reel: non-followers first, auto-shared to followers if it performs
                opts["trialParams"] = {"graduationStrategy": "SS_PERFORMANCE"}
        else:
            opts = {}
        body = {"content": text, "mediaItems": [{"type": "video", "url": media_url}],
                "platforms": [{"platform": platform, "accountId": account["id"],
                               "platformOptions": opts}]}
        if draft:
            body["isDraft"] = True
        elif now:
            body["publishNow"] = True
        else:
            body["scheduledFor"] = due_at
        res = self.call("POST", "/posts", body, idem=idem or str(uuid.uuid4()))
        return res.get("post") or res.get("data") or res

    def get_post(self, post_id):
        res = self.call("GET", f"/posts/{post_id}")
        return res.get("post") or res.get("data") or res

    def post_metrics(self, post_ids):
        """{post_id: {metric: value}} for up to 100 posts in one request."""
        out = {}
        res = self.call("GET", "/metrics/posts", query={
            "postId": ",".join(post_ids[:100]), "limit": 100,
            "metrics": "views,likes,comments,shares,saves,reach,averageWatchTime,"
                       "totalWatchTime,completionRate,engagementRate"})
        for row in res.get("data", []):
            out[row.get("postId")] = row.get("metrics") or {}
        return out


def post_state(post):
    """status, sent_at, link of a one-destination Zernio post."""
    legs = post.get("platforms") or []
    leg = legs[0] if legs else {}
    raw = leg.get("status") or post.get("status") or ""
    return {"status": STATUS.get(raw, raw), "sent_at": leg.get("publishedAt"),
            "link": leg.get("platformPostUrl"),
            "due": leg.get("scheduledFor") or post.get("scheduledFor")}


def load_posted():
    if os.path.exists(POSTED):
        with open(POSTED, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_posted(posted):
    os.makedirs(os.path.dirname(POSTED), exist_ok=True)
    with open(POSTED, "w", encoding="utf-8") as f:
        json.dump(posted, f, ensure_ascii=False, indent=2)


def taken_slots(posted, now):
    """Due times (UTC) of bot posts still waiting to go out, per platform."""
    taken = {}
    for e in posted.values():
        for service, p in e["posts"].items():
            due = p.get("due")
            if due and p.get("status") in ("scheduled", "sending"):
                t = datetime.fromisoformat(due.replace("Z", "+00:00"))
                if t > now:
                    taken.setdefault(service, set()).add(t)
    return taken


def scheduled_counts(posted=None):
    """How many bot posts wait in the queue per platform (no API call)."""
    now = datetime.now(timezone.utc)
    taken = taken_slots(posted if posted is not None else load_posted(), now)
    return {s: len(v) for s, v in taken.items()}


def next_slot(service, posted, now=None):
    """Next free posting time for a platform from config/post_slots.json (Kyiv time)."""
    now = now or datetime.now(timezone.utc)
    with open(SLOTS, encoding="utf-8") as f:
        slots = json.load(f)
    times = slots.get(service) or slots["default"]
    taken = taken_slots(posted, now).get(service, set())
    day = now.astimezone(KYIV).date()
    for d in range(0, 14):
        for hm in sorted(times):
            h, m = map(int, hm.split(":"))
            t = datetime(day.year, day.month, day.day, h, m, tzinfo=KYIV) + timedelta(days=d)
            t = t.astimezone(timezone.utc)
            if t > now + timedelta(minutes=15) and t not in taken:
                return t
    raise RuntimeError("no free slot in the next 14 days")


def publish_video(video, text, entry_id, meta, now=False, due_at=None, draft=False,
                  cover_ms=1000, services=("instagram", "tiktok")):
    """Upload once, post to every connected TikTok / Instagram account, record in
    state/posted.json (saved after each platform, so a retry never double-posts)."""
    z = Zernio(os.environ.get("ZERNIO_API_KEY"))
    accounts = [a for a in z.accounts() if a.get("platform", "").lower() in services]
    if not accounts:
        raise SystemExit("No connected Instagram / TikTok accounts in Zernio")
    posted = load_posted()
    entry = posted.setdefault(entry_id, {"meta": meta, "posts": {}})
    todo = [a for a in accounts if a["platform"].lower() not in entry["posts"]]
    if not todo:
        print(f"{entry_id}: already posted everywhere")
        return
    media_url = z.upload_video(video)
    for a in todo:
        service = a["platform"].lower()
        when = None
        if not now and not draft:
            when = due_at or next_slot(service, posted).strftime("%Y-%m-%dT%H:%M:%SZ")
        post = z.create_post(a, text, media_url, now=now, due_at=when, draft=draft,
                             cover_ms=cover_ms, idem=f"{entry_id}-{service}")
        st = post_state(post)
        entry["posts"][service] = {"via": "zernio", "post_id": post["id"],
                                   "channel_id": a["id"], "status": st["status"],
                                   "due": st["due"] or when}
        print(f"{service}: {st['status']} {st['due'] or when or 'now'} (post {post['id']})")
        save_posted(posted)


def publish(meta_path, now=False, services=("instagram", "tiktok"), draft=False, due_at=None):
    """Same call as buffer.publish: a clip made by make_post.py."""
    from buffer import caption_text  # shared caption format
    with open(meta_path, encoding="utf-8") as f:
        meta = json.load(f)
    publish_video(meta["video"], caption_text(meta), meta["clip_id"], meta, now=now,
                  due_at=due_at, draft=draft, cover_ms=meta.get("cover_ms", 1000),
                  services=services)


def main():
    load_dotenv(os.path.join(ROOT, ".env"))
    cmd = sys.argv[1] if len(sys.argv) > 1 else "accounts"
    if cmd == "accounts":
        z = Zernio(os.environ.get("ZERNIO_API_KEY"))
        for a in z.accounts():
            print(f"  {a.get('platform'):<10} {a.get('username') or '':<20} {a.get('id')}")
    elif cmd == "publish":
        publish(sys.argv[2], now="--now" in sys.argv, draft="--draft" in sys.argv)
    elif cmd == "status":
        z = Zernio(os.environ.get("ZERNIO_API_KEY"))
        for e in load_posted().values():
            for service, p in e["posts"].items():
                if p.get("via") != "zernio":
                    continue
                st = post_state(z.get_post(p["post_id"]))
                print(f"{e['meta'].get('streamer', ''):<10} {service:<10} {st['status']:<10} "
                      f"{st['link'] or st['due'] or ''}")
    elif cmd == "slots":
        posted = load_posted()
        for s in ("tiktok", "instagram"):
            print(s, "next free slot:", next_slot(s, posted).astimezone(KYIV).strftime("%a %d.%m %H:%M Kyiv"))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
