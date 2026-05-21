"""
╔══════════════════════════════════════════════════════╗
║           TIC TAC TOE RPG  –  Prototype              ║
║  Genre: Strategy / Turn-Based / Casual / Board Game  ║
╚══════════════════════════════════════════════════════╝

Mechanics:
  • 3×3 board – every tile has HP; claim it by destroying its HP
  • Gacha system  – spin before match to get your skill deck
  • Cooldown      – skills need turns to recharge
  • Interrupt     – queue an interrupt; timing decides success
  • PvP / PvAI    – two modes
  • Win by classic Tic Tac Toe line (3 in a row/col/diag)
"""

import os
import random
import time
import sys

# ─────────────────────────── ANSI COLORS ────────────────────────────
class C:
    RED    = '\033[91m'
    GREEN  = '\033[92m'
    YELLOW = '\033[93m'
    BLUE   = '\033[94m'
    MAGENTA= '\033[95m'
    CYAN   = '\033[96m'
    WHITE  = '\033[97m'
    BOLD   = '\033[1m'
    DIM    = '\033[2m'
    RESET  = '\033[0m'

def colored(text, *codes):
    return ''.join(codes) + str(text) + C.RESET

# ─────────────────────────── SKILL POOL ─────────────────────────────
SKILL_POOL = [
    # name          type          dmg  cd   desc
    ("Slash",       "single",      8,   1,  "Single hit  │  8 dmg  │ CD 1"),
    ("Piercing",    "single",      6,   0,  "Single hit  │  6 dmg  │ CD 0  (spam-able)"),
    ("Fireball",    "single",     13,   3,  "Heavy hit   │ 13 dmg  │ CD 3"),
    ("Snipe",       "single",     18,   5,  "Sniper shot │ 18 dmg  │ CD 5"),
    ("Quake",       "area_row",    5,   3,  "Row strike  │  5 dmg  │ CD 3"),
    ("Tempest",     "area_col",    5,   3,  "Col strike  │  5 dmg  │ CD 3"),
    ("Blizzard",    "area_all",    3,   4,  "All tiles   │  3 dmg  │ CD 4"),
    ("Bomb",        "area_adj",    6,   3,  "3×3 splash  │  6 dmg  │ CD 3"),
    ("Counter",     "interrupt",   0,   3,  "Interrupt   │ Cancels opponent │ CD 3"),
    ("Disrupt",     "interrupt",   0,   4,  "Interrupt+  │ Higher success   │ CD 4"),
    ("Overcharge",  "single",     10,   2,  "Single hit  │ 10 dmg  │ CD 2"),
    ("Chain",       "area_diag",   4,   4,  "Diag slash  │  4 dmg  │ CD 4"),
]

# ─────────────────────────────── TILE ────────────────────────────────
class Tile:
    def __init__(self):
        self.max_hp = random.randint(12, 22)
        self.hp     = self.max_hp
        self.owner  = None   # None | 'X' | 'O'

    @property
    def claimed(self):
        return self.owner is not None

    def damage(self, amount) -> int:
        """Deal damage; return actual damage dealt."""
        if self.claimed:
            return 0
        dealt = min(self.hp, amount)
        self.hp -= dealt
        return dealt

    def try_claim(self, symbol) -> bool:
        """Claim tile if HP is zero. Returns True on success."""
        if not self.claimed and self.hp == 0:
            self.owner = symbol
            return True
        return False

    def hp_bar(self, width=7) -> str:
        ratio  = self.hp / self.max_hp
        filled = round(ratio * width)
        if ratio > 0.6:
            col = C.GREEN
        elif ratio > 0.3:
            col = C.YELLOW
        else:
            col = C.RED
        bar = col + '█' * filled + C.DIM + '░' * (width - filled) + C.RESET
        return bar

# ─────────────────────────────── SKILL ───────────────────────────────
class Skill:
    def __init__(self, row):
        self.name, self.kind, self.dmg, self._max_cd, self.desc = row
        self.cd = 0            # remaining cooldown turns

    @property
    def ready(self):
        return self.cd == 0

    def use(self):
        self.cd = self._max_cd

    def tick(self):
        if self.cd > 0:
            self.cd -= 1

    def status_str(self):
        if self.ready:
            return colored("  READY  ", C.GREEN, C.BOLD)
        return colored(f" CD:{self.cd:2d}   ", C.RED)

# ─────────────────────────────── BOARD ───────────────────────────────
class Board:
    def __init__(self):
        self.grid = [[Tile() for _ in range(3)] for _ in range(3)]

    def tile(self, r, c) -> Tile:
        return self.grid[r][c]

    def check_win(self, sym) -> bool:
        g = self.grid
        for i in range(3):
            if all(g[i][j].owner == sym for j in range(3)): return True
            if all(g[j][i].owner == sym for j in range(3)): return True
        if all(g[i][i].owner == sym for i in range(3)):     return True
        if all(g[i][2-i].owner == sym for i in range(3)):   return True
        return False

    def is_full(self) -> bool:
        return all(self.grid[r][c].claimed for r in range(3) for c in range(3))

    def unclaimed(self):
        return [(r, c) for r in range(3) for c in range(3)
                if not self.grid[r][c].claimed]

    def display(self, turn: int):
        print()
        print(colored("  ╔══════════════ BATTLEFIELD ══════════════╗", C.CYAN, C.BOLD))
        print(colored(f"  ║             Turn {turn:>3d}                    ║", C.CYAN))
        print(colored("  ╚═════════════════════════════════════════╝", C.CYAN, C.BOLD))
        print()
        print("         Col 0            Col 1            Col 2    ")
        sep = "  ├──────────────────┼──────────────────┼──────────────────┤"
        top = "  ┌──────────────────┬──────────────────┬──────────────────┐"
        bot = "  └──────────────────┴──────────────────┴──────────────────┘"
        print(top)
        for r in range(3):
            # Row label + HP bars
            bar_line = f"  │"
            info_line = f"  │"
            sym_line  = f"  │"
            for c in range(3):
                t = self.tile(r, c)
                if t.claimed:
                    sym = t.owner
                    col = C.RED if sym == 'X' else C.BLUE
                    owner_name = " Player 1" if sym == 'X' else " Player 2"
                    bar_line  += colored(f"  ══ CLAIMED ══    ", col, C.BOLD) + "│"
                    info_line += colored(f"       {sym}          ", col, C.BOLD) + "│"
                    sym_line  += colored(f"  {owner_name:^16}", col) + "│"
                else:
                    bar_line  += f" {t.hp_bar(9)} HP{t.hp:3d}/{t.max_hp:3d} │"
                    info_line += colored(f"     [{r},{c}]        ", C.WHITE) + "│"
                    sym_line  += colored(f"  (attack to claim) │", C.DIM)
            print(f"Row {r}", bar_line)
            print("     ", info_line)
            print("     ", sym_line)
            if r < 2:
                print(sep)
        print(bot)

# ─────────────────────────────── PLAYER ──────────────────────────────
class Player:
    def __init__(self, symbol: str, name: str, is_ai: bool = False):
        self.symbol = symbol
        self.name   = name
        self.is_ai  = is_ai
        self.skills: list[Skill] = []

    def spin_gacha(self, count=4):
        chosen = random.sample(SKILL_POOL, count)
        self.skills = [Skill(row) for row in chosen]

    def ready_skills(self):
        return [s for s in self.skills if s.ready]

    def has_interrupt(self) -> bool:
        return any(s.kind == 'interrupt' and s.ready for s in self.skills)

    def tick(self):
        for s in self.skills:
            s.tick()

    def print_skills(self, header=True):
        col = C.RED if self.symbol == 'X' else C.BLUE
        if header:
            print(colored(f"\n  ┌─ {self.name} ({self.symbol}) – Skill Deck ─────────────────────────────────┐", col))
        for i, sk in enumerate(self.skills, 1):
            ready_str = sk.status_str()
            print(f"  │  [{i}]  {sk.name:<14}{ready_str}  {sk.desc:<42}│")
        if header:
            print(colored(f"  └────────────────────────────────────────────────────────────────────┘", col))

# ─────────────────────── INTERRUPT SUBSYSTEM ────────────────────────
class PendingInterrupt:
    """Represents a queued interrupt from one player against the other."""
    def __init__(self, owner: Player, skill: Skill, power: float):
        self.owner = owner
        self.skill = skill
        self.power = power          # 0.0–1.0 base success chance

# ──────────────────────────── AI LOGIC ───────────────────────────────
class AIBrain:
    """Simple but sensible AI decision engine."""

    def __init__(self, player: Player, board: Board, opponent: Player):
        self.p  = player
        self.b  = board
        self.op = opponent

    def decide(self):
        """Return (skill, target_spec) or ('interrupt', None)."""
        ready = self.p.ready_skills()
        if not ready:
            return None, None

        non_int   = [s for s in ready if s.kind != 'interrupt']
        int_skills = [s for s in ready if s.kind == 'interrupt']

        # Occasionally queue interrupt
        if int_skills and random.random() < 0.22:
            return int_skills[0], 'interrupt'

        if not non_int:
            return ready[0], 'interrupt'

        # Score each skill × best target
        best_score = -1
        best_skill = None
        best_target = None

        for sk in non_int:
            target, score = self._best_target(sk)
            if score > best_score:
                best_score  = score
                best_skill  = sk
                best_target = target

        return best_skill, best_target

    def _best_target(self, sk):
        uncl = self.b.unclaimed()
        if not uncl:
            return None, 0

        if sk.kind == 'single':
            # Prefer tile that will be claimed (hp == dmg finishes it)
            def score(rc):
                t = self.b.tile(*rc)
                if t.hp <= sk.dmg:
                    return 1000 - t.hp   # kills it → highest priority
                return -t.hp             # else prefer lowest HP
            rc = max(uncl, key=score)
            return ('single', rc[0], rc[1]), score(rc)

        elif sk.kind == 'area_row':
            # Row with most unclaimed tiles and lowest total HP
            scores = []
            for r in range(3):
                total_hp = sum(self.b.tile(r, c).hp
                               for c in range(3) if not self.b.tile(r, c).claimed)
                count    = sum(1 for c in range(3) if not self.b.tile(r, c).claimed)
                scores.append((count * 10 - total_hp, r))
            best_r = max(scores)[1]
            return ('row', best_r), max(scores)[0]

        elif sk.kind == 'area_col':
            scores = []
            for c in range(3):
                total_hp = sum(self.b.tile(r, c).hp
                               for r in range(3) if not self.b.tile(r, c).claimed)
                count    = sum(1 for r in range(3) if not self.b.tile(r, c).claimed)
                scores.append((count * 10 - total_hp, c))
            best_c = max(scores)[1]
            return ('col', best_c), max(scores)[0]

        elif sk.kind == 'area_all':
            total = sum(self.b.tile(r, c).hp
                        for r, c in uncl)
            return ('all',), total

        elif sk.kind == 'area_adj':
            # Pick center that affects most unclaimed
            best_rc   = random.choice(uncl)
            best_score = 0
            for cr, cc in uncl:
                affected = [(r, c)
                            for r in range(max(0, cr-1), min(3, cr+2))
                            for c in range(max(0, cc-1), min(3, cc+2))
                            if not self.b.tile(r, c).claimed]
                kills = sum(1 for r, c in affected if self.b.tile(r, c).hp <= sk.dmg)
                s = kills * 100 + len(affected)
                if s > best_score:
                    best_score, best_rc = s, (cr, cc)
            return ('adj', best_rc[0], best_rc[1]), best_score

        elif sk.kind == 'area_diag':
            return ('diag',), len(uncl)

        return None, 0

# ─────────────────────────── GAME ENGINE ─────────────────────────────
class Game:
    INTERRUPT_WINDOW = 3.0   # seconds to react

    def __init__(self, vs_ai: bool):
        self.board   = Board()
        self.vs_ai   = vs_ai
        p2_name      = "AI" if vs_ai else "Player 2"
        self.players = [
            Player('X', "Player 1", is_ai=False),
            Player('O', p2_name,    is_ai=vs_ai),
        ]
        self.turn    = 1
        self.cur     = 0        # index of current player
        self.queued_interrupt: PendingInterrupt | None = None

    @property
    def active(self)  -> Player: return self.players[self.cur]
    @property
    def waiting(self) -> Player: return self.players[1 - self.cur]

    # ── helpers ──
    @staticmethod
    def clr():
        os.system('cls' if os.name == 'nt' else 'clear')

    @staticmethod
    def pause(msg="\n  Press ENTER to continue…"):
        input(msg)

    @staticmethod
    def pick_int(prompt, lo, hi, name_map=None):
        while True:
            raw = input(prompt).strip()
            try:
                v = int(raw)
                if lo <= v <= hi:
                    return v
                print(f"  Enter a number between {lo} and {hi}.")
            except ValueError:
                if name_map and raw in name_map:
                    return name_map[raw]
                print("  Invalid input.")

    @staticmethod
    def pick_rc(prompt, board: Board):
        uncl = board.unclaimed()
        while True:
            raw = input(prompt).strip().replace(' ', '')
            try:
                parts = raw.split(',')
                r, c  = int(parts[0]), int(parts[1])
                if not (0 <= r <= 2 and 0 <= c <= 2):
                    print("  Coordinates out of range (0–2).")
                    continue
                if board.tile(r, c).claimed:
                    print("  That tile is already claimed. Pick another.")
                    continue
                return r, c
            except Exception:
                print("  Format: row,col  e.g.  1,2")

    # ── display helpers ──
    def _show_status_bar(self):
        p1, p2 = self.players
        c1, c2 = C.RED, C.BLUE
        claimed_x = sum(1 for r in range(3) for c in range(3)
                        if self.board.tile(r,c).owner == 'X')
        claimed_o = sum(1 for r in range(3) for c in range(3)
                        if self.board.tile(r,c).owner == 'O')
        print(f"\n  {colored(p1.name+' (X)', c1, C.BOLD)}  Tiles:{claimed_x}   │"
              f"   {colored(p2.name+' (O)', c2, C.BOLD)}  Tiles:{claimed_o}")
        if self.queued_interrupt:
            qi = self.queued_interrupt
            col_i = C.RED if qi.owner.symbol == 'X' else C.BLUE
            print(colored(f"  ⚡ {qi.owner.name} has an interrupt queued!", col_i, C.BOLD))

    # ── gacha phase ──
    def run_gacha(self):
        self.clr()
        print(colored("\n  ╔══════════════  GACHA SPIN  ══════════════╗", C.YELLOW, C.BOLD))
        print(colored(  "  ║  Each player spins for their skill deck  ║", C.YELLOW))
        print(colored(  "  ╚══════════════════════════════════════════╝\n", C.YELLOW, C.BOLD))

        for player in self.players:
            if player.is_ai:
                player.spin_gacha(4)
                print(colored(f"  {player.name} spun their deck. (hidden)", C.DIM))
                continue

            self.pause(f"  [{player.name}]  Press ENTER to SPIN…")
            player.spin_gacha(4)
            print(colored(f"\n  ✦ {player.name} got:", C.YELLOW, C.BOLD))
            player.print_skills(header=False)
            print()

        self.pause("\n  All decks assigned!  Press ENTER to start the match…")

    # ── resolve skills on board ──
    def _apply_skill(self, skill: Skill, target_spec, actor: Player):
        sym  = actor.symbol
        dmg  = skill.dmg
        hits: list[tuple[int,int]] = []

        kind = target_spec[0]

        if kind == 'single':
            hits = [(target_spec[1], target_spec[2])]

        elif kind == 'row':
            r     = target_spec[1]
            hits  = [(r, c) for c in range(3)]

        elif kind == 'col':
            c     = target_spec[1]
            hits  = [(r, c) for r in range(3)]

        elif kind == 'all':
            hits  = [(r, c) for r in range(3) for c in range(3)]

        elif kind == 'adj':
            cr, cc = target_spec[1], target_spec[2]
            hits  = [(r, c)
                     for r in range(max(0, cr-1), min(3, cr+2))
                     for c in range(max(0, cc-1), min(3, cc+2))]

        elif kind == 'diag':
            hits  = [(i, i) for i in range(3)] + [(i, 2-i) for i in range(3)]
            hits  = list(set(hits))

        total_dmg = 0
        claimed   = []
        for r, c in hits:
            t    = self.board.tile(r, c)
            dealt = t.damage(dmg)
            total_dmg += dealt
            if t.hp == 0 and not t.claimed:
                t.try_claim(sym)
                if t.claimed:
                    claimed.append((r, c))

        col = C.RED if sym == 'X' else C.BLUE
        print(colored(f"\n  [{skill.name}] hits {len(hits)} tile(s) for {dmg} dmg each"
                      f" → {total_dmg} total damage.", col))
        for r, c in claimed:
            print(colored(f"  ★ Tile [{r},{c}] CLAIMED by {actor.name}!", col, C.BOLD))

        return bool(claimed)

    # ── choose target interactively ──
    def _choose_target(self, skill: Skill) -> tuple | None:
        kind = skill.kind
        uncl = self.board.unclaimed()

        if not uncl and kind != 'interrupt':
            print("  No unclaimed tiles remaining.")
            return None

        if kind == 'single':
            print(f"  Available tiles: {uncl}")
            r, c = self.pick_rc("  Target [row,col] › ", self.board)
            return ('single', r, c)

        elif kind == 'area_row':
            r = self.pick_int("  Target row [0/1/2] › ", 0, 2)
            return ('row', r)

        elif kind == 'area_col':
            c = self.pick_int("  Target column [0/1/2] › ", 0, 2)
            return ('col', c)

        elif kind == 'area_all':
            print("  → All unclaimed tiles will be hit.")
            return ('all',)

        elif kind == 'area_adj':
            print(f"  Choose epicenter tile: {uncl}")
            r, c = self.pick_rc("  Epicenter [row,col] › ", self.board)
            return ('adj', r, c)

        elif kind == 'area_diag':
            print("  → Both diagonals will be hit.")
            return ('diag',)

        return None

    # ── interrupt resolution ──
    def _try_interrupt(self, defender: Player) -> bool:
        """
        Called before attacker's skill lands.
        Returns True if the attack is cancelled.
        """
        qi = self.queued_interrupt
        if qi is None or qi.owner is not defender:
            return False

        # Clear the queued interrupt regardless of outcome
        self.queued_interrupt = None

        col = C.RED if defender.symbol == 'X' else C.BLUE
        print(colored(f"\n  ⚡ {defender.name} activates [{qi.skill.name}] – INTERRUPT!", col, C.BOLD))

        # Timing minigame for human defender
        if not defender.is_ai:
            print(colored("  ╔═══════════════════════════════════════╗", C.MAGENTA))
            print(colored("  ║   TIMING WINDOW – Press ENTER now!   ║", C.MAGENTA, C.BOLD))
            print(colored("  ╚═══════════════════════════════════════╝", C.MAGENTA))
            print(colored(f"  You have {self.INTERRUPT_WINDOW:.1f}s.  Hit ENTER between 0.8s – 2.2s", C.CYAN))

            import threading
            result  = [None]
            start   = time.time()

            def waiter():
                input("")
                result[0] = time.time() - start

            t = threading.Thread(target=waiter, daemon=True)
            t.start()
            t.join(timeout=self.INTERRUPT_WINDOW)

            elapsed = result[0]
            if elapsed is None:
                print(colored("  Too slow! Interrupt FAILED.", C.RED))
                return False
            if elapsed < 0.8:
                print(colored(f"  Too early ({elapsed:.2f}s)! Interrupt FAILED – predictable.", C.RED))
                return False
            if elapsed <= 2.2:
                print(colored(f"  Perfect timing ({elapsed:.2f}s)! INTERRUPT SUCCESSFUL!", C.GREEN, C.BOLD))
                return True
            print(colored(f"  Too late ({elapsed:.2f}s)! Interrupt FAILED.", C.RED))
            return False

        else:
            # AI defender: probabilistic
            success = random.random() < qi.power
            if success:
                print(colored("  AI interrupt SUCCESSFUL!", C.GREEN, C.BOLD))
            else:
                print(colored("  AI interrupt FAILED!", C.RED))
            return success

    # ── human turn ──
    def _human_turn(self, player: Player):
        player.print_skills()
        ready = player.ready_skills()
        if not ready:
            print(colored("  No skills ready this turn. Waiting…", C.YELLOW))
            time.sleep(1.2)
            return

        # Pick skill
        while True:
            idx = self.pick_int(f"  Choose skill [1–{len(player.skills)}] › ", 1, len(player.skills)) - 1
            sk  = player.skills[idx]
            if sk.ready:
                break
            print(colored(f"  '{sk.name}' is on cooldown ({sk.cd} turn(s) left).", C.RED))

        # Handle interrupt queue
        if sk.kind == 'interrupt':
            power = 0.75 if sk.name == "Disrupt" else 0.55
            self.queued_interrupt = PendingInterrupt(player, sk, power)
            sk.use()
            print(colored(f"  Interrupt [{sk.name}] queued! It will activate on {self.waiting.name}'s next attack.", C.MAGENTA))
            return

        target = self._choose_target(sk)
        if target is None:
            return

        # Check if waiting player has a queued interrupt
        if self._try_interrupt(self.waiting):
            print(colored("  Your action was CANCELLED!", C.RED, C.BOLD))
            time.sleep(1.5)
            return

        self._apply_skill(sk, target, player)
        sk.use()

    # ── AI turn ──
    def _ai_turn(self, player: Player):
        brain  = AIBrain(player, self.board, self.waiting)
        sk, t  = brain.decide()

        if sk is None:
            print(colored("  AI skips (no ready skills).", C.DIM))
            time.sleep(0.8)
            return

        if t == 'interrupt':
            power = 0.75 if sk.name == "Disrupt" else 0.55
            self.queued_interrupt = PendingInterrupt(player, sk, power)
            sk.use()
            print(colored(f"  {player.name} queues an interrupt…", C.MAGENTA))
            time.sleep(1.0)
            return

        print(colored(f"  {player.name} uses [{sk.name}]…", C.CYAN))
        time.sleep(0.9)

        # Check interrupt from human
        if self._try_interrupt(self.waiting):
            print(colored("  AI's action was CANCELLED!", C.RED, C.BOLD))
            time.sleep(1.8)
            return

        self._apply_skill(sk, t, player)
        sk.use()

    # ── main game loop ──
    def play(self):
        self.run_gacha()

        while True:
            self.clr()
            self.board.display(self.turn)
            self._show_status_bar()

            actor = self.active
            col   = C.RED if actor.symbol == 'X' else C.BLUE
            print(colored(f"\n  ▶  {actor.name}'s Turn ({actor.symbol})", col, C.BOLD))

            if actor.is_ai:
                self._ai_turn(actor)
            else:
                self._human_turn(actor)

            # ── check win/draw after action ──
            if self.board.check_win(actor.symbol):
                self.clr()
                self.board.display(self.turn)
                print(colored(f"\n  🏆  {actor.name} ({actor.symbol}) WINS!  🏆\n", C.GREEN, C.BOLD))
                break

            if self.board.is_full():
                self.clr()
                self.board.display(self.turn)
                print(colored("\n  ══  DRAW! The board is full.  ══\n", C.YELLOW, C.BOLD))
                break

            # Tick cooldowns for actor, then switch
            actor.tick()

            if not actor.is_ai:
                self.pause()

            self.cur  = 1 - self.cur
            self.turn += 1

        self.pause("\n  Press ENTER to return to menu…")

# ──────────────────────────── MAIN MENU ──────────────────────────────
BANNER = r"""
  ████████╗██╗ ██████╗    ████████╗ █████╗  ██████╗    ████████╗ ██████╗ ███████╗
     ██╔══╝██║██╔════╝       ██╔══╝██╔══██╗██╔════╝       ██╔══╝██╔═══██╗██╔════╝
     ██║   ██║██║            ██║   ███████║██║            ██║   ██║   ██║█████╗  
     ██║   ██║██║            ██║   ██╔══██║██║            ██║   ██║   ██║██╔══╝  
     ██║   ██║╚██████╗       ██║   ██║  ██║╚██████╗       ██║   ╚██████╔╝███████╗
     ╚═╝   ╚═╝ ╚═════╝       ╚═╝   ╚═╝  ╚═╝ ╚═════╝       ╚═╝    ╚═════╝ ╚══════╝
                                     R P G
"""

def show_help():
    print(colored("\n  ── How to Play ──────────────────────────────────────", C.CYAN))
    print("  • Each tile on the 3×3 board has HP (shown as ██░░ bars).")
    print("  • Deal damage with skills until HP → 0 to CLAIM a tile.")
    print("  • First to line up 3 tiles (row/col/diag) WINS.")
    print()
    print(colored("  ── Skills ───────────────────────────────────────────", C.CYAN))
    print("  • single    – hit one tile")
    print("  • area_row  – hit all tiles in a row")
    print("  • area_col  – hit all tiles in a column")
    print("  • area_all  – hit every unclaimed tile")
    print("  • area_adj  – hit a 3×3 splash around a center")
    print("  • area_diag – hit both diagonals")
    print("  • interrupt – queue to cancel the opponent's NEXT action")
    print()
    print(colored("  ── Interrupt Timing (PvP) ───────────────────────────", C.CYAN))
    print("  Press ENTER within 0.8 – 2.2 seconds of the window opening.")
    print("  Too early → predictable (fail). Too late → missed (fail).")
    input(colored("\n  Press ENTER to return to menu…", C.DIM))

def main():
    while True:
        Game.clr()
        print(colored(BANNER, C.YELLOW, C.BOLD))
        print(colored("  ┌─────────────────────────────┐", C.CYAN))
        print(colored("  │  [1]  Player vs AI          │", C.CYAN))
        print(colored("  │  [2]  Player vs Player      │", C.CYAN))
        print(colored("  │  [3]  How to Play           │", C.CYAN))
        print(colored("  │  [4]  Quit                  │", C.CYAN))
        print(colored("  └─────────────────────────────┘", C.CYAN))

        choice = input(colored("\n  Select option [1-4] › ", C.WHITE)).strip()

        if choice == '1':
            Game(vs_ai=True).play()
        elif choice == '2':
            Game(vs_ai=False).play()
        elif choice == '3':
            show_help()
        elif choice == '4':
            print(colored("\n  Thanks for playing!  See you next time.\n", C.GREEN))
            sys.exit(0)
        else:
            print("  Invalid choice. Press ENTER…")
            input()

if __name__ == '__main__':
    main()
