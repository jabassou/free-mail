"""Build a multi-size .ico from the web icon: python windows/make_icon.py web/icons/icon-512.png build/win/FreeMail.ico"""
import sys
from pathlib import Path

from PIL import Image

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
dst.parent.mkdir(parents=True, exist_ok=True)
Image.open(src).convert("RGBA").save(dst, format="ICO", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
print(f"icon: {dst}")
