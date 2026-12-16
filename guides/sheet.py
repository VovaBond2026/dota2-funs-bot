"""Contact sheet of stills or of a finished video.

  python guides/sheet.py out/guides/bex/stills sheet.png [columns]
"""
import sys
from pathlib import Path

from PIL import Image

src, dst = Path(sys.argv[1]), sys.argv[2]
cols = int(sys.argv[3]) if len(sys.argv) > 3 else 5
files = sorted(f for f in src.iterdir() if f.suffix in (".jpeg", ".jpg", ".png"))
W, H = 400, 711
sheet = Image.new("RGB", (cols * W, -(-len(files) // cols) * H))
for i, f in enumerate(files):
    sheet.paste(Image.open(f).convert("RGB").resize((W - 6, H - 6)), (i % cols * W, i // cols * H))
sheet.save(dst)
print(len(files), "frames ->", dst)
