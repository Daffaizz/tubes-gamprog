import tkinter as tk
from tkinter import font as tkfont
import random
import math
from pathlib import Path
from PIL import Image, ImageTk

# ═══════════════════════════════════════════════════════════════
#  CONSTANTS & DATA
# ═══════════════════════════════════════════════════════════════
SKILL_POOL = [
    ("Slash",       "single",    8,  1, "Single hit │ 8 dmg │ CD 1"),
    ("Piercing",    "single",    6,  0, "Single hit │ 6 dmg │ CD 0"),
    ("Fireball",    "single",   13,  3, "Heavy hit  │ 13 dmg │ CD 3"),
    ("Snipe",       "single",   18,  5, "Sniper shot│ 18 dmg │ CD 5"),
    ("Quake",       "area_row",  5,  3, "Row strike │ 5 dmg │ CD 3"),
    ("Tempest",     "area_col",  5,  3, "Col strike │ 5 dmg │ CD 3"),
    ("Blizzard",    "area_all",  3,  4, "All tiles  │ 3 dmg │ CD 4"),
    ("Bomb",        "area_adj",  6,  3, "3×3 splash │ 6 dmg │ CD 3"),
    ("Counter",     "interrupt", 0,  3, "Interrupt  │ Cancel opp │ CD 3"),
    ("Disrupt",     "interrupt", 0,  4, "Interrupt+ │ High chance│ CD 4"),
    ("Overcharge",  "single",   10,  2, "Single hit │ 10 dmg │ CD 2"),
    ("Chain",       "area_diag", 4,  4, "Diag slash │ 4 dmg │ CD 4"),
]

# Color palette
C = {
    "bg":          "#0b0f0e",
    "surface":     "#0f1514",
    "card":        "#161e1d",
    "card2":       "#1a2423",
    "border":      "#243230",
    "border_hi":   "#2e4440",
    "cyan":        "#00dbe9",
    "cyan_dim":    "#007a85",
    "purple":      "#c084fc",
    "purple_dim":  "#7a5a8a",
    "text":        "#e4e1ea",
    "text_dim":    "#7a8f8d",
    "text_muted":  "#3d5452",
    "X_fg":        "#dbfcff",
    "X_bg":        "#091a19",
    "X_accent":    "#00dbe9",
    "O_fg":        "#f0d0ff",
    "O_bg":        "#15091f",
    "O_accent":    "#c084fc",
    "tile_bg":     "#0a1312",
    "tile_hover":  "#101e1d",
    "tile_claimedX": "#0b1c21",
    "tile_claimedO": "#140b1f",
    "danger":      "#ff5566",
    "success":     "#44ffaa",
    "warn":        "#ffcc44",
    "badge_bg":    "#1e2e2d",
}

SKILL_ICONS = {
    "single":    "⚔",
    "area_row":  "↔",
    "area_col":  "↕",
    "area_all":  "✸",
    "area_adj":  "💣",
    "area_diag": "✕",
    "interrupt": "⚡",
}


# ═══════════════════════════════════════════════════════════════
#  GAME LOGIC
# ═══════════════════════════════════════════════════════════════
class Tile:
    def __init__(self):
        self.max_hp = random.randint(12, 22)
        self.hp = self.max_hp
        self.owner = None

    @property
    def claimed(self):
        return self.owner is not None

    def damage(self, amount):
        if self.claimed:
            return 0
        dealt = min(self.hp, amount)
        self.hp -= dealt
        return dealt

    def try_claim(self, symbol):
        if not self.claimed and self.hp == 0:
            self.owner = symbol
            return True
        return False


class Skill:
    def __init__(self, row):
        self.name, self.kind, self.dmg, self._max_cd, self.desc = row
        self.cd = 0

    @property
    def ready(self):
        return self.cd == 0

    def use(self):
        self.cd = self._max_cd

    def tick(self):
        if self.cd > 0:
            self.cd -= 1


class Player:
    def __init__(self, symbol, name, is_ai=False):
        self.symbol = symbol
        self.name = name
        self.is_ai = is_ai
        self.skills = []

    def spin_gacha(self):
        chosen = random.sample(SKILL_POOL, 4)
        self.skills = [Skill(row) for row in chosen]

    def ready_skills(self):
        return [s for s in self.skills if s.ready]

    def tick(self):
        for s in self.skills:
            s.tick()


class Board:
    def __init__(self):
        self.grid = [[Tile() for _ in range(3)] for _ in range(3)]

    def tile(self, r, c):
        return self.grid[r][c]

    def check_win(self, sym):
        g = self.grid
        for i in range(3):
            if all(g[i][j].owner == sym for j in range(3)):
                return True
            if all(g[j][i].owner == sym for j in range(3)):
                return True
        if all(g[i][i].owner == sym for i in range(3)):
            return True
        if all(g[i][2 - i].owner == sym for i in range(3)):
            return True
        return False

    def is_full(self):
        return all(self.grid[r][c].claimed for r in range(3) for c in range(3))

    def unclaimed(self):
        return [(r, c) for r in range(3) for c in range(3) if not self.grid[r][c].claimed]


# ═══════════════════════════════════════════════════════════════
#  MAIN GUI
# ═══════════════════════════════════════════════════════════════
class TicTacToeRPG_GUI:
    # ─── Init ───────────────────────────────────────────────────
    def __init__(self, root):
        self.root = root
        self.root.title("Tic Tac Toe RPG")
        self.root.geometry("1024x680")
        self.root.configure(bg=C["bg"])
        self.root.resizable(False, False)

        self.assets_dir = Path(__file__).resolve().parent / "assets"
        self.ui_image_cache = {}

        # Game state
        self.board = None
        self.players = []
        self.cur = 0
        self.turn = 1
        self.queued_interrupt = None
        self.pending_skill = None
        self.pending_actor = None
        self.last_vs_ai = True
        self.game_locked = False       # prevents input during animations

        # Animation handles
        self._anim_jobs = []           # all after() ids, cleared on screen switch
        self._pulse_phase = 0.0
        self._tile_flash = {}          # (r,c) -> flash intensity 0.0‑1.0

        # Widget refs
        self.main_frame = tk.Frame(self.root, bg=C["bg"])
        self.main_frame.pack(fill=tk.BOTH, expand=True)

        self.build_main_menu()

    # ─── Utility ─────────────────────────────────────────────────
    def _cancel_all_anims(self):
        for jid in self._anim_jobs:
            try:
                self.root.after_cancel(jid)
            except Exception:
                pass
        self._anim_jobs = []
        self._pulse_phase = 0.0
        self._tile_flash = {}

    def _after(self, ms, fn):
        jid = self.root.after(ms, fn)
        self._anim_jobs.append(jid)
        return jid

    def _load_bg(self, filename, size):
        key = (filename, size)
        if key not in self.ui_image_cache:
            p = self.assets_dir / filename
            img = Image.open(p).convert("RGBA").resize(size, Image.LANCZOS)
            self.ui_image_cache[key] = ImageTk.PhotoImage(img)
        return self.ui_image_cache[key]

    def _clear_frame(self):
        self._cancel_all_anims()
        for w in self.main_frame.winfo_children():
            w.destroy()
        self.main_frame.configure(bg=C["bg"])

    # ─── Shared widget helpers ────────────────────────────────────
    def _styled_btn(self, parent, text, command, accent_color=C["cyan"],
                    font_size=11, padx=18, pady=12):
        """A flat button with hover glow effect."""
        btn = tk.Button(
            parent,
            text=text,
            command=command,
            font=("Consolas", font_size, "bold"),
            bg=C["surface"],
            fg=C["text"],
            activebackground=C["card"],
            activeforeground=accent_color,
            relief=tk.FLAT,
            bd=0,
            padx=padx,
            pady=pady,
            highlightthickness=1,
            highlightbackground=accent_color,
            cursor="hand2",
        )
        btn.bind("<Enter>", lambda e: btn.config(bg=C["card"], fg=accent_color))
        btn.bind("<Leave>", lambda e: btn.config(bg=C["surface"], fg=C["text"]))
        return btn

    def _labeled_frame(self, parent, title, accent=C["cyan"], **pack_kw):
        """Card-style labeled container."""
        outer = tk.Frame(parent, bg=C["border_hi"], padx=1, pady=1)
        outer.pack(**pack_kw)
        inner = tk.Frame(outer, bg=C["card"], padx=10, pady=8)
        inner.pack(fill=tk.BOTH, expand=True)
        tk.Label(
            inner, text=title,
            font=("Consolas", 7, "bold"),
            bg=C["card"], fg=accent,
        ).pack(anchor="w", pady=(0, 4))
        return inner

    # ════════════════════════════════════════════════════════════
    #  MAIN MENU
    # ════════════════════════════════════════════════════════════
    def build_main_menu(self):
        self._clear_frame()
        w, h = 1024, 680

        # Background canvas
        canvas = tk.Canvas(self.main_frame, bg=C["bg"], highlightthickness=0)
        canvas.place(x=0, y=0, width=w, height=h)

        try:
            img = self._load_bg("back_main_menu.png", (w, h))
            canvas.create_image(0, 0, image=img, anchor="nw")
            canvas.bg_img = img
        except Exception:
            pass  # fallback to plain bg

        # Floating particles
        particles = []
        for _ in range(60):
            x = random.uniform(0, w)
            y = random.uniform(0, h)
            sz = random.uniform(1.5, 3)
            col = random.choice([C["cyan"], C["purple"], "#ffffff"])
            oid = canvas.create_oval(x, y, x + sz, y + sz, fill=col, outline="", tags="particle")
            particles.append([x, y, sz, random.uniform(-0.3, 0.3), random.uniform(-0.2, 0.2), oid])

        def animate_particles():
            if not canvas.winfo_exists():
                return
            for p in particles:
                p[0] = (p[0] + p[3]) % w
                p[1] = (p[1] + p[4]) % h
                canvas.coords(p[5], p[0], p[1], p[0] + p[2], p[1] + p[2])
            self._after(20, animate_particles)

        # ── All UI drawn directly on canvas (no opaque Frame overlay) ──
        cx, cy = w // 2, h // 2

        # Subtitle
        canvas.create_text(cx, 160,
                            text="INTO  THE  BEYOND",
                            font=("Consolas", 10, "bold"),
                            fill=C["cyan_dim"],
                            tags="ui")

        # Title (glowing, animated)
        title_id = canvas.create_text(cx, 220,
                                       text="TIC TAC TOE RPG",
                                       font=("Segoe UI", 52, "bold"),
                                       fill=C["cyan"],
                                       tags="ui")

        # ── Rounded-border buttons drawn on canvas ──
        BTN_W, BTN_H, BTN_R = 300, 52, 10
        btn_y = 330
        GAP = 16

        def _draw_rounded_rect(c, x1, y1, x2, y2, r, fill, outline):
            """Rounded rect for main menu: no filled arcs, just standard rectangles and arcs."""
            fill_ids = [
                c.create_rectangle(x1+r, y1, x2-r, y2, fill=fill, outline=""),
                c.create_rectangle(x1, y1+r, x2, y2-r, fill=fill, outline=""),
            ]
            for ang, ex, ey in [(90,x1,y1),(0,x2-2*r,y1),(180,x1,y2-2*r),(270,x2-2*r,y2-2*r)]:
                fill_ids.append(c.create_arc(ex, ey, ex+2*r, ey+2*r, start=ang, extent=90,
                                             fill=fill, outline="", style="pieslice"))
            border_ids = []
            for ang, ex, ey in [(90,x1,y1),(0,x2-2*r,y1),(180,x1,y2-2*r),(270,x2-2*r,y2-2*r)]:
                border_ids.append(c.create_arc(ex, ey, ex+2*r, ey+2*r, start=ang, extent=90,
                             fill="", outline=outline, style="arc", width=1))
            border_ids.extend([
                c.create_line(x1+r, y1, x2-r, y1, fill=outline, width=1),
                c.create_line(x1+r, y2, x2-r, y2, fill=outline, width=1),
                c.create_line(x1, y1+r, x1, y2-r, fill=outline, width=1),
                c.create_line(x2, y1+r, x2, y2-r, fill=outline, width=1),
            ])
            return fill_ids, border_ids

        def place_canvas_btn(text, cmd, accent, y):
            x1 = cx - BTN_W // 2
            y1 = y
            x2 = cx + BTN_W // 2
            y2 = y + BTN_H
            FILL = "#0d1a18"
            HOVER = "#1a2e2a"

            fill_ids, border_ids = _draw_rounded_rect(canvas, x1, y1, x2, y2, BTN_R, FILL, accent)
            lbl = canvas.create_text(cx, (y1+y2)//2,
                                      text=text,
                                      font=("Consolas", 14, "bold"),
                                      fill="#ffffff")

            def _hover_enter(e):
                for i in fill_ids: canvas.itemconfig(i, fill=HOVER)
                canvas.config(cursor="hand2")
            def _hover_leave(e):
                for i in fill_ids: canvas.itemconfig(i, fill=FILL)
                canvas.config(cursor="")
            def _click(e): cmd()

            tag = f"btn_{y}"
            for i in fill_ids + border_ids + [lbl]:
                canvas.addtag_withtag(tag, i)
            canvas.tag_bind(tag, "<Enter>",    _hover_enter)
            canvas.tag_bind(tag, "<Leave>",    _hover_leave)
            canvas.tag_bind(tag, "<Button-1>", _click)

        place_canvas_btn("Player vs AI",     lambda: self.start_game(vs_ai=True),  C["cyan"],   btn_y)
        place_canvas_btn("Player vs Player", lambda: self.start_game(vs_ai=False), C["purple"], btn_y + BTN_H + GAP)

        # Separator
        sep_y = btn_y + (BTN_H + GAP) * 2 + 4
        canvas.create_line(cx - 120, sep_y, cx + 120, sep_y, fill=C["border"], width=1)

        # QUIT button
        place_canvas_btn("Quit", self.root.quit, C["danger"], sep_y + 12)

        # Title glow pulse
        phase = [0.0]
        def pulse_title():
            if not canvas.winfo_exists(): return
            phase[0] += 0.04
            t = 0.75 + 0.25 * math.sin(phase[0])
            r_v = int(0x00 + (0xdc - 0x00) * t)
            g_v = int(0xbe + (0xff - 0xbe) * t)
            b_v = int(0xc0 + (0xff - 0xc0) * t)
            canvas.itemconfig(title_id, fill=f"#{r_v:02x}{g_v:02x}{b_v:02x}")
            self._after(40, pulse_title)

        self._after(100, animate_particles)
        self._after(100, pulse_title)

    # ════════════════════════════════════════════════════════════
    #  GAME START
    # ════════════════════════════════════════════════════════════
    def start_game(self, vs_ai):
        self.last_vs_ai = vs_ai
        self.board = Board()
        self.players = [
            Player('X', "WARDEN", is_ai=False),
            Player('O', "AI" if vs_ai else "VOID", is_ai=vs_ai),
        ]
        for p in self.players:
            p.spin_gacha()
        self.cur = 0
        self.turn = 1
        self.queued_interrupt = None
        self.pending_skill = None
        self.pending_actor = None
        self.game_locked = False

        self.build_battlefield()
        self.log_msg("⚔ Pertandingan dimulai! Fase Gacha selesai.", color=C["success"])
        self.update_ui()
        self.check_turn()

    def restart_game(self):
        self.start_game(vs_ai=self.last_vs_ai)

    # ════════════════════════════════════════════════════════════
    #  BATTLEFIELD BUILD
    # ════════════════════════════════════════════════════════════
    def build_battlefield(self):
        self._clear_frame()
        w, h = 1024, 680

        # Background canvas with back_in_game.png
        bg_canvas = tk.Canvas(self.main_frame, bg=C["bg"], highlightthickness=0)
        bg_canvas.place(x=0, y=0, width=w, height=h)
        try:
            img = self._load_bg("back_in_game.png", (w, h))
            bg_canvas.create_image(0, 0, image=img, anchor="nw")
            bg_canvas.bg_img = img
        except Exception:
            pass

        # ── Top bar ──────────────────────────────────────────────
        top = tk.Frame(self.main_frame, bg=C["surface"],
                       highlightthickness=1, highlightbackground=C["border"])
        top.place(x=0, y=0, width=w, height=44)

        # Title left
        title_f = tk.Frame(top, bg=C["surface"])
        title_f.pack(side=tk.LEFT, padx=20, pady=8)
        tk.Label(
            title_f,
            text="TIC TAC TOE RPG",
            font=("Segoe UI", 15, "bold"),
            bg=C["surface"], fg=C["cyan"],
        ).pack(side=tk.LEFT)

        # Buttons right — styled to match design (outlined pill buttons)
        btn_frame = tk.Frame(top, bg=C["surface"])
        btn_frame.pack(side=tk.RIGHT, padx=12, pady=8)

        def _pill_btn(parent, text, cmd, accent):
            b = tk.Button(
                parent, text=text, command=cmd,
                font=("Consolas", 9, "bold"),
                bg=C["surface"], fg=C["text"],
                activebackground=C["card"], activeforeground=accent,
                relief=tk.FLAT, bd=0, padx=14, pady=5,
                highlightthickness=1, highlightbackground=accent,
                cursor="hand2",
            )
            b.bind("<Enter>", lambda e: b.config(bg=C["card"], fg=accent))
            b.bind("<Leave>", lambda e: b.config(bg=C["surface"], fg=C["text"]))
            return b

        _pill_btn(btn_frame, "≡  MENU", self.build_main_menu, C["purple"]).pack(side=tk.RIGHT, padx=(6, 0))
        _pill_btn(btn_frame, "↻  RESTART", self.restart_game, C["cyan"]).pack(side=tk.RIGHT, padx=(0, 6))

        # Main body
        # Left panel (Player 1)
        self.p1_panel_f = self._build_player_panel(bg_canvas, player_idx=0, side=tk.LEFT)
        bg_canvas.create_window(26, 44 + 20, window=self.p1_panel_f, anchor="nw")

        # Right panel (Player 2)
        self.p2_panel_f = self._build_player_panel(bg_canvas, player_idx=1, side=tk.RIGHT)
        bg_canvas.create_window(1024 - 26, 44 + 20, window=self.p2_panel_f, anchor="ne")

        # Turn indicator banner
        self.turn_banner = tk.Frame(
            bg_canvas, bg=C["card"],
            highlightthickness=2, highlightbackground=C["cyan"],
        )
        bg_canvas.create_window(1024//2, 44 + 20, window=self.turn_banner, anchor="n", width=460)
        self.turn_label = tk.Label(
            self.turn_banner,
            text="WARDEN'S TURN",
            font=("Consolas", 13, "bold"),
            bg=C["card"], fg=C["X_fg"],
            pady=10, padx=20,
        )
        self.turn_label.pack()

        # Board grid
        grid_outer = tk.Frame(
            bg_canvas, bg=C["border_hi"],
            padx=2, pady=2,
            highlightthickness=0,
        )
        bg_canvas.create_window(1024//2, 130, window=grid_outer, anchor="n")
        grid_inner = tk.Frame(grid_outer, bg=C["card2"], padx=10, pady=10)
        grid_inner.pack()
        self.board_frame = grid_inner

        self.tile_btns   = [[None] * 3 for _ in range(3)]
        self.tile_frames = [[None] * 3 for _ in range(3)]
        self.tile_canvas = [[None] * 3 for _ in range(3)]
        for r in range(3):
            for c in range(3):
                self._build_tile(grid_inner, r, c)

        # Combat log
        log_outer = tk.Frame(
            bg_canvas, bg=C["border_hi"],
            padx=1, pady=1,
        )
        bg_canvas.create_window(1024//2, 510, window=log_outer, anchor="n", width=460)
        log_inner = tk.Frame(log_outer, bg=C["card"], padx=12, pady=10)
        log_inner.pack(fill=tk.BOTH, expand=True)
        tk.Label(
            log_inner,
            text="COMBAT  LOG",
            font=("Consolas", 7, "bold"),
            bg=C["card"], fg=C["text_muted"],
        ).pack(anchor="w")
        self.log_text = tk.Text(
            log_inner,
            height=4,
            bg=C["tile_bg"],
            fg=C["text_dim"],
            font=("Consolas", 8),
            state=tk.DISABLED,
            relief=tk.FLAT,
            bd=0,
            highlightthickness=0,
            wrap=tk.WORD,
            padx=6,
            pady=4,
        )
        self.log_text.pack(fill=tk.BOTH, pady=(4, 0))
        self.log_text.tag_configure("success", foreground=C["success"])
        self.log_text.tag_configure("danger",  foreground=C["danger"])
        self.log_text.tag_configure("warn",    foreground=C["warn"])
        self.log_text.tag_configure("cyan",    foreground=C["cyan"])
        self.log_text.tag_configure("purple",  foreground=C["purple"])
        self.log_text.tag_configure("dim",     foreground=C["text_muted"])

        self._start_banner_pulse()

    # ─── Player Panel ────────────────────────────────────────────
    def _build_player_panel(self, parent, player_idx, side):
        player = self.players[player_idx]
        accent  = C["X_accent"] if player_idx == 0 else C["O_accent"]
        fg_col  = C["X_fg"]     if player_idx == 0 else C["O_fg"]
        bg_col  = C["X_bg"]     if player_idx == 0 else C["O_bg"]
        p_label = "P1" if player_idx == 0 else "P2"

        panel = tk.Frame(
            parent, bg=C["card"],
            width=220, height=390,
            highlightthickness=2, highlightbackground=accent,
        )
        panel.pack_propagate(False)

        # ── Header ───────────────────────────────────────────────
        hdr = tk.Frame(panel, bg=bg_col, padx=12, pady=12)
        hdr.pack(fill=tk.X)

        # Name row: "WARDEN (P1)"
        name_row = tk.Frame(hdr, bg=bg_col)
        name_row.pack(fill=tk.X)
        display_name = f"{player.name} ({p_label})"
        tk.Label(
            name_row, text=display_name,
            font=("Consolas", 10, "bold"),
            bg=bg_col, fg=accent,
        ).pack(side=tk.LEFT)

        role_text = "SIGIL OF THE BREACH" if player_idx == 0 else "HARBINGER OF NULL"
        if player.is_ai:
            role_text = "ARTIFICIAL WARLORD"
        tk.Label(
            hdr, text=role_text,
            font=("Consolas", 6),
            bg=bg_col, fg=C["text_muted"],
        ).pack(anchor="w", pady=(2, 0))

        # Separator
        sep = tk.Frame(panel, bg=C["border_hi"], height=1)
        sep.pack(fill=tk.X, padx=8, pady=(4, 0))

        # Skills label
        tk.Label(
            panel, text="── SKILLS ──",
            font=("Consolas", 7, "bold"),
            bg=C["card"], fg=C["text_muted"],
        ).pack(pady=(8, 4))

        # ── Skill cards ──────────────────────────────────────────
        skill_frames = []   # outer frames for each skill slot
        skill_btns   = []   # clickable inner frames
        for i in range(4):
            # outer card frame — acts as the clickable skill card
            card_f = tk.Frame(
                panel,
                bg=C["surface"],
                highlightthickness=1, highlightbackground=C["border"],
                padx=0, pady=0,
            )
            card_f.pack(fill=tk.X, padx=8, pady=3)

            # We use a Frame as the "button" — clicking anywhere on it fires the skill
            card_f.bind("<Button-1>", lambda e, idx=i: self.on_skill_click(player_idx, idx))
            card_f.config(cursor="hand2")

            # Top row: skill name (left) + CD badge (right)
            top_row = tk.Frame(card_f, bg=C["surface"])
            top_row.pack(fill=tk.X, padx=10, pady=(5, 1))
            top_row.bind("<Button-1>", lambda e, idx=i: self.on_skill_click(player_idx, idx))

            name_lbl = tk.Label(
                top_row, text="—",
                font=("Consolas", 9, "bold"),
                bg=C["surface"], fg=accent,
                anchor="w",
            )
            name_lbl.pack(side=tk.LEFT)
            name_lbl.bind("<Button-1>", lambda e, idx=i: self.on_skill_click(player_idx, idx))

            cd_badge = tk.Label(
                top_row, text="CD 0",
                font=("Consolas", 7, "bold"),
                bg=C["badge_bg"], fg=C["text_dim"],
                padx=5, pady=2,
                relief=tk.FLAT,
            )
            cd_badge.pack(side=tk.RIGHT)
            cd_badge.bind("<Button-1>", lambda e, idx=i: self.on_skill_click(player_idx, idx))

            # Description row
            desc_lbl = tk.Label(
                card_f, text="—",
                font=("Consolas", 7),
                bg=C["surface"], fg=C["text_dim"],
                anchor="w", justify=tk.LEFT,
                wraplength=180,
            )
            desc_lbl.pack(fill=tk.X, padx=10, pady=(0, 5))
            desc_lbl.bind("<Button-1>", lambda e, idx=i: self.on_skill_click(player_idx, idx))

            # Store references: (card_frame, name_lbl, cd_badge, desc_lbl)
            skill_frames.append((card_f, name_lbl, cd_badge, desc_lbl))

            # Hover
            def make_hover(cf, nm, acc, pi, ii):
                def on_enter(e):
                    self._skill_hover_card(cf, nm, acc, pi, ii, True)
                def on_leave(e):
                    self._skill_hover_card(cf, nm, acc, pi, ii, False)
                for w in [cf, nm]:
                    w.bind("<Enter>", on_enter)
                    w.bind("<Leave>", on_leave)
            make_hover(card_f, name_lbl, accent, player_idx, i)

            # Dummy button ref for compatibility with existing update_ui code
            skill_btns.append(card_f)

        if player_idx == 0:
            self.p1_skill_btns   = skill_btns
            self.p1_skill_frames = skill_frames
        else:
            self.p2_skill_btns   = skill_btns
            self.p2_skill_frames = skill_frames

        return panel

    def _skill_hover_card(self, card_f, name_lbl, accent, player_idx, skill_idx, entering):
        """Visual hover feedback on skill card frames."""
        if self.cur != player_idx:
            return
        if skill_idx >= len(self.players[player_idx].skills):
            return
        sk = self.players[player_idx].skills[skill_idx]
        if not sk.ready:
            return
        bg = C["card2"] if entering else C["surface"]
        hl = accent    if entering else C["border"]
        card_f.config(bg=bg, highlightbackground=hl)
        for child in card_f.winfo_children():
            try:
                child.config(bg=bg)
                for gc in child.winfo_children():
                    try:
                        gc.config(bg=bg)
                    except Exception:
                        pass
            except Exception:
                pass

    def _skill_hover(self, btn, accent, player_idx, skill_idx, entering):
        """Legacy hover — kept for compatibility."""
        pass

    # ─── Tile ────────────────────────────────────────────────────
    def _build_tile(self, parent, r, c):
        TILE_W, TILE_H = 102, 102

        outer = tk.Frame(
            parent, bg=C["border"],
            padx=1, pady=1,
        )
        outer.grid(row=r, column=c, padx=4, pady=4)

        inner = tk.Frame(outer, bg=C["tile_bg"], width=TILE_W, height=TILE_H)
        inner.pack()
        inner.pack_propagate(False)
        self.tile_frames[r][c] = inner

        # Main label (symbol or HP text)
        btn = tk.Button(
            inner,
            text="",
            font=("Consolas", 8, "bold"),
            bg=C["tile_bg"],
            fg=C["text"],
            activebackground=C["tile_hover"],
            activeforeground=C["cyan"],
            relief=tk.FLAT,
            bd=0,
            justify=tk.CENTER,
            wraplength=92,
            anchor=tk.CENTER,
            command=lambda row=r, col=c: self.on_tile_click(row, col),
            cursor="hand2",
        )
        btn.place(x=0, y=0, width=TILE_W, height=TILE_H - 10)
        self.tile_btns[r][c] = btn

        # HP bar canvas at bottom of tile
        bar_cv = tk.Canvas(
            inner, bg=C["tile_bg"],
            height=8, highlightthickness=0,
        )
        bar_cv.place(x=6, y=TILE_H - 10, width=TILE_W - 12, height=5)
        self.tile_canvas[r][c] = bar_cv

        # Hover effect
        def enter(e):
            t = self.board.tile(r, c)
            if not t.claimed and self.pending_skill:
                inner.config(bg=C["tile_hover"])
                btn.config(bg=C["tile_hover"])
                bar_cv.config(bg=C["tile_hover"])

        def leave(e):
            t = self.board.tile(r, c)
            if not t.claimed:
                inner.config(bg=C["tile_bg"])
                btn.config(bg=C["tile_bg"])
                bar_cv.config(bg=C["tile_bg"])

        btn.bind("<Enter>", enter)
        btn.bind("<Leave>", leave)

    # ════════════════════════════════════════════════════════════
    #  ANIMATIONS
    # ════════════════════════════════════════════════════════════
    def _start_banner_pulse(self):
        phase = [0.0]

        def pulse():
            if not hasattr(self, "turn_banner") or not self.turn_banner.winfo_exists():
                return
            phase[0] += 0.08
            actor = self.players[self.cur]
            if actor.symbol == 'X':
                base = (0, 219, 233)   # cyan
            else:
                base = (235, 178, 255) # purple

            t = 0.5 + 0.5 * math.sin(phase[0])
            r2 = int(base[0] * t * 0.6 + 15)
            g2 = int(base[1] * t * 0.6 + 15)
            b2 = int(base[2] * t * 0.6 + 20)
            border_col = f"#{r2:02x}{g2:02x}{b2:02x}"
            try:
                self.turn_banner.config(highlightbackground=border_col)
            except Exception:
                return
            self._after(40, pulse)

        self._after(40, pulse)

    def _flash_tiles(self, cells, color, count=4):
        """Briefly flash a set of tiles."""
        if not cells or count <= 0:
            return
        for r, c in cells:
            try:
                self.tile_frames[r][c].config(bg=color)
                self.tile_btns[r][c].config(bg=color)
            except Exception:
                pass

        def restore():
            for r2, c2 in cells:
                try:
                    t = self.board.tile(r2, c2)
                    orig = (C["tile_claimedX"] if t.owner == 'X'
                            else C["tile_claimedO"] if t.owner == 'O'
                            else C["tile_bg"])
                    self.tile_frames[r2][c2].config(bg=orig)
                    self.tile_btns[r2][c2].config(bg=orig)
                except Exception:
                    pass
            if count > 1:
                self._after(80, lambda: self._flash_tiles(cells, color, count - 1))

        self._after(80, restore)

    def _animate_claim(self, r, c, symbol):
        """Pulsing claim animation on a tile."""
        accent = C["X_accent"] if symbol == 'X' else C["O_accent"]
        self._flash_tiles([(r, c)], accent, count=3)

    # ════════════════════════════════════════════════════════════
    #  UI UPDATE
    # ════════════════════════════════════════════════════════════
    def log_msg(self, msg, color=None):
        tag = None
        if color == C["success"]:  tag = "success"
        elif color == C["danger"]: tag = "danger"
        elif color == C["warn"]:   tag = "warn"
        elif color == C["cyan"]:   tag = "cyan"
        elif color == C["purple"]: tag = "purple"

        self.log_text.config(state=tk.NORMAL)
        if tag:
            self.log_text.insert(tk.END, f"> {msg}\n", tag)
        else:
            self.log_text.insert(tk.END, f"> {msg}\n")
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

    def update_ui(self):
        actor = self.players[self.cur]

        # Turn banner
        if hasattr(self, "turn_label") and self.turn_label.winfo_exists():
            if actor.symbol == 'X':
                txt = f"⚔  {actor.name}'S TURN"
                fg  = C["X_fg"]
                border = C["X_accent"]
            else:
                txt = f"⚔  {actor.name}'S TURN"
                fg  = C["O_fg"]
                border = C["O_accent"]
            if self.queued_interrupt:
                owner = self.queued_interrupt["owner"]
                txt += f"   ⚡ {owner.name} TRAP ACTIVE"
            self.turn_label.config(text=txt, fg=fg)
            self.turn_banner.config(bg=C["card"])
            self.turn_label.config(bg=C["card"])

        # Board tiles
        for r in range(3):
            for c in range(3):
                t     = self.board.tile(r, c)
                btn   = self.tile_btns[r][c]
                frame = self.tile_frames[r][c]
                bar_cv = self.tile_canvas[r][c] if hasattr(self, "tile_canvas") else None

                if t.claimed:
                    sym_fg = C["X_fg"]        if t.owner == 'X' else C["O_fg"]
                    sym_bg = C["tile_claimedX"] if t.owner == 'X' else C["tile_claimedO"]
                    sym_acc = C["X_accent"]   if t.owner == 'X' else C["O_accent"]
                    btn.config(
                        text=t.owner,
                        font=("Segoe UI", 32, "bold"),
                        fg=sym_fg,
                        bg=sym_bg,
                        disabledforeground=sym_fg,
                        state=tk.DISABLED,
                        anchor=tk.CENTER,
                    )
                    frame.config(bg=sym_bg)
                    if bar_cv:
                        bar_cv.config(bg=sym_bg)
                        bar_cv.delete("all")
                        bar_cv.create_rectangle(
                            0, 2,
                            bar_cv.winfo_reqwidth() or 90, 4,
                            fill=sym_acc, outline="",
                        )
                else:
                    ratio = t.hp / t.max_hp
                    if ratio > 0.6:
                        bar_col = C["cyan"]
                    elif ratio > 0.3:
                        bar_col = C["warn"]
                    else:
                        bar_col = C["danger"]
                    hp_txt = f"HP  {t.hp} / {t.max_hp}"
                    btn.config(
                        text=hp_txt,
                        font=("Consolas", 8),
                        fg=C["text_dim"],
                        bg=C["tile_bg"],
                        state=tk.NORMAL,
                        anchor=tk.CENTER,
                    )
                    frame.config(bg=C["tile_bg"])
                    if bar_cv:
                        bar_cv.config(bg=C["tile_bg"])
                        bar_cv.delete("all")
                        bw = bar_cv.winfo_reqwidth() or 90
                        fill_w = max(2, int(ratio * bw))
                        bar_cv.create_rectangle(
                            0, 2, bw, 4,
                            fill=C["border"], outline="",
                        )
                        bar_cv.create_rectangle(
                            0, 2, fill_w, 4,
                            fill=bar_col, outline="",
                        )

        # Skill panels
        self._update_skills(0, self.p1_skill_btns, C["X_accent"],
                            getattr(self, "p1_skill_frames", None))
        self._update_skills(1, self.p2_skill_btns, C["O_accent"],
                            getattr(self, "p2_skill_frames", None))

    def _update_skills(self, pidx, btns, accent, skill_frames=None):
        player    = self.players[pidx]
        is_active = self.cur == pidx

        for i, sk in enumerate(player.skills):
            icon = SKILL_ICONS.get(sk.kind, "•")

            if skill_frames:
                card_f, name_lbl, cd_badge, desc_lbl = skill_frames[i]
                is_selected = (hasattr(self, "pending_skill") and self.pending_skill == sk)

                if is_selected:
                    nm_text   = f"●  {sk.name}"
                    cd_text   = f"CD {sk._max_cd}"
                    nm_fg     = "#ffffff"
                    card_bg   = C["card2"]
                    border    = "#ffffff"
                    badge_fg  = "#ffffff"
                    desc_fg   = "#ffffff"
                    desc_text = sk.desc
                elif sk.ready:
                    nm_text   = f"{icon}  {sk.name}"
                    cd_text   = f"CD {sk._max_cd}"
                    nm_fg     = accent if is_active else C["text_dim"]
                    card_bg   = C["surface"]
                    border    = accent if is_active else C["border"]
                    badge_fg  = C["text_dim"]
                    desc_fg   = C["text_dim"]
                    desc_text = sk.desc
                else:
                    nm_text  = f"{icon}  {sk.name}"
                    cd_text  = f"CD {sk.cd}"
                    nm_fg    = C["text_muted"]
                    card_bg  = C["surface"]
                    border   = C["border"]
                    badge_fg = C["danger"]
                    desc_fg  = C["text_muted"]
                    desc_text = f"Cooldown: {sk.cd} turn(s) remaining"

                # Update all sub-widgets
                name_lbl.config(text=nm_text, fg=nm_fg, bg=card_bg)
                cd_badge.config(text=cd_text, fg=badge_fg, bg=C["badge_bg"])
                desc_lbl.config(text=desc_text, fg=desc_fg, bg=card_bg)
                card_f.config(bg=card_bg, highlightbackground=border)
                for child in card_f.winfo_children():
                    try:
                        child.config(bg=card_bg)
                        for gc in child.winfo_children():
                            try:
                                gc.config(bg=card_bg)
                            except Exception:
                                pass
                    except Exception:
                        pass
                # restore badge bg always
                cd_badge.config(bg=C["badge_bg"])
            else:
                # fallback (shouldn't happen)
                if sk.ready:
                    label  = f"{icon} {sk.name}\n  {sk.desc}"
                    fg     = accent if is_active else C["text_dim"]
                    bg     = C["surface"]
                    border = accent if is_active else C["border"]
                else:
                    label  = f"  {sk.name}  [ CD: {sk.cd} ]"
                    fg     = C["text_muted"]
                    bg     = C["surface"]
                    border = C["border"]
                btns[i].config(text=label, fg=fg, bg=bg, highlightbackground=border)

    # ════════════════════════════════════════════════════════════
    #  INPUT HANDLERS
    # ════════════════════════════════════════════════════════════
    def on_skill_click(self, player_idx, skill_idx):
        if self.game_locked:
            return
        if player_idx != self.cur:
            return
        player = self.players[player_idx]
        skill = player.skills[skill_idx]
        if not skill.ready:
            return

        if skill.kind == "interrupt":
            power = 0.75 if skill.name == "Disrupt" else 0.55
            self.queued_interrupt = {"owner": player, "skill": skill, "power": power}
            skill.use()
            self.log_msg(
                f"⚡ {player.name} memasang jebakan {skill.name}!",
                color=C["warn"],
            )
            self.end_turn()
            return

        if skill.kind in ("area_all", "area_diag"):
            self.pending_skill = None
            self.pending_actor = None
            self.execute_skill(player, skill, (skill.kind.replace("area_", ""),))
        else:
            self.pending_skill = skill
            self.pending_actor = player
            self.log_msg(
                f"🎯 Pilih target di papan untuk  {skill.name}...",
                color=C["cyan"],
            )
            self.update_ui()

    def on_tile_click(self, r, c):
        if self.game_locked:
            return
        if not self.pending_skill:
            return

        sk = self.pending_skill
        actor = self.pending_actor
        self.pending_skill = None
        self.pending_actor = None

        kind = sk.kind
        if kind == "single":
            target = ("single", r, c)
        elif kind == "area_row":
            target = ("row", r)
        elif kind == "area_col":
            target = ("col", c)
        elif kind == "area_adj":
            target = ("adj", r, c)
        else:
            return

        self.execute_skill(actor, sk, target)

    # ════════════════════════════════════════════════════════════
    #  AI TURN
    # ════════════════════════════════════════════════════════════
    def check_turn(self):
        if self.players[self.cur].is_ai:
            self.game_locked = True
            self._after(900, self.ai_turn)

    def ai_turn(self):
        ai = self.players[self.cur]
        ready = ai.ready_skills()

        if not ready:
            self.log_msg("🤖 AI melewati giliran (semua skill cooldown).", color=C["text_dim"])
            self.game_locked = False
            self.end_turn()
            return

        int_skills = [s for s in ready if s.kind == "interrupt"]
        atk_skills = [s for s in ready if s.kind != "interrupt"]

        # 25% chance AI places interrupt trap
        if int_skills and random.random() < 0.25:
            sk = int_skills[0]
            power = 0.75 if sk.name == "Disrupt" else 0.55
            self.queued_interrupt = {"owner": ai, "skill": sk, "power": power}
            sk.use()
            self.log_msg("🤖 AI memasang jebakan interrupt!", color=C["warn"])
            self.game_locked = False
            self.end_turn()
            return

        if not atk_skills:
            self.game_locked = False
            self.end_turn()
            return

        sk = random.choice(atk_skills)
        uncl = self.board.unclaimed()
        if not uncl:
            self.game_locked = False
            self.end_turn()
            return

        tr, tc = random.choice(uncl)
        if sk.kind == "single":     target = ("single", tr, tc)
        elif sk.kind == "area_row": target = ("row", tr)
        elif sk.kind == "area_col": target = ("col", tc)
        elif sk.kind == "area_adj": target = ("adj", tr, tc)
        else:                       target = (sk.kind.replace("area_", ""),)

        self.game_locked = False
        self.execute_skill(ai, sk, target)

    # ════════════════════════════════════════════════════════════
    #  INTERRUPT MINIGAME
    # ════════════════════════════════════════════════════════════
    def trigger_interrupt_minigame(self, defender, callback):
        if defender.is_ai:
            success = random.random() < self.queued_interrupt["power"]
            self.log_msg("🤖 AI mencoba interrupt...", color=C["warn"])
            self._after(700, lambda: callback(success))
            return

        # ── Human interrupt minigame ──────────────────────────────
        win = tk.Toplevel(self.root)
        win.title("⚡ INTERRUPT!")
        win.geometry("480x260")
        win.configure(bg=C["bg"])
        win.transient(self.root)
        win.grab_set()
        win.resizable(False, False)

        # Center on root
        rx = self.root.winfo_x() + 600 - 240
        ry = self.root.winfo_y() + 400 - 130
        win.geometry(f"+{rx}+{ry}")

        # Glowing border frame
        border = tk.Frame(win, bg=C["danger"], padx=2, pady=2)
        border.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        inner = tk.Frame(border, bg=C["card"], padx=20, pady=16)
        inner.pack(fill=tk.BOTH, expand=True)

        tk.Label(
            inner,
            text="⚡  INTERRUPT INCOMING  ⚡",
            font=("Segoe UI", 16, "bold"),
            bg=C["card"], fg=C["danger"],
        ).pack(pady=(0, 6))

        tk.Label(
            inner,
            text=f"{self.queued_interrupt['owner'].name} mencoba membatalkan aksimu!\nTekan tombol SECEPATNYA untuk counter!",
            font=("Consolas", 9),
            bg=C["card"], fg=C["text_dim"],
            justify=tk.CENTER,
        ).pack(pady=(0, 12))

        # Timer bar
        bar_f = tk.Frame(inner, bg=C["border"], height=6)
        bar_f.pack(fill=tk.X, pady=(0, 14))
        bar_bar = tk.Frame(bar_f, bg=C["danger"], height=6)
        bar_bar.place(x=0, y=0, relwidth=1, height=6)

        success = [False]
        closed  = [False]

        def on_click():
            success[0] = True
            closed[0] = True
            if win.winfo_exists():
                win.destroy()

        counter_btn = tk.Button(
            inner,
            text="⚡  COUNTER ATTACK!",
            font=("Segoe UI", 14, "bold"),
            bg=C["danger"],
            fg="#ffffff",
            activebackground="#cc3344",
            activeforeground="#ffffff",
            relief=tk.FLAT,
            bd=0,
            padx=24,
            pady=12,
            cursor="hand2",
            command=on_click,
        )
        counter_btn.pack()

        # Timer: 1.5 seconds
        TOTAL_MS = 1500
        START_T  = [self.root.winfo_fpixels("1i")]  # dummy; we use after counter

        elapsed = [0]
        def shrink_bar():
            if closed[0] or not win.winfo_exists():
                return
            elapsed[0] += 50
            frac = max(0.0, 1.0 - elapsed[0] / TOTAL_MS)
            bar_bar.place(relwidth=frac)
            if frac <= 0:
                closed[0] = True
                if win.winfo_exists():
                    win.destroy()
            else:
                win.after(50, shrink_bar)

        win.after(50, shrink_bar)

        def timeout():
            if not closed[0] and win.winfo_exists():
                closed[0] = True
                win.destroy()

        win.after(TOTAL_MS + 100, timeout)
        self.root.wait_window(win)
        callback(success[0])

    # ════════════════════════════════════════════════════════════
    #  SKILL EXECUTION
    # ════════════════════════════════════════════════════════════
    def execute_skill(self, actor, skill, target):
        defender = self.players[1 - self.cur]

        def resolve_attack(interrupted):
            self.game_locked = False
            if interrupted:
                self.log_msg(
                    f"💥 INTERRUPT BERHASIL! Aksi {actor.name} dibatalkan!",
                    color=C["danger"],
                )
                skill.use()
                self.queued_interrupt = None
                self.end_turn()
                return

            self.queued_interrupt = None

            # Determine hit cells
            kind = target[0]
            hits = []
            if kind == "single":
                hits = [(target[1], target[2])]
            elif kind == "row":
                hits = [(target[1], c) for c in range(3)]
            elif kind == "col":
                hits = [(r, target[1]) for r in range(3)]
            elif kind == "all":
                hits = [(r, c) for r in range(3) for c in range(3)]
            elif kind == "adj":
                cr, cc = target[1], target[2]
                hits = [
                    (r, c)
                    for r in range(max(0, cr - 1), min(3, cr + 2))
                    for c in range(max(0, cc - 1), min(3, cc + 2))
                ]
            elif kind == "diag":
                hits = list({(i, i) for i in range(3)} | {(i, 2 - i) for i in range(3)})

            # Apply damage
            total_dmg = 0
            claimed = []
            for r, c in hits:
                t = self.board.tile(r, c)
                dealt = t.damage(skill.dmg)
                total_dmg += dealt
                if t.hp == 0 and not t.claimed:
                    t.try_claim(actor.symbol)
                    if t.claimed:
                        claimed.append((r, c))

            # Flash hit cells
            hit_col = C["X_accent"] if actor.symbol == 'X' else C["O_accent"]
            self._flash_tiles(hits, hit_col, count=2)

            # Log
            self.log_msg(
                f"⚔ {actor.name} → {skill.name}  [{total_dmg} dmg, {len(hits)} tile(s)]",
                color=C["X_fg"] if actor.symbol == 'X' else C["O_fg"],
            )
            for r, c in claimed:
                self.log_msg(f"  ⭐ [{r},{c}] diklaim oleh {actor.name}!", color=C["success"])
                self._animate_claim(r, c, actor.symbol)

            skill.use()

            # Check win/draw after short delay (for flash to finish)
            def finish():
                self.update_ui()
                if self.board.check_win(actor.symbol):
                    self._after(400, lambda: self.show_game_over(actor.name, actor.symbol, draw=False))
                elif self.board.is_full():
                    self._after(400, lambda: self.show_game_over("DRAW", "-", draw=True))
                else:
                    self.end_turn()

            self._after(350, finish)

        # Check for queued interrupt from defender
        if self.queued_interrupt and self.queued_interrupt["owner"] == defender:
            self.log_msg(f"⚡ {defender.name} memicu jebakan Interrupt!", color=C["warn"])
            self.game_locked = True
            self.trigger_interrupt_minigame(defender, resolve_attack)
        else:
            resolve_attack(False)

    # ════════════════════════════════════════════════════════════
    #  TURN MANAGEMENT
    # ════════════════════════════════════════════════════════════
    def end_turn(self):
        self.players[self.cur].tick()
        self.cur = 1 - self.cur
        self.turn += 1
        self.update_ui()
        self.check_turn()

    # ════════════════════════════════════════════════════════════
    #  GAME OVER SCREEN
    # ════════════════════════════════════════════════════════════
    def show_game_over(self, winner_name, winner_symbol, draw=False):
        self._clear_frame()
        w, h = 1024, 680
        cx, cy = w // 2, h // 2

        # Background canvas
        bg = tk.Canvas(self.main_frame, bg=C["bg"], highlightthickness=0)
        bg.place(x=0, y=0, width=w, height=h)
        try:
            img = self._load_bg("back_game_over.png", (w, h))
            bg.create_image(0, 0, image=img, anchor="nw")
            bg.bg_img = img
        except Exception:
            pass

        # Floating particles (same as main menu)
        import random as _rand
        _particles = []
        for _ in range(50):
            px = _rand.uniform(0, w)
            py = _rand.uniform(0, h)
            sz = _rand.uniform(1.5, 3)
            col = _rand.choice([C["cyan"], C["purple"], "#ffffff"])
            oid = bg.create_oval(px, py, px+sz, py+sz, fill=col, outline="", tags="particle")
            _particles.append([px, py, sz, _rand.uniform(-0.3, 0.3), _rand.uniform(-0.2, 0.2), oid])

        def _anim_particles():
            if not bg.winfo_exists(): return
            for p in _particles:
                p[0] = (p[0] + p[3]) % w
                p[1] = (p[1] + p[4]) % h
                bg.coords(p[5], p[0], p[1], p[0]+p[2], p[1]+p[2])
            self._after(20, _anim_particles)
        self._after(100, _anim_particles)

        result_col = C["warn"] if draw else (C["cyan"] if winner_symbol == 'X' else C["purple"])

        # GAME OVER glowing title
        title_id = bg.create_text(
            cx, 190,
            text="GAME OVER",
            font=("Segoe UI", 52, "bold"),
            fill=C["cyan"],
        )

        # Stat card (rounded rect)
        CARD_W, CARD_H = 420, 110
        card_x0, card_y0 = cx - CARD_W // 2, cy - 40
        card_x1, card_y1 = cx + CARD_W // 2, cy - 40 + CARD_H
        R = 12
        CARD_FILL = "#111d1b"
        CARD_BORDER = C["border_hi"]

        def _rrect(c, x1, y1, x2, y2, r, fill, border):
            """Clean rounded rect card."""
            c.create_rectangle(x1+r, y1, x2-r, y2, fill=fill, outline="")
            c.create_rectangle(x1, y1+r, x2, y2-r, fill=fill, outline="")
            for ang, ex, ey in [(90,x1,y1),(0,x2-2*r,y1),(180,x1,y2-2*r),(270,x2-2*r,y2-2*r)]:
                c.create_arc(ex, ey, ex+2*r, ey+2*r, start=ang, extent=90,
                             fill=fill, outline="", style="pieslice")
                c.create_arc(ex, ey, ex+2*r, ey+2*r, start=ang, extent=90,
                             fill="", outline=border, style="arc", width=1)
            c.create_line(x1+r, y1, x2-r, y1, fill=border, width=1)
            c.create_line(x1+r, y2, x2-r, y2, fill=border, width=1)
            c.create_line(x1, y1+r, x1, y2-r, fill=border, width=1)
            c.create_line(x2, y1+r, x2, y2-r, fill=border, width=1)
        _rrect(bg, card_x0, card_y0, card_x1, card_y1, R, CARD_FILL, CARD_BORDER)

        # Divider
        mid_x = cx
        bg.create_line(mid_x, card_y0 + 14, mid_x, card_y1 - 14, fill=CARD_BORDER, width=1)

        # WINNER column
        wcx = (card_x0 + mid_x) // 2
        bg.create_text(wcx, card_y0 + 22,
                        text="WINNER" if not draw else "RESULT",
                        font=("Consolas", 9, "bold"), fill=C["text_dim"])
        bg.create_text(wcx, card_y0 + 60,
                        text=winner_name if not draw else "DRAW",
                        font=("Segoe UI", 20, "bold"), fill=result_col)

        # TURNS column
        tcx = (mid_x + card_x1) // 2
        bg.create_text(tcx, card_y0 + 22,
                        text="TURNS",
                        font=("Consolas", 9, "bold"), fill=C["text_dim"])
        bg.create_text(tcx, card_y0 + 60,
                        text=str(self.turn),
                        font=("Segoe UI", 20, "bold"), fill=C["purple"])

        # Pill-shaped buttons
        BTN_W, BTN_H = 160, 46
        by = card_y1 + 40
        GAP = 20

        def _pill(c, x1, y1, x2, y2, fill, border):
            """Fully rounded 'pill' shape buttons for game over screen."""
            r = (y2 - y1) // 2
            fill_ids = [
                c.create_rectangle(x1+r, y1, x2-r, y2, fill=fill, outline=""),
            ]
            fill_ids.append(c.create_arc(x1, y1, x1+2*r, y2, start=90, extent=180, fill=fill, outline="", style="pieslice"))
            fill_ids.append(c.create_arc(x2-2*r, y1, x2, y2, start=270, extent=180, fill=fill, outline="", style="pieslice"))

            border_ids = [
                c.create_arc(x1, y1, x1+2*r, y2, start=90, extent=180, fill="", outline=border, style="arc", width=1),
                c.create_arc(x2-2*r, y1, x2, y2, start=270, extent=180, fill="", outline=border, style="arc", width=1),
                c.create_line(x1+r, y1, x2-r, y1, fill=border, width=1),
                c.create_line(x1+r, y2, x2-r, y2, fill=border, width=1),
            ]
            return fill_ids, border_ids

        # RETRY
        rx1, rx2 = cx - BTN_W - GAP // 2, cx - GAP // 2
        RFILL = "#0d1a18"
        retry_fills, retry_borders = _pill(bg, rx1, by, rx2, by + BTN_H, RFILL, C["cyan"])
        retry_lbl = bg.create_text((rx1+rx2)//2, by + BTN_H//2,
                                    text="RETRY", font=("Consolas", 12, "bold"), fill="#ffffff")

        # MAIN MENU
        mx1, mx2 = cx + GAP // 2, cx + BTN_W + GAP // 2
        MFILL = "#0d1a18"
        menu_fills, menu_borders = _pill(bg, mx1, by, mx2, by + BTN_H, MFILL, C["purple"])
        menu_lbl = bg.create_text((mx1+mx2)//2, by + BTN_H//2,
                                   text="MAIN MENU", font=("Consolas", 12, "bold"), fill="#ffffff")

        def _bind_btn(fills, borders, lbl, fill_n, fill_h, cmd):
            all_ids = fills + borders + [lbl]
            tag = "gobtn_" + str(id(fills))
            for i in all_ids:
                bg.addtag_withtag(tag, i)
            def _enter(e):
                for i in fills: bg.itemconfig(i, fill=fill_h)
                bg.config(cursor="hand2")
            def _leave(e):
                for i in fills: bg.itemconfig(i, fill=fill_n)
                bg.config(cursor="")
            bg.tag_bind(tag, "<Enter>",    _enter)
            bg.tag_bind(tag, "<Leave>",    _leave)
            bg.tag_bind(tag, "<Button-1>", lambda e: cmd())

        _bind_btn(retry_fills, retry_borders, retry_lbl, RFILL, "#1a3028", lambda: self.start_game(vs_ai=self.last_vs_ai))
        _bind_btn(menu_fills, menu_borders, menu_lbl, MFILL, "#1a0f28", self.build_main_menu)

        # Title glow pulse
        phase = [0.0]
        def pulse():
            if not bg.winfo_exists(): return
            phase[0] += 0.05
            t = 0.75 + 0.25 * math.sin(phase[0])
            r_v = int(0x00 + (0xdc - 0x00) * t)
            g_v = int(0xbe + (0xff - 0xbe) * t)
            b_v = int(0xc0 + (0xff - 0xc0) * t)
            try:
                bg.itemconfig(title_id, fill=f"#{r_v:02x}{g_v:02x}{b_v:02x}")
            except Exception:
                return
            self._after(40, pulse)

        self._after(40, pulse)


# ═══════════════════════════════════════════════════════════════
#  ENTRY POINT
# ═══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    root = tk.Tk()
    app = TicTacToeRPG_GUI(root)
    root.mainloop()