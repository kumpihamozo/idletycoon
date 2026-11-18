"""Mélyművek – idle bányaigazgató (Tkinter, csak a Python alapkönyvtár kell hozzá).

Indítás:  python melymuvek.py
Kezelés:  kattints a kék "Szint" táblára (fejlesztés), a ⛏ ikonra (művezető),
          a lift/raktár épületén lévő ikonokra, görgess az egérkerékkel.
"""
import colorsys
import json
import math
import time
import tkinter as tk
from pathlib import Path

SAVE = Path(__file__).with_name("melymuvek_save.json")
N, W, SH, K = 12, 360, 300, 1.34          # tárnák száma, logikai szélesség, felszín magassága, nagyítás
SUF = ["", "K", "M", "B", "T", "Qa", "Qi", "Sx", "Sp", "Oc", "No", "Dc"]
NAMES = ["Szén", "Réz", "Vas", "Ezüst", "Arany", "Rubin", "Zafír", "Ametiszt",
         "Holdkő", "Tűzkristály", "Csillámérc", "Gyémánt"]
QTY = [1, 10, 100, 0]
FONT = "Trebuchet MS"


def fmt(v):
    if v < 1000:
        return f"{v:.1f}" if v < 10 and v % 1 else str(int(v))
    e = min(len(SUF) - 1, int(math.log10(v) // 3))
    return f"{v / 10 ** (3 * e):.2f}{SUF[e]}"


def hsl(h, s, l):
    r, g, b = colorsys.hls_to_rgb((h % 360) / 360, l, s)
    return f"#{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}"


def lerp(a, b, t):
    return "#" + "".join(f"{int(a[i] + (b[i] - a[i]) * t):02x}" for i in range(3))


def fresh():
    return dict(cash=0.0, run=0.0, badges=0, sh=[{"L": 1, "m": 0}], el=1, elm=0, wh=1, whm=0,
                boostEnd=0.0, boostReady=0.0, t=time.time())


class Game:
    def __init__(self, root):
        self.root = root
        root.title("Mélyművek – idle bányaigazgató")
        root.geometry(f"{int(W * K) + 20}x820")
        root.configure(bg="#2a4d78")
        self.S = fresh()
        try:
            self.S.update(json.loads(SAVE.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
        self.stock = [0.0] * N
        self.buf = self.flow = 0.0
        self.qi, self.armed, self.hits = 0, False, []
        self.toast_job = None

        top = tk.Frame(root, bg="#3d6ca3")
        top.pack(fill="x")
        self.inc = self.pill(top, "PASSZÍV BEVÉTEL")
        self.cash = self.pill(top, "ARANY")
        bar = tk.Frame(root, bg="#3d6ca3")
        bar.pack(side="bottom", fill="x")
        self.b_boost = self.button(bar, self.use_boost, "#3f8fd0")
        self.b_tap = self.button(bar, self.tap, "#e8931f", 2)
        self.b_qty = self.button(bar, self.cycle_qty, "#3f8fd0")
        self.b_pre = self.button(bar, self.prestige, "#8a5cd0")
        self.c = tk.Canvas(root, bg="#c28b52", highlightthickness=0, width=int(W * K))
        self.c.pack(fill="both", expand=True)
        self.c.bind("<Button-1>", self.on_click)
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.c.bind_all(ev, self.on_wheel)
        self.toast_lbl = tk.Label(root, bg="#16232d", fg="white", font=(FONT, 11, "bold"), padx=12, pady=5)
        self.draw_static()

        away = time.time() - self.S["t"]
        if away > 30:
            before = self.S["cash"]
            self.advance(away)
            self.toast(f"Távollétedben +{fmt(self.S['cash'] - before)} arany")
        elif self.S["run"] == 0:
            self.toast("Bányássz, majd kattints a Szint táblára!")
        self.last = self.last_save = self.last_ui = time.time()
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.tick()

    # ---------- felület ----------
    def pill(self, parent, title):
        f = tk.Frame(parent, bg="#4aa3e8", padx=10, pady=2)
        f.pack(side="left", fill="x", expand=True, padx=6, pady=6)
        tk.Label(f, text=title, bg="#4aa3e8", fg="#ffe45e", font=(FONT, 8, "bold")).pack()
        lbl = tk.Label(f, text="0", bg="#4aa3e8", fg="white", font=(FONT, 15, "bold"))
        lbl.pack()
        return lbl

    def button(self, parent, cmd, color, weight=1):
        b = tk.Button(parent, command=cmd, bg=color, fg="white", activebackground=color, activeforeground="white",
                      relief="flat", font=(FONT, 10, "bold"), pady=8, cursor="hand2")
        b.pack(side="left", fill="x", expand=True, padx=3, pady=6, ipadx=6 * weight)
        return b

    def toast(self, msg):
        self.toast_lbl.configure(text=msg)
        self.toast_lbl.place(relx=0.5, rely=1.0, y=-64, anchor="s")
        if self.toast_job:
            self.root.after_cancel(self.toast_job)
        self.toast_job = self.root.after(2400, self.toast_lbl.place_forget)

    def need(self, cost):
        self.toast(f"Még {fmt(cost - self.S['cash'])} arany kell")

    def on_wheel(self, e):
        d = -1 if (e.num == 4 or getattr(e, "delta", 0) > 0) else 1
        self.c.yview_scroll(d * 3, "units")

    def on_click(self, e):
        x, y = self.c.canvasx(e.x) / K, self.c.canvasy(e.y) / K
        for hx, hy, hw, hh, fn in reversed(self.hits):
            if hx <= x <= hx + hw and hy <= y <= hy + hh:
                fn()
                self.refresh()
                return

    # ---------- játékmodell ----------
    def boost(self):
        return 2 if time.time() < self.S["boostEnd"] else 1

    def gm(self):
        return 1 + 0.25 * self.S["badges"]

    def rate(self, i, x):
        return 4 ** i * x["L"] * 2 ** (x["L"] // 25) * (2 if x["m"] else 1) * self.gm() * self.boost()

    def unlock(self, i): return 70 * 6 ** i
    def mgr_cost(self, i): return 300 * 6 ** i
    def up_cost(self, i, L, n): return sum(14 * 4.6 ** i * 1.07 ** (L - 1 + k) for k in range(n))
    def el_cap(self): return 10 * 1.6 ** (self.S["el"] - 1) * (2 if self.S["elm"] else 1)
    def wh_cap(self): return 8 * 1.6 ** (self.S["wh"] - 1) * (2 if self.S["whm"] else 1)
    def el_cost(self): return 90 * 1.9 ** (self.S["el"] - 1)
    def wh_cost(self): return 120 * 1.9 ** (self.S["wh"] - 1)
    def sum_rate(self): return sum(self.rate(i, x) for i, x in enumerate(self.S["sh"]))
    def eff(self): return min(self.sum_rate(), self.el_cap(), self.wh_cap())
    def tap_val(self): return 2 + 0.12 * self.sum_rate()

    def qty_for(self, i):
        q = QTY[self.qi]
        if q:
            return q
        L, n, c = self.S["sh"][i]["L"], 0, 0.0
        while n < 500:
            d = 14 * 4.6 ** i * 1.07 ** (L - 1 + n)
            if c + d > self.S["cash"]:
                break
            c += d
            n += 1
        return max(1, n)

    def sim(self, dt):
        S = self.S
        for i, x in enumerate(S["sh"]):
            r = self.rate(i, x)
            self.stock[i] = min(self.stock[i] + r * dt, r * 25 + 1)
        lift = min(self.el_cap() * dt, max(0.0, self.wh_cap() * 6 + 10 - self.buf))
        for i in range(len(S["sh"])):
            if lift <= 0:
                break
            m = min(self.stock[i], lift)
            self.stock[i] -= m
            self.buf += m
            lift -= m
        sell = min(self.buf, self.wh_cap() * dt)
        self.buf -= sell
        S["cash"] += sell
        S["run"] += sell
        self.flow = sell / dt if dt > 0 else 0

    def advance(self, sec):
        sec = min(sec, 8 * 3600)
        while sec > 0:
            d = min(sec, 5)
            self.sim(d)
            sec -= d

    def buy_up(self, i):
        x, n = self.S["sh"][i], self.qty_for(i)
        c = self.up_cost(i, x["L"], n)
        if self.S["cash"] < c:
            return self.need(c)
        self.S["cash"] -= c
        old, x["L"] = x["L"], x["L"] + n
        if x["L"] // 25 > old // 25:
            self.toast("Mérföldkő! A tárna termelése ×2")

    def hire(self, i):
        x, c = self.S["sh"][i], self.mgr_cost(i)
        if x["m"]:
            return
        if self.S["cash"] < c:
            return self.need(c)
        self.S["cash"] -= c
        x["m"] = 1
        self.toast("Művezető felvéve: ×2 termelés")

    def glob(self, k):
        S = self.S
        if (k == "elm" and S["elm"]) or (k == "whm" and S["whm"]):
            return
        cost = {"el": self.el_cost(), "wh": self.wh_cost(), "elm": 3000, "whm": 4000}[k]
        if S["cash"] < cost:
            return self.need(cost)
        S["cash"] -= cost
        if k in ("el", "wh"):
            S[k] += 1
        else:
            S[k] = 1
        self.toast({"el": "A lift gyorsabb!", "wh": "A raktár gyorsabb!"}.get(k, "Vezető felvéve: ×2 kapacitás"))

    def new_shaft(self):
        i, c = len(self.S["sh"]), self.unlock(len(self.S["sh"]))
        if self.S["cash"] < c:
            return self.need(c)
        self.S["cash"] -= c
        self.S["sh"].append({"L": 1, "m": 0})
        self.toast(f"{NAMES[i]}-tárna megnyitva!")

    def tap(self):
        v = self.tap_val()
        self.S["cash"] += v
        self.S["run"] += v
        self.refresh()

    def cycle_qty(self):
        self.qi = (self.qi + 1) % len(QTY)
        self.refresh()

    def use_boost(self):
        if time.time() >= self.S["boostReady"]:
            self.S["boostEnd"] = time.time() + 30
            self.S["boostReady"] = time.time() + 120
            self.toast("Lendület: 30 mp-ig ×2 termelés")
        self.refresh()

    def prestige(self):
        gain = int(math.sqrt(self.S["run"] / 2e6))
        if gain < 1:
            return
        if not self.armed:
            self.armed = True
            self.root.after(4000, self.disarm)
        else:
            badges = self.S["badges"] + gain
            self.S = fresh()
            self.S["badges"] = badges
            self.stock = [0.0] * N
            self.buf, self.armed = 0.0, False
            self.toast(f"Újjászületés! Szorzó: ×{self.gm():.2f}")
        self.refresh()

    def disarm(self):
        self.armed = False
        self.refresh()

    def refresh(self):
        S, now = self.S, time.time()
        self.cash.configure(text=fmt(S["cash"]))
        self.inc.configure(text=f"{fmt(self.eff())}/mp")
        if now < S["boostEnd"]:
            self.b_boost.configure(text=f"⚡ {int(S['boostEnd'] - now) + 1}", state="disabled")
        elif now < S["boostReady"]:
            self.b_boost.configure(text=f"⏳ {int(S['boostReady'] - now) + 1}", state="disabled")
        else:
            self.b_boost.configure(text="⚡ ×2", state="normal")
        self.b_tap.configure(text=f"⛏ BÁNYÁSSZ +{fmt(self.tap_val())}")
        self.b_qty.configure(text=f"×{QTY[self.qi]}" if QTY[self.qi] else "max")
        gain = int(math.sqrt(S["run"] / 2e6))
        self.b_pre.configure(text="Biztos?" if self.armed else f"✦ +{gain}", state="normal" if gain else "disabled")

    def save(self):
        self.S["t"] = time.time()
        try:
            SAVE.write_text(json.dumps(self.S, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass

    def close(self):
        self.save()
        self.root.destroy()

    def tick(self):
        now = time.time()
        dt = now - self.last
        self.last = now
        if dt > 1:
            self.advance(dt)
        else:
            self.sim(dt)
        self.draw(now)
        if now - self.last_ui > 0.2:
            self.last_ui = now
            self.refresh()
        if now - self.last_save > 10:
            self.last_save = now
            self.save()
        self.root.after(33, self.tick)

    # ---------- rajzolás ----------
    def rect(self, x, y, w, h, fill, out="", tag="d", wd=1):
        self.c.create_rectangle(x * K, y * K, (x + w) * K, (y + h) * K, fill=fill, outline=out, width=wd, tags=tag)

    def oval(self, x, y, r, fill, out="", tag="d", rx=None):
        rx = rx or r
        self.c.create_oval((x - rx) * K, (y - r) * K, (x + rx) * K, (y + r) * K, fill=fill, outline=out, tags=tag)

    def poly(self, pts, fill, out="", tag="d", smooth=False):
        self.c.create_polygon([v * K for p in pts for v in p], fill=fill, outline=out, smooth=smooth, tags=tag)

    def arc(self, x, y, r, start, ext, fill, tag="d"):
        self.c.create_arc((x - r) * K, (y - r) * K, (x + r) * K, (y + r) * K, start=start, extent=ext,
                          fill=fill, outline="", style="pieslice", tags=tag)

    def line(self, x1, y1, x2, y2, col, w=2, tag="d"):
        self.c.create_line(x1 * K, y1 * K, x2 * K, y2 * K, fill=col, width=w * K, capstyle="round", tags=tag)

    def rr(self, x, y, w, h, r, fill, out=""):
        pts = [(x + r, y), (x + w - r, y), (x + w, y), (x + w, y + r), (x + w, y + h - r), (x + w, y + h),
               (x + w - r, y + h), (x + r, y + h), (x, y + h), (x, y + h - r), (x, y + r), (x, y)]
        self.poly(pts, fill, out, smooth=True)

    def txt(self, s, x, y, sz, col="white", anchor="center"):
        f = (FONT, max(6, int(sz * K * 0.78)), "bold")
        self.c.create_text(x * K + 1, y * K + 1, text=str(s), font=f, fill="#16232d", anchor=anchor, tags="d")
        self.c.create_text(x * K, y * K, text=str(s), font=f, fill=col, anchor=anchor, tags="d")

    def coin(self, x, y, r):
        self.oval(x, y, r, "#f6b100", "#a96a00")
        self.c.create_text(x * K, y * K, text="$", font=(FONT, max(6, int(r * K * 1.3)), "bold"), fill="#a96a00", tags="d")

    def btn(self, x, y, w, h, label, fn, on, sz=12):
        self.hits.append((x, y, w, h, fn))
        self.rr(x, y, w, h, 6, "#3f8fd0" if on else "#6b7b86", "#d6efff")
        self.txt(label, x + w / 2, y + h / 2, sz)

    def person(self, x, y, r, body, hair, hat=None, tie=None):
        hy = y - r * 2.7
        for dx in (-0.6, 0.1):
            self.rect(x + dx * r, y - r * 0.7, r * 0.5, r * 0.7, "#2a3440")
        self.rect(x - r * 0.75, y - r * 1.9, r * 1.5, r * 1.3, body)
        if tie:
            self.rect(x - r * 0.12, y - r * 1.9, r * 0.24, r * 0.9, tie)
        self.oval(x, hy, r, "#f2c29b", "#5a3a2a")
        self.arc(x, hy + r * 0.2, r * 0.55, 180, 180, "white")
        for s in (-1, 1):
            self.oval(x + s * r * 0.4, hy - r * 0.25, r * 0.24, "white")
            self.oval(x + s * r * 0.4, hy - r * 0.2, r * 0.1, "#222")
        if hat:
            self.arc(x, hy - r * 0.25, r * 1.05, 0, 180, hat)
            self.rect(x - r * 0.2, hy - r * 0.38, r * 1.5, r * 0.3, hat)
        else:
            self.arc(x, hy - r * 0.3, r * 1.02, 0, 180, hair)

    def draw_static(self):
        t = "s"
        for b in range(30):
            f = b / 30
            col = lerp((0x6f, 0xdc, 0xf0), (0xc3, 0xec, 0xee), f / .6) if f < .6 else lerp((0xc3, 0xec, 0xee), (0xdc, 0xf3, 0xd2), (f - .6) / .4)
            self.rect(0, b * 250 / 30, W, 250 / 30 + 1, col, tag=t)
        for k in range(9):
            a = k * math.pi / 4.5
            self.poly([(190, 150), (190 + math.cos(a) * 330 - 12, 150 + math.sin(a) * 330),
                       (190 + math.cos(a) * 330 + 12, 150 + math.sin(a) * 330)], "#d4f2ec", tag=t) if math.sin(a) < 0 else None
        self.oval(190, 150, 22, "#fff6a8", tag=t)
        for cx, b, w, h, col in ((110, 250, 150, 110, "#9fb6d3"), (235, 250, 170, 150, "#a9bfdb"), (335, 250, 120, 95, "#98b0cf")):
            self.poly([(cx - w / 2, b), (cx, b - h), (cx + w / 2, b)], col, tag=t)
            self.poly([(cx - w * .17, b - h * .65), (cx, b - h), (cx + w * .17, b - h * .65), (cx + w * .05, b - h * .57),
                       (cx - w * .06, b - h * .66)], "#f4faff", tag=t)
        self.poly([(0, 215), (120, 200), (200, 225), (290, 208), (360, 222), (360, 252), (0, 252)], "#7cc76a", tag=t, smooth=True)
        for x, y, s in ((8, 250, 1.1), (128, 250, .8), (226, 250, .9), (348, 250, 1.2)):
            self.rect(x - 2, y - 8, 4, 8, "#5a3b25", tag=t)
            for k in range(3):
                self.poly([(x - 14 * s + k * 2, y - 8 - k * 18 * s), (x, y - 34 * s - k * 18 * s), (x + 14 * s - k * 2, y - 8 - k * 18 * s)], "#2f6d52", tag=t)
        for x, y in ((40, 50), (270, 40), (310, 95)):
            for k, d in enumerate((0, 14, 28)):
                self.oval(x + d, y - (6 if k == 1 else 0), 8, "#f2fbfb", tag=t, rx=14)
        self.rect(0, 254, W, SH - 254, "#c28b52", tag=t)
        self.rect(0, 250, W, 6, "#86d63a", tag=t)
        for x in range(-6, W, 46):
            self.oval(x + 24, 262, 9, "#9fb2c4", "#5f7488", tag=t, rx=22)

    def building(self, x):
        self.poly([(x - 6, 100), (x + 6, 84), (x + 74, 84), (x + 86, 100)], "#d9461f", "#16232d")
        self.rr(x, 100, 80, 152, 5, "#4f7f95", "#16232d")
        self.rr(x + 6, 106, 68, 62, 4, "#6aa0b5", "#2d5568")
        self.rect(x + 24, 112, 32, 18, "#1b2a33")
        for k in range(4):
            self.rect(x + 25, 114 + k * 4, 30, 1.5, "#34505d")
        self.rect(x, 174, 80, 5, "#16232d")

    def window(self, x, hired, draw, key, cost):
        self.rr(x + 16, 190, 48, 62, 8, "#1b2a33", "#6aa0b5")
        if hired:
            draw()
        else:
            self.txt("Vezető", x + 40, 210, 12, "#cfe3ee")
            self.btn(x + 20, 224, 40, 20, fmt(cost), lambda: self.glob(key), self.S["cash"] >= cost, 10)

    def draw(self, t):
        S, c = self.S, self.c
        c.delete("d")
        self.hits = []
        rc = len(S["sh"]) + (1 if len(S["sh"]) < N else 0)
        H = 272 + rc * 104 + 16
        c.configure(scrollregion=(0, 0, W * K, H * K))
        self.rect(0, SH, W, H - SH, "#c28b52")
        stock_total = sum(self.stock)
        for i in range(rc):
            R, ty = 272 + i * 104, 272 + i * 104 + 34
            x = S["sh"][i] if i < len(S["sh"]) else None
            for k in range(7):
                self.rect(120 + (k * 43 + i * 17) % 230, R + 6 + (k * 9) % 22, 7, 3, "#b57d47")
            self.rect(100, ty, 260, 56, "#3a393c" if x else "#2b2a2d")
            self.rect(100, ty + 53, 260, 3, "#d49a78")
            if not x:
                cost = self.unlock(i)
                self.btn(125, ty + 10, 190, 36, f"Új tárna: {NAMES[i]} · {fmt(cost)}", self.new_shaft, S["cash"] >= cost, 13)
                continue
            for bx, bw in ((108, 18), (224, 14)):
                self.rect(bx + 4, ty, 6, 53, "#8a5b30")
                self.rect(bx, ty, bw, 5, "#8a5b30")
            self.oval(180, ty + 6, 3, "#ffe27a")
            self.rect(266, ty, 94, 53, hsl(12 + i * 28, .45, .36))
            for k in range(9):
                self.oval(276 + (k * 23 + i * 7) % 76, ty + 8 + (k * 17) % 38, 3.2, "#2b2321")
            self.rr(110, ty + 31, 24, 22, 2, "#a9743d", "#5b3a1c")
            self.coin(116, ty + 22, 6)
            self.txt(fmt(self.stock[i]), 125, ty + 22, 12, anchor="w")
            if x["m"]:
                self.person(160, ty + 53, 8, "#f4f7f9", "#7a4a2a", None, "#3ec3d6")
            for k in range(min(1 + x["L"] // 15, 3)):
                mx, a = 198 + k * 28, math.sin(t * 5 + k * 1.3)
                self.line(mx + 6, ty + 38, mx + 16 + a * 3, ty + 30 + a * 6, "#7a5a36")
                self.poly([(mx + 14 + a * 3, ty + 26 + a * 6), (mx + 22 + a * 3, ty + 32 + a * 6), (mx + 15 + a * 3, ty + 36 + a * 6)], "#9fe3ff")
                self.person(mx, ty + 53, 8, "#f5d22a", "#f5d22a", "#f5d22a")
                self.oval(mx, ty + 20, 1.8, "white")
            mc = self.mgr_cost(i)
            if x["m"]:
                self.rr(190, R + 2, 26, 26, 6, "#3a9a62", "#d6ffe6")
                self.txt("✓", 203, R + 15, 15)
            else:
                self.btn(190, R + 2, 26, 26, "⛏", lambda i=i: self.hire(i), S["cash"] >= mc, 15)
                self.txt(fmt(mc), 203, R + 38, 9, "#ffe27a" if S["cash"] >= mc else "#c9d3d8")
            n = self.qty_for(i)
            cost = self.up_cost(i, x["L"], n)
            on = S["cash"] >= cost
            self.hits.append((300, ty + 4, 56, 56, lambda i=i: self.buy_up(i)))
            self.rr(304, ty + 6, 48, 40, 7, "#2f8de0" if on else "#6b7b86", "#d6efff")
            self.txt("Szint", 328, ty + 15, 10)
            self.txt(x["L"], 328, ty + 33, 17)
            self.txt((f"×{n} " if n > 1 else "") + fmt(cost), 328, ty + 52, 9, "#ffe27a" if on else "#c9d3d8")
        # lift akna
        self.rect(34, 252, 68, H - 252, "#1f2d35", "#0e171d", wd=2)
        for i in range(rc):
            ty = 272 + i * 104 + 34
            self.rr(52, ty + 4, 32, 40, 4, "#37454d", "#1d2a31")
            self.txt(i + 1, 68, ty + 24, 16, "#8ea3ad")
        cy = 258 + (math.sin(t * .45) * .5 + .5) * max(0, rc * 104 - 90)
        self.rr(40, cy, 56, 68, 9, "#27424f", "#7fb2c8")
        self.coin(52, cy + 11, 5.5)
        self.txt(fmt(min(self.el_cap() * 1.5, stock_total)), 60, cy + 11, 12, anchor="w")
        self.person(68, cy + 65, 9, "#d83a2a", "#d83a2a", "#d83a2a")
        # felszíni épületek
        self.building(28)
        self.building(252)
        self.coin(36, 68, 8)
        self.txt(fmt(self.buf), 48, 68, 16, anchor="w")
        self.txt(f"+{fmt(self.eff())}/mp", 292, 68, 14, "#ffe27a")
        for bx, key, icon, lvl, cost in ((55, "el", "$↓", S["el"], self.el_cost()), (279, "wh", "▤", S["wh"], self.wh_cost())):
            ok = S["cash"] >= cost
            self.btn(bx, 146, 26, 24, icon, lambda k=key: self.glob(k), ok, 13)
            self.txt(f"L{lvl} · {fmt(cost)}", bx + 13, 186, 9, "#ffe27a" if ok else "#c9d3d8")
        self.window(28, S["elm"], lambda: self.person(68, 250, 11, "#f4f7f9", "#8a4a28", None, "#3ec3d6"), "elm", 3000)
        self.window(252, S["whm"], lambda: self.person(292, 250, 11, "#3b4e66", "#4a2e1e", None, "#f3d12a"), "whm", 4000)
        # csatorna, hulló érc, hordár kocsival
        self.rect(108, 148, 16, 9, "#3b6d86")
        self.poly([(114, 160), (144, 160), (138, 170), (120, 170)], "#e8582a")
        if self.flow > .01:
            for k in range(6):
                p = (t * 1.6 + k / 6) % 1
                self.oval(128 + math.sin(k * 3) * 4, 172 + p * 72, 2.5, "#2b2b30")
        u = (t * .14) % 1
        px, d = (135 + u * 2 * 100, -1) if u < .5 else (235 - (u - .5) * 2 * 100, 1)
        self.rr(px + d * 14 - 10, 236, 20, 12, 2, "#5b7482", "#2b3d47")
        for off in (-5, 5):
            self.oval(px + d * 14 + off, 250, 2.5, "#222")
        if self.buf > 1 and u < .5:
            for k in range(4):
                self.oval(px + d * 14 - 6 + k * 4, 235, 2.6, "#2b2b30")
        self.person(px, 250, 8, "#f5822a", "#f5822a", "#f5822a")


def main():
    root = tk.Tk()
    Game(root)
    root.mainloop()


if __name__ == "__main__":
    main()
