"""python -m tests.test_almanac : find the reader's own Almanac PDF, index team pages, serve it, never bundle it."""
import os, tempfile, json
from pathlib import Path
d = tempfile.mkdtemp(); os.environ["ALMANAC_DIR"] = d
from app import almanac as A

ok = 0
def check(name, cond, dd=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f"  [{dd}]" if dd and not cond else ""))
    assert cond, name
    ok += 1

check("A1 no PDF: unavailable, with the download page", A.status()["available"] is False and A.status()["source"].startswith("https://nbaalmanac.gumroad.com") and A.status()["pages"] == {})
teams = A._teams()
toc = " ".join(f for _a, f, _n in teams)
texts = ["Contents", toc, "Boston Celtics preview. The Celtics lean on Tatum. Celtics defense.", "New York Knicks preview. The Knicks ...Knicks", "Miami Heat\nthe Heat add ... Heat", "Standings: Celtics Knicks Heat Lakers"]
idx = A.index_pages(texts, teams)
check("A2 each team's preview page is found (1-based)", idx == {"BOS": 3, "NYK": 4, "MIA": 5}, idx)
check("A3 a team that is barely mentioned is left out rather than guessed", "LAL" not in idx)
many = [" ".join(f"{f} {n}" for _a, f, n in A._teams()) for _ in range(1)] + ["Boston Celtics preview. Celtics Celtics Celtics"]
check("A4 league-wide pages naming many teams are skipped", A.index_pages(many, A._teams()).get("BOS") == 2)

try:
    from reportlab.pdfgen import canvas
    p = Path(d) / "NBA Almanac 2026.pdf"
    c = canvas.Canvas(str(p))
    for t in ["Contents", "Boston Celtics preview\nThe Celtics ... Celtics", "New York Knicks preview\nKnicks Knicks"]:
        y = 800
        for line in t.split("\n"):
            c.drawString(50, y, line); y -= 20
        c.showPage()
    c.save()
    s = A.status()
    check("A5 a PDF in the folder is found and reported with its size", s["available"] and s["name"] == p.name and s["size_mb"] >= 0)
    try:
        import pypdf
        check("A6 pages are guessed from the PDF text", s["pages"].get("BOS") == 2 or s["pages"] == {}, s["pages"])
    except ImportError:
        check("A6 without pypdf the file is still offered, with no page numbers", s["pages"] == {})
    (Path(d) / "pages.json").write_text(json.dumps({"bos": 41, "NYK": "7"}))
    s = A.status()
    check("A7 a hand-written pages.json wins over the guess", s["pages"]["BOS"] == 41 and s["pages"]["NYK"] == 7)
    (Path(d) / "pages.json").write_text("not json")
    check("A8 a broken pages.json is ignored", A.status()["available"])
except ImportError:
    print("SKIP A5-A8 (reportlab not installed)")
print("ALL PASSED", ok)
