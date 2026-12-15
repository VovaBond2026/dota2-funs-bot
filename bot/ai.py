"""Gemini: judge a clip, write the hook / caption / hashtags, translate captions.

The clip is sent as a small low-res proxy (Gemini samples video at ~1 fps anyway),
so one request stays well under the inline size limit.
"""

import base64
import json
import os
import subprocess
import time
import urllib.error
import urllib.request

from media import ROOT, find_ffmpeg

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
MODELS = [m for m in [os.environ.get("GEMINI_MODEL"), "gemini-3.5-flash",
                      "gemini-flash-latest", "gemini-3.6-flash", "gemini-3.5-flash-lite",
                      "gemini-flash-lite-latest"] if m]
PLAYBOOK = os.path.join(ROOT, "state", "playbook.md")              # written by learn.py
PLAYBOOK_MANUAL = os.path.join(ROOT, "config", "playbook_manual.md")  # written by people
TRENDS = os.path.join(ROOT, "state", "trends.md")                    # written by trends.py
COMPETITORS = os.path.join(ROOT, "state", "competitors.md")         # written by competitors.py
NEW_HEROES = os.path.join(ROOT, "config", "new_heroes.json")         # heroes Gemini can't know
HERO_SOURCES = ["title", "speech", "hud", "appearance", "unknown"]
TRUSTED_HERO_SOURCES = {"title", "speech", "hud"}

SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "highlight_score": {"type": "INTEGER", "description": "1-10, how likely this goes viral as a TikTok"},
        "is_dota_gameplay": {"type": "BOOLEAN"},
        "hero": {"type": "STRING", "description": "English name of the hero the streamer plays, or 'unknown'"},
        "hero_source": {"type": "STRING", "enum": HERO_SOURCES,
                        "description": "how you know the hero: title = clip/stream title names it, speech = said in the clip, hud = hero name readable on screen, appearance = only by how the model looks, unknown"},
        "what_happens": {"type": "STRING", "description": "Ukrainian, 1 sentence"},
        "reason": {"type": "STRING", "description": "Ukrainian, why this score"},
        "best_start": {"type": "NUMBER", "description": "seconds, where the moment starts"},
        "best_end": {"type": "NUMBER", "description": "seconds, where it ends"},
        "peak_time": {"type": "NUMBER", "description": "seconds, the single most striking instant (the kill / fail / loudest reaction)"},
        "hook": {"type": "STRING", "description": "Ukrainian on-screen hook, max 8 words, no emoji"},
        "seo_line": {"type": "STRING", "description": "first caption line for search: streamer + hero + what happens + 'Dota 2'"},
        "caption": {"type": "STRING", "description": "Ukrainian post caption, 1-2 short sentences + a question"},
        "hashtags": {"type": "ARRAY", "items": {"type": "STRING"}},
        "subtitles_uk": {
            "type": "ARRAY",
            "items": {"type": "OBJECT", "properties": {
                "i": {"type": "INTEGER"}, "text": {"type": "STRING"}},
                "required": ["i", "text"]},
        },
    },
    "required": ["highlight_score", "is_dota_gameplay", "hero", "hero_source",
                 "what_happens", "reason",
                 "best_start", "best_end", "peak_time", "hook", "seo_line", "caption",
                 "hashtags", "subtitles_uk"],
}

PROMPT = """You edit a Ukrainian TikTok / Instagram Reels channel @dota2_funs about Dota 2.
You get a Twitch clip of the streamer {streamer} (a former pro player; streams in {lang_name}).
Clip title on Twitch: {title!r}. Length: {duration:.0f}s.
Speech transcript by segment (index: start-end: text):
{transcript}

Watch the video and listen to it. Then:
1. highlight_score: 1-10. Be strict: most clips are NOT worth posting.
   Ask: would a random Dota player who doesn't know this streamer stop scrolling,
   watch to the end and send it to a friend?
   9-10 = insane play, huge fail, hilarious or iconic reaction/rage, something people
          will quote; clear without any context.
   7-8  = a clear, satisfying moment with a payoff (kill, outplay, throw, funny line)
          that a stranger understands in 3 seconds.
   5-6  = mildly interesting, talking/commentary, a reaction without a visible reason,
          needs context. (Not good enough to post.)
   1-4  = menus, hero picking, waiting, just talking, nothing happens. Not Dota -> 1.
   Do not give 7+ just because the streamer is famous or talks a lot.
2. best_start / best_end: a SHORT window, 12-25 seconds (never more than 25). Start 1-2 s
   before the action begins, end right after the payoff and the streamer's reaction.
   Cut all waiting / walking / talking before it. Short clips get watched to the end.
   peak_time: the exact second the payoff lands inside that window (the kill, the fail,
   the punchline, the loudest reaction) - the video opens with a 2.5 s teaser of it
   (1.5 s before peak_time to 1 s after), then plays the whole episode from best_start;
   the peak frame is also the cover. Be precise: a wrong peak_time spoils the teaser.
3. hook: the text on screen in the first second, in Ukrainian, max 8 words, no emoji.
   It must create curiosity or tension about THIS moment (not generic), e.g. a question,
   a bold claim or "дивись, що буде далі". Use the streamer's name when it helps.
4. seo_line: the first line of the caption, written for TikTok / Instagram search:
   streamer name + hero + what happens + "Dota 2", e.g.
   "Topson Hoodwink соло кіл за 3 секунди | Dota 2". Ukrainian, max ~70 characters.
   caption: Ukrainian post text, 1-2 short sentences that add context + one question to
   the viewers to get comments. Mention the streamer.
5. hashtags: exactly 3-4 precise ones: #dota2 or #дота2, plus the hero and the streamer
   (e.g. #dota2 #hoodwink #topson #дота2українською). No generic spam tags.
6. subtitles_uk: for EVERY transcript segment, a natural, short Ukrainian translation
   (keep slang and emotion; if already Ukrainian, copy it with typos fixed). Never Russian.
7. hero / hero_source: which hero the streamer plays. Your knowledge of Dota 2 heroes
   is out of date: new heroes exist that you have never seen, and they look like
   nothing you know - do NOT map them to an older look-alike (e.g. a new hero is not
   Hoodwink just because it has similar colours). Trust, in this order: the clip /
   stream title, what is said, the hero name readable on the HUD. If you only judge by
   looks, set hero_source = "appearance"; if unsure, hero = "unknown".
   Name a hero in hook / seo_line / caption / what_happens / hashtags ONLY when
   hero_source is title, speech or hud. Otherwise write about the streamer and the
   moment without naming any hero, and use no hero hashtag.
{new_heroes}
Write all Ukrainian text in natural modern Ukrainian.
{playbook}"""


def load_new_heroes():
    if not os.path.exists(NEW_HEROES):
        return []
    with open(NEW_HEROES, encoding="utf-8") as f:
        return json.load(f).get("heroes", [])


def hero_in_title(title):
    """A new hero named in the clip / stream title (e.g. 'Testing Bex & Bogg')."""
    low = (title or "").lower()
    for h in load_new_heroes():
        if any(n.lower() in low for n in [h["name"], *h.get("aliases", [])]):
            return h
    return None


def new_heroes_text(title):
    heroes = load_new_heroes()
    if not heroes:
        return ""
    lines = ["   Heroes released after your training (you will not recognise them by sight):"]
    lines += [f"   - {h['name']} (released {h['released']}): {h['looks']}" for h in heroes]
    hit = hero_in_title(title)
    if hit:
        lines.append(f"   The title names {hit['name']}: the streamer is most likely playing "
                     f"{hit['name']} in this clip - use it (hero_source = title) unless the "
                     "video clearly shows a different hero.")
    return "\n".join(lines)


def make_proxy(src, out):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    subprocess.run([
        find_ffmpeg(), "-y", "-loglevel", "error", "-i", src, "-t", "60",
        "-vf", "scale=960:-2,fps=2", "-c:v", "libx264", "-crf", "32", "-preset", "veryfast",
        "-c:a", "aac", "-ac", "1", "-b:a", "48k", out,
    ], check=True)
    return out


def _call(model, body, key):
    req = urllib.request.Request(
        API.format(model=model), data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
    )
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.load(r)


def generate_text(prompt, temperature=0.4):
    """Plain text answer from Gemini (no video)."""
    key = os.environ.get("GEMINI_API_KEY")
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": temperature}}
    last_err = None
    for model in MODELS:
        for attempt in range(3):
            try:
                data = _call(model, body, key)
                return data["candidates"][0]["content"]["parts"][0]["text"].strip()
            except urllib.error.HTTPError as e:
                last_err = f"{model}: HTTP {e.code}"
                if e.code in (429, 500, 503):
                    time.sleep(10 * (attempt + 1))
                    continue
                break
            except (KeyError, IndexError) as e:
                last_err = f"{model}: bad response {e}"
                break
    raise RuntimeError(f"Gemini failed: {last_err}")


def analyze_clip(src, streamer, lang, title, duration, segments):
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise SystemExit("GEMINI_API_KEY is not set in .env")

    proxy = make_proxy(src, os.path.join(ROOT, "out", "tmp", "proxy.mp4"))
    with open(proxy, "rb") as f:
        video_b64 = base64.b64encode(f.read()).decode()

    transcript = "\n".join(
        f"{i}: {s['start']:.1f}-{s['end']:.1f}: {s['text']}" for i, s in enumerate(segments)
    ) or "(no speech)"
    playbook = ""
    for path, title in ((PLAYBOOK_MANUAL, "Rules from the channel owner (always follow)"),
                        (PLAYBOOK, "What has worked on this channel so far (follow it)"),
                        (TRENDS, "What makes Dota 2 shorts go viral right now (follow it)"),
                        (COMPETITORS, "Why competitors' Dota 2 shorts took off or flopped, "
                                      "from second-by-second breakdowns (follow it)")):
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                playbook += f"\n{title}:\n" + f.read()

    prompt = PROMPT.format(streamer=streamer, lang_name={"uk": "Ukrainian"}.get(lang, "English"),
                           title=title, duration=duration, transcript=transcript,
                           playbook=playbook, new_heroes=new_heroes_text(title))
    body = {
        "contents": [{"parts": [
            {"inline_data": {"mime_type": "video/mp4", "data": video_b64}},
            {"text": prompt},
        ]}],
        "generationConfig": {"responseMimeType": "application/json",
                             "responseSchema": SCHEMA, "temperature": 0.7},
    }

    last_err = None
    for model in MODELS:
        for attempt in range(3):
            try:
                data = _call(model, body, key)
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                result = json.loads(text)
                result["_model"] = model
                return result
            except urllib.error.HTTPError as e:
                last_err = f"{model}: HTTP {e.code} {e.read()[:300]!r}"
                print(f"    Gemini {last_err[:100]}")
                if e.code == 503:      # overloaded: try the next model quickly
                    break
                if e.code in (429, 500):
                    time.sleep(15 * (attempt + 1))
                    continue
                break
            except (KeyError, IndexError, json.JSONDecodeError) as e:
                last_err = f"{model}: bad response {e}"
                break
    raise RuntimeError(f"Gemini failed: {last_err}")
