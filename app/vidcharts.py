"""Animated chart videos (MP4): comet trail, breathing shot chart, age race, stat skyline.

Each chart is drawn frame by frame with matplotlib and piped into ffmpeg (H.264, 1280x720, 30 fps), so the file plays in any
browser, downloads, and can be posted anywhere. `render(kind, data, path)` takes plain data; the `load_*` helpers build that data from
the stored games/shots (breathing, skyline) or from the NBA career feed (comet, age race). Nothing here touches the network itself
except `load_careers`, which goes through playerbio's cached profile call."""
import math, subprocess
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection, PatchCollection
from matplotlib.patches import Arc, Circle, Rectangle, RegularPolygon

W, H, FPS = 1280, 720, 30
BG, PANEL, FG, MUTE, GRID = "#0a1210", "#101c18", "#eaf3ee", "#8aa096", "#22332c"
GREEN, GOLD = "#2ee27a", "#f5c542"
PALETTE = [GREEN, GOLD, "#5aa9ff", "#ff6b6b", "#c58bff", "#ffa04d", "#3fd9d0", "#f58bd0"]
KINDS = {"comet": "Comet trail", "breathing": "Breathing shot chart", "agerace": "Age race", "skyline": "Stat skyline"}


class VideoError(Exception):
    pass


# ---- plumbing ---------------------------------------------------------------------------------
def _fig():
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100, facecolor=BG)
    return fig

def _style(ax):
    ax.set_facecolor(PANEL)
    for s in ax.spines.values():
        s.set_color(GRID)
    ax.tick_params(colors=MUTE, labelsize=11)
    ax.grid(color=GRID, lw=.7, alpha=.8)
    ax.set_axisbelow(True)

def _title(fig, title, sub=None):
    fig.text(.045, .945, title, color=FG, fontsize=24, fontweight="bold", va="center")
    if sub:
        fig.text(.045, .90, sub, color=MUTE, fontsize=12.5, va="center")

def _credit(fig, txt="Celtics Hub"):
    fig.text(.965, .945, txt, color=MUTE, fontsize=10, ha="right", va="center")

def _smooth(f):
    f = min(1.0, max(0.0, f))
    return f * f * (3 - 2 * f)

def encode(fig, n_frames, draw, path, fps=FPS, progress=None):
    """Calls draw(i) before capturing each of n_frames frames and writes the MP4 to path."""
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
           "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "veryfast", "-movflags", "+faststart", str(path)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    last = None
    try:
        for i in range(n_frames):
            if i and last is not None and draw(i) is False:   # draw returns False when nothing changed (a hold): reuse the frame
                p.stdin.write(last)
            else:
                if i == 0:
                    draw(0)
                fig.canvas.draw()
                last = np.asarray(fig.canvas.buffer_rgba()).tobytes()
                p.stdin.write(last)
            if progress and i % 15 == 0:
                progress(i / n_frames)
        p.stdin.close()
        err = p.stderr.read().decode()[-400:]
        if p.wait() != 0:
            raise VideoError("ffmpeg failed: " + err)
    except BrokenPipeError:
        raise VideoError("ffmpeg stopped early: " + p.stderr.read().decode()[-400:])
    finally:
        plt.close(fig)


# ---- 1. comet trail ---------------------------------------------------------------------------
def usage36(r):
    """Possessions a player ends per 36 minutes: (FGA + .44 FTA + TOV) per minute x 36. Falls back to points per 36 if shot attempts are missing."""
    mn = r.get("min") or 0
    if not mn:
        return None
    if r.get("fga") is not None and r.get("fta") is not None:
        return (r["fga"] + .44 * r["fta"] + (r.get("tov") or 0)) / mn * 36
    return (r.get("pts") or 0) / mn * 36

def comet(data, path, progress=None, step=1.0):
    """data = {"title", "players": [{"name","color","seasons":[{"label","x","y"}]}], "xlabel","ylabel"}. Players are lined up by career year."""
    pl = data["players"]
    allp = [s for p in pl for s in p["seasons"]]
    if not allp:
        raise VideoError("no seasons to draw")
    xs, ys = [s["x"] for s in allp], [s["y"] for s in allp]
    padx, pady = (max(xs) - min(xs)) * .08 or 1, (max(ys) - min(ys)) * .12 or 1
    n_steps = max(len(p["seasons"]) for p in pl) - 1
    per = int(FPS * step)
    total = max(1, n_steps) * per + FPS * 2
    fig = _fig()
    ax = fig.add_axes([.07, .1, .66, .76])
    side = fig.add_axes([.76, .1, .2, .76]); side.axis("off")
    _title(fig, data.get("title", "Comet trail"), data.get("sub", "Each dot is a player. Seasons run in career order; the tail shows where they came from."))
    _credit(fig)

    def pos(p, u):
        s = p["seasons"]
        u = max(0, min(len(s) - 1, u))
        i = min(int(u), len(s) - 2) if len(s) > 1 else 0
        f = _smooth(u - i) if len(s) > 1 else 0
        a, b = s[i], s[min(i + 1, len(s) - 1)]
        return a["x"] + (b["x"] - a["x"]) * f, a["y"] + (b["y"] - a["y"]) * f

    def draw(i):
        ax.clear(); side.clear(); side.axis("off"); _style(ax)
        ax.set_xlim(min(xs) - padx, max(xs) + padx); ax.set_ylim(min(ys) - pady, max(ys) + pady)
        ax.set_xlabel(data.get("xlabel", "Usage"), color=MUTE, fontsize=12); ax.set_ylabel(data.get("ylabel", "Efficiency"), color=MUTE, fontsize=12)
        ax.axvline(float(np.median(xs)), color=GRID, ls="--", lw=1); ax.axhline(float(np.median(ys)), color=GRID, ls="--", lw=1)
        ax.text(.985, .975, "more usage, more efficient", transform=ax.transAxes, ha="right", va="top", color=MUTE, fontsize=11, alpha=.7)
        u = min(i / per, n_steps)
        for k, p in enumerate(pl):
            col = p["color"]
            pu = min(u, len(p["seasons"]) - 1)
            for j, s in enumerate(p["seasons"][:int(pu) + 1]):   # faint marks for seasons already passed
                ax.scatter(s["x"], s["y"], s=18, color=col, alpha=.25, zorder=2)
            pts = np.array([pos(p, max(0, pu - t * .05)) for t in range(40, -1, -1)])
            segs = np.stack([pts[:-1], pts[1:]], axis=1)
            fade = np.linspace(0, 1, len(segs))
            cols = [matplotlib.colors.to_rgba(col, a ** 1.6 * .9) for a in fade]
            ax.add_collection(LineCollection(segs, colors=cols, linewidths=1 + fade * 5, capstyle="round", zorder=3))
            hx, hy = pos(p, pu)
            for sz, al in ((900, .07), (420, .12), (170, .25)):
                ax.scatter(hx, hy, s=sz, color=col, alpha=al, zorder=4, linewidths=0)
            ax.scatter(hx, hy, s=70, color="white", edgecolor=col, linewidth=2.2, zorder=5)
            cur = p["seasons"][min(int(round(pu)), len(p["seasons"]) - 1)]
            ax.annotate(p["name"].split()[-1], (hx, hy), xytext=(10, 10), textcoords="offset points", color=col, fontsize=12.5, fontweight="bold", zorder=6)
            ended = u > len(p["seasons"]) - 1
            side.text(0, .93 - k * .15, p["name"], color=col, fontsize=13, fontweight="bold", va="top", alpha=.55 if ended else 1)
            side.text(0, .93 - k * .15 - .045, f'{cur["label"]}  ·  {cur["x"]:.1f} / {cur["y"]:.1f}' + ("  (done)" if ended else ""), color=MUTE, fontsize=10.5, va="top")
        side.text(0, .03, f"Career year {min(int(round(u)), n_steps) + 1}", color=FG, fontsize=26, fontweight="bold")
        if i > n_steps * per:
            return None

    encode(fig, total, draw, path, progress=progress)


# ---- 3. age race ------------------------------------------------------------------------------
def agerace(data, path, progress=None, milestones=(22, 25, 30)):
    """data = {"title","metric","players":[{"name","color","seasons":[{"age","v"}]}]}. Lines draw together by age."""
    pl = [p for p in data["players"] if p["seasons"]]
    if not pl:
        raise VideoError("no seasons with ages to draw")
    ages = [s["age"] for p in pl for s in p["seasons"]]
    a0, a1 = min(ages), max(ages)
    vmax = max(s["v"] for p in pl for s in p["seasons"]) * 1.12
    metric = data.get("metric", "Points per game")

    def val(p, a):
        s = p["seasons"]
        if a < s[0]["age"] - 1e-9:
            return None
        if a > s[-1]["age"] + 1e-9:
            return s[-1]["v"]
        for x, y in zip(s, s[1:]):
            if x["age"] <= a <= y["age"]:
                f = (a - x["age"]) / max(1e-9, y["age"] - x["age"])
                return x["v"] + (y["v"] - x["v"]) * f
        return s[-1]["v"]

    timeline = []
    per = int(FPS * .45)
    for k in range(int((a1 - a0) * per) + 1):
        timeline.append(a0 + k / per)
    out = []
    for a in timeline:
        out.append(a)
        if any(abs(a - m) < 1e-6 for m in milestones) and a0 < a < a1:
            out += [a] * int(FPS * 1.6)
    out += [a1] * int(FPS * 2)
    fig = _fig()
    ax = fig.add_axes([.07, .1, .66, .76]); side = fig.add_axes([.76, .1, .2, .76]); side.axis("off")
    _title(fig, data.get("title", "Age race"), data.get("sub", f"{metric}, lined up by age instead of year."))
    _credit(fig)

    def draw(i):
        a = out[i]
        if i and out[i - 1] == a and not (a >= a1):
            return False
        ax.clear(); side.clear(); side.axis("off"); _style(ax)
        ax.set_xlim(a0 - .6, a1 + 1.2); ax.set_ylim(0, vmax)
        ax.set_xlabel("Age", color=MUTE, fontsize=12); ax.set_ylabel(metric, color=MUTE, fontsize=12)
        ax.set_xticks(range(int(a0), int(a1) + 1, 2 if a1 - a0 > 14 else 1))
        for m in milestones:
            if a0 < m < a1:
                ax.axvline(m, color=GRID, lw=1, ls=":")
        ax.axvline(a, color=FG, lw=1.2, alpha=.5)
        cur = []
        for p in pl:
            col = p["color"]
            xs = [s["age"] for s in p["seasons"] if s["age"] <= a]
            ys = [s["v"] for s in p["seasons"] if s["age"] <= a]
            v = val(p, a)
            if v is not None and a <= p["seasons"][-1]["age"] + 1e-9:
                xs.append(a); ys.append(v)
            if xs:
                ax.plot(xs, ys, color=col, lw=7, alpha=.12, solid_capstyle="round")
                ax.plot(xs, ys, color=col, lw=3, solid_capstyle="round")
                ax.scatter(xs[:-1], ys[:-1], s=22, color=col, zorder=3)
            if v is not None and a <= p["seasons"][-1]["age"] + 1e-9:
                ax.scatter([a], [v], s=90, color="white", edgecolor=col, linewidth=2.4, zorder=5)
                ax.annotate(f'{p["name"].split()[-1]} {v:.1f}', (a, v), xytext=(10, 6), textcoords="offset points", color=col, fontsize=12, fontweight="bold")
            cur.append((p, v))
        live = [(p, v) for p, v in cur if v is not None and a <= p["seasons"][-1]["age"] + 1e-9]
        done = [p for p, v in cur if v is not None and a > p["seasons"][-1]["age"] + 1e-9]
        ranked = sorted(live, key=lambda c: -c[1])
        side.text(0, .96, f"Age {a:.0f}" if abs(a - round(a)) < .02 else f"Age {a:.1f}", color=FG, fontsize=30, fontweight="bold", va="top")
        side.text(0, .86, "Who's ahead", color=MUTE, fontsize=11, va="top")
        for r, (p, v) in enumerate(ranked):
            side.text(0, .80 - r * .085, f'{r + 1}.  {p["name"]}', color=p["color"], fontsize=13, fontweight="bold" if r == 0 else "normal", va="top")
            side.text(.98, .80 - r * .085, f"{v:.1f}", color=FG, fontsize=13, ha="right", va="top")
        y0 = .80 - len(ranked) * .085 - .03
        for r, p in enumerate(done):
            side.text(0, y0 - r * .06, f'{p["name"]}: career data ends at {p["seasons"][-1]["age"]}', color=MUTE, fontsize=10.5, va="top")
        waiting = [p["name"] for p, v in cur if v is None and a < p["seasons"][0]["age"]]
        if waiting:
            side.text(0, .06, "Not in the league yet: " + ", ".join(waiting), color=MUTE, fontsize=10.5, va="bottom", wrap=True)

    encode(fig, len(out), draw, path, progress=progress)


# ---- 2. breathing shot chart --------------------------------------------------------------------
def draw_court(ax, color="#3a5248", lw=1.6):
    """Half court in NBA shot units (tenths of a foot): hoop at 0,0, baseline y=-52.5, half-court y=417.5."""
    for patch in (Rectangle((-250, -52.5), 500, 470, fill=False), Rectangle((-80, -52.5), 160, 190, fill=False), Rectangle((-60, -52.5), 120, 190, fill=False),
                  Circle((0, 0), 7.5, fill=False), Arc((0, 142.5), 120, 120, theta1=0, theta2=180), Arc((0, 142.5), 120, 120, theta1=180, theta2=360, ls="--"),
                  Arc((0, 0), 80, 80, theta1=0, theta2=180), Arc((0, 0), 475, 475, theta1=22, theta2=158),
                  Arc((0, 417.5), 120, 120, theta1=180, theta2=360)):
        patch.set_edgecolor(color); patch.set_linewidth(lw); patch.set_facecolor("none"); ax.add_patch(patch)
    ax.plot([-220, -220], [-52.5, 90], color=color, lw=lw); ax.plot([220, 220], [-52.5, 90], color=color, lw=lw)
    ax.plot([-30, 30], [-40, -40], color=color, lw=lw)

def _hex_centers(size=26):
    dx, dy = size * math.sqrt(3), size * 1.5
    out = []
    r = 0
    y = -52.5 + size
    while y < 417.5 - size * .2:
        off = dx / 2 if r % 2 else 0
        x = -250 + off + dx / 2
        while x < 250 - dx / 2 + 1:
            out.append((x, y)); x += dx
        y += dy; r += 1
    return out, size

def breathing(data, path, progress=None, hold=1.1):
    """data = {"title","team","months":[{"label","shots":[[x,y,made],...]}]}. Hexagons swell with attempts that month and run red-to-green with accuracy."""
    months = [m for m in data["months"] if m["shots"]]
    if not months:
        raise VideoError("no shots to draw")
    centers, size = _hex_centers()
    cx = np.array([c[0] for c in centers]); cy = np.array([c[1] for c in centers])
    # hex index of every shot (nearest centre)
    def bins(shots):
        n = np.zeros(len(centers)); mk = np.zeros(len(centers))
        for x, y, m in shots:
            d = (cx - x) ** 2 + (cy - y) ** 2
            j = int(np.argmin(d))
            if d[j] <= (size * 1.2) ** 2:
                n[j] += 1; mk[j] += m
        return n, mk
    B = [bins(m["shots"]) for m in months]
    all_m = sum(mk.sum() for n, mk in B); all_n = sum(n.sum() for n, mk in B)
    base = all_m / max(1, all_n)
    nmax = max(1.0, float(np.percentile(np.concatenate([n[n > 0] for n, _ in B]), 95)))
    K = 4
    def fgp(n, mk):
        return (mk + K * base) / (n + K)
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list("fg", ["#ff4d5e", "#46535b", GREEN])
    per_hold, per_move = int(FPS * hold), int(FPS * 1.1)
    seq = []
    for k in range(len(months)):
        seq += [(k, k, 0.0)] * per_hold
        if k + 1 < len(months):
            seq += [(k, k + 1, (j + 1) / per_move) for j in range(per_move)]
    seq += [(len(months) - 1, len(months) - 1, 0.0)] * FPS
    fig = _fig()
    ax = fig.add_axes([.04, .04, .56, .80]); ax.set_facecolor(PANEL)
    side = fig.add_axes([.64, .1, .32, .78]); side.axis("off")
    _title(fig, data.get("title", "Breathing shot chart"), f'{data.get("team", "")}  ·  bigger = more shots that month, greener = better accuracy'.strip(" ·"))
    _credit(fig)

    def draw(i):
        a, b, f = seq[i]; f = _smooth(f)
        n = B[a][0] * (1 - f) + B[b][0] * f
        mk = B[a][1] * (1 - f) + B[b][1] * f
        ax.clear(); ax.set_facecolor(PANEL); ax.set_xlim(-255, 255); ax.set_ylim(-57, 422); ax.set_aspect("equal"); ax.axis("off")
        draw_court(ax)
        t = i / FPS
        patches, cols = [], []
        for j in np.nonzero(n > .05)[0]:
            s = (.28 + .72 * min(1.0, math.sqrt(n[j] / nmax))) * (1 + .045 * math.sin(t * 2.4 + j * .7))
            conf = n[j] / (n[j] + 2)
            patches.append(RegularPolygon((cx[j], cy[j]), 6, radius=size * 1.02 * s * conf ** .5, orientation=math.pi / 6))
            cols.append(cmap(min(1, max(0, .5 + (fgp(n[j], mk[j]) - base) * 2.6))))
        pc = PatchCollection(patches, facecolors=cols, edgecolors="none", alpha=.92); ax.add_collection(pc)
        side.clear(); side.axis("off")
        lab = months[a]["label"] if f < .5 else months[b]["label"]
        side.text(0, .95, lab, color=FG, fontsize=34, fontweight="bold", va="top")
        tn, tm = float(n.sum()), float(mk.sum())
        side.text(0, .82, f"{tn:.0f} shots   {tm / max(tn, 1) * 100:.1f}% FG", color=MUTE, fontsize=14, va="top")
        side.text(0, .70, "Team accuracy by month", color=MUTE, fontsize=11, va="top")
        mx = side.inset_axes([0, .22, 1, .44]); mx.set_facecolor(PANEL)
        pcts = [m_[1].sum() / max(1, m_[0].sum()) * 100 for m_ in B]
        mx.bar(range(len(B)), pcts, color=[GREEN if k == (a if f < .5 else b) else "#2b4137" for k in range(len(B))])
        mx.set_ylim(max(0, min(pcts) - 8), max(pcts) + 4); mx.set_xticks([]); mx.tick_params(colors=MUTE, labelsize=9)
        for sp in mx.spines.values():
            sp.set_color(GRID)
        side.text(0, .17, "red = cold    grey = average    green = hot", color=MUTE, fontsize=10.5)
        if a == b and i and seq[i - 1][0] == seq[i - 1][1] == a and not (a == len(months) - 1):
            return False

    encode(fig, len(seq), draw, path, progress=progress)


# ---- 4. stat skyline ----------------------------------------------------------------------------
def skyline(data, path, progress=None):
    """data = {"title","team","stat","games":[{"label","opp","v","win"}]}. One building per game, height = value; the biggest nights light up."""
    g = data["games"]
    if len(g) < 2:
        raise VideoError("need at least two games for a skyline")
    vmax = max(x["v"] for x in g)
    hi = sorted(x["v"] for x in g)[int(len(g) * .88)]
    view = min(14, len(g))
    secs = max(8, min(26, len(g) * .28))
    total = int(FPS * secs) + FPS * 2
    rng = np.random.default_rng(7)
    far = rng.uniform(.25, .6, len(g) * 2 + 40)
    stars = rng.uniform(0, 1, (160, 3))
    fig = _fig()
    ax = fig.add_axes([0, 0, 1, .86]); ax.set_facecolor("#060c0b")
    _title(fig, data.get("title", "Stat skyline"), f'{data.get("team", "")}  ·  one building per game, height = {data.get("stat", "points")}  ·  gold towers = biggest nights'.strip(" ·"))
    _credit(fig)

    def draw(i):
        prog = _smooth(min(1, i / (FPS * secs)))
        left = prog * (len(g) - view)
        ax.clear(); ax.set_facecolor("#060c0b"); ax.axis("off")
        ax.set_xlim(left - .5, left + view + .5); ax.set_ylim(-.12 * vmax, vmax * 1.28)
        grad = np.linspace(0, 1, 64).reshape(-1, 1)
        ax.imshow(grad, extent=(left - 1, left + view + 1, 0, vmax * 1.4), origin="lower", aspect="auto", cmap=matplotlib.colors.LinearSegmentedColormap.from_list("sky", ["#0b1a16", "#050a09"]), zorder=0)
        ax.scatter(left + stars[:, 0] * view, vmax * (.6 + stars[:, 1] * .75), s=stars[:, 2] * 3.2, color="white", alpha=.5, zorder=1)
        # far skyline, half speed
        for k in range(len(far)):
            x = k * .55 - 8 + left * .5
            if left - 2 < x < left + view + 2:
                ax.add_patch(Rectangle((x, 0), .5, vmax * far[k] * .7, color="#0d1c18", zorder=1))
        reveal = left + view * (.55 + .45 * prog)
        lit_w, dim_w = [], []
        for k, x in enumerate(g):
            if k < left - 1 or k > left + view + 1:
                continue
            grow = _smooth((reveal - k) / 2.2)
            if grow <= 0:
                continue
            h = x["v"] * grow
            big = x["v"] >= hi
            body = "#1d4d36" if x.get("win", True) else "#27384a"
            if big:
                body = "#8f6d12"
            ax.add_patch(Rectangle((k - .36, 0), .72, h, facecolor=body, edgecolor="#0a1210", lw=1, zorder=3))
            ax.add_patch(Rectangle((k + .36, 0), .14, h * .96, facecolor="#0f2a1e" if not big else "#5a440a", zorder=2))
            nwin = int(h / vmax * 22)
            wc = GOLD if big else ("#9dffc8" if x.get("win", True) else "#9cc3ff")
            for r in range(nwin):
                for c in range(3):
                    lit = ((k * 7 + r * 3 + c * 5) % 5) != 0
                    (lit_w if lit else dim_w).append((wc, (k - .27 + c * .22, .03 * vmax + r * vmax / 24, .12, vmax / 60)))
            if big and grow > .9:
                for sz, al in ((1600, .05), (700, .08), (250, .12)):
                    ax.scatter(k, h, s=sz, color=GOLD, alpha=al, zorder=2, linewidths=0)
                ax.plot([k, k], [h, h + vmax * .07], color=GOLD, lw=2, zorder=4)
                ax.text(k, h + vmax * .09, f'{x["v"]:.0f}', color=GOLD, ha="center", fontsize=15, fontweight="bold", zorder=6)
                ax.text(k, h + vmax * .165, x["label"] + " " + x.get("opp", ""), color=FG, ha="center", fontsize=9.5, zorder=6)
        for lst, al in ((lit_w, .85), (dim_w, .12)):
            if lst:
                ax.add_collection(PatchCollection([Rectangle((q[0], q[1]), q[2], q[3]) for _, q in lst], facecolors=[matplotlib.colors.to_rgba(c_, al) for c_, _ in lst], edgecolors="none", zorder=4))
        ax.axhline(0, color="#1c2e27", lw=2, zorder=5)
        ax.add_patch(Rectangle((left - 1, -.12 * vmax), view + 2, .12 * vmax, color="#0b1512", zorder=5))
        mid = int(min(len(g) - 1, max(0, round(left + view / 2))))
        ax.text(left + .2, -.07 * vmax, f'{g[mid]["label"]}   game {mid + 1} of {len(g)}', color=MUTE, fontsize=12, zorder=7, va="center")
        wins = sum(1 for x in g[:mid + 1] if x.get("win", True))
        ax.text(left + view - .2, -.07 * vmax, f"{wins}-{mid + 1 - wins}", color=FG, fontsize=14, fontweight="bold", ha="right", zorder=7, va="center")

    encode(fig, total, draw, path, progress=progress)


RENDER = {"comet": comet, "breathing": breathing, "agerace": agerace, "skyline": skyline}

def render(kind, data, path, progress=None):
    if kind not in RENDER:
        raise VideoError("unknown video " + kind)
    RENDER[kind](data, path, progress=progress)


# ---- data loaders -------------------------------------------------------------------------------
def _year_rows(seasons):
    """One row per season; a traded season keeps its TOT row."""
    by = {}
    for r in seasons or []:
        if r.get("team") == "TOT" or r["season"] not in by:
            by[r["season"]] = r
    return [by[k] for k in sorted(by)]

def short_season(s):
    return s[:4] + "-" + s[5:]

def load_careers(profiles, names, kind="comet", metric="pts", min_gp=20):
    """profiles: list of playerbio.profile() dicts (one per player, in the same order as names). Returns the data dict for comet / agerace."""
    metric_names = {"pts": "Points per game", "reb": "Rebounds per game", "ast": "Assists per game", "ts": "True shooting %"}
    players = []
    for k, (prof, name) in enumerate(zip(profiles, names)):
        rows = [r for r in _year_rows((prof or {}).get("regular")) if (r.get("gp") or 0) >= min_gp and r.get("min")]
        if not rows:
            continue
        if kind == "comet":
            ss = [{"label": short_season(r["season"]), "x": usage36(r), "y": r.get("ts")} for r in rows]
            ss = [s for s in ss if s["x"] is not None and s["y"] is not None]
        else:
            ss = [{"age": r["age"], "v": r.get(metric)} for r in rows if r.get("age") and r.get(metric) is not None]
        if ss:
            players.append({"name": name, "color": PALETTE[k % len(PALETTE)], "seasons": ss})
    if not players:
        raise VideoError("career stats are not available (the NBA site could not be reached)")
    if kind == "comet":
        used_fga = all((r.get("fga") is not None) for p in profiles for r in _year_rows((p or {}).get("regular")))
        return {"title": "Who took on more and stayed efficient", "players": players,
                "xlabel": "Usage: shots, free throws and turnovers per 36 minutes" if used_fga else "Points per 36 minutes (usage stand-in)",
                "ylabel": "True shooting %"}
    return {"title": "Age race", "metric": metric_names.get(metric, metric), "players": players,
            "sub": f"{metric_names.get(metric, metric)}, lined up by age instead of year."}

def load_shots_by_month(conn, team, season_sql, season_args):
    """Shots from the stored games as {'months': [{'label','shots':[[x,y,made]]}]}, grouped by calendar month of the game (UTC, shifted back 8h so late games count on their own night)."""
    sql = f"""SELECT s.x,s.y,s.made,g.start_utc FROM shots s JOIN games g ON g.game_id=s.game_id
              WHERE s.team=? AND g.status=3 AND {season_sql.replace('game_id', 's.game_id')} ORDER BY g.start_utc"""
    by = {}
    for x, y, m, d in conn.execute(sql, (team, *season_args)).fetchall():
        try:
            dt = datetime.fromisoformat(str(d).replace("Z", "+00:00"))
        except ValueError:
            continue
        key = (dt.year, dt.month) if dt.hour >= 8 else ((dt.year, dt.month) if dt.day > 1 else (dt.year - (dt.month == 1), 12 if dt.month == 1 else dt.month - 1))
        by.setdefault(key, []).append([x, y, int(m)])
    return {"months": [{"label": datetime(k[0], k[1], 1).strftime("%B %Y"), "shots": v} for k, v in sorted(by.items())]}

def load_skyline(conn, team, season_sql, season_args):
    sql = f"""SELECT game_id,start_utc,home,away,home_score,away_score FROM games g
              WHERE (home=? OR away=?) AND status=3 AND {season_sql} ORDER BY start_utc"""
    games = []
    for gid, d, h, a, hs, as_ in conn.execute(sql, (team, team, *season_args)).fetchall():
        if hs is None or as_ is None:
            continue
        us, them, opp = (hs, as_, a) if h == team else (as_, hs, h)
        try:
            lab = datetime.fromisoformat(str(d).replace("Z", "+00:00")).strftime("%b %d").replace(" 0", " ")
        except ValueError:
            lab = str(d)[:10]
        games.append({"label": lab, "opp": ("vs " if h == team else "@ ") + opp, "v": us, "win": us > them})
    return {"team": team, "stat": "points scored", "games": games}
