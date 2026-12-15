"""One full cycle: find fresh clips -> let Gemini judge them -> render the best one.

  python bot/make_post.py                 # analyse up to 4 candidates, render the best
  python bot/make_post.py --check 6 --posts 2

Output for each post: out/queue/<clip_id>.mp4 + .json (hook, caption, hashtags, score...).
Analysed clips are cached in state/analyzed.json so Gemini is never asked twice.
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(__file__))
from twitch import load_dotenv  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(ROOT, ".env"))

from ai import analyze_clip, hero_in_title  # noqa: E402
from fetch_clips import collect, load_used, save_used  # noqa: E402
from media import download_clip, render_vertical  # noqa: E402
from subtitles import karaoke_ass, phrases_ass, shift, transcribe  # noqa: E402

ANALYZED = os.path.join(ROOT, "state", "analyzed.json")
QUEUE = os.path.join(ROOT, "out", "queue")


def load_json(path, default):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return default


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", type=int, default=12, help="how many candidates to analyse")
    ap.add_argument("--posts", type=int, default=1, help="how many videos to render")
    ap.add_argument("--min-score", type=int, default=7,
                    help="post nothing rather than a clip below this Gemini score")
    args = ap.parse_args()
    make_posts(args.check, args.posts, args.min_score)


MAX_LEN_S = 25.0   # TikTok watch-through: short clips win (Topson's 13 s clip ~10x others)
MIN_LEN_S = 10.0
TEASER_S = 2.5        # highlight shown first, then the whole episode from its start
TEASER_LEAD_S = 1.5   # of it: lead-up before the peak (the rest is the payoff after it)


def clip_window(a, duration):
    """(start, end, peak) of the part to post: Gemini's window, forced to 10-25 s and
    kept around the peak moment."""
    start = max(0.0, float(a["best_start"]) - 0.5)
    end = min(duration, float(a["best_end"]) + 0.5)
    peak = a.get("peak_time")
    peak = float(peak) if peak is not None and 0 <= float(peak) <= duration else None
    if end - start > MAX_LEN_S:
        if peak is not None and peak > start + MAX_LEN_S - 4:
            # keep ~15 s before the peak and the reaction after it
            start = max(0.0, peak - 15.0)
        end = min(duration, start + MAX_LEN_S)
    if end - start < MIN_LEN_S:
        center = peak if peak is not None else (start + end) / 2
        start = max(0.0, center - MIN_LEN_S * 0.6)
        end = min(duration, start + MIN_LEN_S)
    if peak is not None and not (start <= peak <= end):
        peak = None
    return start, end, peak


def _norm(tag):
    return "".join(ch for ch in tag.lower() if ch.isalnum())


def safe_hashtags(a, c):
    """Hashtags without a guessed hero: keep a hero tag only when Gemini read the hero
    from the title, the speech or the HUD; add the tag of a new hero the title names."""
    from ai import TRUSTED_HERO_SOURCES, hero_in_title
    tags = ["#" + h.lstrip("#").replace(" ", "") for h in a["hashtags"]]
    hero = a.get("hero") or ""
    if hero and a.get("hero_source") not in TRUSTED_HERO_SOURCES:
        bad = _norm(hero)
        if bad and bad != "unknown":
            dropped = [t for t in tags if _norm(t) == bad]
            tags = [t for t in tags if _norm(t) != bad]
            if dropped:
                print(f"    dropped guessed hero tag {dropped} (hero_source={a.get('hero_source')})")
    hit = hero_in_title(c.get("title"))
    if hit:
        for t in hit.get("tags", []):
            if _norm(t) not in {_norm(x) for x in tags}:
                tags.insert(2, "#" + t)
    return tags


def streamers_behind_share(streamers, window=10):
    """Names of streamers whose share of the last `window` posts is below their
    configured "share" (e.g. Topson 0.4)."""
    targets = {n: s["share"] for n, s in streamers.items() if s.get("share")}
    if not targets:
        return []
    posted = load_json(os.path.join(ROOT, "state", "posted.json"), {})
    recent = sorted((e["meta"] for e in posted.values() if e.get("meta")),
                    key=lambda m: m.get("created", ""))[-window:]
    behind = []
    for name, target in targets.items():
        mine = sum(1 for m in recent if m.get("streamer") == name)
        share = mine / len(recent) if recent else 0
        print(f"{name}: {mine}/{len(recent)} recent posts ({share:.0%}), target {target:.0%}")
        if share < target:
            behind.append(name)
    return behind


def scan_vods(streamers, max_segments):
    from twitch import Twitch
    from vod import vod_candidates
    tw = Twitch(os.environ.get("TWITCH_CLIENT_ID"), os.environ.get("TWITCH_CLIENT_SECRET"))
    lst = list(streamers.values())
    users = tw.users([s["login"] for s in lst])
    live = tw.live_streams([u["id"] for u in users.values()])
    return vod_candidates(tw, lst, users, live, max_segments=max_segments)


def make_posts(check=12, posts=1, min_score=7):
    """Render up to `posts` videos; return the list of their .json metadata paths."""
    made = []
    with open(os.path.join(ROOT, "config", "streamers.json"), encoding="utf-8") as f:
        streamers = {s["name"]: s for s in json.load(f)["streamers"]}
    analyzed = load_json(ANALYZED, {})

    # 1) moments the bot finds itself in the newest stream recordings (by sound)
    vod_cands = []
    if os.environ.get("VOD_SCAN", "1") == "1":
        try:
            vod_cands = scan_vods(streamers, int(os.environ.get("VOD_SEGMENTS", "6")))
        except Exception as e:  # noqa: BLE001 - fall back to viewer clips only
            print(f"VOD scan failed: {type(e).__name__}: {str(e)[:200]}")
    # streamers below their target share of recent posts (e.g. Topson 40%) get
    # priority: more of their clips are checked and they win the pick
    behind = streamers_behind_share(streamers)
    if behind:
        print("below target share, prioritised:", ", ".join(behind))
    # 2) clips made by viewers on Twitch
    report, clip_cands = collect(check, priority=behind)
    used = load_used()
    candidates = [c for c in vod_cands if c["id"] not in used] + clip_cands
    print(f"{len(vod_cands)} moments from stream recordings + {len(clip_cands)} viewer clips")

    scored = []
    for c in candidates:
        s = streamers[c["streamer"]]
        stale = (c["id"] in analyzed and "hero_source" not in analyzed[c["id"]]
                 and hero_in_title(c["title"]))  # analysed before Gemini knew this hero
        if c["id"] in analyzed and not stale:
            a = analyzed[c["id"]]
        else:
            print(f"- analysing [{c['streamer']}] {c['title'][:50]!r} ({c['views']} views)")
            try:
                src = c.get("local_path") or download_clip(c["url"], c["id"])
                segs, lang = transcribe(src, lang=s["lang"])
                a = analyze_clip(src, c["streamer"], s["lang"], c["title"], c["duration"], segs)
            except Exception as e:  # one broken clip must not stop the whole run
                print(f"    skipped: {type(e).__name__}: {str(e)[:150]}")
                continue
            a["segments"] = segs
            a["candidate"] = c
            analyzed[c["id"]] = a
            save_json(ANALYZED, analyzed)
        print(f"    score {a['highlight_score']}/10 - {a['what_happens']}")
        prio = c["streamer"] in behind
        # a prioritised streamer's clip may be one point below the bar
        if a["is_dota_gameplay"] and a["highlight_score"] >= min_score - (1 if prio else 0):
            scored.append((1 if prio else 0, a["highlight_score"], c["score"], c, a))

    scored.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
    scored = [x[1:] for x in scored]
    if not scored:
        print("No clip is good enough right now. Try again later.")
        return made

    used = load_used()
    os.makedirs(QUEUE, exist_ok=True)
    for _, _, c, a in scored[:posts]:
        s = streamers[c["streamer"]]
        login = s["login"]
        src = c.get("local_path")
        if not src or not os.path.exists(src):
            src = download_clip(c["url"], c["id"])
        start, end, peak = clip_window(a, float(c["duration"]))
        # 2.5 s teaser of the highlight first (1.5 s lead-up + the payoff), so the
        # first seconds of the video are the action itself; then the whole episode
        # plays from its start
        teaser_len = TEASER_S if peak is not None else 0.0
        teaser_start = (max(0.0, min(peak - TEASER_LEAD_S, float(c["duration"]) - TEASER_S))
                        if teaser_len else 0.0)
        teaser = (teaser_start, teaser_len) if teaser_len else None

        subs_path = os.path.join(ROOT, "out", "tmp", f"{c['id']}.ass")
        segs = a["segments"]
        if s["lang"] == "uk":
            karaoke_ass(shift(segs, start, end), subs_path, offset=teaser_len)
        else:
            uk = {t["i"]: t["text"] for t in a.get("subtitles_uk", [])}
            items = [dict(start=seg["start"], end=seg["end"], text=uk.get(i, ""))
                     for i, seg in enumerate(segs)]
            phrases_ass(items, subs_path, start, end, offset=teaser_len)

        out = os.path.join(QUEUE, f"{c['id']}.mp4")
        try:
            render_vertical(src, out, a["hook"], credit=f"twitch.tv/{login}", srt=subs_path,
                            cam=s.get("cam"), start=start, max_seconds=end - start,
                            teaser=teaser)
        except Exception as e:  # noqa: BLE001 - never lose a good clip over the teaser
            print(f"    teaser render failed ({type(e).__name__}), rendering without it")
            teaser_len = 0.0
            if s["lang"] == "uk":
                karaoke_ass(shift(segs, start, end), subs_path)
            else:
                phrases_ass(items, subs_path, start, end)
            render_vertical(src, out, a["hook"], credit=f"twitch.tv/{login}", srt=subs_path,
                            cam=s.get("cam"), start=start, max_seconds=end - start)
        meta = {
            "clip_id": c["id"], "clip_url": c["url"], "streamer": c["streamer"],
            "twitch": f"https://twitch.tv/{login}", "video": out,
            "hook": a["hook"], "caption": a["caption"], "seo_line": a.get("seo_line", ""),
            "hashtags": safe_hashtags(a, c)[:4],
            "hero": a.get("hero"), "hero_source": a.get("hero_source"),
            "score": a["highlight_score"], "what_happens": a["what_happens"],
            "reason": a["reason"], "window": [round(start, 1), round(end, 1)],
            "length_s": round(end - start + teaser_len, 1),
            # cover = the peak frame inside the teaser
            "cover_ms": int((peak - teaser_start) * 1000) if teaser_len else 1000,
            "model": a.get("_model"), "created": datetime.now(timezone.utc).isoformat(),
        }
        meta_path = os.path.join(QUEUE, f"{c['id']}.json")
        save_json(meta_path, meta)
        used[c["id"]] = meta["created"]
        save_used(used)
        made.append(meta_path)
        print(f"\nREADY: {out}\n  hook: {a['hook']}\n  caption: {a['caption']}\n"
              f"  tags: {' '.join(a['hashtags'])}\n  score {a['highlight_score']}: {a['reason']}")
    return made


if __name__ == "__main__":
    main()
