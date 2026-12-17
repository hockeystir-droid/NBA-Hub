"""Generate mascot art. Today: one team at a time, for tuning the style.

    python -m mascot_art.generate --team BOS --dry-run     # print the prompt, spend nothing
    python -m mascot_art.generate --team BOS               # one image -> output/mascots/BOS.png
    python -m mascot_art.generate --team BOS --quality low # cheaper draft while you tweak style.json
    python -m mascot_art.generate --team BOS --transparent # cut-out version (for the site's round medallion)
    python -m mascot_art.generate --list

Existing files are never overwritten unless --force; with --keep-old the previous version is moved to BOS.prev.png.
Every call is also logged to output/mascots/log.jsonl (team, model, quality, prompt) so a good result can be reproduced.
"""
import argparse, json, sys, time
from pathlib import Path
from . import image_client
from .prompt_builder import build_prompt, load_style, load_teams

OUT_DIR = Path("output/mascots")

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--team", help="three-letter abbreviation, e.g. BOS")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="print the prompt and the settings; no API call")
    ap.add_argument("--quality", choices=["low", "medium", "high", "auto"])
    ap.add_argument("--transparent", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--keep-old", action="store_true", help="with --force: move the existing image to {ABBR}.prev.png first")
    ap.add_argument("--out", default=str(OUT_DIR))
    a = ap.parse_args(argv)
    teams, style = load_teams(), load_style()
    if a.list:
        for k, t in teams.items():
            print(f'{k}  {t["city"]} {t["team"]:<13} {t["character"]}')
        return 0
    if not a.team:
        ap.error("pass --team BOS (or --list). The 30-team batch runner comes after the style is approved.")
    abbr = a.team.upper()
    if abbr not in teams:
        print(f"unknown team {abbr}; known: {' '.join(teams)}"); return 1
    prompt = build_prompt(teams[abbr], style, a.transparent)
    quality = a.quality or style["quality"]
    out = Path(a.out) / f"{abbr}.png"
    print(f'{abbr}: {teams[abbr]["character"]}  |  model {style["model"]}, {style["size"]}, quality {quality}' + (", transparent" if a.transparent else ""))
    if a.dry_run:
        print("\n" + prompt); print(f"\n(dry run; would write {out})"); return 0
    if out.exists() and not a.force:
        print(f"{out} already exists; add --force to regenerate"); return 1
    image_client.load_env()
    t0 = time.time()
    try:
        png = image_client.generate(prompt, style, quality, a.transparent)
    except image_client.GenerationError as e:
        print(f"failed: {e}"); return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists() and a.keep_old:
        out.replace(out.with_suffix(".prev.png"))
    tmp = out.with_suffix(".png.tmp"); tmp.write_bytes(png); tmp.replace(out)
    with open(out.parent / "log.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"team": abbr, "model": style["model"], "size": style["size"], "quality": quality, "transparent": a.transparent,
                            "seconds": round(time.time() - t0, 1), "prompt": prompt}) + "\n")
    print(f"wrote {out} ({len(png) // 1024} KB, {time.time() - t0:.0f}s)")
    return 0

if __name__ == "__main__":
    sys.exit(main())
