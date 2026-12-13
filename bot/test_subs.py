"""Quick check: transcribe a clip and write karaoke captions.

Usage: python bot/test_subs.py downloads/<clip>.mp4 [lang]
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from subtitles import karaoke_ass, transcribe  # noqa: E402

src = sys.argv[1]
lang = sys.argv[2] if len(sys.argv) > 2 else None
t = time.time()
segs, detected = transcribe(src, lang=lang)
print(f"language {detected}, {len(segs)} segments, {time.time() - t:.1f}s")
for s in segs[:8]:
    print(f"{s['start']:6.1f}  {s['text']}")
print(karaoke_ass(segs, os.path.join("out", "tmp", "test.ass")))
