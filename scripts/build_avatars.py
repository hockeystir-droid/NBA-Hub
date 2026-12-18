"""Build player avatars: static/avatars/{person_id}.png (256x256, transparent, chest-up).

    python -m scripts.build_avatars                    # players on TRACKED_TEAMS (from the database)
    python -m scripts.build_avatars --team BOS,MIA     # players of these teams
    python -m scripts.build_avatars --all              # every player in the database
    python -m scripts.build_avatars --league           # every NBA player this season (needs the NBA site; the Mac server does this on demand anyway)
    python -m scripts.build_avatars --ids 1628369,1627759
    python -m scripts.build_avatars --skip-filter      # crop + resize only (for portraits you illustrated yourself)
    python -m scripts.build_avatars --force            # rebuild avatars that already exist

For each player it downloads the official transparent headshot to static/avatars/raw/{id}.png (kept, so a rebuild
needs no network), then writes the stylized portrait: flat cel-shaded color, ink outlines and light cross-hatching in
the shadows, with an ink contour around the figure. Existing avatars are never overwritten unless --force, so
hand-made portraits dropped straight into static/avatars/ are safe. Run on a normal home connection.
"""
import argparse, sys, time
from pathlib import Path
import httpx
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps
from app.config import STATIC_DIR, TRACKED_TEAMS
from app.db import conn

HEADSHOT_URL = "https://cdn.nba.com/headshots/nba/latest/1040x760/{person_id}.png"
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:130.0) Firefox/130.0", "Referer": "https://www.nba.com/"}
OUT = 256
WORK = 512            # stylize at 2x, then shrink: keeps the ink lines crisp
INK = (22, 24, 28)
# Tuning knobs for the look (tuned on a synthetic cutout; adjust after seeing real headshots):
SMOOTH = 2.2          # blur radius before color reduction: higher = flatter, fewer details
PALETTE = 11          # number of flat tones
EDGE_T = 18           # sensitivity of ink lines between tone shapes (lower = more lines)
DETAIL_T = 30         # sensitivity of fine features (eyes, brows, trim)
SHADOW_T = 16         # how much darker than its surroundings a spot must be to get hatched

def crop_square(img: Image.Image) -> Image.Image:
    """Chest-up square: full height, centered horizontally (NBA headshots are 1040x760 with the player centered)."""
    w, h = img.size
    s = min(w, h)
    left = (w - s) // 2
    return img.crop((left, 0, left + s, s))

def _hatch(size: int, step: int = 8) -> Image.Image:
    """Diagonal line pattern (white lines on black) used as cross-hatching in shadow areas."""
    m = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(m)
    for k in range(-size, size * 2, step):
        d.line([(k, 0), (k - size, size)], fill=255, width=2)
    return m

def stylize(img: Image.Image) -> Image.Image:
    """Photo cutout -> hand-inked sports-editorial look. Keeps the transparent background."""
    img = img.convert("RGBA").resize((WORK, WORK), Image.LANCZOS)
    alpha = img.getchannel("A")
    rgb = img.convert("RGB")

    # 1. cel shading: blur away grain, reduce to a small adaptive palette, then let each neighbourhood vote
    #    for one tone (ModeFilter) so boundaries are clean shapes instead of speckle
    soft = rgb.filter(ImageFilter.GaussianBlur(SMOOTH))
    flat = soft.quantize(colors=PALETTE, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB").filter(ImageFilter.ModeFilter(7))
    flat = ImageEnhance.Color(flat).enhance(1.15)
    flat = ImageEnhance.Contrast(flat).enhance(1.08)
    gray = ImageOps.grayscale(flat)

    # 2. ink lines: boundaries between tone shapes, plus strong features of the original (eyes, brows, jersey trim)
    shapes = gray.filter(ImageFilter.FIND_EDGES).point(lambda v: 255 if v > EDGE_T else 0)
    detail = ImageOps.grayscale(rgb.filter(ImageFilter.GaussianBlur(1.6))).filter(ImageFilter.FIND_EDGES).point(lambda v: 255 if v > DETAIL_T else 0)
    lines = ImageChops.lighter(shapes, detail).filter(ImageFilter.MedianFilter(3)).filter(ImageFilter.MaxFilter(3))

    # 3. light cross-hatching, only where a spot is clearly darker than its surroundings (folds, under the chin),
    #    drawn as a darker shade of the local color rather than black
    local = gray.filter(ImageFilter.GaussianBlur(22))
    shadow = ImageChops.subtract(local, gray).point(lambda v: 255 if v > SHADOW_T else 0).filter(ImageFilter.MinFilter(5))
    hatch = ImageChops.multiply(shadow, _hatch(WORK))
    shaded = Image.composite(ImageEnhance.Brightness(flat).enhance(0.5), flat, hatch)

    out = Image.composite(Image.new("RGB", (WORK, WORK), INK), shaded, lines)

    # 4. bold outer contour: grow the silhouette and paint the new rim in ink
    grown = alpha.filter(ImageFilter.MaxFilter(9))
    rim = ImageChops.subtract(grown, alpha)
    out = Image.composite(Image.new("RGB", (WORK, WORK), INK), out, rim)
    final = out.convert("RGBA")
    final.putalpha(grown)                      # nothing is painted outside the figure + rim
    return final.resize((OUT, OUT), Image.LANCZOS)

def render_avatar(raw_path: Path, out_path: Path, skip_filter: bool = False) -> None:
    img = crop_square(Image.open(raw_path).convert("RGBA"))
    img = img.resize((OUT, OUT), Image.LANCZOS) if skip_filter else stylize(img)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(".png.tmp")
    img.save(tmp, format="PNG", optimize=True)
    tmp.replace(out_path)

def download_headshot(client: httpx.Client, person_id: int, raw_path: Path) -> str:
    """'saved', 'exists', or why there is no headshot (e.g. 'HTTP 404' for a player the NBA has no photo for)."""
    if raw_path.exists():
        return "exists"
    r = client.get(HEADSHOT_URL.format(person_id=person_id))
    if r.status_code != 200 or not r.headers.get("content-type", "").startswith("image/"):
        return f"HTTP {r.status_code}" if r.status_code != 200 else "not an image"
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    raw_path.write_bytes(r.content)
    return "saved"

def player_ids(args) -> list[int]:
    if args.ids:
        return [int(x) for x in args.ids.split(",") if x.strip()]
    if args.league:
        from app import leagueavg
        from app.config import current_season
        return sorted({int(r["id"]) for r in leagueavg.rows(current_season()) if r.get("id")})
    with conn() as c:
        if args.all:
            rows = c.execute("SELECT person_id FROM players").fetchall()
        else:
            teams = [t.strip().upper() for t in args.team.split(",")] if args.team else TRACKED_TEAMS
            rows = c.execute(f"SELECT person_id FROM players WHERE team IN ({','.join('?' * len(teams))})", teams).fetchall()
    return sorted({r[0] for r in rows})

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ids"); ap.add_argument("--team"); ap.add_argument("--all", action="store_true"); ap.add_argument("--league", action="store_true")
    ap.add_argument("--skip-filter", action="store_true", help="crop and resize only, no stylizing")
    ap.add_argument("--force", action="store_true"); ap.add_argument("--delay", type=float, default=0.4)
    args = ap.parse_args(argv)
    avatars, raw = STATIC_DIR / "avatars", STATIC_DIR / "avatars" / "raw"
    ids = player_ids(args)
    if not ids:
        print("no players found; run the backend once so the roster is loaded, or pass --ids"); return 1
    built = skipped = missing = 0
    with httpx.Client(headers=HEADERS, timeout=30, follow_redirects=True) as client:
        for pid in ids:
            out_path, raw_path = avatars / f"{pid}.png", raw / f"{pid}.png"
            if out_path.exists() and not args.force:
                skipped += 1; continue
            try:
                got = download_headshot(client, pid, raw_path)
            except httpx.HTTPError as e:
                got = f"network error: {e!r}"
            if got not in ("saved", "exists"):
                print(f"{pid}: no headshot ({got})"); missing += 1; continue
            try:
                render_avatar(raw_path, out_path, args.skip_filter)
            except Exception as e:  # a corrupt download should not stop the batch
                print(f"{pid}: could not render ({e!r})"); missing += 1; continue
            built += 1
            if got == "saved":
                time.sleep(args.delay)
    print(f"\nbuilt {built}, already there {skipped}, no headshot/failed {missing}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
