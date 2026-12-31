"""Animated chart videos (MP4): comet trail, breathing shot chart, age race, stat skyline.

Each chart is drawn frame by frame with matplotlib and piped into ffmpeg (H.264, 1280x720, 30 fps), so the file plays in any
browser, downloads, and can be posted anywhere. `render(kind, data, path)` takes plain data; the `load_*` helpers build that data from
the stored games/shots (breathing, skyline) or from the NBA career feed (comet, age race). Nothing here touches the network itself
except `load_careers`, which goes through playerbio's cached profile call."""
import math, shutil, subprocess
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
KINDS = {"comet": "Comet trail", "breathing": "Breathing shot chart", "agerace": "Age race", "skyline": "Stat skyline", "barrace": "Bar chart race", "shotrain": "Shot rain", "momentum": "Momentum wave",
         "lineuppulse": "Lineup pulse", "horserace": "Standings horse race"}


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

def ffmpeg_exe():
    """The ffmpeg program: one already installed, otherwise the copy that ships with the imageio-ffmpeg package."""
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        raise VideoError("ffmpeg is missing: run  pip install imageio-ffmpeg  (or install ffmpeg) and restart the server")

def encode(fig, n_frames, draw, path, fps=FPS, progress=None):
    """Calls draw(i) before capturing each of n_frames frames and writes the MP4 to path."""
    cmd = [ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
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


# ---- 5. bar chart race --------------------------------------------------------------------------
def barrace(data, path, progress=None, top=8, step=.55):
    """data = {"title","unit","players":[{"name","color","years":{year: running total}}]}. Bars grow and swap as players pass each other."""
    pl = data["players"]
    years = sorted({y for p in pl for y in p["years"]})
    if len(years) < 2:
        raise VideoError("need at least two seasons to race")
    y0, y1 = years[0], years[-1]
    def tot(p, y):   # running total after season y (0 before the first season, last value after the last)
        ys = [k for k in p["years"] if k <= y]
        return p["years"][max(ys)] if ys else 0.0
    def at(p, u):    # u = fractional year
        a = int(math.floor(u)); f = u - a
        return tot(p, a) + (tot(p, a + 1) - tot(p, a)) * _smooth(f)
    per = int(FPS * step)
    n = (y1 - y0) * per + 1
    fig = _fig()
    ax = fig.add_axes([.2, .08, .74, .78])
    _title(fig, data.get("title", "Bar chart race"), data.get("sub", ""))
    _credit(fig)
    names = [p["name"] for p in pl]

    def ranks(u):
        vals = [(at(p, u), k) for k, p in enumerate(pl)]
        vals.sort(key=lambda t: (-t[0], t[1]))
        return {k: r for r, (v, k) in enumerate(vals)}, {k: v for v, k in vals}

    def draw(i):
        u = y0 + i / per
        ax.clear(); ax.set_facecolor(BG)
        a = min(int(math.floor(u)), y1 - 1); f = _smooth(u - a)
        ra, _ = ranks(a); rb, _ = ranks(a + 1)
        _, v = ranks(u)
        vmax = max(v.values()) * 1.12 or 1
        ax.set_xlim(0, vmax); ax.set_ylim(top - .4, -.8); ax.axis("off")
        for k, p in enumerate(pl):
            r = ra[k] + (rb[k] - ra[k]) * f
            if r > top - .2 or v[k] <= 0:
                continue
            ax.barh(r, v[k], height=.74, color=p["color"], alpha=.92, zorder=3)
            ax.text(-vmax * .012, r, p["name"], ha="right", va="center", color=FG, fontsize=14, fontweight="bold")
            ax.text(v[k] + vmax * .008, r, f'{v[k]:,.0f}', ha="left", va="center", color=FG, fontsize=13)
        for gx in np.linspace(0, vmax, 6)[1:]:
            ax.axvline(gx, color=GRID, lw=.8, zorder=0)
        ax.text(vmax * .985, top - 1.2, str(int(math.floor(u + .5))), ha="right", va="bottom", color=FG, alpha=.85, fontsize=74, fontweight="bold")
        ax.text(vmax * .985, top - .35, data.get("unit", ""), ha="right", va="bottom", color=MUTE, fontsize=13)
        if i >= n - 1:
            return None

    encode(fig, n + FPS * 2, lambda i: draw(min(i, n - 1)) if i < n else False, path, progress=progress)


# ---- 6. shot rain ------------------------------------------------------------------------------
def shotrain(data, path, progress=None, secs=22):
    """data = {"title","team","shots":[[x,y,made,label?],...] in game order}. Every shot drops onto the court in order; makes glow, misses fade."""
    shots = data["shots"]
    if len(shots) < 5:
        raise VideoError("Not enough stored shots for that choice. Try another season (or \"All stored seasons\"), another team, or fewer player filters.")
    N = len(shots)
    X = np.array([s[0] for s in shots], float); Y = np.array([s[1] for s in shots], float); M = np.array([s[2] for s in shots], int)
    total = int(FPS * secs); tail = FPS * 2
    fall = int(FPS * .45)
    start = np.linspace(0, total - fall, N)           # frame at which each shot starts to fall
    land = start + fall
    cum_m = np.cumsum(M)
    fig = _fig()
    ax = fig.add_axes([.04, .04, .56, .80]); side = fig.add_axes([.64, .1, .32, .78]); side.axis("off")
    _title(fig, data.get("title", "Shot rain"), f'{data.get("team", "")}  ·  every shot in order  ·  green = made, red = missed'.strip(" ·"))
    _credit(fig)
    labels = data.get("labels")

    def draw(i):
        ax.clear(); ax.set_facecolor(PANEL); ax.set_xlim(-255, 255); ax.set_ylim(-57, 422); ax.set_aspect("equal"); ax.axis("off")
        draw_court(ax)
        landed = land <= i
        age = (i - land) / FPS
        k = int(landed.sum())
        if k:
            mk, ms = landed & (M == 1), landed & (M == 0)
            if ms.any():
                ax.scatter(X[ms], Y[ms], s=14, color="#ff5d6c", alpha=float(np.clip(.55 - age[ms].mean() * .12, .13, .55)), linewidths=0, zorder=2)
            if mk.any():
                ax.scatter(X[mk], Y[mk], s=20, color=GREEN, alpha=.75, linewidths=0, zorder=3)
            fresh = landed & (age < .9) & (M == 1)
            if fresh.any():
                ax.scatter(X[fresh], Y[fresh], s=420 * (1 - age[fresh]), color=GREEN, alpha=.22, linewidths=0, zorder=4)
        drop = (start <= i) & (land > i)
        if drop.any():
            f = (i - start[drop]) / fall
            yy = Y[drop] + (1 - f ** 2) * 190
            ax.scatter(X[drop], yy, s=32, color=list(np.where(M[drop] == 1, GREEN, "#ff5d6c")), alpha=.9, linewidths=0, zorder=5)
        side.clear(); side.axis("off")
        made = int(cum_m[k - 1]) if k else 0
        side.text(0, .95, f"{k:,}", color=FG, fontsize=54, fontweight="bold", va="top")
        side.text(0, .78, "shots", color=MUTE, fontsize=14, va="top")
        side.text(0, .68, f"{made / max(k, 1) * 100:.1f}% FG   ({made:,} made)", color=FG, fontsize=16, va="top")
        if labels and k:
            side.text(0, .58, labels[min(k, N) - 1], color=MUTE, fontsize=14, va="top")
        side.text(0, .06, "Dots fade as misses age; makes stay lit.", color=MUTE, fontsize=11)

    encode(fig, total + tail, lambda i: draw(min(i, total + 1)) if i <= total + 1 else False, path, progress=progress)


# ---- 8. momentum wave ---------------------------------------------------------------------------
TEAM_COLORS = {"ATL": "#e03a3e", "BKN": "#c9d1d6", "CHA": "#1fb1c9", "CHI": "#ce1141", "CLE": "#d4385c", "DAL": "#3d8bd6", "DEN": "#fec524", "DET": "#e0344b",
               "GSW": "#ffc72c", "HOU": "#ce1141", "IND": "#fdbb30", "LAC": "#3b82f6", "LAL": "#a77fe0", "MEM": "#7b94c4", "MIA": "#e0455f", "MIL": "#4cae6d",
               "MIN": "#5aa0d8", "NOP": "#c8a96a", "NYK": "#f58426", "OKC": "#3aa0f0", "ORL": "#4aa8e8", "PHI": "#4f8fe0", "PHX": "#e56020", "POR": "#f0605f",
               "SAC": "#9b6fd0", "SAS": "#c4ced4", "TOR": "#e8476a", "UTA": "#f9a01b", "WAS": "#f26078", "BOS": GREEN}

def momentum(data, path, progress=None, secs=20):
    """data = {"title","us","them","points":[[game_seconds, margin_for_us, us_score, them_score]],"length"}. A rolling tide: green when we lead, their colour when we trail."""
    pts = data["points"]
    if len(pts) < 3:
        raise VideoError("this game has no play-by-play to draw")
    L = data.get("length") or pts[-1][0]
    ts = np.arange(0, L + 1, 4.0)
    tt = np.array([p[0] for p in pts], float)
    def stepval(col):
        idx = np.searchsorted(tt, ts, side="right") - 1
        return np.array([pts[max(i, 0)][col] if i >= 0 else 0 for i in idx], float)
    mg, us, th = stepval(1), stepval(2), stepval(3)
    lim = max(8, float(np.abs(mg).max()) * 1.15)
    cu, ct = TEAM_COLORS.get(data.get("us", ""), GREEN), TEAM_COLORS.get(data.get("them", ""), "#ff6b6b")
    if cu == ct:
        ct = "#ff6b6b"
    total = int(FPS * secs); tail = FPS * 2
    fig = _fig()
    ax = fig.add_axes([.07, .1, .88, .70])
    _title(fig, data.get("title", "Momentum wave"), data.get("sub", f'Score margin through the game  ·  above the line, {data.get("us", "")} lead'))
    _credit(fig)
    scoreT = fig.text(.955, .90, "", color=FG, fontsize=22, fontweight="bold", ha="right", va="center")

    def clock(t):
        q = int(t // 720) + 1 if t < 2880 else 5 + int((t - 2880) // 300)
        start = 720 * (q - 1) if q <= 4 else 2880 + 300 * (q - 5)
        ln = 720 if q <= 4 else 300
        rem = max(0, ln - (t - start))
        return f'{"Q%d" % q if q <= 4 else "OT%d" % (q - 4) if q > 5 else "OT"}  {int(rem // 60)}:{int(rem % 60):02d}'

    def draw(i):
        prog = _smooth(min(1, i / total)); T = prog * L
        k = int(np.searchsorted(ts, T))
        ax.clear(); _style(ax); ax.grid(False)
        ax.set_xlim(0, L); ax.set_ylim(-lim, lim)
        ax.set_xticks([x for x in (720, 1440, 2160, 2880) if x <= L]); ax.set_xticklabels(["Q2", "Q3", "Q4", "OT"][:len([x for x in (720, 1440, 2160, 2880) if x <= L])], color=MUTE)
        ax.set_ylabel("Margin (points)", color=MUTE, fontsize=12)
        for x in (720, 1440, 2160):
            ax.axvline(x, color=GRID, lw=1, ls=":")
        ax.axhline(0, color=MUTE, lw=1.2, alpha=.7)
        x = ts[:k + 1]; y = mg[:k + 1].copy()
        if len(x):
            wob = np.sin(x / 55.0 - i / 5.0) * lim * .018 * np.clip(np.abs(y) / lim * 3, .15, 1)   # the tide ripples
            yy = y + wob
            ax.fill_between(x, 0, yy, where=yy >= 0, color=cu, alpha=.55, interpolate=True, lw=0)
            ax.fill_between(x, 0, yy, where=yy <= 0, color=ct, alpha=.55, interpolate=True, lw=0)
            ax.plot(x, yy, color=FG, lw=1.6, alpha=.9)
            ax.scatter([x[-1]], [yy[-1]], s=80, color="white", zorder=5)
            m = y[-1]
            ax.annotate(f'{"+" if m > 0 else ""}{m:.0f}', (x[-1], yy[-1]), xytext=(0, 14 if m >= 0 else -22), textcoords="offset points", ha="center", color=FG, fontsize=15, fontweight="bold")
        ax.text(.01, .96, data.get("us", ""), transform=ax.transAxes, color=cu, fontsize=13, fontweight="bold", va="top")
        ax.text(.01, .04, data.get("them", ""), transform=ax.transAxes, color=ct, fontsize=13, fontweight="bold", va="bottom")
        scoreT.set_text(f'{data.get("us", "")} {us[min(k, len(us) - 1)]:.0f}  –  {th[min(k, len(th) - 1)]:.0f} {data.get("them", "")}   ·   {clock(min(T, L - 1))}')

    encode(fig, total + tail, lambda i: draw(min(i, total)) if i <= total else False, path, progress=progress)


# ---- 9. lineup pulse ----------------------------------------------------------------------------
def lineuppulse(data, path, progress=None, secs=30):
    """data = {"title","team","names":{id:name},"stints":[{"s","e","lineup":[ids],"pf","pa"}],"length"}. Five circles grow and shrink with each player's plus-minus."""
    st = sorted(data["stints"], key=lambda s: s["s"])
    if not st:
        raise VideoError("this game has no lineup data")
    L = data.get("length") or st[-1]["e"]
    names = data["names"]
    ids = sorted({p for s in st for p in s["lineup"]})
    def pm_at(t):
        pm = {p: 0.0 for p in ids}
        for s in st:
            if s["s"] >= t:
                break
            f = min(1.0, (t - s["s"]) / max(1, s["e"] - s["s"]))
            for p in s["lineup"]:
                pm[p] += (s["pf"] - s["pa"]) * f
        return pm
    lim = max(6.0, max(abs(v) for t in np.linspace(0, L, 60) for v in pm_at(t).values()))
    color = {p: PALETTE[k % len(PALETTE)] for k, p in enumerate(ids)}
    total = int(FPS * secs); tail = FPS * 2
    fig = _fig()
    ax = fig.add_axes([.04, .12, .92, .62]); ax.set_xlim(0, 10); ax.set_ylim(0, 5); ax.axis("off")
    _title(fig, data.get("title", "Lineup pulse"), f'{data.get("team", "")}  ·  circle size = running plus-minus, green when up, red when down'.strip(" ·"))
    _credit(fig)
    clockT = fig.text(.955, .90, "", color=FG, fontsize=24, fontweight="bold", ha="right", va="center")
    slots = {}   # player -> slot, stable while on the floor
    state = {"cur": None}
    appear = {}

    def cur_stint(t):
        c = None
        for s in st:
            if s["s"] <= t:
                c = s
            else:
                break
        return c

    def clock(t):
        q = int(t // 720) + 1 if t < 2880 else 5 + int((t - 2880) // 300)
        start = 720 * (q - 1) if q <= 4 else 2880 + 300 * (q - 5)
        ln = 720 if q <= 4 else 300
        rem = max(0, ln - (t - start))
        return f'Q{q}  {int(rem // 60)}:{int(rem % 60):02d}' if q <= 4 else f'OT{q - 4}  {int(rem // 60)}:{int(rem % 60):02d}'

    def draw(i):
        T = min(1, i / total) * (L - 1)
        s = cur_stint(T) or st[0]
        if state["cur"] is not s:
            keep = {p: slots[p] for p in s["lineup"] if p in slots}
            free = [k for k in range(5) if k not in keep.values()]
            for p in s["lineup"]:
                if p not in keep:
                    keep[p] = free.pop(0); appear[p] = i
            slots.clear(); slots.update(keep); state["cur"] = s
        ax.clear(); ax.set_xlim(0, 10); ax.set_ylim(0, 5); ax.axis("off")
        pm = pm_at(T)
        for p, k in slots.items():
            cx = 1 + k * 2
            size = 70 + 120 * abs(pm[p]) / lim
            grow = _smooth((i - appear.get(p, -99)) / (FPS * .5))
            col = GREEN if pm[p] >= 0 else "#ff5d6c"
            r = size * grow
            ax.scatter(cx, 2.6, s=r * 95, color=col, alpha=.14, linewidths=0)
            ax.scatter(cx, 2.6, s=r * 55, color=col, alpha=.85, edgecolor="white", linewidth=1.6, zorder=3)
            ax.text(cx, 2.6, f'{"+" if pm[p] > 0 else ""}{pm[p]:.0f}', ha="center", va="center", color="#06110c", fontsize=15 + 7 * abs(pm[p]) / lim, fontweight="bold", zorder=4)
            ax.text(cx, .45, names.get(p, str(p)), ha="center", color=FG, fontsize=13, fontweight="bold")
        clockT.set_text(clock(T))
        ax.text(0.05, 4.75, f'Lineup {sum(1 for x in st if x["s"] <= T)} of {len(st)}', color=MUTE, fontsize=12, va="center")

    encode(fig, total + tail, lambda i: draw(min(i, total)) if i <= total else False, path, progress=progress)


# ---- 10. standings horse race -------------------------------------------------------------------
def horserace(data, path, progress=None, secs=20):
    """data = {"title","teams":[{"abbr","wins":[running wins after each game]}]}. Teams run down the track as wins add up."""
    tms = data["teams"]
    G = max((len(t["wins"]) for t in tms), default=0)
    if G < 2:
        raise VideoError("not enough finished games for a race")
    top_w = max(t["wins"][-1] for t in tms if t["wins"]) or 1
    tms = sorted(tms, key=lambda t: t["abbr"])
    n = len(tms)
    total = int(FPS * secs); tail = FPS * 2
    fig = _fig()
    ax = fig.add_axes([.07, .11, .70, .75]); side = fig.add_axes([.8, .11, .17, .75]); side.axis("off")
    _title(fig, data.get("title", "Standings horse race"), data.get("sub", "Every team runs one step per win. Game by game."))
    _credit(fig)
    def val(t, g):
        w = t["wins"]
        if not w:
            return 0.0
        g = max(0.0, min(len(w), g))
        a = int(g)
        lo = w[a - 1] if a >= 1 else 0
        hi = w[min(a, len(w) - 1)] if a < len(w) else w[-1]
        return lo + (hi - lo) * _smooth(g - a)

    def draw(i):
        g = _smooth(min(1, i / total)) * G
        ax.clear(); ax.set_facecolor(PANEL)
        ax.set_xlim(-1, top_w * 1.06 + 1); ax.set_ylim(n - .3, -.8)
        for s in ax.spines.values():
            s.set_color(GRID)
        ax.set_yticks([]); ax.tick_params(colors=MUTE); ax.set_xlabel("Wins", color=MUTE, fontsize=12)
        ax.axvline(top_w, color=GOLD, lw=1.5, ls="--", alpha=.7)
        for k, t in enumerate(tms):
            col = TEAM_COLORS.get(t["abbr"], "#9bb0a5")
            ax.axhline(k, color=GRID, lw=.6, zorder=0)
            v = val(t, g)
            gait = abs(math.sin(i * .5 + k)) * .18
            ax.plot([max(0, v - 3.5), v], [k, k], color=col, lw=3.5, alpha=.35, solid_capstyle="round", zorder=2)
            ax.scatter(v, k - gait * .6, s=130, color=col, edgecolor="white", linewidth=1.2, zorder=4)
            ax.text(-.6, k, t["abbr"], color=col, fontsize=9.5, fontweight="bold", va="center", ha="right")
        side.clear(); side.axis("off")
        side.text(0, 1.0, f"Game {min(G, int(round(g)))}", color=FG, fontsize=26, fontweight="bold", va="top")
        ranked = sorted(tms, key=lambda t: -val(t, g))[:10]
        for r, t in enumerate(ranked):
            gp = min(len(t["wins"]), int(round(g)))
            w = int(round(val(t, g)))
            side.text(0, .90 - r * .07, f'{r + 1}. {t["abbr"]}', color=TEAM_COLORS.get(t["abbr"], FG), fontsize=13, fontweight="bold", va="top")
            side.text(.98, .90 - r * .07, f"{w}-{gp - w}", color=FG, fontsize=13, ha="right", va="top")

    encode(fig, total + tail, lambda i: draw(min(i, total)) if i <= total else False, path, progress=progress)

RENDER = {"comet": comet, "breathing": breathing, "agerace": agerace, "skyline": skyline, "barrace": barrace, "shotrain": shotrain,
          "momentum": momentum, "lineuppulse": lineuppulse, "horserace": horserace}

def render(kind, data, path, progress=None):
    if kind not in RENDER:
        from . import vidcharts2
        if kind in vidcharts2.RENDER2:
            return vidcharts2.RENDER2[kind](data, path, progress=progress)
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
    metric_names = {"pts": "Points per game", "reb": "Rebounds per game", "ast": "Assists per game", "ts": "True shooting %", "stl": "Steals per game", "blk": "Blocks per game", "min": "Minutes per game"}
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

def _pid_sql(pids):
    return (" AND s.person_id IN (%s)" % ",".join("?" * len(pids)), [int(p) for p in pids]) if pids else ("", [])

def load_shots_by_month(conn, team, season_sql, season_args, pids=None):
    """Shots from the stored games as {'months': [{'label','shots':[[x,y,made]]}]}, grouped by calendar month of the game (UTC, shifted back 8h so late games count on their own night)."""
    sql = f"""SELECT s.x,s.y,s.made,g.start_utc FROM shots s JOIN games g ON g.game_id=s.game_id
              WHERE s.team=? AND g.status=3 AND {season_sql.replace('game_id', 's.game_id')}{_pid_sql(pids)[0]} ORDER BY g.start_utc"""
    by = {}
    for x, y, m, d in conn.execute(sql, (team, *season_args, *_pid_sql(pids)[1])).fetchall():
        try:
            dt = datetime.fromisoformat(str(d).replace("Z", "+00:00"))
        except ValueError:
            continue
        key = (dt.year, dt.month) if dt.hour >= 8 else ((dt.year, dt.month) if dt.day > 1 else (dt.year - (dt.month == 1), 12 if dt.month == 1 else dt.month - 1))
        by.setdefault(key, []).append([x, y, int(m)])
    return {"months": [{"label": datetime(k[0], k[1], 1).strftime("%B %Y"), "shots": v} for k, v in sorted(by.items())]}

def load_skyline(conn, team, season_sql, season_args, metric="pts"):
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
        v = {"pts": us, "opp": them, "total": us + them}.get(metric, us)
        games.append({"label": lab, "opp": ("vs " if h == team else "@ ") + opp, "v": v, "win": us > them})
    return {"team": team, "stat": {"pts": "points scored", "opp": "points allowed", "total": "total points in the game"}.get(metric, "points scored"), "games": games}


def load_race(profiles, names, metric="pts"):
    """Running career totals by season (points or threes made), one entry per player, for the bar chart race."""
    key = {"pts": "pts_t", "fg3m": "fg3m_t"}[metric]
    players = []
    for k, (prof, name) in enumerate(zip(profiles, names)):
        run, yrs = 0, {}
        for r in _year_rows((prof or {}).get("regular")):
            if r.get(key) is None:
                raise VideoError("career totals are missing from the saved player data; delete the player_*.json files next to the database and try again")
            run += r[key]
            yrs[int(r["season"][:4]) + 1] = run
        if yrs:
            players.append({"name": name.split()[-1] if name.count(" ") < 2 else name, "color": PALETTE[k % len(PALETTE)], "years": yrs})
    if not players:
        raise VideoError("career stats are not available (the NBA site could not be reached)")
    lab = "Career points" if metric == "pts" else "Career three-pointers made"
    return {"title": lab + ", season by season", "unit": lab.lower(), "players": players, "sub": "Running regular-season totals at the end of each season."}

def load_shotrain(conn, team, season_sql, season_args, pids=None):
    sql = f"""SELECT s.x,s.y,s.made,g.start_utc FROM shots s JOIN games g ON g.game_id=s.game_id
              WHERE s.team=? AND g.status=3 AND {season_sql.replace('game_id', 's.game_id')}{_pid_sql(pids)[0]} ORDER BY g.start_utc, s.game_id, s.action_number"""
    shots, labels = [], []
    for x, y, m, d in conn.execute(sql, (team, *season_args, *_pid_sql(pids)[1])).fetchall():
        shots.append([x, y, int(m)])
        try:
            labels.append(datetime.fromisoformat(str(d).replace("Z", "+00:00")).strftime("%b %d").replace(" 0", " "))
        except ValueError:
            labels.append(str(d)[:10])
    if len(shots) > 9000:   # keep the picture readable and the render quick: an even sample, still in order
        idx = np.linspace(0, len(shots) - 1, 9000).astype(int)
        shots, labels = [shots[i] for i in idx], [labels[i] for i in idx]
    return {"team": team, "shots": shots, "labels": labels}

def _elapsed(period, clock):
    from .rates import parse_seconds
    rem = parse_seconds(clock)
    if rem is None or period is None:
        return None
    start = 720 * (period - 1) if period <= 4 else 2880 + 300 * (period - 5)
    return start + (720 if period <= 4 else 300) - rem

def pick_game(conn, team, game_id=None, need="plays"):
    """The requested game, or the team's latest finished game that has stored play-by-play. Returns (game_id, home, away)."""
    if game_id:
        r = conn.execute("SELECT game_id,home,away FROM games WHERE game_id=?", (game_id,)).fetchone()
    else:
        tbl = "plays" if need == "plays" else "stints"
        r = conn.execute(f"SELECT game_id,home,away FROM games g WHERE (home=? OR away=?) AND status=3 AND EXISTS (SELECT 1 FROM {tbl} t WHERE t.game_id=g.game_id) ORDER BY start_utc DESC LIMIT 1", (team, team)).fetchone()
    if not r:
        raise VideoError("no finished game with play-by-play is stored yet" if not game_id else "no such game")
    return tuple(r)

def load_momentum(conn, team, game_id=None):
    gid, home, away = pick_game(conn, team, game_id, "plays")
    us, them = (team, away if team == home else home) if team in (home, away) else (home, away)
    pts, last = [[0, 0, 0, 0]], 0
    for per, clk, sh, sa in conn.execute("SELECT period,clock,score_home,score_away FROM plays WHERE game_id=? AND score_home IS NOT NULL AND score_away IS NOT NULL ORDER BY action_number", (gid,)):
        t = _elapsed(per, clk)
        if t is None:
            continue
        a, b = (sh, sa) if us == home else (sa, sh)
        if (a, b) != (pts[-1][2], pts[-1][3]):
            pts.append([max(t, pts[-1][0]), a - b, a, b])
        last = max(last, t)
    L = max(2880, int(math.ceil(last / 300.0) * 300)) if last <= 2880 else 2880 + 300 * int(math.ceil((last - 2880) / 300.0))
    return {"us": us, "them": them, "points": pts, "length": L, "title": f"Momentum wave: {us} vs {them}" if us == home else f"Momentum wave: {us} at {them}"}

def load_lineups(conn, team, game_id=None):
    gid, home, away = pick_game(conn, team, game_id, "stints")
    tm = team if team in (home, away) else home
    st = []
    for s, e, pf, pa, lu in conn.execute("SELECT start_s,end_s,pf,pa,lineup FROM stints WHERE game_id=? AND team=? ORDER BY seq", (gid, tm)):
        ids = [int(x) for x in str(lu).split("-") if x.isdigit()]
        if len(ids) == 5 and e > s:
            st.append({"s": s, "e": e, "pf": pf or 0, "pa": pa or 0, "lineup": ids})
    names = {}
    for pid, nm in conn.execute("SELECT person_id,player FROM player_games WHERE game_id=? AND team=?", (gid, tm)):
        names[pid] = (nm or str(pid)).split()[-1]
    opp = away if tm == home else home
    return {"team": tm, "names": names, "stints": st, "length": st[-1]["e"] if st else 0,
            "title": f"Lineup pulse: {tm} vs {opp}" if tm == home else f"Lineup pulse: {tm} at {opp}"}

def load_horse(conn, season_sql, season_args, teams=None):
    sql = f"SELECT home,away,home_score,away_score FROM games g WHERE status=3 AND home_score IS NOT NULL AND {season_sql} ORDER BY start_utc, game_id"
    run, wins = {}, {}
    for h, a, hs, as_ in conn.execute(sql, season_args):
        for t, w in ((h, hs > as_), (a, as_ > hs)):
            wins[t] = wins.get(t, 0) + (1 if w else 0)
            run.setdefault(t, []).append(wins[t])
    keep = set(teams) if teams else None
    return {"teams": [{"abbr": t, "wins": w} for t, w in run.items() if keep is None or t in keep]}
