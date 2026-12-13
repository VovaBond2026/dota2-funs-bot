"""Forget that clips were used, so they can be rendered again (for testing).

Usage: python bot/unuse.py CLIP_ID [CLIP_ID ...]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from fetch_clips import load_used, save_used  # noqa: E402

used = load_used()
for cid in sys.argv[1:]:
    print(cid, "removed" if used.pop(cid, None) else "was not marked")
save_used(used)
