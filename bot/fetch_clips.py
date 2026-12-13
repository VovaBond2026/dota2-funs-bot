"""Find the freshest highlight clips of the configured streamers.

Order of preference for each streamer:
  1. live right now      -> clips made during the current stream
  2. offline             -> clips from their latest stream (VOD time window)
  3. no VOD available    -> clips from the last 7 / 30 / 90 days

Candidates are ranked by views per hour of age (fresh and fast-growing wins),
live streams get a bonus. Already used clips are skipped.

Usage:
  python bot/fetch_clips.py                 # print top candidates
  python bot/fetch_clips.py --top 5 --json out/candidates.json
  python bot/fetch_clips.py --mark-used CLIP_ID [CLIP_ID ...]
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(__file__))
from twitch import Twitch, load_dotenv  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.path.join(ROOT, "config", "streamers.json")
USED = os.path.join(ROOT, "state", "used_clips.json")


def iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def parse_duration(s):
    """Twitch VOD duration like '3h2m10s' -> timedelta."""
    parts = dict((u, int(v)) for v, u in re.findall(r"(\d+)([hms])", s))
    return timedelta(hours=parts.get("h", 0), minutes=parts.get("m", 0), seconds=parts.get("s", 0))


def load_used():
    if not os.path.exists(USED):
        return {}
    with open(USED, encoding="utf-8") as f:
        return json.load(f)


def save_used(used):
    os.makedirs(os.path.dirname(USED), exist_ok=True)
    with open(USED, "w", encoding="utf-8") as f:
        json.dump(used, f, ensure_ascii=False, indent=2)


def clips_for_streamer(tw, user, live, sel, now):
    """Return (source, clips) for one streamer, freshest source first."""
    uid = user["id"]
    n = sel["clips_per_streamer"]

    if live:
        return "live", tw.clips(uid, live["started_at"], iso(now), first=n)

    vod = tw.latest_vod(uid)
    if vod:
        start = parse_iso(vod["created_at"])
        end = start + parse_duration(vod["duration"]) + timedelta(minutes=30)
        clips = tw.clips(uid, iso(start), iso(min(end, now)), first=n)
        if clips:
            return f"last stream {start:%Y-%m-%d}", clips

    for days in sel["fallback_days"]:
        clips = tw.clips(uid, iso(now - timedelta(days=days)), iso(now), first=n)
        if clips:
            return f"last {days} days", clips
    return "none", []


def score(clip, source, sel, now):
    age_h = max((now - parse_iso(clip["created_at"])).total_seconds() / 3600, 0.25)
    s = clip["view_count"] / (age_h + 2) ** sel["age_decay"]
    if source == "live":
        s *= sel["live_bonus"]
    return s


PRIORITY_EXTRA = 8   # how many clips of a prioritised streamer are checked per run


def collect(top, priority=None):
    load_dotenv(os.path.join(ROOT, ".env"))
    with open(CONFIG, encoding="utf-8") as f:
        cfg = json.load(f)
    sel = cfg["selection"]
    tw = Twitch(os.environ.get("TWITCH_CLIENT_ID"), os.environ.get("TWITCH_CLIENT_SECRET"))
    now = datetime.now(timezone.utc)
    used = load_used()

    users = tw.users([s["login"] for s in cfg["streamers"]])
    live = tw.live_streams([u["id"] for u in users.values()])

    # learned from the channel's results by learn.py (1.0 = average streamer)
    weights_path = os.path.join(ROOT, "state", "streamer_weights.json")
    weights = {}
    if os.path.exists(weights_path):
        with open(weights_path, encoding="utf-8") as f:
            weights = json.load(f)

    candidates, report = [], []
    for s in cfg["streamers"]:
        user = users.get(s["login"].lower())
        if not user:
            report.append((s["name"], "not found on Twitch", 0))
            continue
        source, clips = clips_for_streamer(tw, user, live.get(user["id"]), sel, now)
        # Also look at the week's most-watched clips: a great moment from 3 days ago
        # beats a boring one from an hour ago. Fresher clips still score higher.
        seen = {c["id"] for c in clips}
        days = s.get("pool_days", sel.get("pool_days", 7))
        week = tw.clips(user["id"], iso(now - timedelta(days=days)),
                        iso(now), first=sel["clips_per_streamer"])
        clips = [(source, c) for c in clips] + [("this week", c) for c in week
                                                 if c["id"] not in seen]
        kept = 0
        for src_label, c in clips:
            if c["id"] in used:
                continue
            if c.get("game_id") and c["game_id"] != sel["dota2_game_id"]:
                continue
            if c.get("language") in sel["blocked_clip_languages"]:
                continue
            if c["duration"] < sel["min_clip_seconds"] or c["view_count"] < sel["min_views"]:
                continue
            candidates.append({
                "id": c["id"],
                "streamer": s["name"],
                "streamer_lang": s["lang"],
                "source": src_label,
                "title": c["title"],
                "views": c["view_count"],
                "duration": c["duration"],
                "created_at": c["created_at"],
                "url": c["url"],
                "language": c.get("language"),
                "score": round(score(c, src_label, sel, now) * weights.get(s["name"], 1.0), 2),
            })
            kept += 1
        report.append((s["name"], source, kept))

    candidates.sort(key=lambda c: c["score"], reverse=True)
    priority = set(priority or [])
    # prioritised streamers (below their target share) first, with a bigger cap
    first = [c for c in candidates if c["streamer"] in priority][:PRIORITY_EXTRA]
    picked, per_streamer = list(first), {}
    taken = {c["id"] for c in first}
    cap = sel.get("max_per_streamer_in_top", 2)
    for c in candidates:
        if c["id"] in taken or per_streamer.get(c["streamer"], 0) >= cap:
            continue
        per_streamer[c["streamer"]] = per_streamer.get(c["streamer"], 0) + 1
        picked.append(c)
        if len(picked) >= top + len(first):
            break
    return report, picked


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--json", help="write candidates to this file")
    ap.add_argument("--mark-used", nargs="+", metavar="CLIP_ID")
    args = ap.parse_args()

    if args.mark_used:
        used = load_used()
        stamp = iso(datetime.now(timezone.utc))
        for cid in args.mark_used:
            used[cid] = stamp
        save_used(used)
        print(f"Marked {len(args.mark_used)} clip(s) as used.")
        return

    report, top = collect(args.top)
    print("Streamers:")
    for name, source, kept in report:
        print(f"  {name:<15} {source:<22} {kept} new clip(s)")
    print(f"\nTop {len(top)} candidates:")
    for i, c in enumerate(top, 1):
        print(f"{i:>2}. [{c['streamer']}] {c['title'][:60]!r}  "
              f"{c['views']} views, {c['duration']:.0f}s, {c['source']}, score {c['score']}")
        print(f"    {c['url']}")

    if args.json:
        os.makedirs(os.path.dirname(os.path.abspath(args.json)), exist_ok=True)
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(top, f, ensure_ascii=False, indent=2)
        print(f"\nSaved to {args.json}")


if __name__ == "__main__":
    main()
