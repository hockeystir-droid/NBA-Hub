"""Ten more chart videos: team race, shot growth, win probability, lineup net bar race, minutes share, zone morph, scoring ladder,
box-score tape, shot migration and ridgeline. Same plumbing as vidcharts (matplotlib frames piped to ffmpeg)."""
import math, re
from datetime import datetime

import numpy as np
from matplotlib.patches import Rectangle, FancyBboxPatch

from .vidcharts import (VideoError, W, H, FPS, BG, PANEL, FG, MUTE, GRID, GREEN, GOLD, PALETTE, _fig, _title, _credit, _smooth, encode,
                        draw_court, _elapsed, pick_game, load_momentum, load_race, short_season)

KINDS2 = {"h2hrace": "Team vs team race", "shotgrowth": "Shot chart growth", "winprob": "Win probability wave", "netbar": "Lineup net-rating race",
          "minshare": "Minutes share", "zonemorph": "Shot zone morph", "ladder": "Scoring ladder", "boxtape": "Box-score tape",
          "migration": "Shot migration", "ridgeline": "Scoring ridgeline"}
DB_KINDS2 = ("h2hrace", "shotgrowth", "winprob", "netbar", "minshare", "zonemorph", "boxtape", "migration", "ridgeline")
ZONE8 = ["Rim", "Paint", "Mid L", "Mid C", "Mid R", "Corner 3", "Wing 3", "Top 3"]


def _secs(secs, hold=2):
    main = int(FPS * secs)
    return main, main + int(FPS * hold)

def _axes(fig, rect=(.07, .11, .88, .74)):
    ax = fig.add_axes(rect)
    ax.set_facecolor(PANEL)
    for s in ax.spines.values():
        s.set_color(GRID)
    ax.tick_params(colors=MUTE, labelsize=11)
    ax.grid(color=GRID, lw=.7, alpha=.8)
    ax.set_axisbelow(True)
    return ax

def _season_of(game_id):
    try:
        y = 2000 + int(str(game_id)[3:5])
        return f"{y}-{(y + 1) % 100:02d}"
    except ValueError:
        return "?"

def _mins(txt):
    """Minutes played as a number from 'PT32M10.00S', '32:10' or '32'."""
    if txt is None:
        return 0.0
    t = str(txt)
    m = re.match(r"PT(\d+)M([\d.]+)S", t)
    if m:
        return int(m.group(1)) + float(m.group(2)) / 60
    m = re.match(r"(\d+):(\d+)", t)
    if m:
        return int(m.group(1)) + int(m.group(2)) / 60
    try:
        return float(t)
    except ValueError:
        return 0.0

def _day(d):
    try:
        return datetime.fromisoformat(str(d).replace("Z", "+00:00"))
    except ValueError:
        return None

def zone8(x, y, three):
    if x is None or y is None:
        return None
    if math.hypot(x, y) <= 40:
        return 0
    if three:
        if y < 90 and abs(x) > 200:
            return 5
        return 7 if abs(x) <= 80 else 6
    if abs(x) <= 80 and y < 190:
        return 1
    return 2 if x < -80 else 4 if x > 80 else 3

def _groups(rows):
    """rows: (date, season, payload). One group per season when two or more seasons are stored, otherwise one per month."""
    seasons = sorted({r[1] for r in rows})
    out = {}
    for d, s, p in rows:
        if len(seasons) > 1:
            k = s
        else:
            dt = _day(d)
            k = dt.strftime("%b %Y") if dt else "?"
        out.setdefault(k, []).append(p)
    return out


# ============================ 1. team vs team race ============================
def load_h2h(c, a, b, sql, args):
    if a == b:
        raise VideoError("pick two different teams")
    res = {}
    for t in (a, b):
        net, w, n, k = [], [], 0, 0
        for h, aw, hs, as_ in c.execute(f"SELECT home,away,home_score,away_score FROM games g WHERE status=3 AND home_score IS NOT NULL AND (home=? OR away=?) AND {sql} ORDER BY start_utc, game_id", (t, t, *args)):
            me, op = (hs, as_) if h == t else (as_, hs)
            n += me - op
            k += 1 if me > op else 0
            net.append(n); w.append(k)
        res[t] = {"net": net, "w": w}
    if min(len(res[a]["net"]), len(res[b]["net"])) < 2:
        raise VideoError("each team needs at least two finished games in that choice")
    return {"a": a, "b": b, "A": res[a], "B": res[b], "title": f"{a} vs {b}: season race"}

def h2hrace(data, path, progress=None, secs=18):
    A, B = data["A"], data["B"]
    G = max(len(A["net"]), len(B["net"]))
    ymax = max(10, max(abs(v) for v in A["net"] + B["net"]) * 1.15)
    total, full = _secs(secs)
    fig = _fig(); ax = _axes(fig, (.07, .11, .70, .75)); side = fig.add_axes([.8, .11, .17, .75]); side.axis("off")
    _title(fig, data["title"], "Cumulative point differential, game by game. Higher is better."); _credit(fig)
    def draw(i):
        ax.clear(); ax.set_facecolor(PANEL); ax.grid(color=GRID, lw=.7, alpha=.8); ax.set_xlim(0, G); ax.set_ylim(-ymax, ymax); ax.tick_params(colors=MUTE, labelsize=11)
        for s in ax.spines.values(): s.set_color(GRID)
        ax.axhline(0, color=MUTE, lw=1.2); ax.set_xlabel("Games played", color=MUTE)
        f = _smooth(min(1, i / total)) * G
        side.clear(); side.axis("off")
        for j, (t, S, col) in enumerate(((data["a"], A, GREEN), (data["b"], B, GOLD))):
            n = len(S["net"]); k = min(n, f)
            xs = list(range(1, int(k) + 1)); ys = S["net"][:int(k)]
            if k >= 1 and int(k) < n:
                fr = k - int(k); ys = ys + [ys[-1] + (S["net"][int(k)] - ys[-1]) * fr]; xs = xs + [k]
            if xs:
                ax.plot([0] + xs, [0] + ys, color=col, lw=3.4); ax.scatter([xs[-1]], [ys[-1]], s=110, color=col, zorder=5, edgecolor="white")
                ax.text(xs[-1] + G * .01, ys[-1], t, color=col, fontsize=15, fontweight="bold", va="center")
            g = max(1, min(n, int(round(k)))) if k >= 1 else 0
            side.text(0, .9 - j * .32, t, color=col, fontsize=22, fontweight="bold", va="top")
            side.text(0, .82 - j * .32, f"{S['w'][g-1] if g else 0}-{max(0, g - (S['w'][g-1] if g else 0))}" , color=FG, fontsize=20, va="top")
            side.text(0, .74 - j * .32, f"{(S['net'][g-1] if g else 0):+d} net points", color=MUTE, fontsize=13, va="top")
        side.text(0, .22, f"Game {int(round(f))}", color=FG, fontsize=18, va="top")
    encode(fig, full, draw, path, progress=progress)


# ============================ 2. shot chart growth ============================
def load_growth(c, pid, sql, args):
    rows = c.execute(f"SELECT s.x,s.y,s.made,s.player,s.game_id FROM shots s JOIN games g ON g.game_id=s.game_id WHERE s.person_id=? AND g.status=3 AND {sql.replace('game_id','s.game_id')} ORDER BY g.start_utc, s.game_id, s.action_number", (int(pid), *args)).fetchall()
    shots = [(r[0], r[1], int(r[2]), _season_of(r[4])) for r in rows if r[0] is not None]
    if len(shots) < 20:
        raise VideoError("Not enough stored shots for that player. Try \"All stored seasons\".")
    name = next((r[3] for r in rows if r[3]), "Player")
    return {"name": name, "shots": [list(s[:3]) for s in shots], "seasons": [s[3] for s in shots]}

def shotgrowth(data, path, progress=None, secs=None):
    shots = data["shots"]; N = len(shots); seas = data["seasons"]
    order = list(dict.fromkeys(seas))
    secs = secs or max(12, min(26, 6 + 3 * len(order)))
    total, full = _secs(secs)
    X = np.array([s[0] for s in shots], float); Y = np.array([s[1] for s in shots], float); M = np.array([s[2] for s in shots], int)
    sidx = np.array([order.index(s) for s in seas])
    fig = _fig(); ax = fig.add_axes([.04, .04, .56, .80]); side = fig.add_axes([.64, .1, .32, .78]); side.axis("off")
    _title(fig, f"{data['name']}: shot chart growth", "Every stored shot, season by season. Green = made, red = missed."); _credit(fig)
    def draw(i):
        k = int(N * _smooth(min(1, i / total)))
        ax.clear(); ax.set_facecolor(PANEL); ax.set_xlim(-255, 255); ax.set_ylim(-57, 422); ax.set_aspect("equal"); ax.axis("off"); draw_court(ax)
        mk, ms = np.zeros(N, bool), np.zeros(N, bool); mk[:k] = M[:k] == 1; ms[:k] = M[:k] == 0
        if ms.any(): ax.scatter(X[ms], Y[ms], s=10, color="#ff5d6c", alpha=.28, linewidths=0, zorder=2)
        if mk.any(): ax.scatter(X[mk], Y[mk], s=13, color=GREEN, alpha=.6, linewidths=0, zorder=3)
        side.clear(); side.axis("off")
        cur = order[sidx[k - 1]] if k else order[0]
        side.text(0, .96, cur, color=GOLD, fontsize=34, fontweight="bold", va="top")
        side.text(0, .84, f"{int(M[:k].sum()):,} of {k:,} made  ({100 * M[:k].mean():.1f}% FG)" if k else "", color=FG, fontsize=14, va="top")
        y0 = .70
        for j, s in enumerate(order):
            sel = np.where(sidx == j)[0]; done = sel[sel < k]
            if not len(done): continue
            fg = M[done].mean() * 100
            side.add_patch(Rectangle((0, y0 - j * .075 - .03), .85 * fg / 70, .045, color=GREEN if s == cur else "#2a6a49", lw=0))
            side.text(.0, y0 - j * .075 + .02, f"{s}  {fg:.1f}%", color=FG, fontsize=11, va="bottom")
    encode(fig, full, draw, path, progress=progress)


# ============================ 3. win probability wave ============================
def _phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))

def load_winprob(c, team, game_id):
    d = load_momentum(c, team, game_id)
    pts, L = d["points"], d["length"]
    ts = list(range(0, L + 1, 15)); wp, mg, sa, sb = [], [], [], []
    j = 0
    for t in ts:
        while j + 1 < len(pts) and pts[j + 1][0] <= t: j += 1
        _, m, a, b = pts[j]
        rem = max(0, L - t); sig = max(1.3, 12.0 * math.sqrt(rem / 2880.0))
        wp.append(_phi(m / sig) if rem > 0 else (1.0 if m > 0 else 0.0 if m < 0 else .5))
        mg.append(m); sa.append(a); sb.append(b)
    return {"title": d["title"].replace("Momentum wave", "Win probability"), "us": d["us"], "them": d["them"], "t": ts, "wp": wp, "margin": mg, "a": sa, "b": sb, "length": L}

def winprob(data, path, progress=None, secs=20):
    t = np.array(data["t"], float); wp = np.array(data["wp"]) * 100; L = data["length"]
    total, full = _secs(secs)
    fig = _fig(); ax = _axes(fig, (.07, .11, .70, .75)); side = fig.add_axes([.8, .11, .17, .75]); side.axis("off")
    _title(fig, data["title"], "Chance of winning, by time. A simple model from score and time left."); _credit(fig)
    def draw(i):
        ax.clear(); ax.set_facecolor(PANEL); ax.set_xlim(0, L); ax.set_ylim(0, 100); ax.grid(color=GRID, lw=.7, alpha=.8); ax.tick_params(colors=MUTE, labelsize=11)
        for s in ax.spines.values(): s.set_color(GRID)
        ax.set_xticks([720 * q for q in range(5)] + ([L] if L > 2880 else [])); ax.set_xticklabels([f"Q{q+1}" for q in range(4)] + ["End"] + (["OT"] if L > 2880 else []))
        ax.axhline(50, color=MUTE, lw=1.2); ax.set_ylabel(f"{data['us']} win chance (%)", color=MUTE)
        k = max(1, int(len(t) * _smooth(min(1, i / total))))
        ax.fill_between(t[:k], 50, wp[:k], where=wp[:k] >= 50, color=GREEN, alpha=.35, interpolate=True)
        ax.fill_between(t[:k], 50, wp[:k], where=wp[:k] < 50, color="#ff6b6b", alpha=.35, interpolate=True)
        ax.plot(t[:k], wp[:k], color=FG, lw=2.6); ax.scatter([t[k - 1]], [wp[k - 1]], s=100, color=GOLD, zorder=5, edgecolor="white")
        side.clear(); side.axis("off")
        side.text(0, .95, f"{data['us']}  {data['a'][k-1]}", color=GREEN, fontsize=20, fontweight="bold", va="top")
        side.text(0, .86, f"{data['them']}  {data['b'][k-1]}", color="#ff8d8d", fontsize=20, fontweight="bold", va="top")
        side.text(0, .70, f"{wp[k-1]:.0f}%", color=FG, fontsize=44, fontweight="bold", va="top")
        side.text(0, .56, "win chance", color=MUTE, fontsize=13, va="top")
        side.text(0, .45, f"Biggest swing so far: {np.abs(np.diff(wp[:k])).max() if k > 1 else 0:.0f} pts / 15 s", color=MUTE, fontsize=10.5, va="top")
    encode(fig, full, draw, path, progress=progress)


# ============================ 4. lineup net-rating bar race ============================
def load_netbar(c, team, sql, args, top=8):
    games = [r[0] for r in c.execute(f"SELECT game_id FROM games g WHERE status=3 AND (home=? OR away=?) AND {sql} ORDER BY start_utc, game_id", (team, team, *args))]
    names = {}
    for pid, nm in c.execute(f"SELECT person_id,player FROM player_games WHERE team=? AND game_id IN (SELECT game_id FROM games g WHERE status=3 AND {sql})", (team, *args)):
        names[pid] = (nm or str(pid)).split()[-1]
    per, tot = [], {}
    for g in games:
        d = {}
        for pf, pa, lu, secs in c.execute("SELECT pf,pa,lineup,secs FROM stints WHERE game_id=? AND team=?", (g, team)):
            ids = sorted(int(x) for x in str(lu).split("-") if x.isdigit())
            if len(ids) != 5: continue
            k = "-".join(map(str, ids)); a = d.setdefault(k, [0, 0]); a[0] += (pf or 0) - (pa or 0); a[1] += secs or 0
        if d: per.append(d)
        for k, (n, s) in d.items(): tot[k] = tot.get(k, [0, 0]); tot[k][0] += n; tot[k][1] += s
    if len(per) < 2:
        raise VideoError("need at least two games with stored lineup data")
    best = sorted((k for k in tot if tot[k][1] >= 180), key=lambda k: -abs(tot[k][0]))[:top] or sorted(tot, key=lambda k: -abs(tot[k][0]))[:top]
    frames, run = [], {k: 0 for k in best}
    for d in per:
        for k in best: run[k] += d.get(k, [0, 0])[0]
        frames.append([run[k] for k in best])
    lab = [" · ".join(names.get(int(x), x) for x in k.split("-")) for k in best]
    return {"team": team, "labels": lab, "frames": frames, "title": f"{team}: lineup plus-minus race"}

def netbar(data, path, progress=None, secs=20):
    F = np.array(data["frames"], float); G, n = F.shape
    lim = max(10, np.abs(F).max() * 1.15)
    total, full = _secs(secs)
    fig = _fig(); ax = fig.add_axes([.30, .10, .66, .76]); _title(fig, data["title"], "Cumulative points scored minus allowed with each five-man lineup on the floor, game by game."); _credit(fig)
    def draw(i):
        f = _smooth(min(1, i / total)) * (G - 1); a = int(f); b = min(G - 1, a + 1); v = F[a] + (F[b] - F[a]) * (f - a)
        ax.clear(); ax.set_facecolor(PANEL); ax.set_xlim(-lim, lim); ax.set_ylim(-.6, n - .4); ax.invert_yaxis(); ax.grid(color=GRID, lw=.7, axis="x", alpha=.8)
        for s in ax.spines.values(): s.set_color(GRID)
        ax.tick_params(colors=MUTE, labelsize=11); ax.axvline(0, color=MUTE, lw=1.4)
        order = np.argsort(-v)
        ax.set_yticks(range(n)); ax.set_yticklabels([data["labels"][j] for j in order], color=FG, fontsize=10.5)
        for r, j in enumerate(order):
            ax.barh(r, v[j], color=GREEN if v[j] >= 0 else "#ff6b6b", height=.7)
            ax.text(v[j] + (lim * .015 if v[j] >= 0 else -lim * .015), r, f"{v[j]:+.0f}", color=FG, va="center", ha="left" if v[j] >= 0 else "right", fontsize=12, fontweight="bold")
        ax.text(.99, .03, f"After game {int(round(f)) + 1} of {G}", transform=ax.transAxes, color=GOLD, fontsize=16, ha="right", fontweight="bold")
    encode(fig, full, draw, path, progress=progress)


# ============================ 5. minutes share ============================
def load_minshare(c, team, sql, args, top=7):
    games = c.execute(f"SELECT game_id,start_utc FROM games g WHERE status=3 AND (home=? OR away=?) AND {sql} ORDER BY start_utc, game_id", (team, team, *args)).fetchall()
    if len(games) < 3:
        raise VideoError("need at least three finished games")
    by, tot, nm = {}, {}, {}
    for gid, pid, name, mn in c.execute(f"SELECT game_id,person_id,player,minutes FROM player_games WHERE team=? AND game_id IN (SELECT game_id FROM games g WHERE status=3 AND {sql})", (team, *args)):
        m = _mins(mn)
        by.setdefault(gid, {})[pid] = m; tot[pid] = tot.get(pid, 0) + m; nm[pid] = (name or str(pid)).split()[-1]
    keep = sorted(tot, key=lambda p: -tot[p])[:top]
    series = {nm[p]: [] for p in keep}; series["Others"] = []
    for gid, _ in games:
        d = by.get(gid, {}); s = sum(d.values()) or 1
        for p in keep: series[nm[p]].append(100 * d.get(p, 0) / s)
        series["Others"].append(100 * sum(v for q, v in d.items() if q not in keep) / s)
    def roll(a, w=3): return [float(np.mean(a[max(0, j - w + 1):j + 1])) for j in range(len(a))]
    return {"team": team, "series": {k: roll(v) for k, v in series.items()}, "title": f"{team}: who plays the minutes"}

def minshare(data, path, progress=None, secs=18):
    names = list(data["series"]); Y = np.array([data["series"][k] for k in names]); G = Y.shape[1]
    total, full = _secs(secs)
    cols = PALETTE[:len(names) - 1] + ["#4a5a54"]
    fig = _fig(); ax = _axes(fig, (.07, .11, .70, .75)); side = fig.add_axes([.8, .11, .17, .75]); side.axis("off")
    _title(fig, data["title"], "Each colour is one player's share of the team's minutes (three-game rolling average)."); _credit(fig)
    def draw(i):
        k = max(2, int(2 + (G - 2) * _smooth(min(1, i / total))))
        ax.clear(); ax.set_facecolor(PANEL); ax.set_xlim(1, G); ax.set_ylim(0, 100); ax.tick_params(colors=MUTE, labelsize=11)
        for s in ax.spines.values(): s.set_color(GRID)
        ax.set_xlabel("Game", color=MUTE); ax.set_ylabel("% of team minutes", color=MUTE)
        ax.stackplot(range(1, k + 1), Y[:, :k], colors=cols, alpha=.9)
        side.clear(); side.axis("off")
        for j, nmz in enumerate(names):
            side.add_patch(Rectangle((0, .93 - j * .1), .08, .05, color=cols[j], lw=0)); side.text(.13, .955 - j * .1, f"{nmz}  {Y[j, k - 1]:.0f}%", color=FG, fontsize=12, va="center")
    encode(fig, full, draw, path, progress=progress)


# ============================ 6. zone morph / 9. migration ============================
def load_zones(c, team, sql, args, pids=None):
    q = f"SELECT g.start_utc,s.game_id,s.x,s.y,s.made,s.is_three FROM shots s JOIN games g ON g.game_id=s.game_id WHERE s.team=? AND g.status=3 AND {sql.replace('game_id','s.game_id')}"
    a = [team, *args]
    if pids:
        q += " AND s.person_id IN (%s)" % ",".join("?" * len(pids)); a += [int(p) for p in pids]
    q += " ORDER BY g.start_utc, s.game_id, s.action_number"
    rows = [(d, _season_of(g), (zone8(x, y, t), int(m))) for d, g, x, y, m, t in c.execute(q, a) if x is not None]
    rows = [r for r in rows if r[2][0] is not None]
    if len(rows) < 40:
        raise VideoError("Not enough stored shots for that choice. Try \"All stored seasons\", another team, or fewer player filters.")
    gp = _groups(rows)
    if len(gp) < 2:
        raise VideoError("Need shots from at least two seasons or two months to show a change.")
    per = []
    for k, items in gp.items():
        n = np.zeros(8); mk = np.zeros(8)
        for z, m in items: n[z] += 1; mk[z] += m
        if n.sum() >= 15:
            per.append({"label": k, "share": list(100 * n / n.sum()), "fg": [float(100 * mk[j] / n[j]) if n[j] >= 3 else None for j in range(8)], "n": int(n.sum())})
    if len(per) < 2:
        raise VideoError("Need at least two periods with 15 or more shots each.")
    return {"team": team, "periods": per}

def zonemorph(data, path, progress=None, secs=None):
    P = data["periods"]; secs = secs or max(10, min(24, 3 * len(P) + 3)); total, full = _secs(secs)
    S = np.array([p["share"] for p in P]); mx = max(35, S.max() * 1.15)
    fig = _fig(); ax = fig.add_axes([.07, .07, .48, .72], polar=True); side = fig.add_axes([.62, .1, .34, .78]); side.axis("off")
    _title(fig, f"{data['team']}: shot zone morph", "Share of shot attempts from each zone. The shape reshapes as time passes."); _credit(fig)
    ang = np.linspace(0, 2 * np.pi, 8, endpoint=False)
    def draw(i):
        f = _smooth(min(1, i / total)) * (len(P) - 1); a = int(f); b = min(len(P) - 1, a + 1); v = S[a] + (S[b] - S[a]) * (f - a)
        ax.clear(); ax.set_facecolor(PANEL); ax.set_theta_zero_location("N"); ax.set_theta_direction(-1); ax.set_ylim(0, mx); ax.set_xticks(ang); ax.set_xticklabels(ZONE8, color=FG, fontsize=12); ax.set_yticks([mx * .25, mx * .5, mx * .75, mx]); ax.set_yticklabels([f"{mx*q:.0f}%" for q in (.25, .5, .75, 1)], color=MUTE, fontsize=9)
        ax.grid(color=GRID); ax.spines["polar"].set_color(GRID)
        ax.plot(np.append(ang, ang[0]), np.append(S[0], S[0][0]), color=MUTE, lw=1.8, ls="--", zorder=4)
        ax.plot(np.append(ang, ang[0]), np.append(S[-1], S[-1][0]), color=GOLD, lw=2.2, ls=":", zorder=4)
        ax.fill(np.append(ang, ang[0]), np.append(v, v[0]), color=GREEN, alpha=.35); ax.plot(np.append(ang, ang[0]), np.append(v, v[0]), color=GREEN, lw=3.2)
        side.clear(); side.axis("off"); side.set_xlim(0, 1); side.set_ylim(0, 1)
        cur = P[int(round(f))]
        side.text(0, .95, cur["label"], color=GOLD, fontsize=32, fontweight="bold", va="top"); side.text(0, .84, f"{cur['n']:,} shots", color=MUTE, fontsize=13, va="top")
        for j, z in enumerate(ZONE8):
            side.text(0, .72 - j * .075, f"{z}", color=FG, fontsize=12, va="center"); side.text(.55, .72 - j * .075, f"{v[j]:.0f}%", color=GREEN, fontsize=12, fontweight="bold", va="center", ha="right")
            d = round(float(v[j] - S[0][j])) + 0; side.text(.95, .72 - j * .075, f"{d:+d} vs start", color=GOLD if d >= 0 else "#ff8d8d", fontsize=11, va="center", ha="right")
        side.plot([0, .08], [.10, .10], color=MUTE, lw=2, ls="--"); side.text(.12, .10, f"First period ({P[0]['label']})", color=MUTE, fontsize=10.5, va="center")
        side.plot([0, .08], [.04, .04], color=GOLD, lw=2.4, ls=":"); side.text(.12, .04, f"Latest period ({P[-1]['label']})", color=GOLD, fontsize=10.5, va="center")
    encode(fig, full, draw, path, progress=progress)

CATS = [("Rim", GREEN, [0]), ("Paint", "#7fd6a2", [1]), ("Mid-range", GOLD, [2, 3, 4]), ("Corner 3", "#5aa9ff", [5]), ("Above-break 3", "#c58bff", [6, 7])]

def migration(data, path, progress=None, secs=None):
    P = data["periods"]; secs = secs or max(10, min(24, 2.5 * len(P) + 4)); total, full = _secs(secs)
    V = np.array([[sum(p["share"][j] for j in idx) for _, _, idx in CATS] for p in P]); n = len(P)
    fig = _fig(); ax = _axes(fig, (.07, .13, .72, .72)); side = fig.add_axes([.82, .13, .15, .72]); side.axis("off")
    _title(fig, f"{data['team']}: shot migration", "Where the shots come from, one column per period. Each column fills to 100%."); _credit(fig)
    def draw(i):
        f = _smooth(min(1, i / total)) * n
        ax.clear(); ax.set_facecolor(PANEL); ax.set_xlim(-.6, n - .4); ax.set_ylim(0, 100); ax.tick_params(colors=MUTE, labelsize=10)
        for s in ax.spines.values(): s.set_color(GRID)
        ax.set_xticks(range(n)); ax.set_xticklabels([p["label"] for p in P], rotation=0 if n <= 8 else 45, color=MUTE)
        for x in range(n):
            g = max(0, min(1, f - x))
            if g <= 0: continue
            b = 0
            for j, (nmz, col, _) in enumerate(CATS):
                h = V[x, j] * g; ax.bar(x, h, bottom=b, color=col, width=.72, edgecolor=BG, lw=1); b += h
                if g > .9 and h > 7: ax.text(x, b - h / 2, f"{V[x, j]:.0f}", color="#08110d", ha="center", va="center", fontsize=10, fontweight="bold")
        side.clear(); side.axis("off")
        for j, (nmz, col, _) in enumerate(CATS):
            side.add_patch(Rectangle((0, .9 - j * .1), .12, .05, color=col, lw=0)); side.text(.2, .925 - j * .1, nmz, color=FG, fontsize=12, va="center")
        k = min(n - 1, int(f)); three = V[k, 3] + V[k, 4]
        side.text(0, .35, f"{three:.0f}%", color="#c58bff", fontsize=34, fontweight="bold", va="top"); side.text(0, .25, f"of shots were threes\n({P[k]['label']})", color=MUTE, fontsize=11, va="top")
    encode(fig, full, draw, path, progress=progress)


# ============================ 7. scoring ladder ============================
def load_ladder(profiles, names):
    d = load_race(profiles, names, "pts")
    pl = [{"name": p["name"], "color": p["color"], "totals": [p["years"][y] for y in sorted(p["years"])]} for p in d["players"]]
    return {"players": pl, "title": "Career scoring ladder"}

def ladder(data, path, progress=None, secs=22):
    pl = data["players"]; Y = max(len(p["totals"]) for p in pl); top = max(p["totals"][-1] for p in pl)
    step = 5000 if top > 12000 else 2000 if top > 5000 else 1000
    lim = (int(top / step) + 1) * step; total, full = _secs(secs)
    fig = _fig(); ax = _axes(fig, (.08, .11, .74, .75)); _title(fig, data["title"], "Climbing the all-time scoring ladder: running regular-season points by year of career. Each rung is a milestone."); _credit(fig)
    def draw(i):
        f = _smooth(min(1, i / total)) * (Y - 1) + 1
        ax.clear(); ax.set_facecolor(PANEL); ax.set_xlim(.7, Y + 2.8); ax.set_ylim(0, lim); ax.tick_params(colors=MUTE, labelsize=11)
        for s in ax.spines.values(): s.set_color(GRID)
        ax.set_xlabel("Season of career", color=MUTE)
        for r in range(step, lim + 1, step):
            ax.axhline(r, color=GRID, lw=1.6); ax.text(Y + 2.7, r, f"{r:,}", color=MUTE, fontsize=10, va="bottom", ha="right")
        for p in pl:
            t = p["totals"]; k = min(len(t), f); xs = list(range(1, int(k) + 1)); ys = t[:int(k)]
            if int(k) < len(t) and k > 1: fr = k - int(k); ys = ys + [ys[-1] + (t[int(k)] - ys[-1]) * fr]; xs = xs + [k]
            if not xs: continue
            ax.plot([0.7] + xs, [0] + ys, color=p["color"], lw=3.2); ax.scatter([xs[-1]], [ys[-1]], s=100, color=p["color"], edgecolor="white", zorder=5)
            ax.text(xs[-1] + .15, ys[-1], f"{p['name']}  {int(ys[-1]):,}", color=p["color"], fontsize=12, fontweight="bold", va="center")
    encode(fig, full, draw, path, progress=progress)


# ============================ 8. box-score tape ============================
def load_tape(c, pid, sql, args):
    rows = c.execute(f"SELECT g.start_utc,g.home,g.away,p.team,p.pts,p.reb,p.ast,p.minutes,p.player FROM player_games p JOIN games g ON g.game_id=p.game_id WHERE p.person_id=? AND g.status=3 AND {sql.replace('game_id','g.game_id')} ORDER BY g.start_utc, g.game_id", (int(pid), *args)).fetchall()
    rows = [r for r in rows if _mins(r[7]) > 0]
    if len(rows) < 3:
        raise VideoError("That player has fewer than three stored games in this choice.")
    g = []
    for d, h, a, t, pts, reb, ast, mn, nm in rows:
        dt = _day(d); opp = a if t == h else h
        g.append({"d": dt.strftime("%b %d").replace(" 0", " ") if dt else "", "opp": ("vs " if t == h else "@ ") + str(opp), "pts": pts or 0, "reb": reb or 0, "ast": ast or 0})
    return {"name": rows[0][8] or "Player", "games": g}

def boxtape(data, path, progress=None, secs=None):
    g = data["games"]; N = len(g); secs = secs or max(10, min(28, N * .5)); total, full = _secs(secs)
    P = np.array([x["pts"] for x in g], float); R = np.array([x["reb"] for x in g], float); A = np.array([x["ast"] for x in g], float)
    cp, cr, ca = np.cumsum(P) / np.arange(1, N + 1), np.cumsum(R) / np.arange(1, N + 1), np.cumsum(A) / np.arange(1, N + 1)
    fig = _fig(); ax = fig.add_axes([0, .34, 1, .50]); ax.axis("off"); low = fig.add_axes([.07, .06, .55, .22]); side = fig.add_axes([.68, .04, .29, .26]); side.axis("off")
    _title(fig, f"{data['name']}: box-score tape", "Every game scrolls by, with the season average updating underneath."); _credit(fig)
    vis = 6.5; mx = max(P.max(), 20)
    def draw(i):
        f = _smooth(min(1, i / total)) * (N - 1)
        ax.clear(); ax.axis("off"); ax.set_xlim(f - vis / 2, f + vis / 2); ax.set_ylim(0, 1)
        for j in range(max(0, int(f - vis)), min(N, int(f + vis) + 2)):
            hot = P[j] >= mx * .75; cur = abs(j - f) < .5
            ax.add_patch(FancyBboxPatch((j - .42, .08), .84, .84, boxstyle="round,pad=0.0,rounding_size=.08", fc="#16261f" if not cur else "#1e3a2d", ec=GOLD if hot else GRID, lw=2.6 if hot else 1.2))
            ax.text(j, .84, g[j]["d"], color=MUTE, fontsize=11, ha="center"); ax.text(j, .75, g[j]["opp"], color=FG, fontsize=13, ha="center", fontweight="bold")
            ax.add_patch(Rectangle((j - .3, .16), .6, .42 * P[j] / mx, color=GREEN if not hot else GOLD, lw=0))
            ax.text(j, .62, f"{int(P[j])}", color=FG, fontsize=22, ha="center", fontweight="bold"); ax.text(j, .11, f"{int(R[j])} reb  {int(A[j])} ast", color=MUTE, fontsize=10.5, ha="center", va="bottom")
        ax.axvline(f, color=GOLD, lw=1, alpha=.0)
        k = int(round(f)); low.clear(); low.set_facecolor(PANEL); low.tick_params(colors=MUTE, labelsize=9)
        for s in low.spines.values(): s.set_color(GRID)
        low.plot(range(1, k + 2), cp[:k + 1], color=GREEN, lw=2.6); low.set_xlim(1, N); low.set_ylim(0, max(cp.max(), P.mean()) * 1.4); low.set_title("Points per game so far", color=MUTE, fontsize=10, loc="left")
        side.clear(); side.axis("off")
        for j, (lab, v) in enumerate((("PTS", cp[k]), ("REB", cr[k]), ("AST", ca[k]))):
            side.text(.05 + j * .33, .75, f"{v:.1f}", color=FG, fontsize=26, fontweight="bold"); side.text(.05 + j * .33, .45, lab + " avg", color=MUTE, fontsize=11)
        side.text(.05, .15, f"Game {k + 1} of {N}", color=GOLD, fontsize=14)
    encode(fig, full, draw, path, progress=progress)


# ============================ 10. scoring ridgeline ============================
def load_ridge(c, team, sql, args, pids=None, names=None):
    """Points per game for a team's top five scorers, or for the chosen players on any team (stored games only)."""
    q = f"SELECT p.person_id,p.player,p.pts,g.start_utc FROM player_games p JOIN games g ON g.game_id=p.game_id WHERE g.status=3 AND {sql.replace('game_id','g.game_id')}"
    a = list(args)
    if not pids:
        q += " AND p.team=?"; a.append(team)
    q += " ORDER BY g.start_utc, g.game_id"
    by, nm = {}, {}
    for pid, name, pts, _ in c.execute(q, a):
        by.setdefault(pid, []).append(pts or 0); nm[pid] = name or str(pid)
    ids = [int(p) for p in pids] if pids else sorted(by, key=lambda p: -sum(by[p]))[:5]
    pl = [{"name": nm[p], "pts": by[p]} for p in ids if p in by and len(by[p]) >= 5]
    missing = [(names or {}).get(str(p)) or str(p) for p in ids if not (p in by and len(by[p]) >= 5)]
    if not pl:
        if pids:
            raise VideoError("No stored games (five or more) for: " + ", ".join(missing) + ". Choose \"Every season on record\" to fetch their games from the NBA site.")
        raise VideoError("No player has five or more stored games in this choice.")
    return {"team": "Selected players" if pids else team, "players": pl, "missing": missing}

def hist_ridge(cache_dir, players, stype, seasons_of, rows_fn=None, pause=0.6):
    """players: [(pid, name)]. seasons_of(pid) -> list of 'YYYY-YY'. Every game of each player's career, from the NBA site (cached)."""
    rows_fn = rows_fn or _nba_game_rows
    cache_dir = Path(cache_dir); cache_dir.mkdir(parents=True, exist_ok=True)
    cur = int(__import__("app.config", fromlist=["current_season"]).current_season()[:4])
    out, missing = [], []
    for pid, name in players:
        games, bad = [], 0
        for season in sorted(seasons_of(pid)):
            y = int(season[:4])
            for pt in _STYPES[stype]:
                f = cache_dir / f"zg_{pid}_{season}_{pt[:3]}.json"
                d = None
                if _fresh(f, y, cur):
                    try: d = json.loads(f.read_text())
                    except (OSError, ValueError): d = None
                if d is None:
                    try:
                        d = [[str(r.get("GAME_DATE")), int(_num(r.get("PTS")) or 0)] for r in rows_fn(pid, season, pt)]
                        time.sleep(pause)
                    except Exception as e:
                        bad += 1; log.warning("game log %s %s: %s", pid, season, e)
                        if bad >= 3: break
                        continue
                    try: f.write_text(json.dumps(d))
                    except OSError: pass
                games += d
            if bad >= 3: break
        games.sort(key=lambda g: g[0])
        if len(games) >= 5:
            out.append({"name": name, "pts": [g[1] for g in games]})
        else:
            missing.append(name)
    if not out:
        raise VideoError("Could not load game logs from the NBA site. Check the server's internet connection and try again.")
    return {"team": "Career game logs", "players": out, "missing": missing}

def _nba_game_rows(pid, season, ptype):
    from nba_api.stats.endpoints import playergamelog
    return playergamelog.PlayerGameLog(player_id=pid, season=season, season_type_all_star=ptype, timeout=60).player_game_log.get_data_frame().to_dict("records")

def ridgeline(data, path, progress=None, secs=16):
    pl = data["players"]; xmax = max(max(p["pts"]) for p in pl) + 6; xs = np.linspace(0, xmax, 240); total, full = _secs(secs); n = len(pl)
    fig = _fig(); ax = fig.add_axes([.18, .11, .78, .75]); _title(fig, f"{data['team']}: scoring ridgeline", "How often each player scores each number of points. The ridges grow as the games are added."); _credit(fig)
    def kde(v):
        v = np.array(v, float); bw = max(1.6, 1.06 * (v.std() or 3) * len(v) ** -.2)
        return np.exp(-.5 * ((xs[:, None] - v[None, :]) / bw) ** 2).sum(1) / (len(v) * bw * math.sqrt(2 * math.pi))
    peak = max(kde(p["pts"]).max() for p in pl)
    def draw(i):
        f = _smooth(min(1, i / total))
        ax.clear(); ax.set_facecolor(PANEL); ax.set_xlim(0, xmax); ax.set_ylim(-.2, n * .9 + 1.2); ax.tick_params(colors=MUTE, labelsize=11); ax.set_yticks([])
        for s in ax.spines.values(): s.set_color(GRID)
        ax.set_xlabel("Points in a game", color=MUTE); ax.grid(color=GRID, axis="x", lw=.7, alpha=.8)
        for r, p in enumerate(pl):
            k = max(3, int(round(3 + (len(p["pts"]) - 3) * f))); v = p["pts"][:k]; base = (n - 1 - r) * .9
            y = kde(v) / peak * 1.5
            ax.fill_between(xs, base, base + y, color=PALETTE[r % len(PALETTE)], alpha=.55, zorder=2 + r * .01); ax.plot(xs, base + y, color=PALETTE[r % len(PALETTE)], lw=2.2, zorder=3)
            med = float(np.median(v)); ax.plot([med, med], [base, base + .35], color="white", lw=2, zorder=4)
            ax.text(-.5, base + .12, p["name"], color=FG, fontsize=12, ha="right", fontweight="bold", transform=ax.transData); ax.text(xmax - .3, base + .12, f"{k} games, median {med:.0f}", color="#d6e6dc", fontsize=10, ha="right")
        if data.get("missing"):
            ax.text(.0, -.075, "No games found for: " + ", ".join(data["missing"]), color="#ffb4b4", fontsize=10.5, transform=ax.transAxes)
    encode(fig, full, draw, path, progress=progress)


RENDER2 = {"h2hrace": h2hrace, "shotgrowth": shotgrowth, "winprob": winprob, "netbar": netbar, "minshare": minshare, "zonemorph": zonemorph,
           "ladder": ladder, "boxtape": boxtape, "migration": migration, "ridgeline": ridgeline}


# ============================ history: every season since 1996-97, straight from the NBA site ============================
import json, logging, time
from pathlib import Path
log = logging.getLogger("celtics.videos")
HIST_FROM = 1996
_STYPES = {"regular": ["Regular Season"], "playoffs": ["Playoffs"], "all": ["Regular Season", "Playoffs"]}

def _fresh(f, y=None, cur=None):
    """Past seasons never change, so their cache file is kept forever; the current season is refreshed daily."""
    if not f.exists():
        return False
    if y is not None and cur is not None and y < cur:
        return True
    return time.time() - f.stat().st_mtime < 86400

def _season_of_date(s):
    s = str(s).replace("-", "")
    try:
        y, m = int(s[:4]), int(s[4:6])
    except ValueError:
        return "?"
    y = y if m >= 10 else y - 1
    return f"{y}-{(y + 1) % 100:02d}"

def _nba_rows(team_id, player_id, season, ptype):
    from nba_api.stats.endpoints import shotchartdetail
    e = shotchartdetail.ShotChartDetail(team_id=team_id, player_id=player_id, season_nullable=season, season_type_all_star=ptype, context_measure_simple="FGA", timeout=60)
    return e.shot_chart_detail.get_data_frame().to_dict("records")

def _num(v):
    try:
        return None if v is None or v != v else float(v)
    except (TypeError, ValueError):
        return None

def _count8(rows):
    n, mk = [0] * 8, [0] * 8
    for r in rows:
        x, y = _num(r.get("LOC_X")), _num(r.get("LOC_Y"))
        z = zone8(x, y, str(r.get("SHOT_TYPE") or "").startswith("3"))
        if z is not None:
            n[z] += 1; mk[z] += 1 if int(_num(r.get("SHOT_MADE_FLAG")) or 0) else 0
    return n, mk

def _periods_from(counts):
    per = []
    for label, (n, mk) in counts.items():
        t = sum(n)
        if t >= 15:
            per.append({"label": label, "share": [100 * v / t for v in n], "fg": [100 * mk[j] / n[j] if n[j] >= 3 else None for j in range(8)], "n": t})
    return per

def hist_team_zones(cache_dir, abbr, team_id, stype, current_start, rows_fn=None, pause=0.6):
    rows_fn = rows_fn or _nba_rows
    cache_dir = Path(cache_dir); cache_dir.mkdir(parents=True, exist_ok=True)
    counts, failed, streak = {}, 0, 0
    for y in range(HIST_FROM, current_start + 1):
        season = f"{y}-{(y + 1) % 100:02d}"
        f = cache_dir / f"zh_{abbr}_{season}_{stype}.json"
        d = None
        if _fresh(f, y, current_start):
            try:
                d = json.loads(f.read_text())
            except (OSError, ValueError):
                d = None
        if d is None:
            n, mk = [0] * 8, [0] * 8
            try:
                for pt in _STYPES[stype]:
                    a, b = _count8(rows_fn(team_id, 0, season, pt))
                    n = [p + q for p, q in zip(n, a)]; mk = [p + q for p, q in zip(mk, b)]
                    time.sleep(pause)
            except Exception as e:
                failed += 1; streak += 1
                log.warning("history %s %s: %s", abbr, season, e)
                if streak >= 3:
                    break   # the NBA site is not answering: stop instead of waiting through every season
                continue
            streak = 0
            d = {"n": n, "mk": mk}
            try:
                f.write_text(json.dumps(d))
            except OSError:
                pass
        if sum(d["n"]) >= 15:
            counts[season] = (d["n"], d["mk"])
    per = _periods_from(counts)
    if len(per) < 2:
        raise VideoError("Could not load historical shots from the NBA site (%d seasons failed). Check the server's internet connection and try again." % failed if failed else "The NBA site returned no historical shots for that team.")
    return {"team": abbr, "periods": per}

def hist_player_shots(cache_dir, pid, stype, rows_fn=None):
    """A player's whole career of shots: [{x,y,made,season}] and his name."""
    rows_fn = rows_fn or _nba_rows
    cache_dir = Path(cache_dir); cache_dir.mkdir(parents=True, exist_ok=True)
    f = cache_dir / f"zp_{pid}_{stype}.json"
    if _fresh(f):
        try:
            return json.loads(f.read_text())
        except (OSError, ValueError):
            pass
    shots, name = [], ""
    for pt in _STYPES[stype]:
        for r in rows_fn(0, int(pid), "", pt):
            x, y = _num(r.get("LOC_X")), _num(r.get("LOC_Y"))
            if x is None or y is None:
                continue
            name = name or str(r.get("PLAYER_NAME") or "")
            shots.append([x, y, 1 if int(_num(r.get("SHOT_MADE_FLAG")) or 0) else 0, _season_of_date(r.get("GAME_DATE")), str(r.get("GAME_DATE")), 1 if str(r.get("SHOT_TYPE") or "").startswith("3") else 0])
        time.sleep(.6)
    shots.sort(key=lambda s: s[4])
    d = {"name": name, "shots": shots}
    try:
        f.write_text(json.dumps(d))
    except OSError:
        pass
    return d

def hist_growth(cache_dir, pid, stype, rows_fn=None):
    d = hist_player_shots(cache_dir, pid, stype, rows_fn)
    if len(d["shots"]) < 20:
        raise VideoError("The NBA site returned too few shots for that player.")
    return {"name": d["name"] or "Player", "shots": [s[:3] for s in d["shots"]], "seasons": [s[3] for s in d["shots"]]}

def hist_player_zones(cache_dir, pids, stype, rows_fn=None):
    """Zone shares per season for the chosen players together (career shots, any team)."""
    counts = {}
    for pid in pids:
        for x, y, m, season, _, three in hist_player_shots(cache_dir, pid, stype, rows_fn)["shots"]:
            z = zone8(x, y, three)
            if z is None:
                continue
            n, mk = counts.setdefault(season, ([0] * 8, [0] * 8))
            n[z] += 1; mk[z] += m
    per = sorted(_periods_from(counts), key=lambda p: p["label"])
    if len(per) < 2:
        raise VideoError("Not enough historical shots for those players.")
    return {"team": "Selected players", "periods": per}
