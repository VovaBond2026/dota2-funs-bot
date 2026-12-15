"""Render a downloaded clip with the 2.5 s teaser (layout / ffmpeg check).

Usage: python bot/test_teaser.py downloads/<clip>.mp4 <login> <start> <end> <peak>
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from media import ROOT, render_vertical  # noqa: E402

src, login, start, end, peak = sys.argv[1], sys.argv[2], *map(float, sys.argv[3:6])
cams = {s["login"]: s.get("cam") for s in
        json.load(open(os.path.join(ROOT, "config", "streamers.json"), encoding="utf-8"))["streamers"]}
out = os.path.join(ROOT, "out", "test_teaser.mp4")
render_vertical(src, out, "Тест тизера: дія в першу секунду", credit=f"twitch.tv/{login}",
                cam=cams.get(login), start=start, max_seconds=end - start, teaser=(max(0.0, peak - 1.5), 2.5))
print(out)
