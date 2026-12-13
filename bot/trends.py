"""Weekly trend research: what Dota 2 short videos went viral lately, and why.

Sources (all free, no extra keys):
  * Twitch API   - the most-watched Dota 2 clips of the last 30 days (what moments
                   people clip and watch);
  * Gemini + Google Search grounding - the most viewed Dota 2 YouTube Shorts / TikToks
                   / Reels of the last month;
  * Gemini video understanding - Gemini watches a few of those YouTube videos itself.
The result is a short list of patterns in state/trends.md. ai.py adds it to every
clip-judging prompt, next to the owner's rules and the channel's own playbook.

  python bot/trends.py           # refresh if older than 7 days
  python bot/trends.py --force
"""

import json
import os
import re
import sys
import urllib.error
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(__file__))
from twitch import Twitch, load_dotenv  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(ROOT, ".env"))

from ai import MODELS, _call  # noqa: E402

TRENDS = os.path.join(ROOT, "state", "trends.md")
MAX_AGE_DAYS = 7
DOTA = "29595"


def iso(d):
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def twitch_top(now):
    tw = Twitch(os.environ.get("TWITCH_CLIENT_ID"), os.environ.get("TWITCH_CLIENT_SECRET"))
    data = tw.get("clips", [("game_id", DOTA), ("started_at", iso(now - timedelta(days=30))),
                            ("ended_at", iso(now)), ("first", "40")])["data"]
    return [{"views": c["view_count"], "streamer": c["broadcaster_name"], "lang": c["language"],
             "title": c["title"], "seconds": round(c["duration"])} for c in data]


def gemini(parts, tools=None, temperature=0.3):
    key = os.environ.get("GEMINI_API_KEY")
    body = {"contents": [{"parts": parts}], "generationConfig": {"temperature": temperature}}
    if tools:
        body["tools"] = tools
    last = None
    for model in MODELS:
        try:
            data = _call(model, body, key)
            return "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
        except urllib.error.HTTPError as e:
            last = f"{model}: HTTP {e.code} {e.read()[:150]!r}"
        except (KeyError, IndexError) as e:
            last = f"{model}: {e}"
    raise RuntimeError(last)


def web_viral():
    """Gemini with Google Search: viral Dota 2 shorts of the last month (+ YouTube URLs)."""
    prompt = ("Using Google Search, find the most viewed Dota 2 short-form videos "
              "(YouTube Shorts, TikTok, Instagram Reels) published in the last 30 days, "
              "in any language. List up to 12: platform, title, creator, approximate views, "
              "length, and the URL. Then describe what they have in common: type of "
              "moment, first-second hook, on-screen text, length, editing, captions, sound.")
    return gemini([{"text": prompt}], tools=[{"google_search": {}}])


def watch(urls):
    """Let Gemini watch up to 3 YouTube videos and describe why they work."""
    notes = []
    for url in urls[:3]:
        try:
            text = gemini([
                {"file_data": {"file_uri": url}},
                {"text": "This Dota 2 short went viral. In 4 bullets: what happens in the "
                         "first 2 seconds, the on-screen text/hook, length and pacing, and "
                         "why people watch to the end and share it."},
            ])
            notes.append(f"{url}\n{text.strip()}")
        except Exception as e:  # noqa: BLE001 - optional step
            notes.append(f"{url}: could not watch ({str(e)[:80]})")
    return notes


def main():
    now = datetime.now(timezone.utc)
    if os.path.exists(TRENDS) and "--force" not in sys.argv:
        age = now - datetime.fromtimestamp(os.path.getmtime(TRENDS), timezone.utc)
        if age < timedelta(days=MAX_AGE_DAYS):
            print(f"trends are {age.days} day(s) old, next refresh after {MAX_AGE_DAYS}")
            return

    clips = twitch_top(now)
    print(f"Twitch: {len(clips)} top Dota 2 clips of the last 30 days")
    try:
        web = web_viral()
    except Exception as e:  # noqa: BLE001
        web = f"(web search unavailable: {str(e)[:120]})"
    urls = re.findall(r"https?://(?:www\.)?(?:youtube\.com/shorts/|youtu\.be/|youtube\.com/watch\?v=)[\w\-?=&]+", web)
    watched = watch(list(dict.fromkeys(urls)))
    print(f"web research: {len(web)} chars, watched {len(watched)} video(s)")

    summary = gemini([{"text": (
        "You advise the Ukrainian TikTok / Reels channel @dota2_funs (bot-made clips of "
        "Dota 2 ex-pro streamers: Topson, Dendi, Ghostik, Gorgc, SingSing...). From the "
        "research below, write max 10 concrete, actionable bullets on what makes Dota 2 "
        "shorts go viral right now: moment types, the first second, hook text, length, "
        "editing, captions/hashtags. Note which points are well supported. No intro.\n\n"
        f"TOP TWITCH DOTA 2 CLIPS (30 days):\n{json.dumps(clips, ensure_ascii=False)}\n\n"
        f"VIRAL SHORTS ON THE WEB:\n{web}\n\nVIDEOS WATCHED:\n" + "\n\n".join(watched))}])

    os.makedirs(os.path.dirname(TRENDS), exist_ok=True)
    with open(TRENDS, "w", encoding="utf-8") as f:
        f.write(f"<!-- trend research {now:%Y-%m-%d} -->\n{summary.strip()}\n")
    print("trends updated:\n" + summary.strip())


if __name__ == "__main__":
    main()
