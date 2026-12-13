"""Buffer API client: upload a video and queue it on Instagram (Reel) and TikTok.

  python bot/buffer.py channels                 # check the key, list channels
  python bot/buffer.py publish out/queue/<id>.json [--now]
  python bot/buffer.py metrics                  # sent posts with their metrics

Docs: https://developers.buffer.com
"""

import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from twitch import load_dotenv  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://api.buffer.com"
UPLOADS = "https://uploads.buffer.com/uploads"
POSTED = os.path.join(ROOT, "state", "posted.json")


class Buffer:
    def __init__(self, key):
        if not key:
            raise SystemExit("BUFFER_API_KEY is not set in .env")
        self.key = key
        self._org = None

    def gql(self, query, variables=None):
        body = json.dumps({"query": query, "variables": variables or {}}).encode()
        req = urllib.request.Request(API, data=body, headers={
            "Content-Type": "application/json", "Authorization": f"Bearer {self.key}"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.load(r)
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"Buffer HTTP {e.code}: {e.read()[:400]!r}")
        if data.get("errors"):
            raise RuntimeError(f"Buffer error: {data['errors']}")
        return data["data"]

    def org_id(self):
        if not self._org:
            orgs = self.gql("query { account { organizations { id name } } }")["account"]["organizations"]
            self._org = orgs[0]["id"]
        return self._org

    def channels(self):
        q = """query($org: OrganizationId!) {
                 channels(input: {organizationId: $org}) { id name service isQueuePaused isDisconnected } }"""
        return self.gql(q, {"org": self.org_id()})["channels"]

    def upload_video(self, path):
        size = os.path.getsize(path)
        meta = ",".join([
            "filename " + base64.b64encode(os.path.basename(path).encode()).decode(),
            "organizationId " + base64.b64encode(self.org_id().encode()).decode(),
        ])
        with open(path, "rb") as f:
            data = f.read()
        req = urllib.request.Request(UPLOADS, data=data, method="POST", headers={
            "Authorization": f"Bearer {self.key}", "Tus-Resumable": "1.0.0",
            "Content-Type": "application/offset+octet-stream",
            "Upload-Length": str(size), "Upload-Metadata": meta})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                asset = json.load(r)
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"Upload failed HTTP {e.code}: {e.read()[:400]!r}")
        self.wait_ready(asset["id"], asset.get("status"))
        return asset["id"]

    def wait_ready(self, asset_id, status=None):
        q = """query($org: OrganizationId!, $ids: [AssetId!]!) {
                 assets(input: {organizationId: $org, ids: $ids}) { edges { node { id status } } } }"""
        delay = 5
        for _ in range(20):
            if status == "ready":
                return
            if status == "failed":
                raise RuntimeError(f"Buffer could not process asset {asset_id}")
            time.sleep(delay)
            delay = min(delay * 2, 60)
            edges = self.gql(q, {"org": self.org_id(), "ids": [asset_id]})["assets"]["edges"]
            status = edges[0]["node"]["status"] if edges else None
        raise RuntimeError(f"Asset {asset_id} is still processing")

    def scheduled_count(self, channel_id):
        q = """query($org: OrganizationId!, $ch: [ChannelId!]) {
                 posts(first: 50, input: {organizationId: $org,
                       filter: {status: [scheduled], channelIds: $ch}}) { edges { node { id } } } }"""
        return len(self.gql(q, {"org": self.org_id(), "ch": [channel_id]})["posts"]["edges"])

    def create_post(self, channel, text, asset_id, now=False, draft=False, due_at=None,
                    cover_ms=1000, trial=None):
        metadata = {}
        if channel["service"].lower() == "instagram":
            ig = {"type": "reel", "shouldShareToFeed": True}
            if trial is None:
                trial = os.environ.get("IG_TRIAL_REELS", "1") == "1"
            if trial:
                # Trial Reel: shown to non-followers first, shared with followers
                # automatically if it performs (account has very few followers)
                ig["trialReelGraduationStrategy"] = "automatic"
            metadata["instagram"] = ig
        q = """mutation($input: CreatePostInput!) {
                 createPost(input: $input) {
                   ... on PostActionSuccess { post { id status dueAt } }
                   ... on MutationError { message } } }"""
        inp = {
            "text": text, "channelId": channel["id"], "schedulingType": "automatic",
            "mode": "shareNow" if now else ("customScheduled" if due_at else "addToQueue"),
            "assets": [{"video": {"id": asset_id, "metadata": {"thumbnailOffset": int(cover_ms)}}}],
        }
        if metadata:
            inp["metadata"] = metadata
        if draft:
            inp["saveToDraft"] = True
        if due_at and not now:
            inp["dueAt"] = due_at
        res = self.gql(q, {"input": inp})["createPost"]
        if "post" not in res and trial and "trial" in str(res.get("message", "")).lower():
            # this account / API refused a trial reel: post a normal reel instead
            print(f"    trial reel refused ({res.get('message')}), posting a normal reel")
            return self.create_post(channel, text, asset_id, now, draft, due_at, cover_ms, False)
        if "post" not in res:
            raise RuntimeError(f"createPost on {channel['service']}: {res.get('message')}")
        return res["post"]


def caption_text(meta):
    """SEO line first (TikTok / Instagram search reads the start of the caption),
    then the caption with its question, the streamer link and 3-4 precise tags."""
    tags = " ".join(meta.get("hashtags", [])[:4])
    seo = meta.get("seo_line", "").strip()
    head = f"{seo}\n\n" if seo else ""
    return f"{head}{meta['caption']}\n\nСтрімер: {meta['twitch']}\n{tags}".strip()


def publish(meta_path, now=False, services=("instagram", "tiktok"), draft=False, due_at=None):
    with open(meta_path, encoding="utf-8") as f:
        meta = json.load(f)
    b = Buffer(os.environ.get("BUFFER_API_KEY"))
    chans = [c for c in b.channels()
             if c["service"].lower() in services and not c["isDisconnected"]]
    if not chans:
        raise SystemExit("No connected Instagram / TikTok channels in Buffer")
    asset = b.upload_video(meta["video"])
    posted = {}
    if os.path.exists(POSTED):
        with open(POSTED, encoding="utf-8") as f:
            posted = json.load(f)
    entry = posted.setdefault(meta["clip_id"], {"meta": meta, "posts": {}})
    for c in chans:
        post = b.create_post(c, caption_text(meta), asset, now=now, draft=draft, due_at=due_at,
                             cover_ms=meta.get("cover_ms", 1000))
        entry["posts"][c["service"].lower()] = {"post_id": post["id"], "channel_id": c["id"],
                                                "status": post["status"], "due": post.get("dueAt")}
        print(f"{c['service']}: {post['status']} {post.get('dueAt') or ''} (post {post['id']})")
    os.makedirs(os.path.dirname(POSTED), exist_ok=True)
    with open(POSTED, "w", encoding="utf-8") as f:
        json.dump(posted, f, ensure_ascii=False, indent=2)


def main():
    load_dotenv(os.path.join(ROOT, ".env"))
    cmd = sys.argv[1] if len(sys.argv) > 1 else "channels"
    if cmd == "channels":
        b = Buffer(os.environ.get("BUFFER_API_KEY"))
        print("organization:", b.org_id())
        for c in b.channels():
            print(f"  {c['service']:<10} {c['name']:<20} {c['id']}  paused={c['isQueuePaused']}")
    elif cmd == "publish":
        publish(sys.argv[2], now="--now" in sys.argv, draft="--draft" in sys.argv)
    elif cmd == "publish-now":
        # publish every still-scheduled post the bot created (or the given post ids)
        b = Buffer(os.environ.get("BUFFER_API_KEY"))
        ids = sys.argv[2:]
        if not ids:
            with open(POSTED, encoding="utf-8") as f:
                ids = [p["post_id"] for e in json.load(f).values() for p in e["posts"].values()]
        q = """mutation($id: PostId!) { publishPostNow(input: {id: $id}) {
                 ... on PostActionSuccess { post { id status } }
                 ... on MutationError { message } } }"""
        for pid in ids:
            res = b.gql(q, {"id": pid})["publishPostNow"]
            print(pid, res.get("post", {}).get("status") or res.get("message"))
    elif cmd == "status":
        b = Buffer(os.environ.get("BUFFER_API_KEY"))
        with open(POSTED, encoding="utf-8") as f:
            posted = json.load(f)
        q = "query($id: PostId!) { post(input: {id: $id}) { id status dueAt externalLink } }"
        for clip, e in posted.items():
            for service, p in e["posts"].items():
                try:
                    post = b.gql(q, {"id": p["post_id"]})["post"]
                    print(f"{e['meta']['streamer']:<10} {service:<10} {post['status']:<10} "
                          f"{post.get('externalLink') or ''}")
                except RuntimeError as err:
                    print(f"{e['meta']['streamer']:<10} {service:<10} ? {str(err)[:120]}")
    elif cmd == "queue":
        b = Buffer(os.environ.get("BUFFER_API_KEY"))
        for c in b.channels():
            print(f"  {c['service']:<10} scheduled: {b.scheduled_count(c['id'])}")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
