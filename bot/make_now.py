"""Make N videos right now and publish them immediately (manual push).

  python bot/make_now.py --posts 2 --min-score 5
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from twitch import load_dotenv  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(ROOT, ".env"))

from publisher import publish  # noqa: E402
from make_post import make_posts  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--posts", type=int, default=2)
    ap.add_argument("--min-score", type=int, default=5)
    ap.add_argument("--check", type=int, default=15)
    args = ap.parse_args()
    made = make_posts(check=args.check, posts=args.posts, min_score=args.min_score)
    for meta_path in made:
        publish(meta_path, now=True)
    print(f"published {len(made)} video(s)")


if __name__ == "__main__":
    main()
