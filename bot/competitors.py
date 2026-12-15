"""Competitor research: which Dota 2 shorts of other channels took off, and exactly why.

Every run (cheap, throttled):
  1. Snapshot  - every FETCH_EVERY_H hours read the public RSS feed of each channel in
                 config/competitors.json (no API key: title, publish time, views) and
                 keep a view history per short in state/competitors.json.
  2. Outliers  - a short "took off" when its views are >= WIN_RATIO x the channel's own
                 median (so a 5k video on a 1k channel counts, a 50k one on a 60k channel
                 does not). Clear flops (<= FLOP_RATIO x median) are kept for contrast.
  3. Deep dive - Gemini watches each new outlier / flop itself (YouTube URL) and fills a
                 detailed breakdown: first 2 s (picture, sound, text), every beat with
                 timestamps, payoff moment, ending / loop, editing, layout, subtitles,
                 sound, emotion, title, why it worked or failed, and what our bot should
                 copy. Up to MAX_DEEP_PER_DAY videos a day.
  4. Synthesis - once a day, when there are new breakdowns, Gemini compares winners
                 with flops of the last 30 days and writes state/competitors.md: rules
                 with evidence (how many videos, examples). ai.py adds it to every
                 clip-judging prompt.

  python bot/competitors.py            # normal, throttled run
  python bot/competitors.py --force    # fetch, analyse and summarise now
"""

import json
import os
import re
import statistics
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(__file__))
from twitch import load_dotenv  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(ROOT, ".env"))

from ai import MODELS, _call  # noqa: E402

CONFIG = os.path.join(ROOT, "config", "competitors.json")
STORE = os.path.join(ROOT, "state", "competitors.json")
INSIGHTS = os.path.join(ROOT, "state", "competitors.md")

FETCH_EVERY_H = 6
WIN_RATIO = 2.5          # views >= 2.5x channel median -> took off
FLOP_RATIO = 0.35        # views <= 0.35x channel median -> flop (for contrast)
MIN_AGE_H = 24           # judge a video only after a day
FLOP_MIN_AGE_H = 96      # and call it a flop only after 4 days
MAX_AGE_D = 30           # forget older videos
MAX_DEEP_PER_DAY = 6     # Gemini breakdowns a day (winners first)
MAX_FLOPS_PER_DAY = 2
MAX_PER_RUN = 3          # one run is every 30 min: spread the breakdowns over the day
TIME_BUDGET_S = 600      # stop starting new breakdowns after 10 min in one run
SYNTH_EVERY_H = 20

UA = {"User-Agent": "Mozilla/5.0 (dota2-funs-bot research)", "Accept-Language": "en"}

BREAKDOWN = {
    "type": "OBJECT",
    "properties": {
        "duration_s": {"type": "NUMBER"},
        "language": {"type": "STRING", "description": "spoken / on-screen language"},
        "content_type": {"type": "STRING", "description": "e.g. pro fail, streamer rage, funny voice line, outplay, bug, meme edit, donation reaction, tutorial"},
        "who": {"type": "STRING", "description": "streamer / pro / player shown, if known"},
        "heroes": {"type": "ARRAY", "items": {"type": "STRING"}},
        "first_2s_visual": {"type": "STRING", "description": "exactly what is on screen in the first 2 seconds"},
        "first_2s_audio": {"type": "STRING", "description": "exactly what is heard in the first 2 seconds"},
        "hook_text": {"type": "STRING", "description": "on-screen text in the first second, verbatim, or 'none'"},
        "beats": {"type": "ARRAY", "description": "the video second by second, every change",
                  "items": {"type": "OBJECT", "properties": {
                      "t": {"type": "NUMBER"}, "what": {"type": "STRING"}},
                      "required": ["t", "what"]}},
        "payoff_at_s": {"type": "NUMBER", "description": "second of the main payoff (kill, fail, punchline)"},
        "ending": {"type": "STRING", "description": "how it ends: cut right after the reaction, loop to start, freeze, outro..."},
        "loops": {"type": "BOOLEAN", "description": "end flows back into the start"},
        "layout": {"type": "STRING", "description": "9:16 crop, facecam position/size, zooms on the action"},
        "editing": {"type": "STRING", "description": "number of cuts, zooms, slow-mo, freeze frames, sound effects, meme inserts, music"},
        "subtitles": {"type": "STRING", "description": "are there captions, style, size, position, word-by-word?"},
        "sound": {"type": "STRING", "description": "streamer voice, game sounds, added music or meme sounds, loudness"},
        "emotion": {"type": "STRING", "description": "main feeling for the viewer: schadenfreude, awe, laugh, cringe, rage..."},
        "context_needed": {"type": "BOOLEAN", "description": "does a random Dota player need context to get it"},
        "title_analysis": {"type": "STRING", "description": "what the title does (curiosity, name drop, irony, question...)"},
        "why": {"type": "STRING", "description": "for a winner: why it took off; for a flop: why it did not. Concrete, refer to seconds."},
        "copy_for_us": {"type": "STRING", "description": "for a bot that cuts Twitch clips of ex-pro streamers into Ukrainian shorts: one concrete thing to copy (or avoid)"},
        "replicable": {"type": "INTEGER", "description": "1-5: how well such a video can be made from Twitch streamer clips"},
    },
    "required": ["duration_s", "content_type", "first_2s_visual", "first_2s_audio", "hook_text",
                 "beats", "payoff_at_s", "ending", "loops", "layout", "editing", "subtitles",
                 "sound", "emotion", "context_needed", "title_analysis", "why", "copy_for_us",
                 "replicable"],
}


def now_utc():
    return datetime.now(timezone.utc)


def load(path, default):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return default


def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


def http(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def unescape(s):
    return (s.replace("&amp;", "&").replace("&quot;", '"').replace("&#39;", "'")
             .replace("&lt;", "<").replace("&gt;", ">"))


# ---------------------------------------------------------------- 1. snapshot
def fetch(store, channels):
    t = now_utc().isoformat(timespec="seconds")
    videos = store.setdefault("videos", {})
    ok = 0
    for ch in channels:
        try:
            feed = http("https://www.youtube.com/feeds/videos.xml?channel_id=" + ch["channel_id"])
        except Exception as e:  # noqa: BLE001 - one channel must not stop the rest
            print(f"  {ch['name']}: feed error {str(e)[:80]}")
            continue
        ok += 1
        for e in re.findall(r"<entry>(.*?)</entry>", feed, re.S):
            vid = re.search(r"<yt:videoId>([^<]+)", e).group(1)
            views = re.search(r'views="(\d+)"', e)
            v = videos.setdefault(vid, {
                "channel": ch["name"], "channel_id": ch["channel_id"],
                "title": unescape(re.search(r"<media:title>([^<]*)", e).group(1)),
                "published": re.search(r"<published>([^<]+)", e).group(1),
                "short": "/shorts/" in e, "views": []})
            if views:
                v["views"].append([t, int(views.group(1))])
                v["views"] = v["views"][-12:]
    # forget old videos (keep analysed ones for the 30-day synthesis window)
    cutoff = now_utc() - timedelta(days=MAX_AGE_D)
    for vid in [k for k, v in videos.items() if datetime.fromisoformat(v["published"]) < cutoff]:
        del videos[vid]
    store["fetched_at"] = t
    print(f"competitors: {ok}/{len(channels)} feeds read, {len(videos)} videos tracked")


# ---------------------------------------------------------------- 2. outliers
def age_h(v):
    return (now_utc() - datetime.fromisoformat(v["published"])).total_seconds() / 3600


def last_views(v):
    return v["views"][-1][1] if v["views"] else 0


def score(store):
    """Set ratio = views / channel median (shorts older than a day) on every short."""
    by_ch = {}
    for v in store["videos"].values():
        if v["short"] and v["views"] and age_h(v) >= MIN_AGE_H:
            by_ch.setdefault(v["channel_id"], []).append(last_views(v))
    medians = {c: statistics.median(vs) for c, vs in by_ch.items() if len(vs) >= 4}
    store["medians"] = {c: int(m) for c, m in medians.items()}
    for v in store["videos"].values():
        m = medians.get(v["channel_id"])
        v["ratio"] = round(last_views(v) / m, 2) if (m and v["views"]) else None
    return medians


def candidates(store):
    an = store.setdefault("analyses", {})
    vids = [(k, v) for k, v in store["videos"].items()
            if v["short"] and v.get("ratio") is not None and k not in an
            and v.get("fails", 0) < 2]
    wins = sorted([(k, v) for k, v in vids if v["ratio"] >= WIN_RATIO and age_h(v) >= MIN_AGE_H],
                  key=lambda kv: -kv[1]["ratio"])
    flops = sorted([(k, v) for k, v in vids if v["ratio"] <= FLOP_RATIO and age_h(v) >= FLOP_MIN_AGE_H],
                   key=lambda kv: kv[1]["ratio"])
    # one winner per channel first, so a single channel can't take the whole day
    seen, first, rest = set(), [], []
    for kv in wins:
        (rest if kv[1]["channel_id"] in seen else first).append(kv)
        seen.add(kv[1]["channel_id"])
    return [("winner", k, v) for k, v in first + rest], [("flop", k, v) for k, v in flops]


# ---------------------------------------------------------------- 3. deep dive
def gemini_json(parts, schema, temperature=0.3):
    key = os.environ.get("GEMINI_API_KEY")
    body = {"contents": [{"parts": parts}],
            "generationConfig": {"responseMimeType": "application/json",
                                 "responseSchema": schema, "temperature": temperature}}
    last = None
    for model in MODELS:
        for attempt in range(2):
            try:
                data = _call(model, body, key)
                return json.loads(data["candidates"][0]["content"]["parts"][0]["text"]), model
            except urllib.error.HTTPError as e:
                last = f"{model}: HTTP {e.code} {e.read()[:150]!r}"
                if e.code in (429, 500) and attempt == 0:
                    time.sleep(20)
                    continue
                break
            except (KeyError, IndexError, json.JSONDecodeError) as e:
                last = f"{model}: {e}"
                break
    raise RuntimeError(last)


def deep_dive(kind, vid, v, median):
    url = f"https://www.youtube.com/watch?v={vid}"
    verdict = (f"It TOOK OFF: {last_views(v):,} views, {v['ratio']}x this channel's median "
               f"of {int(median):,}." if kind == "winner" else
               f"It FLOPPED: {last_views(v):,} views, only {v['ratio']}x this channel's median "
               f"of {int(median):,}.")
    prompt = (
        f"This is a Dota 2 YouTube Short by the channel '{v['channel']}', title {v['title']!r}, "
        f"published {v['published'][:10]}. {verdict}\n"
        "Watch AND listen to the whole video carefully, frame by frame. Describe only what "
        "you actually see and hear, with timestamps; do not guess (name a hero or player "
        "only if it is clearly shown, said or in the title, else write 'unknown'). "
        "Fill every field. "
        "In 'why', explain the real mechanics behind the result (retention in the first "
        "2 seconds, clarity without context, payoff timing, rewatch/loop, shareability, "
        "title), comparing with what a typical video of this channel is like. "
        "'copy_for_us' is for @dota2_funs: a bot that cuts Twitch clips of ex-pro "
        "streamers (Topson, Dendi, Gorgc, Ghostik...) into Ukrainian shorts with a hook "
        "text and subtitles; give one concrete, doable instruction. Answer in English.")
    data, model = gemini_json([{"file_data": {"file_uri": url}}, {"text": prompt}], BREAKDOWN)
    return {"kind": kind, "url": url, "channel": v["channel"], "title": v["title"],
            "published": v["published"], "views": last_views(v), "ratio": v["ratio"],
            "analysed_at": now_utc().isoformat(timespec="seconds"), "model": model, **data}


def analyse(store, medians, force=False):
    an = store.setdefault("analyses", {})
    today = now_utc().date().isoformat()
    done_today = sum(1 for a in an.values() if a.get("analysed_at", "")[:10] == today)
    budget = MAX_DEEP_PER_DAY - done_today
    if budget <= 0 and not force:
        print(f"competitors: {done_today} breakdowns today, daily limit reached")
        return 0
    budget = min(max(budget, 1), MAX_PER_RUN)
    wins, flops = candidates(store)
    flops_today = sum(1 for a in an.values()
                      if a.get("analysed_at", "")[:10] == today and a["kind"] == "flop")
    # reserve one slot for a flop (up to MAX_FLOPS_PER_DAY): without flops there is
    # nothing to contrast the winners with
    n_flops = min(len(flops), max(0, MAX_FLOPS_PER_DAY - flops_today), 1 if budget > 1 else 0)
    queue = flops[:n_flops] + wins[:budget - n_flops]
    print(f"competitors: {len(wins)} unanalysed winners, {len(flops)} flops, "
          f"analysing {len(queue)} now")
    n = 0
    started = time.monotonic()
    for kind, vid, v in queue:
        if time.monotonic() - started > TIME_BUDGET_S:
            print("competitors: time budget used, the rest waits for the next run")
            break
        try:
            a = deep_dive(kind, vid, v, medians[v["channel_id"]])
        except Exception as e:  # noqa: BLE001 - try again on a later run
            v["fails"] = v.get("fails", 0) + 1
            print(f"  {vid}: Gemini could not watch it, try {v['fails']}/2 ({str(e)[:120]})")
            continue
        an[vid] = a
        n += 1
        print(f"  {kind} {v['ratio']}x {last_views(v):,} views | {v['channel']} | {v['title'][:60]}")
        print(f"    why: {a['why'][:220]}")
        save(STORE, store)  # keep progress if a later call times out
    return n


# ---------------------------------------------------------------- 4. synthesis
def synthesise(store):
    cutoff = (now_utc() - timedelta(days=MAX_AGE_D)).isoformat()
    an = [a for a in store.get("analyses", {}).values() if a["analysed_at"] >= cutoff]
    wins = [a for a in an if a["kind"] == "winner"]
    if len(wins) < 3:
        print(f"competitors: only {len(wins)} winners analysed, synthesis waits")
        return
    slim = [{k: a[k] for k in a if k not in ("model", "analysed_at")} for a in an]
    prompt = (
        "You advise @dota2_funs, a Ukrainian TikTok / Instagram Reels channel run by a bot. "
        "The bot picks Twitch clips of ex-pro Dota 2 streamers (Topson, Dendi, Gorgc, "
        "Ghostik, SingSing...), cuts a 12-25 s window, adds a 1.5 s teaser of the peak, "
        "a Ukrainian hook text on top, Ukrainian subtitles and a caption.\n\n"
        "Below are detailed second-by-second breakdowns of competitor Dota 2 shorts from "
        f"the last {MAX_AGE_D} days: WINNERS (views far above their channel's median) and "
        "FLOPS (far below). Compare them and find what really separates winners from "
        "flops. Write in Ukrainian, Markdown, no intro, exactly these sections:\n"
        "## Що повторювати\n6-10 bullets. Each: a concrete rule the bot can apply "
        "(which moments to pick, where to start the cut, the first 2 s, hook text "
        "pattern, length, ending/loop, subtitles, sound), then in italics the evidence: "
        "how many winners vs flops show it and 1-2 example URLs.\n"
        "## Чого уникати\n3-6 bullets in the same format, from the flops.\n"
        "## Що зараз в тренді\nHeroes, streamers, memes, patch topics that appear in "
        "several recent winners (last 7 days), with URLs.\n"
        "## Формули хуків\n5 hook-text templates taken from winner patterns, always in "
        "Ukrainian (translate Russian / English examples), max 8 words.\n"
        "Only claims backed by the data; say 'слабкий доказ' when only 1-2 videos support "
        "it.\n\nDATA:\n" + json.dumps(slim, ensure_ascii=False))
    key = os.environ.get("GEMINI_API_KEY")
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.3}}
    last = None
    for model in MODELS:
        try:
            data = _call(model, body, key)
            text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
            break
        except (urllib.error.HTTPError, KeyError, IndexError) as e:
            last = f"{model}: {e}"
    else:
        raise RuntimeError(last)
    head = (f"<!-- competitor research {now_utc():%Y-%m-%d %H:%M} UTC: {len(wins)} winners, "
            f"{len(an) - len(wins)} flops from {len({a['channel'] for a in an})} channels -->\n")
    with open(INSIGHTS, "w", encoding="utf-8") as f:
        f.write(head + text.strip() + "\n")
    store["synth_at"] = now_utc().isoformat(timespec="seconds")
    store["synth_count"] = len(an)
    print("competitor insights updated:\n" + text.strip()[:1500])


def main():
    force = "--force" in sys.argv
    cfg = load(CONFIG, {"channels": []})
    store = load(STORE, {})
    fetched = store.get("fetched_at")
    if force or not fetched or now_utc() - datetime.fromisoformat(fetched) >= timedelta(hours=FETCH_EVERY_H):
        fetch(store, cfg["channels"])
        save(STORE, store)
    medians = score(store)
    if not os.environ.get("GEMINI_API_KEY"):
        print("competitors: GEMINI_API_KEY not set, skipping breakdowns")
        return
    # summary first (cheap, text only), so a slow video breakdown can never block it
    synth_at = store.get("synth_at")
    stale = not synth_at or now_utc() - datetime.fromisoformat(synth_at) >= timedelta(hours=SYNTH_EVERY_H)
    fresh = len(store.get("analyses", {})) != store.get("synth_count")
    if force or (fresh and (stale or not os.path.exists(INSIGHTS))):
        try:
            synthesise(store)
        except Exception as e:  # noqa: BLE001
            print(f"competitors: synthesis failed ({str(e)[:120]})")
        save(STORE, store)
    analyse(store, medians, force)
    save(STORE, store)


if __name__ == "__main__":
    main()
