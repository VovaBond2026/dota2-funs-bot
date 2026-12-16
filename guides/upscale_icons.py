"""Upscale Valve's tiny icons (items are 88x64) so they can fill a phone screen.

  python guides/upscale_icons.py bex      # pip install realesrgan-ncnn-py pillow
Writes guides/remotion/public/<hero>/hd/<name>.png next to the originals.
"""
import os
import sys
from pathlib import Path

from PIL import Image, ImageFilter
from realesrgan_ncnn_py import Realesrgan

PUB = Path(__file__).resolve().parent / "remotion/public"


def main(short):
    base = PUB / short
    out = base / "hd"
    out.mkdir(exist_ok=True)
    model = Realesrgan(gpuid=0, model=4)  # x4plus
    files = [*(base / "items").glob("*.png"), *(base / "heroes").glob("*.png"), *base.glob(f"{short}_*.png")]
    for f in files:
        dst = out / f.name
        if dst.exists():
            continue
        im = Image.open(f).convert("RGB")
        im = model.process_pil(im)
        if im.width < 500:  # items: 352x256 -> 704x512
            im = im.resize((im.width * 2, im.height * 2), Image.LANCZOS)
            im = im.filter(ImageFilter.UnsharpMask(2.5, 70, 2))
        tmp = dst.with_suffix(".tmp.png")
        im.save(tmp)
        tmp.replace(dst)
        print(dst.name, im.size, flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
    sys.stdout.flush()
    os._exit(0)  # the Vulkan wrapper crashes on normal interpreter teardown
