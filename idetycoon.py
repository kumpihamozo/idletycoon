"""Neon Nights: a small Roblox-style, walk-around idle tycoon.

Run with Python 3. The game uses Tkinter from the standard library.
The fictional club is an adult venue; gameplay is about building and managing it.
"""

from __future__ import annotations

import json
import random
import time
import tkinter as tk
from copy import deepcopy
from pathlib import Path
from tkinter import messagebox, ttk


SAVE_FILE = Path(__file__).with_name("neon_nights_save.json")
WORLD_WIDTH = 2200
WORLD_HEIGHT = 1350
BG = "#10111b"
PANEL = "#1a1c2b"
TEXT = "#f4f3fb"
MUTED = "#a4a8bd"
PINK = "#ff4fa3"
CYAN = "#59e1e8"
GREEN = "#76e3a1"
GOLD = "#ffd166"
PLAYER_SPEED = 245.0
COLLECTOR_POSITION = (270, 445)

DEFAULT_STATE = {
	"cash": 0.0,
	"reputation": 10.0,
	"guests": 0,
	"guest_fraction": 0.0,
	"night": 1,
	"performers": 0,
	"bartenders": 0,
	"security": 0,
	"interior": 0,
	"marketing": 0,
	"vip": 0,
	"manager": 0,
	"venue": 0,
	"fame": 0,
	"milestones": [],
	"buildings": [],
	"uncollected": 0.0,
	"player_x": 220.0,
	"player_y": 330.0,
	"last_saved": time.time(),
}

BUILD_PADS = [
	{"id": "dropper_1", "title": "Első pénzgyártó", "short": "STARTER DROPPER", "description": "Ingyenes kezdő gép • $2/mp", "cost": 0, "needs": (), "pos": (410, 330), "color": "#a56cff"},
	{"id": "dropper_2", "title": "Gyors dropper", "short": "GYORS DROPPER", "description": "Még több pénz • +$6/mp", "cost": 250, "needs": ("dropper_1",), "pos": (630, 330), "color": "#48a8ff"},
	{"id": "conveyor", "title": "Neon futószalag", "short": "FUTÓSZALAG", "description": "A dropper gépek 35%-kal gyorsabban termelnek.", "cost": 600, "needs": ("dropper_2",), "pos": (850, 330), "color": "#ffd166"},
	{"id": "dropper_3", "title": "Prémium dropper", "short": "PRÉMIUM DROPPER", "description": "Erős pénzgyártó • +$18/mp", "cost": 1200, "needs": ("conveyor",), "pos": (1070, 330), "color": "#63d69a"},
	{"id": "interior", "title": "Klubbelső", "short": "KLUBBELSŐ", "description": "Növeli a klub színvonalát.", "cost": 900, "needs": ("dropper_3",), "pos": (1290, 330), "color": "#ff70c5"},
	{"id": "neon_sign", "title": "Neon klubtábla", "short": "NEON TÁBLA", "description": "A gépek termelése 20%-kal nő.", "cost": 1800, "needs": ("interior",), "pos": (1510, 330), "color": "#59e1e8"},
	{"id": "performers", "title": "Fellépőcsapat", "short": "FELLÉPŐCSAPAT", "description": "Több vendég és extra bevétel.", "cost": 800, "needs": ("dropper_1",), "pos": (470, 570), "color": "#e783ff"},
	{"id": "bartenders", "title": "Klubpult", "short": "KLUBPULT", "description": "A vendégek többet költenek.", "cost": 650, "needs": ("interior",), "pos": (1290, 570), "color": "#f7a94b"},
	{"id": "security", "title": "Biztonsági pont", "short": "BIZTONSÁG", "description": "Biztonságosabb klub, jobb hírnév.", "cost": 500, "needs": ("dropper_1",), "pos": (470, 810), "color": "#5795ff"},
	{"id": "marketing", "title": "Hirdetőtábla", "short": "MARKETING", "description": "Több érdeklődő érkezik.", "cost": 900, "needs": ("neon_sign",), "pos": (1510, 570), "color": "#fa6d83"},
	{"id": "vip", "title": "VIP-részleg", "short": "VIP RÉSZLEG", "description": "Prémium vendégélmény és bevétel.", "cost": 3000, "needs": ("bartenders",), "pos": (1290, 810), "color": "#d8b7ff"},
	{"id": "auto_collector", "title": "Automata pénzgyűjtő", "short": "AUTO GYŰJTŐ", "description": "Automatikusan begyűjti a szalag pénzét.", "cost": 3500, "needs": ("conveyor",), "pos": (850, 570), "color": "#55e4d1"},
	{"id": "manager", "title": "Üzletvezető", "short": "ÜZLETVEZETŐ", "description": "Távollétedben is hatékonyabb működés.", "cost": 5000, "needs": ("marketing",), "pos": (1510, 810), "color": "#ffffff"},
	{"id": "venue", "title": "Második telek", "short": "ÚJ TELEK", "description": "Nagyobb klub és több vendég.", "cost": 15000, "needs": ("vip",), "pos": (1750, 570), "color": "#ff72a8"},
	{"id": "upper_floor", "title": "Emeletbővítés", "short": "EMELET", "description": "Nagy bővítés a klubbirodalomnak.", "cost": 12000, "needs": ("venue",), "pos": (1750, 810), "color": "#77d5ff"},
]
BUILD_PAD_BY_ID = {pad["id"]: pad for pad in BUILD_PADS}


def money(amount: float) -> str:
	return f"${amount:,.0f}"


class NeonNightsGame:
	def __init__(self, root: tk.Tk) -> None:
		self.root = root
		self.root.title("Neon Nights — Walk-around Tycoon")
		self.root.geometry("1280x820")
		self.root.minsize(1000, 680)
		self.root.configure(bg=BG)
		self.state = self.load_game()
		self.messages: list[str] = []
		self.keys_down: set[str] = set()
		self.walk_target: tuple[float, float] | None = None
		self.near_pad: str | None = None
		self.last_move_time = time.time()
		self.last_tick = time.time()
		self.last_event = time.time()
		self.boost_until = 0.0
		self.boost_multiplier = 1.0
		self.closing = False
		self.state.setdefault("buildings", [])
		self.state.setdefault("uncollected", 0.0)
		self.state.setdefault("guest_fraction", 0.0)
		self.state.setdefault("player_x", 220.0)
		self.state.setdefault("player_y", 330.0)
		self.configure_styles()
		self.build_ui()
		self.apply_offline_progress()
		self.check_milestones()
		self.log("Üdv a Neon Nights telekén! Sétálj az első zöld körre az építéshez.")
		self.refresh()
		self.root.protocol("WM_DELETE_WINDOW", self.close_game)
		self.root.after(30, self.move_player)
		self.root.after(1000, self.tick)

	def configure_styles(self) -> None:
		style = ttk.Style()
		style.theme_use("clam")
		style.configure("Neon.Horizontal.TProgressbar", troughcolor="#33364a",
						background=PINK, bordercolor="#33364a", lightcolor=PINK,
						darkcolor=PINK)

	def load_game(self) -> dict:
		state = deepcopy(DEFAULT_STATE)
		try:
			if SAVE_FILE.exists():
				loaded = json.loads(SAVE_FILE.read_text(encoding="utf-8"))
				for key in state:
					if key in loaded:
						state[key] = loaded[key]
		except (OSError, ValueError, TypeError):
			pass
		return state

	def save_game(self) -> None:
		self.state["last_saved"] = time.time()
		try:
			SAVE_FILE.write_text(json.dumps(self.state, ensure_ascii=False, indent=2), encoding="utf-8")
		except OSError:
			self.log("A mentés nem sikerült — ellenőrizd a mappa jogosultságait.")

	def apply_offline_progress(self) -> None:
		elapsed = max(0.0, min(time.time() - float(self.state["last_saved"]), 8 * 3600))
		if elapsed < 5:
			return
		earned = self.income_per_second() * elapsed
		if self.is_built("auto_collector"):
			self.state["cash"] += earned
		else:
			self.state["uncollected"] += earned
		guest_total = float(self.state.get("guest_fraction", 0.0)) + self.guests_per_second() * elapsed
		self.state["guests"] += int(guest_total)
		self.state["guest_fraction"] = guest_total % 1
		self.log(f"Amíg távol voltál ({int(elapsed // 60)} perc), {money(earned)} gyűlt össze.")

	def build_ui(self) -> None:
		header = tk.Frame(self.root, bg=BG)
		header.pack(fill="x", padx=22, pady=(14, 8))
		tk.Label(header, text="NEON NIGHTS", bg=BG, fg=PINK,
				 font=("Segoe UI", 22, "bold")).pack(side="left")
		tk.Label(header, text="  WALK-AROUND TYCOON", bg=BG, fg=MUTED,
				 font=("Segoe UI", 10, "bold")).pack(side="left", pady=(7, 0))
		self.night_label = tk.Label(header, text="", bg=BG, fg=GOLD,
									font=("Segoe UI", 11, "bold"))
		self.night_label.pack(side="right")

		stats = tk.Frame(self.root, bg=BG)
		stats.pack(fill="x", padx=18, pady=(0, 10))
		self.cash_label = self.stat_card(stats, "KÉSZPÉNZ", GREEN)
		self.rate_label = self.stat_card(stats, "TERMELÉS / MP", CYAN)
		self.guest_label = self.stat_card(stats, "VENDÉGEK", PINK)
		self.rep_label = self.stat_card(stats, "HÍRNÉV", GOLD)

		body = tk.Frame(self.root, bg=BG)
		body.pack(fill="both", expand=True, padx=22, pady=(0, 8))
		body.columnconfigure(0, weight=1)
		body.columnconfigure(1, weight=0)
		body.rowconfigure(0, weight=1)
		self.world_canvas = tk.Canvas(body, bg="#78ad68", bd=0, highlightthickness=0,
									  cursor="crosshair")
		self.world_canvas.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
		self.world_canvas.bind("<Configure>", lambda _event: self.draw_world())
		self.world_canvas.bind("<Button-1>", self.set_walk_target)
		self.world_canvas.bind("<KeyPress>", self.key_down)
		self.world_canvas.bind("<KeyRelease>", self.key_up)
		self.world_canvas.focus_set()

		right = tk.Frame(body, bg=BG, width=286)
		right.grid(row=0, column=1, sticky="nsew")
		right.grid_propagate(False)
		self.make_section(right, "MOZGÁS", "Sétálj rá a zöld karikákra!")
		controls = tk.Frame(right, bg=PANEL, padx=11, pady=9)
		controls.pack(fill="x", pady=(6, 10))
		tk.Label(controls, text="WASD / nyilak: séta\nKattintás: odasétálás\nZöld kör: automatikus építés",
				 bg=PANEL, fg=TEXT, font=("Segoe UI", 9), justify="left").pack(anchor="w")
		self.make_section(right, "KÖVETKEZŐ ÉPÍTÉS", "A világban keresd a zöld kört.")
		self.next_building = tk.Label(right, text="", bg=PANEL, fg=GREEN,
									  font=("Segoe UI", 9, "bold"), justify="left",
								  anchor="nw", wraplength=250, padx=11, pady=9)
		self.next_building.pack(fill="x", pady=(6, 10))
		self.make_section(right, "PÉNZGYŰJTŐ", "A dropper mellett találod.")
		self.collect_label = tk.Label(right, text="", bg=PANEL, fg=GOLD,
									  font=("Segoe UI", 9, "bold"), justify="left",
								  anchor="nw", wraplength=250, padx=11, pady=9)
		self.collect_label.pack(fill="x", pady=(6, 10))
		self.make_section(right, "AKCIÓK", "")
		actions = tk.Frame(right, bg=PANEL, padx=8, pady=7)
		actions.pack(fill="x", pady=(6, 10))
		self.small_action(actions, "🎉 Tematikus est  $350", self.theme_night)
		self.small_action(actions, "🍸 Boldog óra  $200", self.happy_hour)
		self.small_action(actions, "📣 Közösségi kampány  $500", self.social_campaign)
		self.make_section(right, "KÖVETKEZŐ MÉRFÖLDKŐ", "")
		goal = tk.Frame(right, bg=PANEL, padx=10, pady=9)
		goal.pack(fill="x", pady=(6, 10))
		self.goal_title = tk.Label(goal, text="", bg=PANEL, fg=TEXT,
								   font=("Segoe UI", 9, "bold"), anchor="w")
		self.goal_title.pack(fill="x")
		self.goal_bar = ttk.Progressbar(goal, style="Neon.Horizontal.TProgressbar",
										maximum=100, mode="determinate")
		self.goal_bar.pack(fill="x", pady=7)
		self.goal_detail = tk.Label(goal, text="", bg=PANEL, fg=MUTED,
									font=("Segoe UI", 8), anchor="w")
		self.goal_detail.pack(fill="x")
		self.make_section(right, "KLUBNAPLÓ", "")
		log_panel = tk.Frame(right, bg=PANEL, padx=9, pady=7)
		log_panel.pack(fill="both", expand=True, pady=(6, 0))
		self.log_text = tk.Text(log_panel, bg=PANEL, fg=MUTED, bd=0,
								font=("Segoe UI", 8), wrap="word", height=5,
								state="disabled", highlightthickness=0)
		self.log_text.pack(fill="both", expand=True)

		footer = tk.Frame(self.root, bg=BG)
		footer.pack(fill="x", padx=22, pady=(0, 8))
		tk.Label(footer, text="Építés: sétálj a zöld körre  •  Új játék visszaállítja a telket",
				 bg=BG, fg="#777b92", font=("Segoe UI", 8)).pack(side="left")
		tk.Button(footer, text="Új játék", command=self.reset_game).pack(side="right")

	def stat_card(self, parent: tk.Widget, title: str, color: str) -> tk.Label:
		card = tk.Frame(parent, bg=PANEL, padx=13, pady=8)
		card.pack(side="left", fill="x", expand=True, padx=5)
		tk.Label(card, text=title, bg=PANEL, fg=MUTED,
				 font=("Segoe UI", 8, "bold")).pack(anchor="w")
		label = tk.Label(card, text="", bg=PANEL, fg=color,
						font=("Segoe UI", 16, "bold"))
		label.pack(anchor="w", pady=(2, 0))
		return label

	def make_section(self, parent: tk.Widget, title: str, subtitle: str) -> None:
		tk.Label(parent, text=title, bg=BG, fg=TEXT,
				 font=("Segoe UI", 10, "bold")).pack(anchor="w")
		if subtitle:
			tk.Label(parent, text=subtitle, bg=BG, fg=MUTED,
					 font=("Segoe UI", 8)).pack(anchor="w", pady=(1, 0))

	def small_action(self, parent: tk.Widget, text: str, command) -> None:
		tk.Button(parent, text=text, command=command).pack(fill="x", pady=2)

	def is_built(self, key: str) -> bool:
		return key in self.state.get("buildings", []) or int(self.state.get(key, 0)) > 0

	def pad_unlocked(self, pad: dict) -> bool:
		return all(self.is_built(need) for need in pad["needs"])

	def buy_pad(self, key: str) -> bool:
		pad = BUILD_PAD_BY_ID[key]
		if self.is_built(key) or not self.pad_unlocked(pad):
			return False
		if self.state["cash"] < pad["cost"]:
			self.log(f"Még {money(pad['cost'] - self.state['cash'])} kell ehhez az építéshez.")
			return False
		self.state["cash"] -= pad["cost"]
		self.state.setdefault("buildings", []).append(key)
		if key in ("performers", "bartenders", "security", "interior", "marketing", "vip", "manager", "venue"):
			self.state[key] = int(self.state.get(key, 0)) + 1
		if key == "security":
			self.state["reputation"] += 1.5
		elif key in ("interior", "vip", "venue", "neon_sign"):
			self.state["reputation"] += 1
		self.log(f"Felépült: {pad['title']}!")
		self.refresh()
		return True

	def key_down(self, event) -> None:
		key = event.keysym.lower()
		if key in ("w", "a", "s", "d", "up", "down", "left", "right"):
			self.keys_down.add(key)
			self.walk_target = None

	def key_up(self, event) -> None:
		self.keys_down.discard(event.keysym.lower())

	def set_walk_target(self, event) -> None:
		self.world_canvas.focus_set()
		camera_x, camera_y = self.camera_offset()
		target_x = max(40, min(WORLD_WIDTH - 40, event.x + camera_x))
		target_y = max(40, min(WORLD_HEIGHT - 40, event.y + camera_y))
		self.walk_target = (target_x, target_y)

	def camera_offset(self) -> tuple[float, float]:
		width = max(1, self.world_canvas.winfo_width())
		height = max(1, self.world_canvas.winfo_height())
		camera_x = max(0, min(WORLD_WIDTH - width, self.state["player_x"] - width / 2))
		camera_y = max(0, min(WORLD_HEIGHT - height, self.state["player_y"] - height / 2))
		return camera_x, camera_y

	def move_player(self) -> None:
		if self.closing:
			return
		now = time.time()
		elapsed = min(0.06, max(0.0, now - self.last_move_time))
		self.last_move_time = now
		dx = float("d" in self.keys_down or "right" in self.keys_down) - float("a" in self.keys_down or "left" in self.keys_down)
		dy = float("s" in self.keys_down or "down" in self.keys_down) - float("w" in self.keys_down or "up" in self.keys_down)
		if dx or dy:
			self.walk_target = None
		elif self.walk_target:
			target_x, target_y = self.walk_target
			dx, dy = target_x - self.state["player_x"], target_y - self.state["player_y"]
			if dx * dx + dy * dy < 10 * 10:
				self.walk_target = None
				dx = dy = 0
		if dx or dy:
			length = (dx * dx + dy * dy) ** 0.5
			self.state["player_x"] = max(35, min(WORLD_WIDTH - 35,
				self.state["player_x"] + dx / length * PLAYER_SPEED * elapsed))
			self.state["player_y"] = max(35, min(WORLD_HEIGHT - 35,
				self.state["player_y"] + dy / length * PLAYER_SPEED * elapsed))
		self.check_proximity()
		self.draw_world()
		self.root.after(30, self.move_player)

	def check_proximity(self) -> None:
		px, py = self.state["player_x"], self.state["player_y"]
		nearby = None
		for pad in BUILD_PADS:
			if self.is_built(pad["id"]) or not self.pad_unlocked(pad):
				continue
			x, y = pad["pos"]
			if (px - x) ** 2 + (py - y) ** 2 <= 39 ** 2:
				nearby = pad["id"]
				break
		if nearby and nearby != self.near_pad:
			self.buy_pad(nearby)
		self.near_pad = nearby
		cx, cy = COLLECTOR_POSITION
		if self.is_built("dropper_1") and not self.is_built("auto_collector"):
			if (px - cx) ** 2 + (py - cy) ** 2 <= 40 ** 2 and self.state["uncollected"] > 0:
				self.collect_cash()

	def draw_world(self) -> None:
		if not hasattr(self, "world_canvas"):
			return
		canvas = self.world_canvas
		width, height = max(1, canvas.winfo_width()), max(1, canvas.winfo_height())
		camera_x, camera_y = self.camera_offset()
		canvas.delete("all")
		canvas.create_rectangle(0, 0, width, height, fill="#78ad68", outline="")
		first_x = int(camera_x // 90) * 90
		first_y = int(camera_y // 90) * 90
		for wx in range(first_x, int(camera_x + width) + 90, 90):
			for wy in range(first_y, int(camera_y + height) + 90, 90):
				x, y = wx - camera_x, wy - camera_y
				canvas.create_rectangle(x, y, x + 88, y + 88,
										fill="#78ad68" if (wx // 90 + wy // 90) % 2 else "#80b571",
										outline="")
		# Main paths connect the expansion pads across the large property.
		for world_y in (330, 570, 810):
			y = world_y - camera_y
			canvas.create_rectangle(-camera_x, y - 28, WORLD_WIDTH - camera_x, y + 28,
									fill="#b9aa8a", outline="")
			canvas.create_line(-camera_x, y, WORLD_WIDTH - camera_x, y,
							fill="#d6c9a7", dash=(12, 12), width=2)
		canvas.create_rectangle(360 - camera_x, 250 - camera_y,
							  1840 - camera_x, 900 - camera_y,
							  fill="", outline="#d9e7a0", width=4)
		# Parkland, trees, and a distant street make the build plot feel like a world.
		for tx, ty in ((100, 140), (330, 145), (690, 145), (1080, 145), (1480, 145),
					   (1950, 150), (2050, 300), (2050, 720), (1980, 1040),
					   (1550, 1090), (1110, 1080), (700, 1080), (170, 1040), (130, 740)):
			x, y = tx - camera_x, ty - camera_y
			if -60 < x < width + 60 and -60 < y < height + 60:
				canvas.create_oval(x - 15, y - 10, x + 15, y + 16, fill="#3b754c", outline="")
				canvas.create_oval(x - 13, y - 19, x + 13, y + 9, fill="#4d9657", outline="#367448")
		# Existing buildings are drawn where their green build circles used to be.
		for pad in BUILD_PADS:
			key = pad["id"]
			wx, wy = pad["pos"]
			x, y = wx - camera_x, wy - camera_y
			if self.is_built(key):
				self.draw_building(canvas, x, y, pad)
				continue
			unlocked = self.pad_unlocked(pad)
			color = "#37e879" if unlocked else "#7b8490"
			outline = "#d4ffbd" if unlocked else "#a1a7ad"
			radius = 31
			canvas.create_oval(x - radius - 5, y - radius - 5, x + radius + 5, y + radius + 5,
							   fill="#315d3d" if unlocked else "#5c6268", outline=outline, width=2)
			canvas.create_oval(x - radius, y - radius, x + radius, y + radius,
							   fill=color, outline="#efffe8", width=2)
			canvas.create_text(x, y, text="+$" if pad["cost"] else "🏗",
						   fill="#12351e", font=("Segoe UI", 10, "bold"))
			label_color = "#f1f1dc" if unlocked else "#d5d5d5"
			canvas.create_text(x, y - 46, text=pad["short"], fill=label_color,
						   font=("Segoe UI", 8, "bold"))
			canvas.create_text(x, y + 46, text="INGYENES" if pad["cost"] == 0 else money(pad["cost"]),
						   fill=GOLD if unlocked else "#e0e0e0", font=("Segoe UI", 8, "bold"))
		# Cash pickup spot sits beside the starter machine.
		if self.is_built("dropper_1") and not self.is_built("auto_collector"):
			cx, cy = COLLECTOR_POSITION
			x, y = cx - camera_x, cy - camera_y
			canvas.create_oval(x - 35, y - 35, x + 35, y + 35,
							   fill="#22c98d", outline="#c5ffe1", width=3)
			canvas.create_text(x, y, text="$", fill="#103c2e", font=("Segoe UI", 23, "bold"))
			canvas.create_text(x, y + 47, text=f"GYŰJTÉS  {money(self.state['uncollected'])}",
						   fill=TEXT, font=("Segoe UI", 8, "bold"))
		# Draw the player on top of the map.
		px, py = self.state["player_x"] - camera_x, self.state["player_y"] - camera_y
		canvas.create_oval(px - 15, py + 7, px + 15, py + 17, fill="#436443", outline="")
		canvas.create_oval(px - 13, py - 13, px + 13, py + 13,
						   fill="#3987ff", outline="#eaf4ff", width=3)
		canvas.create_oval(px - 5, py - 7, px + 5, py + 3, fill="#ffe0bd", outline="")
		canvas.create_text(px, py - 27, text="TE", fill=TEXT, font=("Segoe UI", 8, "bold"))
		canvas.create_rectangle(12, 12, 186, 39, fill="#263729", outline="#b6cba3")
		canvas.create_text(99, 25, text="A SAJÁT KLUBTELEK", fill=TEXT,
						   font=("Segoe UI", 9, "bold"))

	def draw_building(self, canvas: tk.Canvas, x: float, y: float, pad: dict) -> None:
		color = pad["color"]
		canvas.create_rectangle(x - 39, y - 25, x + 39, y + 25,
								fill="#394454", outline=color, width=3)
		canvas.create_polygon(x - 45, y - 25, x, y - 48, x + 45, y - 25,
							   fill=color, outline=color)
		canvas.create_rectangle(x - 9, y - 6, x + 9, y + 24,
								fill="#ae8b68", outline="#f1d5a5")
		canvas.create_text(x, y + 39, text=pad["short"], fill=TEXT,
						   font=("Segoe UI", 8, "bold"))

	def collect_cash(self) -> None:
		amount = float(self.state.get("uncollected", 0))
		if amount <= 0:
			return
		self.state["cash"] += amount
		self.state["uncollected"] = 0.0
		self.log(f"Begyűjtötted a szalagról: {money(amount)}!")
		self.refresh()

	def guests_per_second(self) -> float:
		performers = int(self.state["performers"])
		marketing = int(self.state["marketing"])
		venues = int(self.state["venue"])
		fame_bonus = 1 + int(self.state["fame"]) * 0.15
		return (performers * 0.55 + marketing * 0.18) * (
			1 + float(self.state["reputation"]) / 100
		) * (1 + venues * 0.7) * fame_bonus

	def income_per_second(self) -> float:
		buildings = set(self.state.get("buildings", []))
		machine_income = (2.0 * ("dropper_1" in buildings)
						  + 6.0 * ("dropper_2" in buildings)
						  + 18.0 * ("dropper_3" in buildings)
						  + 5.0 * int(self.state["bartenders"])
						  + 12.0 * int(self.state["vip"])
						  + 30.0 * ("upper_floor" in buildings))
		machine_multiplier = (1.35 if "conveyor" in buildings else 1.0)
		machine_multiplier *= 1.2 if "neon_sign" in buildings else 1.0
		business_income = self.guests_per_second() * (
			16 + int(self.state["bartenders"]) * 5 + int(self.state["vip"]) * 12
		)
		wages = (int(self.state["performers"]) * 2.2
				 + int(self.state["bartenders"]) * 1.8
				 + int(self.state["security"]) * 2.5
				 + int(self.state["manager"]) * 3)
		return max(0.0, machine_income * machine_multiplier + business_income - wages) * self.boost_multiplier

	def tick(self) -> None:
		if self.closing:
			return
		now = time.time()
		elapsed = min(now - self.last_tick, 5)
		self.last_tick = now
		income = self.income_per_second() * elapsed
		if self.is_built("auto_collector"):
			self.state["cash"] += income + self.state.get("uncollected", 0.0)
			self.state["uncollected"] = 0.0
		else:
			self.state["uncollected"] += income
		guest_total = float(self.state.get("guest_fraction", 0.0)) + self.guests_per_second() * elapsed
		self.state["guests"] += int(guest_total)
		self.state["guest_fraction"] = guest_total % 1
		self.state["night"] += 1 if int(now // 60) != int((now - elapsed) // 60) else 0
		if now >= self.boost_until and self.boost_multiplier != 1:
			self.boost_multiplier = 1
			self.log("A boldog óra véget ért.")
		self.random_event(now)
		self.check_milestones()
		self.refresh()
		if int(now) % 20 == 0:
			self.save_game()
		self.root.after(1000, self.tick)

	def random_event(self, now: float) -> None:
		if now - self.last_event < 35:
			return
		self.last_event = now
		if random.random() > 0.38:
			return
		event = random.choice(("buzz", "review", "inspection", "slow"))
		if event == "buzz":
			bonus = 180 + self.state["marketing"] * 40
			self.state["cash"] += bonus
			self.state["reputation"] += 1
			self.log(f"Egy ajánlás felkapta a klubot: +{money(bonus)}!")
		elif event == "review":
			self.state["reputation"] += 2
			self.log("A vendégek dicsérték a kiszolgálást. Hírnév +2.")
		elif event == "inspection":
			if self.state["security"]:
				self.state["reputation"] += 1
				self.log("Sikeres biztonsági ellenőrzés — hírnév +1.")
			else:
				self.state["reputation"] = max(0, self.state["reputation"] - 1)
				self.log("Ellenőrzés: biztonsági ponttal javíthatsz a klubon.")
		else:
			self.log("Csendesebb este van. Egy új fejlesztés felpörgetheti a klubot!")

	def theme_night(self) -> None:
		if self.state["cash"] < 350:
			self.log("A tematikus esthez $350 szükséges.")
			return
		self.state["cash"] -= 350
		self.state["reputation"] += 3 + self.state["marketing"] * 0.3
		bonus = 100 + self.state["performers"] * 90 + self.state["venue"] * 120
		self.state["cash"] += bonus
		self.log(f"Sikeres tematikus est! Bevétel: {money(bonus)}, hírnév nőtt.")
		self.refresh()

	def happy_hour(self) -> None:
		if self.state["cash"] < 200:
			self.log("A boldog órához $200 szükséges.")
			return
		self.state["cash"] -= 200
		self.boost_multiplier = 2.5
		self.boost_until = time.time() + 30
		self.log("Boldog óra: 30 mp-ig 2,5× bevétel!")
		self.refresh()

	def social_campaign(self) -> None:
		if self.state["cash"] < 500:
			self.log("A kampányhoz $500 szükséges.")
			return
		self.state["cash"] -= 500
		self.state["reputation"] += 4
		self.state["guests"] += 25 + self.state["marketing"] * 5
		self.log("A kampány sikeres: hírnév +4, új vendégek érkeztek.")
		self.refresh()

	def milestone(self) -> tuple[str, int, int, str]:
		guests = int(self.state["guests"])
		goals = [(100, "Az első 100 vendég", "Hűséges közönség épül!"),
				 (500, "500 vendég fogadása", "A környék kedvence lettél!"),
				 (2000, "2000 vendég fogadása", "A város már ismeri a neved!"),
				 (10000, "10 000 vendég fogadása", "Klublegenda vagy!"),
				 (25000, "25 000 vendég fogadása", "Neon Nights: ikonikus klub!")]
		target, title, reward = next((goal for goal in goals if guests < goal[0]),
									 (50000, "50 000 vendég fogadása", "A város legnagyobb klubja!"))
		previous = next((goal[0] for goal in reversed(goals) if goal[0] < target), 0)
		return title, previous, target, reward

	def check_milestones(self) -> None:
		rewards = {100: 500, 500: 1500, 2000: 5000, 10000: 20000, 25000: 50000}
		claimed = set(self.state.get("milestones", []))
		for target, reward in rewards.items():
			if self.state["guests"] >= target and target not in claimed:
				self.state["cash"] += reward
				self.state["reputation"] += 2
				claimed.add(target)
				self.log(f"Mérföldkő: {target:,} vendég! Jutalom: {money(reward)} és hírnév +2.")
		self.state["milestones"] = sorted(claimed)

	def refresh(self) -> None:
		if not hasattr(self, "cash_label"):
			return
		self.cash_label.configure(text=money(self.state["cash"]))
		self.rate_label.configure(text=f"{money(self.income_per_second())}/mp")
		self.guest_label.configure(text=f"{int(self.state['guests']):,}")
		self.rep_label.configure(text=f"{self.state['reputation']:.0f} ★")
		self.night_label.configure(text=f"🌙 {int(self.state['night'])}. játéknap  •  Hírnév {int(self.state['fame'])}")
		upcoming = next((pad for pad in BUILD_PADS if not self.is_built(pad["id"])), None)
		if upcoming:
			locked = not self.pad_unlocked(upcoming)
			self.next_building.configure(text=f"{upcoming['title']}\n{upcoming['description']}\nÁr: {money(upcoming['cost'])}\n" + ("Előfeltétel még zárva." if locked else "Keresd a zöld kört a telken!"))
		else:
			self.next_building.configure(text="Minden épület elkészült! Te vagy a tycoon-legenda.")
		if self.is_built("auto_collector"):
			self.collect_label.configure(text="Automata gyűjtő aktív — a pénz egyenesen a kasszába kerül.")
		else:
			self.collect_label.configure(text=f"A szalagon vár: {money(self.state['uncollected'])}\nSétálj a zöld $ körre a gyűjtéshez.")
		title, previous, target, reward = self.milestone()
		self.goal_title.configure(text=title)
		self.goal_bar["value"] = min(100, max(0, (self.state["guests"] - previous) / max(1, target - previous) * 100))
		self.goal_detail.configure(text=f"{int(self.state['guests']):,} / {target:,} vendég  •  {reward}")
		self.draw_world()

	def log(self, message: str) -> None:
		if not hasattr(self, "log_text"):
			self.messages.append(message)
			return
		timestamp = time.strftime("%H:%M")
		self.log_text.configure(state="normal")
		self.log_text.insert("1.0", f"{timestamp}  {message}\n")
		if int(self.log_text.index("end-1c").split(".")[0]) > 35:
			self.log_text.delete("36.0", "end")
		self.log_text.configure(state="disabled")

	def reset_game(self) -> None:
		if not messagebox.askyesno("Új játék", "Biztosan törlöd a mentést és új telket kezdesz?", parent=self.root):
			return
		self.state = deepcopy(DEFAULT_STATE)
		self.state["last_saved"] = time.time()
		self.keys_down.clear()
		self.walk_target = None
		self.near_pad = None
		self.boost_multiplier = 1.0
		self.save_game()
		self.log("Új telek! Sétálj az első zöld körre.")
		self.refresh()

	def close_game(self) -> None:
		self.closing = True
		self.save_game()
		self.root.destroy()


def main() -> None:
	root = tk.Tk()
	NeonNightsGame(root)
	root.mainloop()


if __name__ == "__main__":
	main()