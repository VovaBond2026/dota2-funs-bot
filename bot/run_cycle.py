"""Entry point for the scheduled (cloud) run.

Each run makes at most one new video, and only if needed:
  * today's posts < DAILY_MAX (default 5)
  * the Buffer queue holds fewer than QUEUE_TARGET posts (default 2) per channel
Then the best fresh clip (Gemini score >= MIN_SCORE, default 7) is rendered and sent
to Buffer: queued for automatic posting if AUTO_PUBLISH=1, otherwise saved as a
Buffer draft for you to approve in the Buffer app.
"""

import json
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(__file__))
from twitch import load_dotenv  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(ROOT, ".env"))

from publisher import NAME as PUBLISHER, POSTED, publish, scheduled_counts  # noqa: E402
from make_post import make_posts  # noqa: E402

KYIV = timezone(timedelta(hours=2))


def env_int(name, default):
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def posts_today():
    if not os.path.exists(POSTED):
        return 0
    with open(POSTED, encoding="utf-8") as f:
        posted = json.load(f)
    today = datetime.now(KYIV).date()
    n = 0
    for entry in posted.values():
        created = entry.get("meta", {}).get("created")
        if created and datetime.fromisoformat(created).astimezone(KYIV).date() == today:
            n += 1
    return n


def hours_since_last_post():
    if not os.path.exists(POSTED):
        return 999.0
    with open(POSTED, encoding="utf-8") as f:
        posted = json.load(f)
    times = [datetime.fromisoformat(e["meta"]["created"]) for e in posted.values()
             if e.get("meta", {}).get("created")]
    if not times:
        return 999.0
    return (datetime.now(timezone.utc) - max(times)).total_seconds() / 3600


def current_min_score():
    """Normal bar is MIN_SCORE (7). If nothing has been posted for FALLBACK_AFTER_H
    hours (3), accept the best clip down to FALLBACK_MIN_SCORE (5), so the channel
    keeps posting even on days without big moments. Never below that floor."""
    normal = env_int("MIN_SCORE", 7)
    gap = hours_since_last_post()
    if gap >= env_int("FALLBACK_AFTER_H", 3):
        low = env_int("FALLBACK_MIN_SCORE", 5)
        print(f"last post {gap:.1f} h ago -> fallback: best clip with score >= {low}")
        return low
    return normal


ONE_OFF = os.path.join(ROOT, "state", "one_off.json")


def pending_one_off():
    """ONE_OFF_AT (repo variable, ISO time, e.g. 2026-12-13T21:50:00Z): make exactly one
    extra video scheduled for that time. Used for tests; ignored once done or past."""
    at = os.environ.get("ONE_OFF_AT", "").strip()
    if not at:
        return None
    when = datetime.fromisoformat(at.replace("Z", "+00:00"))
    done = {}
    if os.path.exists(ONE_OFF):
        with open(ONE_OFF, encoding="utf-8") as f:
            done = json.load(f)
    if at in done or when <= datetime.now(timezone.utc) + timedelta(minutes=10):
        return None
    return at


def mark_one_off(at, meta_path):
    done = {}
    if os.path.exists(ONE_OFF):
        with open(ONE_OFF, encoding="utf-8") as f:
            done = json.load(f)
    done[at] = meta_path
    with open(ONE_OFF, "w", encoding="utf-8") as f:
        json.dump(done, f, indent=1)


def need_new_video(auto):
    if pending_one_off():
        print(f"one-off video pending for {pending_one_off()}")
        return True
    daily_max = env_int("DAILY_MAX", 5)
    target = env_int("QUEUE_TARGET", 2)
    done = posts_today()
    print(f"posts today: {done}/{daily_max}, mode: {'auto-queue' if auto else 'drafts'}")
    if done >= daily_max:
        print("Daily limit reached.")
        return False
    key = "BUFFER_API_KEY" if PUBLISHER == "buffer" else "ZERNIO_API_KEY"
    if auto and not os.environ.get(key):
        print(f"{key} is not set: nothing can be published, skip making videos.")
        return False
    if auto:
        counts = scheduled_counts()
        print(f"queue ({PUBLISHER}):", counts)
        if len(counts) >= 2 and min(counts.values()) >= target:
            print("Queue is full enough, nothing to do.")
            return False
    return True


def main():
    auto = os.environ.get("AUTO_PUBLISH", "0") == "1"
    need = need_new_video(auto)
    if "--precheck" in sys.argv:
        # lets the workflow skip installing heavy tools when there is nothing to do
        out = os.environ.get("GITHUB_OUTPUT")
        if out:
            with open(out, "a", encoding="utf-8") as f:
                f.write(f"need={'1' if need else '0'}\n")
        return
    if not need:
        return

    one_off = pending_one_off()
    min_score = env_int("FALLBACK_MIN_SCORE", 5) if one_off else current_min_score()
    made = make_posts(check=env_int("CHECK", 10), posts=1, min_score=min_score)
    for meta_path in made:
        if one_off:
            print(f"one-off: scheduling for {one_off}")
            publish(meta_path, draft=not auto, due_at=one_off)
            mark_one_off(one_off, os.path.basename(meta_path))
        else:
            publish(meta_path, draft=not auto)


if __name__ == "__main__":
    main()
