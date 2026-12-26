#!/usr/bin/env python3
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import glob, sys
out = sys.argv[1] if len(sys.argv) > 1 else "og.png"
def font(names, size):
    for n in names:
        hits = glob.glob("/usr/share/fonts/**/" + n, recursive=True)
        if hits:
            try: return ImageFont.truetype(hits[0], size)
            except Exception: pass
    return ImageFont.load_default()
serif = lambda s: font(["Fraunces*.ttf", "Fraunces-*.ttf", "PlayfairDisplay*.ttf", "DejaVuSerif-Bold.ttf"], s)
sans = lambda s: font(["NunitoSans*.ttf", "Inter*.ttf", "DejaVuSans.ttf"], s)
W, H = 1200, 630
img = Image.new("RGB", (W, H), "#fff6e6")
d = ImageDraw.Draw(img)
for y in range(H):
    t = y / H
    d.line([(0, y), (W, y)], fill=(255, int(246 - 20 * t), int(230 - 40 * t)))
glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
gd = ImageDraw.Draw(glow)
gd.ellipse([760, -160, 1360, 440], fill=(255, 196, 92, 150))
glow = glow.filter(ImageFilter.GaussianBlur(60))
img = Image.alpha_composite(img.convert("RGBA"), glow)
d = ImageDraw.Draw(img)
cx, cy, r = 960, 250, 120
import math
for i in range(12):
    a = i * math.pi / 6
    x1, y1 = cx + math.cos(a) * (r + 28), cy + math.sin(a) * (r + 28)
    x2, y2 = cx + math.cos(a) * (r + 70), cy + math.sin(a) * (r + 70)
    d.line([(x1, y1), (x2, y2)], fill="#f0a020", width=12)
d.ellipse([cx - r, cy - r, cx + r, cy + r], fill="#f5a524")
d.ellipse([cx - r + 22, cy - r + 18, cx + r - 50, cy + r - 60], fill="#ffc65a")
# hills
d.pieslice([-300, 470, 900, 1100], 180, 360, fill="#bfe0c4")
d.pieslice([500, 500, 1600, 1100], 180, 360, fill="#9fd0ab")
d.rectangle([0, 560, W, H], fill="#8cc59b")
d.text((72, 64), "GOODLIGHT", font=sans(30), fill="#b86f08")
d.text((68, 118), "Only good things", font=serif(92), fill="#2a241c")
d.text((68, 222), "happening in", font=serif(92), fill="#2a241c")
d.text((68, 326), "the world.", font=serif(92), fill="#2a241c")
d.text((72, 452), "Real, sourced good news from around the globe.", font=sans(32), fill="#5d5144")
d.rounded_rectangle([72, 512, 640, 572], radius=30, fill="#2a241c")
d.text((98, 524), "Made for poidh bounty #1627 · Base", font=sans(28), fill="#fff6e6")
img.convert("RGB").save(out, "PNG", optimize=True)
print("wrote", out)
