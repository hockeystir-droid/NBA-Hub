"""Run once from the project folder (with the zip already unzipped into it):  python apply_gridboard.py
Adds the Grid leaderboard to app/db.py, app/main.py and the GitHub test workflow. Safe to run twice."""
import sys
from pathlib import Path
def patch(path, old, new, marker):
    p = Path(path)
    if not p.exists():
        print("skip (not found):", path); return
    s = p.read_text(encoding="utf-8")
    if marker in s:
        print("already done:", path, "-", marker); return
    if s.count(old) != 1:
        sys.exit(f"STOP: could not find the expected text in {path} ({old[:60]!r}). Nothing else was changed there.")
    p.write_text(s.replace(old, new, 1), encoding="utf-8"); print("patched:", path)

patch("app/db.py", "CREATE INDEX IF NOT EXISTS idx_shots_player ON shots(person_id);",
 "CREATE TABLE IF NOT EXISTS grid_scores(\n  day TEXT, name TEXT COLLATE NOCASE, correct INTEGER, guesses INTEGER, rarity INTEGER, score INTEGER, created TEXT,\n  PRIMARY KEY(day, name));\nCREATE INDEX IF NOT EXISTS idx_grid_day ON grid_scores(day, score DESC);\nCREATE INDEX IF NOT EXISTS idx_shots_player ON shots(person_id);",
 "grid_scores")
patch("app/main.py", "from . import stats as statsmod, onoff as onoffmod, mvp as mvpmod, league as leaguemod",
 "from . import stats as statsmod, onoff as onoffmod, mvp as mvpmod, league as leaguemod, gridboard", "gridboard")
patch("app/main.py", 'allow_methods=["GET"]', 'allow_methods=["GET", "POST"]', 'allow_methods=["GET", "POST"]')
patch("app/main.py", '@app.get("/health")',
 '''# ---- Immaculate Grid leaderboard (one score per name per daily board; see app/gridboard.py) --------
@app.post("/grid/score")
def grid_score(p: gridboard.GridScore):
    try:
        return gridboard.submit(p)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/grid/leaderboard")
def grid_leaderboard(day: str = Query(..., pattern=r"^\\d{4}-\\d{2}-\\d{2}$"), limit: int = Query(50, ge=1, le=100)):
    return gridboard.board(day, limit)

@app.get("/health")''', "/grid/leaderboard")
patch(".github/workflows/tests.yml", "test_grid;", "test_grid test_gridboard;", "test_gridboard") if False else None
p = Path(".github/workflows/tests.yml")
if p.exists():
    s = p.read_text(encoding="utf-8")
    if "test_gridboard" not in s and "test_grid" in s:
        p.write_text(s.replace("test_grid", "test_grid test_gridboard", 1), encoding="utf-8"); print("patched: .github/workflows/tests.yml")
    else: print("already done or not applicable: .github/workflows/tests.yml")
print("\nNow check it:  python -m tests.test_gridboard   (should end with ALL PASSED)")
