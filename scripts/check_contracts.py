"""Check that the Contracts tab can read Basketball-Reference from this computer.

    python -m scripts.check_contracts            # Boston
    python -m scripts.check_contracts MIA

Fetches one page, prints what was understood (or why not), and stores nothing."""
import sys
from app import contracts as C

team = (sys.argv[1] if len(sys.argv) > 1 else "BOS").upper()
d, err = C._fetch(team)
if not d:
    print(f"{team}: no data - {err}"); raise SystemExit(1)
print(f"{team}: {len(d['players'])} players, seasons {', '.join(d['seasons'])}")
for p in d["players"][:5]:
    print("  ", p["name"], p["age"], [f"${v/1e6:.1f}M" if v else "-" for v in p["salaries"]], p["options"])
print("totals:", [f"${v/1e6:.1f}M" for v in d["totals"]])
