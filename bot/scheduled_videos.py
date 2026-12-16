"""Publish ready-made videos (GitHub Release assets, e.g. hero guides) at a set time.

Each entry of state/scheduled_videos.json is handed to Buffer once, as a post scheduled
for its `due` time (UTC), by the first bot run that can reach Buffer. Buffer then
publishes it exactly on time. An entry whose time has already passed goes out at once.

  [{"tag": "hero-guides", "asset": "abaddon_guide.mp4", "id": "guide-abaddon-742a",
    "seo": "...", "caption": "...", "tags": "#dota2 #abaddon", "due": "2026-12-17T07:00:00Z"}]
"""

import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUEUE = os.path.join(ROOT, "state", "scheduled_videos.json")
POSTED = os.path.join(ROOT, "state", "posted.json")


def load(path, default):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return default


def main():
    items = load(QUEUE, [])
    now = datetime.now(timezone.utc)
    changed = False
    for it in items:
        if it.get("done"):
            continue
        if it["id"] in load(POSTED, {}):
            it["done"] = now.isoformat()
            changed = True
            continue
        due = datetime.fromisoformat(it["due"].replace("Z", "+00:00"))
        late = due < now + timedelta(minutes=5)
        print(f"{it['id']}: {'publishing now (time passed)' if late else 'scheduling for ' + it['due']}")
        out = os.path.join(ROOT, "out")
        try:
            subprocess.run(["gh", "release", "download", it["tag"], "-p", it["asset"],
                            "-D", out, "--clobber"], check=True)
            cmd = [sys.executable, os.path.join(ROOT, "bot", "publish_file.py"),
                   "--video", os.path.join(out, it["asset"]), "--id", it["id"],
                   "--seo", it.get("seo", ""), "--caption", it["caption"],
                   "--tags", it.get("tags", "")]
            cmd += ["--now"] if late else ["--due", due.strftime("%Y-%m-%dT%H:%M:%S.000Z")]
            subprocess.run(cmd, check=True)
        except subprocess.CalledProcessError as e:
            print(f"  failed ({e}); will retry next run")
            continue
        it["done"] = now.isoformat()
        changed = True
    if changed:
        with open(QUEUE, "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
