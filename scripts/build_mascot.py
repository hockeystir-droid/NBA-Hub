"""Turn a mascot picture YOU supply into static/mascots/{TEAM}.png, in the same hand-inked style as the player portraits.

    python -m scripts.build_mascot ~/Downloads/mascot.png                 # writes static/mascots/BOS.png
    python -m scripts.build_mascot ~/Downloads/mascot.jpg --team BOS
    python -m scripts.build_mascot pic.png --bg-tolerance 60              # plain background not fully removed? raise this
    python -m scripts.build_mascot pic.png --no-cutout                    # do not use the AI cut-out (plain backgrounds only)
    python -m scripts.build_mascot pic.png --full                         # keep the whole figure instead of head-and-chest
    python -m scripts.build_mascot pic.png --skip-filter                  # crop and resize only (art that is already drawn)
    python -m scripts.build_mascot --folder ~/Downloads/mascot_pics       # batch: every file named {ABBR}.png/.jpg (ATL.png, BOS.jpg ...)

Photos with busy backgrounds (arena, crowd, court) are cut out with an AI background remover (rembg) so only the mascot is
drawn; a transparent PNG is used as is. If rembg is not installed it falls back to removing a plain background by flood-fill.
One-time setup:  pip install rembg onnxruntime   (first run downloads a ~170 MB model, once).
Redo from the saved originals:  python -m scripts.build_mascot --folder static/mascots/raw --force Output is 512x512, transparent, chest-up like the player portraits.
The original is kept in static/mascots/raw/ so you can re-run with other settings. Replaces an existing file only
with --force (the placeholder emblem counts as existing).
"""
import argparse, re, sys
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter
from app.config import STATIC_DIR
from scripts import build_avatars as ba

SIZE = 512

def remove_plain_background(img: Image.Image, tol: int) -> Image.Image:
    """If the picture has no transparency, make the flat background transparent (flood fill from the four corners)."""
    img = img.convert("RGBA")
    if img.getchannel("A").getextrema()[0] < 250:
        return img                                   # already has a cutout
    w, h = img.size
    rgb = img.convert("RGB")
    mark = (255, 0, 255)
    for corner in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        if rgb.getpixel(corner) != mark:
            ImageDraw.floodfill(rgb, corner, mark, thresh=tol)
    bg = ImageChops.difference(rgb, Image.new("RGB", (w, h), mark)).convert("L").point(lambda v: 0 if v == 0 else 255)
    bg = bg.filter(ImageFilter.MedianFilter(5))      # drop stray specks left by JPEG noise
    img.putalpha(ImageChops.multiply(img.getchannel("A"), bg))
    return img

_SESSION = {}

def ai_cutout(img: Image.Image, model: str) -> Image.Image | None:
    """Subject cut-out with rembg. Returns None if rembg is not installed. The model session is reused across a batch."""
    try:
        from rembg import new_session, remove
    except ImportError:
        return None
    if model not in _SESSION:
        print(f"  loading cut-out model '{model}' (first time downloads ~170 MB)...")
        _SESSION[model] = new_session(model)
    out = remove(img.convert("RGB"), session=_SESSION[model]).convert("RGBA")
    out.putalpha(out.getchannel("A").point(lambda v: 255 if v > 110 else 0).filter(ImageFilter.MedianFilter(5)))   # crisp edge, no faint halo
    return out

def frame(img: Image.Image, full: bool) -> Image.Image:
    """Crop to the figure, then to a square: head-and-chest (top square) unless --full."""
    box = img.getchannel("A").point(lambda v: 255 if v > 16 else 0).getbbox()
    if not box:
        raise SystemExit("nothing left after removing the background; try a lower --bg-tolerance or a transparent PNG")
    img = img.crop(box)
    w, h = img.size
    if full or h <= w:
        s = max(w, h)
        sq = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        sq.paste(img, ((s - w) // 2, s - h if full else (s - h) // 2))   # full figure sits on the bottom edge
        return sq
    return img.crop((0, 0, w, w))                    # taller than wide: keep the top square

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image", nargs="?"); ap.add_argument("--team", default="BOS"); ap.add_argument("--folder")
    ap.add_argument("--bg-tolerance", type=int, default=40); ap.add_argument("--full", action="store_true")
    ap.add_argument("--skip-filter", action="store_true"); ap.add_argument("--no-cutout", action="store_true"); ap.add_argument("--model", default="u2net"); ap.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    if args.folder:
        folder = Path(args.folder).expanduser()
        files = sorted(f for f in folder.iterdir() if f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp") and re.fullmatch(r"[A-Za-z]{2,3}", f.stem))
        if not files:
            print(f"no files named like ATL.png / BOS.jpg in {folder}"); return 1
        bad = 0
        for f in files:
            sub = [str(f), "--team", f.stem, "--bg-tolerance", str(args.bg_tolerance)] + (["--full"] if args.full else []) + (["--skip-filter"] if args.skip_filter else []) + (["--no-cutout"] if args.no_cutout else []) + ["--model", args.model] + (["--force"] if args.force else [])
            try:
                bad += main(sub) != 0
            except SystemExit as e:
                print(f"{f.name}: {e}"); bad += 1
        print(f"\n{len(files) - bad} done, {bad} skipped or failed")
        return 0
    if not args.image:
        ap.error("give an image file, or --folder DIR")
    team = args.team.upper()
    src, out = Path(args.image).expanduser(), STATIC_DIR / "mascots" / f"{team}.png"
    if not src.is_file():
        print(f"cannot find {src}"); return 1
    if out.exists() and out.stat().st_size and not args.force:
        print(f"{out} already exists; add --force to replace it"); return 1
    raw = STATIC_DIR / "mascots" / "raw" / f"{team}{src.suffix.lower() or '.png'}"
    raw.parent.mkdir(parents=True, exist_ok=True)
    raw.write_bytes(src.read_bytes())
    pic = Image.open(src).convert("RGBA")
    if pic.getchannel("A").getextrema()[0] >= 250 and not args.no_cutout:     # a flat photo: find the mascot itself
        cut = ai_cutout(pic, args.model)
        if cut is None:
            print("  rembg is not installed, so only a plain background can be removed. Run: pip install rembg onnxruntime")
        else:
            pic = cut
    img = frame(remove_plain_background(pic, args.bg_tolerance), args.full)
    if args.skip_filter:
        img = img.resize((SIZE, SIZE), Image.LANCZOS)
    else:
        ba.OUT, ba.WORK = SIZE, SIZE * 2              # same look as the players, at mascot resolution
        img = ba.stylize(img)
    img.save(out, format="PNG", optimize=True)
    print(f"wrote {out}  (original kept at {raw})")
    return 0

if __name__ == "__main__":
    sys.exit(main())
