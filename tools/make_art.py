#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 claudiocli
"""Draw the add-on icon (512x512) and fanart (1920x1080) with Pillow.

Replace the generated images with your own artwork whenever you like.
Usage: python3 tools/make_art.py
"""

import math
import os

from PIL import Image, ImageDraw, ImageFont

MEDIA = os.path.join(os.path.dirname(__file__), "..", "plugin.video.worldtv", "resources", "media")
BG_TOP, BG_BOTTOM = (10, 25, 60), (5, 90, 140)
ACCENT = (255, 190, 40)


def gradient(size):
    w, h = size
    img = Image.new("RGB", size)
    draw = ImageDraw.Draw(img)
    for y in range(h):
        t = y / float(h - 1)
        color = tuple(int(a + (b - a) * t) for a, b in zip(BG_TOP, BG_BOTTOM))
        draw.line([(0, y), (w, y)], fill=color)
    return img


def globe(draw, cx, cy, r, width):
    white = (235, 245, 255)
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=white, width=width)
    for k in (-2, -1, 1, 2):  # meridians
        rx = abs(r * math.cos(math.radians(90 - k * 30)))
        draw.ellipse([cx - rx, cy - r, cx + rx, cy + r], outline=white, width=max(2, width // 2))
    draw.line([cx, cy - r, cx, cy + r], fill=white, width=max(2, width // 2))
    for k in (-1, 0, 1):  # parallels
        y = cy + k * r * 0.5
        half = math.sqrt(max(r * r - (y - cy) ** 2, 0))
        draw.line([cx - half, y, cx + half, y], fill=white, width=max(2, width // 2))


def font(size):
    for name in ("DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except (IOError, OSError):
            continue
    return ImageFont.load_default()


def tv_badge(draw, x, y, w, h):
    draw.rounded_rectangle([x, y, x + w, y + h], radius=h // 5, fill=ACCENT)
    f = font(int(h * 0.62))
    draw.text((x + w / 2, y + h / 2), "TV", font=f, fill=(10, 25, 60), anchor="mm")


def main():
    os.makedirs(MEDIA, exist_ok=True)

    icon = gradient((512, 512))
    d = ImageDraw.Draw(icon)
    globe(d, 256, 230, 165, 10)
    tv_badge(d, 166, 375, 180, 100)
    icon.save(os.path.join(MEDIA, "icon.png"), optimize=True)

    fan = gradient((1920, 1080))
    d = ImageDraw.Draw(fan)
    globe(d, 1450, 540, 380, 8)
    d.text((140, 430), "World TV", font=font(150), fill=(235, 245, 255))
    d.text((146, 610), "Free TV from all over the world", font=font(48), fill=ACCENT)
    fan.save(os.path.join(MEDIA, "fanart.jpg"), quality=85)
    print("art written to", os.path.abspath(MEDIA))


if __name__ == "__main__":
    main()
