"""Draws an original shamrock-and-basketball emblem to use as static/mascots/BOS.png (512x512, transparent).
Run: python -m scripts.make_mascot_emblem [--force]   Replace the file with your own art any time."""
import math, sys
from pathlib import Path
from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / "static" / "mascots" / "BOS.png"
S, N = 4, 512                      # draw at 4x, then shrink for smooth edges
GREEN, DARK, GOLD, WHITE, ORANGE, INK = (0, 122, 51), (0, 78, 32), (186, 150, 83), (255, 255, 255), (232, 120, 36), (30, 24, 20)

def heart(d, cx, cy, r, ang, fill, outline=None, w=0):
    """A heart = two circles + a triangle, rotated by ang so the point faces the centre."""
    pts = []
    for dx in (-r * .5, r * .5):
        pts.append((dx, -r * .25, r * .55))
    def rot(x, y):
        c, s = math.cos(ang), math.sin(ang)
        return (cx + x * c - y * s) * S, (cy + x * s + y * c) * S
    for dx, dy, rr in pts:
        x, y = rot(dx, dy)
        d.ellipse([x - rr * S, y - rr * S, x + rr * S, y + rr * S], fill=fill, outline=outline, width=w)
    tri = [rot(-r * 1.02, -r * .08), rot(r * 1.02, -r * .08), rot(0, r * 1.05)]
    d.polygon(tri, fill=fill)

def main(force=False):
    if OUT.exists() and not force:
        print(f"{OUT} exists - pass --force to replace it"); return
    im = Image.new("RGBA", (N * S, N * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    k = lambda v: int(v * S)
    # basketball
    bx, by, br = 256, 340, 150
    d.ellipse([k(bx - br), k(by - br), k(bx + br), k(by + br)], fill=ORANGE, outline=INK, width=k(7))
    d.line([k(bx - br), k(by), k(bx + br), k(by)], fill=INK, width=k(6))
    d.line([k(bx), k(by - br), k(bx), k(by + br)], fill=INK, width=k(6))
    # shamrock: three hearts around a centre, curved stem, on a gold-ringed green disc
    cx, cy = 256, 190
    d.ellipse([k(cx - 140), k(cy - 140), k(cx + 140), k(cy + 140)], fill=WHITE, outline=GOLD, width=k(10))
    d.line([k(cx), k(cy + 30), k(cx - 12), k(cy + 92), k(cx + 14), k(cy + 128)], fill=DARK, width=k(16), joint="curve")
    for a in (0, 2 * math.pi / 3, 4 * math.pi / 3):
        hx, hy = cx + math.sin(a) * 58, cy - math.cos(a) * 58 - 4
        heart(d, hx, hy, 54, a, DARK)
        heart(d, hx, hy, 47, a, GREEN)
    im.resize((N, N), Image.LANCZOS).save(OUT)
    print("wrote", OUT)

if __name__ == "__main__":
    main("--force" in sys.argv)
