"""Learn from the channel's own results.

1. Pull metrics of every post the bot made (Buffer: views, reactions, comments,
   shares, reach, average watch time...) and store them in state/posted.json.
2. Per-streamer weights (state/streamer_weights.json): streamers whose videos get
   more views are picked more often by fetch_clips.py.
3. Once a day, when there is enough data, Gemini compares winners and losers and
   rewrites state/playbook.md. ai.py adds the playbook to every clip-judging prompt,
   so hooks, captions and clip choice follow what actually worked.

  python bot/learn.py            # normal run (cheap, safe to run often)
  python bot/learn.py --force    # rebuild the playbook now
"""

import json
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(__file__))
from twitch import load_dotenv  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(ROOT, ".env"))

from ai import PLAYBOOK, generate_text  # noqa: E402
from buffer import POSTED, Buffer  # noqa: E402  (Buffer: old posts / backup publisher)

STATE = os.path.join(ROOT, "state")
WEIGHTS = os.path.join(STATE, "streamer_weights.json")
LEARN_META = os.path.join(STATE, "learn_meta.json")
LOG = os.path.join(STATE, "learning_log.md")
KYIV = timezone(timedelta(hours=2))

# Buffer refreshes metrics on its own, once a day per channel (~00:30 UTC), and
# querying does not trigger a refresh. The free API plan allows 600 requests a day
# (150 per 15 min) shared with queue checks and publishing, so each sent post is read
# once a day, after that refresh. (Hourly reads used up the whole daily quota.)
BUFFER_REFRESH_UTC = 1   # read after this hour UTC, once Buffer has refreshed
MAX_READS = 40           # per run, so one run never drains the 15-min bucket
TRACK_DAYS = 14          # views mostly settle within two weeks
MIN_POSTS = 3            # posts with views needed before writing a playbook

Q_POST = """query($id: PostId!) { post(input: {id: $id}) {
              status sentAt externalLink metricsUpdatedAt metrics { type value } } }"""


def load(path, default):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return default


def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def parse(ts):
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def last_buffer_refresh(now):
    """Most recent moment by which Buffer's daily metrics refresh should be done."""
    cut = now.replace(hour=BUFFER_REFRESH_UTC, minute=0, second=0, microsecond=0)
    return cut if now >= cut else cut - timedelta(days=1)


def needs_read(p, now):
    last = p.get("metrics_at")
    last = parse(last) if last else None
    if p.get("status") == "sent":
        # numbers only change at Buffer's daily refresh: one read per post per day
        return last is None or last < last_buffer_refresh(now)
    # not sent yet: nothing to learn until its time has come; then pick up the status
    due = p.get("due")
    if due and parse(due) > now:
        return False
    return last is None or now - last > timedelta(hours=1)


ZERNIO_EVERY_H = 3       # one batched metrics request for all Zernio posts this often

# Zernio metric names -> the names the rest of learn.py (and old Buffer rows) use
ZERNIO_MAP = {"views": "views", "likes": "reactions", "comments": "comments",
              "shares": "shares", "saves": "saves", "reach": "reach",
              "averageWatchTime": "averageTimeWatched", "totalWatchTime": "totalTimeWatched",
              "completionRate": "completionRate", "engagementRate": "engagementRate"}


def refresh_zernio(posted, now, force=False):
    from zernio import Zernio, post_state
    mine = [p for e in posted.values() for p in e["posts"].values() if p.get("via") == "zernio"]
    if not mine:
        return 0
    z = Zernio(os.environ.get("ZERNIO_API_KEY"))
    changed = 0
    # 1) posts whose time has come: pick up status, publish time and link (1 call each)
    for p in mine:
        if p.get("status") == "sent" or not (force or needs_read(p, now)):
            continue
        try:
            st = post_state(z.get_post(p["post_id"]))
        except RuntimeError as e:
            print("  zernio status error:", str(e)[:160])
            continue
        p.update({k: v for k, v in st.items() if v})
        p["metrics_at"] = now.isoformat()
        changed += 1
    # 2) metrics of every recent sent post in one request
    live = [p for p in mine if p.get("status") == "sent" and p.get("sent_at")
            and now - parse(p["sent_at"]) <= timedelta(days=TRACK_DAYS)]
    last = max((parse(p["metrics_src_at"]) for p in live if p.get("metrics_src_at")), default=None)
    if live and (force or last is None or now - last >= timedelta(hours=ZERNIO_EVERY_H)):
        try:
            got = z.post_metrics([p["post_id"] for p in live])
        except RuntimeError as e:
            print("  zernio metrics error:", str(e)[:160])
            got = {}
        for p in live:
            m = got.get(p["post_id"])
            if m is not None:
                p["metrics"] = {ZERNIO_MAP.get(k, k): v for k, v in m.items() if v is not None}
            p["metrics_src_at"] = now.isoformat()
            changed += 1
    return changed


def refresh_metrics(posted, now, force=False):
    changed = refresh_zernio(posted, now, force)
    # Old Buffer posts: Buffer's free API allows only ~66 calls a day (2000 / 30 days),
    # kept for publishing; read their metrics only when asked (BUFFER_METRICS=1).
    if os.environ.get("BUFFER_METRICS") != "1" and os.environ.get("PUBLISHER") != "buffer":
        return changed
    b = Buffer(os.environ.get("BUFFER_API_KEY"))
    for entry in posted.values():
        for p in entry["posts"].values():
            if p.get("via", "buffer") != "buffer":
                continue
            sent = p.get("sent_at")
            if sent and now - parse(sent) > timedelta(days=TRACK_DAYS):
                continue
            if not force and not needs_read(p, now):
                continue
            if changed >= MAX_READS and not force:
                print(f"  metrics: read cap {MAX_READS} reached, the rest next run")
                return changed
            try:
                post = b.gql(Q_POST, {"id": p["post_id"]})["post"]
            except RuntimeError as e:
                print("  metrics error:", str(e)[:120])
                if "HTTP 429" in str(e):
                    print("  Buffer rate limit hit: stop reading metrics this run")
                    return changed
                continue
            p["status"] = post["status"]
            p["sent_at"] = post.get("sentAt") or sent
            p["link"] = post.get("externalLink") or p.get("link")
            if post.get("metrics"):
                p["metrics"] = {m["type"]: m["value"] for m in post["metrics"]}
            # when Buffer itself last pulled numbers from TikTok / Instagram
            p["metrics_src_at"] = post.get("metricsUpdatedAt") or p.get("metrics_src_at")
            p["metrics_at"] = now.isoformat()
            changed += 1
    return changed


def rows(posted):
    """One row per published video with features + summed metrics."""
    out = []
    for clip_id, e in posted.items():
        m = e["meta"]
        sent = [p.get("sent_at") for p in e["posts"].values() if p.get("sent_at")]
        if not sent:
            continue
        total = {}
        per = {}
        for service, p in e["posts"].items():
            met = p.get("metrics") or {}
            per[service] = met
            for k in ("views", "reactions", "comments", "shares", "reach"):
                total[k] = total.get(k, 0) + (met.get(k) or 0)
        age_h = (datetime.now(timezone.utc) - parse(min(sent))).total_seconds() / 3600
        window = m.get("window") or [0, 0]
        out.append({
            "clip_id": clip_id, "streamer": m["streamer"], "gemini_score": m.get("score"),
            "moment": m.get("what_happens"), "hook": m.get("hook"), "caption": m.get("caption"),
            "hashtags": m.get("hashtags"), "length_s": round(window[1] - window[0], 1),
            "posted_kyiv": parse(min(sent)).astimezone(KYIV).strftime("%a %H:%M"),
            "age_h": round(age_h), "total": total, "per_platform": per,
        })
    return out


def update_weights(data):
    """Streamer weight = his average views / channel average views (smoothed, clamped)."""
    mature = [r for r in data if r["age_h"] >= 24]
    if len(mature) < MIN_POSTS:
        return None
    avg = sum(r["total"]["views"] for r in mature) / len(mature) or 1
    by = {}
    for r in mature:
        by.setdefault(r["streamer"], []).append(r["total"]["views"])
    weights = {}
    for s, views in by.items():
        n = len(views)
        ratio = (sum(views) / n) / avg
        smoothed = (ratio * n + 1.0 * 2) / (n + 2)   # shrink towards 1 when few videos
        weights[s] = round(min(1.6, max(0.6, smoothed)), 2)
    save(WEIGHTS, weights)
    return weights


PROMPT = """You are the growth analyst of the Ukrainian TikTok / Instagram Reels channel
@dota2_funs (Dota 2 clips of ex-pro streamers, posted by a bot).
Below are the bot's published videos with what was in them and how they performed
(views, reactions = likes, comments, shares, reach, averageTimeWatched in seconds;
age_h = hours since posting; tiktok and instagram separately and summed).

{data}

Write a short PLAYBOOK the bot will follow when choosing clips and writing the
on-screen hook, caption and hashtags. Rules:
- Compare the best and worst videos. Only state a pattern if the data supports it;
  say how strong the evidence is (number of videos). With few videos, say so and keep
  rules tentative.
- Cover: which moments / streamers work, hook style (question, claim, emotion, name),
  hook length, video length, caption style and question, hashtags, posting time,
  differences between TikTok and Instagram.
- Max 15 bullet points, each concrete and actionable ("do X", "avoid Y").
- Ukrainian language for examples, English or Ukrainian for the rules.
- No introduction, start straight with the bullets."""


def write_playbook(data, now):
    table = json.dumps(sorted(data, key=lambda r: r["total"]["views"], reverse=True),
                       ensure_ascii=False, indent=1)
    text = generate_text(PROMPT.format(data=table))
    header = (f"<!-- generated {now.astimezone(KYIV):%Y-%m-%d %H:%M} Kyiv "
              f"from {len(data)} videos -->\n")
    with open(PLAYBOOK, "w", encoding="utf-8") as f:
        f.write(header + text + "\n")
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"\n## {now.astimezone(KYIV):%Y-%m-%d %H:%M} — {len(data)} videos\n\n{text}\n")
    return text


def main():
    now = datetime.now(timezone.utc)
    posted = load(POSTED, {})
    if not posted:
        print("No posts yet.")
        return
    changed = refresh_metrics(posted, now, force="--force" in sys.argv)
    save(POSTED, posted)
    data = rows(posted)
    with_views = [r for r in data if r["total"]["views"] > 0]
    print(f"metrics refreshed for {changed} post(s); {len(data)} videos, "
          f"{len(with_views)} with views")
    for r in sorted(data, key=lambda r: r["total"]["views"], reverse=True)[:10]:
        t = r["total"]
        print(f"  {t['views']:>7} views {t['reactions']:>5} likes {t['comments']:>4} com "
              f"{t['shares']:>4} sh  [{r['streamer']}] {r['hook']}")

    weights = update_weights(data)
    if weights:
        print("streamer weights:", weights)

    meta = load(LEARN_META, {})
    today = now.astimezone(KYIV).date().isoformat()
    force = "--force" in sys.argv
    if len(with_views) < MIN_POSTS and not force:
        print(f"Playbook: waiting for {MIN_POSTS} videos with views.")
    elif meta.get("playbook_date") == today and not force:
        print("Playbook already updated today.")
    else:
        text = write_playbook(data, now)
        meta["playbook_date"] = today
        save(LEARN_META, meta)
        print("Playbook updated:\n" + text)


if __name__ == "__main__":
    main()
