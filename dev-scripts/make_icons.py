"""
Make the app's icons in fbc/static/img/ from its name, in the cyborg theme's
colours: icon-192.png, icon-512.png, icon-maskable-512.png (for Android, with
the letters well inside the safe zone) and apple-touch-icon.png (180 px; iOS
adds its own rounded corners).

The owner has no logo, so these are plain. To use a logo, replace the four
files with ones of the same names and sizes; nothing else needs to change.
Run it from the repo root, with Pillow in the environment:

    pipenv run python dev-scripts/make_icons.py
"""

import os

from PIL import Image, ImageDraw, ImageFont

BACKGROUND = "#060606"  # cyborg's page background
FOREGROUND = "#2a9fd6"  # cyborg's primary blue
TEXT = "FBC"
FONTS = [
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
]
OUT = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "fbc", "static", "img"
)


def font(size):
    for path in FONTS:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    raise SystemExit("No bold font found; add one to FONTS in this script.")


def make(size, text_width, name):
    """A square icon with TEXT centred and `text_width` of the size wide."""
    image = Image.new("RGB", (size, size), BACKGROUND)
    draw = ImageDraw.Draw(image)
    points = 10
    while True:
        candidate = font(points + 2)
        left, top, right, bottom = draw.textbbox((0, 0), TEXT, font=candidate)
        if right - left > size * text_width:
            break
        points += 2
    chosen = font(points)
    left, top, right, bottom = draw.textbbox((0, 0), TEXT, font=chosen)
    x = (size - (right - left)) / 2 - left
    y = (size - (bottom - top)) / 2 - top
    draw.text((x, y), TEXT, font=chosen, fill=FOREGROUND)
    image.save(os.path.join(OUT, name), optimize=True)
    print("wrote", name)


os.makedirs(OUT, exist_ok=True)
make(192, 0.62, "icon-192.png")
make(512, 0.62, "icon-512.png")
# Android may crop a maskable icon to a circle of 80% of its size.
make(512, 0.46, "icon-maskable-512.png")
make(180, 0.62, "apple-touch-icon.png")
