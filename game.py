"""Think Fast - one level being played: player, enemies, the person you protect, items, combat."""
import math
import random
from collections import deque

import pygame

import gfx
from items import ITEMS, LOOT, idef
from levels import T, W, H, SOLID_H, SEARCH_TILES, TILE_NAMES, THEMES, VIP_LOOKS, BOSSES

OY = 32                     # world is drawn below the 32 px HUD bar
VIS = 1.22                  # draw scale for people
ISC = 1.3                   # draw scale for items
SCREEN_W, SCREEN_H = 960, 640
MAXH = max(SOLID_H.values())
DIRS8 = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]

PLAYER_LOOK = dict(skin=(226, 182, 140), shirt=(52, 110, 220), pants=(40, 46, 70), hair=(60, 36, 22))

ETYPES = {
    "thug": dict(name="Thug", hp=4, speed=82, dmg=1, vdmg=1, reach=24, windup=0.5, recover=0.55, cd=0.7, r=9,
                 sc=1.0, pref=0.2,
                 look=dict(skin=(205, 160, 120), shirt=(58, 58, 68), pants=(40, 40, 50), hair=(30, 25, 20), band=(190, 40, 40))),
    "runner": dict(name="Runner", hp=3, speed=125, dmg=1, vdmg=1, reach=22, windup=0.34, recover=0.4, cd=0.55, r=8,
                   sc=0.92, pref=0.6,
                   look=dict(skin=(150, 105, 72), shirt=(214, 120, 30), pants=(50, 50, 60), hair=(20, 18, 16), band=(30, 30, 30))),
    "brute": dict(name="Brute", hp=9, speed=58, dmg=2, vdmg=3, reach=28, windup=0.75, recover=0.8, cd=0.9, r=12,
                  sc=1.3, pref=0.25, heavy=True,
                  look=dict(skin=(190, 140, 100), shirt=(100, 36, 36), pants=(46, 40, 40), hair=(16, 16, 16))),
    "thrower": dict(name="Thrower", hp=3, speed=88, dmg=1, vdmg=1, reach=22, windup=0.45, recover=0.5, cd=0.6, r=8,
                    sc=0.95, pref=1.0, ammo=3,
                    look=dict(skin=(226, 186, 150), shirt=(60, 120, 60), pants=(60, 60, 50), hair=(150, 90, 40), band=(240, 240, 240))),
    "scav": dict(name="Scavenger", hp=4, speed=96, dmg=1, vdmg=1, reach=24, windup=0.45, recover=0.5, cd=0.6, r=9,
                 sc=0.98, pref=0.5,
                 look=dict(skin=(200, 150, 110), shirt=(120, 60, 160), pants=(46, 40, 60), hair=(40, 30, 30), band=(240, 200, 60))),
    "boss": dict(name="Boss", hp=30, speed=72, dmg=2, vdmg=3, reach=32, windup=0.6, recover=0.7, cd=0.75, r=15,
                 sc=1.75, pref=0.3, heavy=True, look=None),
    "dummy": dict(name="Punching Bag", hp=999, speed=0, dmg=0, vdmg=0, reach=0, windup=1, recover=1, cd=1, r=10,
                  sc=1.0, pref=0, look=None),
}


def norm(x, y):
    d = math.hypot(x, y)
    if d < 1e-6:
        return 0.0, 0.0
    return x / d, y / d


def ang_diff(a, b):
    return abs((a - b + math.pi) % math.tau - math.pi)


class Inp:
    __slots__ = ("mx", "my", "ax", "ay", "attack", "throw", "use", "roll", "focus", "drop")

    def __init__(self):
        self.mx = self.my = 0.0
        self.ax, self.ay = 1.0, 0.0
        self.attack = self.throw = self.use = self.roll = self.focus = self.drop = False


class Thing:
    """An item, either lying on the floor, in someone's hand or flying through the air."""

    def __init__(self, kind, x=0.0, y=0.0, contents=None):
        d = idef(kind)
        self.kind = kind
        self.dur = d["dur"]
        self.charges = d["charges"]
        self.contents = list(contents) if contents else None
        self.x, self.y, self.z, self.vz = x, y, 0.0, 0.0
        self.bob = random.uniform(0, 6)

    @property
    def d(self):
        return ITEMS[self.kind]


class Actor:
    def __init__(self, x, y, r):
        self.x, self.y, self.r = x, y, r
        self.kx = self.ky = 0.0
        self.fx, self.fy = 0.0, 1.0
        self.flash = 0.0
        self.phase = 0.0
        self.moving = False
        self.state = "idle"
        self.st = 0.0
        self.sc = 1.0


class Player(Actor):
    def __init__(self, x, y):
        super().__init__(x, y, 8)
        self.hp = self.maxhp = 5
        self.armor = 0
        self.held = None
        self.aim = 0.0
        self.swing_t = 0.0
        self.swing_dur = 0.2
        self.swing_done = True
        self.swing_cd = 0.0
        self.roll_t = 0.0
        self.roll_cd = 0.0
        self.rdx = self.rdy = 0.0
        self.iframes = 0.0
        self.search_t = 0.0
        self.search_total = 0.0
        self.search_obj = None
        self.focus = 100.0
        self.look = PLAYER_LOOK


class VIP(Actor):
    def __init__(self, x, y, name, look, hp):
        super().__init__(x, y, 9)
        self.name = name
        self.look = VIP_LOOKS[look % len(VIP_LOOKS)]
        self.hp = self.maxhp = hp
        self.state = "cower"
        self.hurt_t = 0.0


class Enemy(Actor):
    def __init__(self, kind, x, y, boss_n=None):
        tp = ETYPES[kind]
        super().__init__(x, y, tp["r"])
        self.kind = kind
        self.tp = tp
        self.hp = self.maxhp = tp["hp"]
        self.speed = tp["speed"] * random.uniform(0.92, 1.08)
        self.dmg, self.vdmg, self.reach = tp["dmg"], tp["vdmg"], tp["reach"]
        self.sc = tp["sc"]
        self.look = tp["look"]
        self.name = tp["name"]
        self.cd = random.uniform(0.2, 0.9)
        self.aggro_t = 0.0
        self.pref_player = random.random() < tp["pref"]
        self.held = None
        self.ammo = tp.get("ammo", 0)
        self.state = "move"
        self.strike_tgt = None
        self.nav_t = 0.0
        self.nav = (0.0, 0.0)
        self.special_cd = 3.0
        self.charge_cd = 4.0
        self.summon_t = 12.0
        self.armor = 0
        self.moves = ()
        self.throw_kind = None
        self.paint = 0.0
        self.paint_col = None
        self.throw_with = None
        self.cdir = (1.0, 0.0)
        self.boss_n = boss_n
        self.hit_flash_hp = 0.0
        self.wobble = 0.0
        if kind == "boss":
            b = BOSSES[boss_n]
            self.name = b["name"]
            self.hp = self.maxhp = b["hp"]
            self.look = b["look"]
            self.moves = b["moves"]
            self.throw_kind = b.get("throw_kind")
            self.armor = b.get("armor", 0)
            self.pref_player = False


class Proj:
    def __init__(self, thing, x, y, vx, vy, life, owner, z0=16):
        self.thing, self.x, self.y, self.vx, self.vy = thing, x, y, vx, vy
        self.life, self.owner = life, owner
        self.t = 0.0
        self.z = z0
        self.z0 = z0
        self.hits = set()
        self.spin = random.uniform(0, 6)


class Particle:
    __slots__ = ("x", "y", "z", "vx", "vy", "vz", "life", "max", "col", "size", "grav")

    def __init__(self, x, y, z, vx, vy, vz, life, col, size=3, grav=420):
        self.x, self.y, self.z, self.vx, self.vy, self.vz = x, y, z, vx, vy, vz
        self.life = self.max = life
        self.col, self.size, self.grav = col, size, grav


class Game:
    def __init__(self, lv, audio=None, rng_seed=None):
        if rng_seed is not None:
            random.seed(rng_seed)
        self.lv = lv
        self.n = lv["n"]
        self.theme_key = lv["theme"]
        self.theme = THEMES[lv["theme"]]
        self.audio = audio
        self.grid = [list(r) for r in lv["grid"]]
        self.static_loot = {}
        lrng = random.Random(self.n * 101 + 7)
        for r in range(H):
            for c in range(W):
                ch = self.grid[r][c]
                if ch in SEARCH_TILES:
                    self.static_loot[(c, r)] = [lrng.choice(LOOT[ch]) for _ in range(SEARCH_TILES[ch])]
        self.player = Player(*lv["player"])
        self.vips = [VIP(v["pos"][0], v["pos"][1], v["name"], v["look"], lv["vip_hp"]) for v in lv["vips"]]
        self.enemies = []
        self.pending = []
        for e in lv["enemies"]:
            en = Enemy(e["kind"], e["pos"][0], e["pos"][1], e.get("boss"))
            if e.get("t", 0) > 0:
                self.pending.append((e["t"], en))
            else:
                self.enemies.append(en)
        self.pending.sort(key=lambda p: p[0])
        self.total_enemies = len(self.enemies) + len(self.pending)
        self.dummy = None
        if lv.get("dummy"):
            self.dummy = Enemy("dummy", *lv["dummy"])
            self.dummy.state = "dummy"
            self.enemies.append(self.dummy)
        self.items = [Thing(it["kind"], it["pos"][0], it["pos"][1], it.get("contents")) for it in lv["items"]]
        self.projs = []
        self.parts = []
        self.texts = []
        self.traps = []
        self.rings = []
        self.boomq = []
        self.time_total = lv["time"]
        self.time_left = lv["time"]
        self.t = 0.0
        self.outcome = None
        self.reason = ""
        self.end_t = 0.0
        self.shake = 0.0
        self.hitstop = 0.0
        self.focus_on = False
        self.fields = {}
        self.mods = lv.get("mods", [])
        self.dark = "dark" in self.mods
        self.panic = "panic" in self.mods
        self.tutorial = lv.get("tutorial", False)
        self.tstep = 0
        self.tflags = {"moved": 0.0, "focus": 0.0}
        self.tmsg_t = 0.0
        self.active = not self.tutorial
        self.stats = dict(hits=0, kos=0, dmg_taken=0, ff=0, thrown=0, searched=0)
        self.last_tick = 999
        self.banner = None
        self.banner_t = 0.0
        if self.tutorial:
            for e in self.enemies:
                if e.kind != "dummy":
                    e.state = "dormant"
        self.floor = self._render_floor()
        self.rows = self._render_walls()
        self.light = None
        self.boss = next((e for e in self.enemies if e.kind == "boss"), None)
        for a in [self.player] + self.vips + self.enemies + [en for _, en in self.pending]:
            self.depenetrate(a)

    # ------------------------------------------------------------------ helpers
    def sfx(self, name, vol=1.0):
        if self.audio:
            self.audio.play(name, vol)

    def say(self, x, y, msg, col=(255, 255, 255), life=1.0, size=20):
        self.texts.append([x, y, msg, col, life, life, size])

    def burst(self, x, y, z, cols, n=10, spd=120, up=160, life=0.6, size=3, grav=420):
        for _ in range(n):
            a = random.uniform(0, math.tau)
            s = random.uniform(0.3, 1.0) * spd
            self.parts.append(Particle(x, y, z, math.cos(a) * s, math.sin(a) * s * 0.7,
                                       random.uniform(0.3, 1.0) * up, life * random.uniform(0.6, 1.2),
                                       random.choice(cols), size, grav))

    def solid(self, c, r):
        if c < 0 or r < 0 or c >= W or r >= H:
            return True
        return self.grid[r][c] in SOLID_H

    def solid_at(self, x, y):
        return self.solid(int(x // T), int(y // T))

    def los(self, x0, y0, x1, y1, step=10):
        d = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(d / step))
        for i in range(1, n):
            t = i / n
            if self.solid_at(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t):
                return False
        return True

    def clear_path(self, x0, y0, x1, y1, r):
        if not self.los(x0, y0, x1, y1):
            return False
        nx, ny = norm(y0 - y1, x1 - x0)
        return (self.los(x0 + nx * r, y0 + ny * r, x1 + nx * r, y1 + ny * r) and
                self.los(x0 - nx * r, y0 - ny * r, x1 - nx * r, y1 - ny * r))

    def field(self, tc, tr):
        key = (tc, tr)
        f = self.fields.get(key)
        if f is not None:
            return f
        INF = 1e9
        f = [[INF] * W for _ in range(H)]
        if 0 <= tc < W and 0 <= tr < H:
            f[tr][tc] = 0
            q = deque([(tc, tr)])
            while q:
                c, r = q.popleft()
                d0 = f[r][c]
                for dc, dr in DIRS8:
                    nc, nr = c + dc, r + dr
                    if self.solid(nc, nr):
                        continue
                    if dc and dr and (self.solid(c + dc, r) or self.solid(c, r + dr)):
                        continue
                    nd = d0 + (1.41 if dc and dr else 1)
                    if nd < f[nr][nc]:
                        f[nr][nc] = nd
                        q.append((nc, nr))
        self.fields[key] = f
        return f

    def nav_dir(self, x, y, tx, ty, r=8):
        if self.clear_path(x, y, tx, ty, r * 0.9):
            return norm(tx - x, ty - y)
        f = self.field(int(tx // T), int(ty // T))
        c, rr = int(x // T), int(y // T)
        if not (0 <= c < W and 0 <= rr < H):
            return norm(tx - x, ty - y)
        best = f[rr][c]
        bd = None
        for dc, dr in DIRS8:
            nc, nr = c + dc, rr + dr
            if self.solid(nc, nr):
                continue
            if dc and dr and (self.solid(c + dc, rr) or self.solid(c, rr + dr)):
                continue
            v = f[nr][nc]
            if v < best - 0.01:
                best = v
                bd = (nc, nr)
        if bd is None:
            # stuck on a tile edge: head to the middle of our own tile
            return norm(c * T + T / 2 - x, rr * T + T / 2 - y)
        return norm(bd[0] * T + T / 2 - x, bd[1] * T + T / 2 - y)

    def move(self, a, dx, dy):
        r = a.r
        if dx:
            a.x += dx
            self._collide(a, r, True, dx)
        if dy:
            a.y += dy
            self._collide(a, r, False, dy)

    def _collide(self, a, r, horiz, delta):
        """Only the leading edge is checked, so an actor that already overlaps a wall sideways
        can never get flung through it."""
        e = 0.01
        hit = False
        if horiz:
            r0, r1 = int((a.y - r + e) // T), int((a.y + r - e) // T)
            c = int((a.x + r - e) // T) if delta > 0 else int((a.x - r + e) // T)
            for rr in range(r0, r1 + 1):
                if self.solid(c, rr):
                    a.x = c * T - r if delta > 0 else (c + 1) * T + r
                    hit = True
                    break
        else:
            c0, c1 = int((a.x - r + e) // T), int((a.x + r - e) // T)
            rr = int((a.y + r - e) // T) if delta > 0 else int((a.y - r + e) // T)
            for c in range(c0, c1 + 1):
                if self.solid(c, rr):
                    a.y = rr * T - r if delta > 0 else (rr + 1) * T + r
                    hit = True
                    break
        a.x = min(max(a.x, T + r), (W - 1) * T - r)
        a.y = min(max(a.y, T + r), (H - 1) * T - r)
        return hit

    def depenetrate(self, a):
        """Push an actor out of any wall it was placed overlapping."""
        for _ in range(4):
            moved = False
            for rr in range(int((a.y - a.r) // T), int((a.y + a.r) // T) + 1):
                for c in range(int((a.x - a.r) // T), int((a.x + a.r) // T) + 1):
                    if not self.solid(c, rr):
                        continue
                    nx = min(max(a.x, c * T), c * T + T)
                    ny = min(max(a.y, rr * T), rr * T + T)
                    dx, dy = a.x - nx, a.y - ny
                    d = math.hypot(dx, dy)
                    if d >= a.r:
                        continue
                    if d < 1e-6:
                        a.x, a.y = (int(a.x // T) + 0.5) * T, (int(a.y // T) + 0.5) * T
                        continue
                    a.x += dx / d * (a.r - d + 0.1)
                    a.y += dy / d * (a.r - d + 0.1)
                    moved = True
            if not moved:
                break

    def hit_wall_moving(self, a, dx, dy):
        ox, oy = a.x, a.y
        self.move(a, dx, dy)
        return abs(a.x - (ox + dx)) > 0.5 or abs(a.y - (oy + dy)) > 0.5

    def free_spot(self, x, y, avoid_items=True):
        """Nearest open floor spot to (x, y) for dropping an item."""
        for rad in (0, 10, 18, 26, 34, 44):
            for k in range(8 if rad else 1):
                a = k * math.tau / 8
                px, py = x + math.cos(a) * rad, y + math.sin(a) * rad
                if self.solid_at(px, py) or self.solid_at(px + 6, py) or self.solid_at(px - 6, py) \
                        or self.solid_at(px, py + 5) or self.solid_at(px, py - 5):
                    continue
                if avoid_items and any(abs(it.x - px) < 10 and abs(it.y - py) < 10 for it in self.items):
                    continue
                return px, py
        return x, y

    def live_enemies(self):
        return [e for e in self.enemies if e.state not in ("ko", "dummy")]

    # ------------------------------------------------------------------ prerender
    def _render_floor(self):
        th = self.theme
        surf = pygame.Surface((W * T, H * T))
        rng = random.Random(self.n * 31)
        for r in range(H):
            for c in range(W):
                if self.theme_key == "kitchen":
                    col = th["floor"] if (c + r) % 2 == 0 else th["floor2"]
                else:
                    col = th["floor"] if (c * 7 + r * 3) % 5 else th["floor2"]
                col = gfx.shade(col, rng.uniform(0.94, 1.05))
                surf.fill(col, (c * T, r * T, T, T))
                for _ in range(5):
                    px, py = rng.randrange(0, T, 4), rng.randrange(0, T, 4)
                    surf.fill(gfx.shade(col, rng.choice((0.88, 0.92, 1.07))), (c * T + px, r * T + py, 4, 4))
                pygame.draw.line(surf, gfx.shade(col, 0.86), (c * T, r * T), (c * T + T, r * T))
                pygame.draw.line(surf, gfx.shade(col, 0.86), (c * T, r * T), (c * T, r * T + T))
        if self.theme_key == "garage":
            for c in range(2, W - 2, 3):
                for r in (2, 7, 11, 16):
                    if not self.solid(c, r):
                        pygame.draw.rect(surf, (210, 190, 70), (c * T + 2, r * T, 3, T))
        if self.theme_key == "alley":
            for _ in range(6):
                x, y = rng.randrange(T, (W - 1) * T), rng.randrange(T, (H - 1) * T)
                pygame.draw.ellipse(surf, (50, 56, 74), (x, y, rng.randint(20, 50), rng.randint(10, 22)))
        if self.theme_key == "roof":
            for _ in range(300):
                x, y = rng.randrange(0, W * T), rng.randrange(0, H * T)
                surf.fill((72, 74, 84), (x, y, 2, 2))
        if self.theme_key == "site":
            for _ in range(10):
                x, y = rng.randrange(T, (W - 1) * T), rng.randrange(T, (H - 1) * T)
                pygame.draw.ellipse(surf, (110, 84, 56), (x, y, rng.randint(30, 70), rng.randint(14, 30)))
        return surf

    def _block(self, s, x, ytop, w, d, h, col, topcol=None):
        topcol = topcol or gfx.shade(col, 1.2)
        pygame.draw.rect(s, gfx.shade(col, 0.78), (x, ytop + d, w, h))
        pygame.draw.rect(s, topcol, (x, ytop, w, d))
        pygame.draw.rect(s, gfx.shade(col, 0.45), (x, ytop, w, d + h), 1)

    def _render_walls(self):
        th = self.theme
        rows = []
        for r in range(H):
            s = pygame.Surface((W * T, T + MAXH), pygame.SRCALPHA)
            any_ = False
            for c in range(W):
                ch = self.grid[r][c]
                if ch not in SOLID_H:
                    continue
                any_ = True
                hh = SOLID_H[ch]
                x = c * T
                if ch == "#":
                    self._block(s, x, MAXH - hh, T, T, hh, th["wall"], th["wall_top"])
                    ty = MAXH - hh
                    wrng = random.Random(r * 977 + c)
                    for _ in range(4):
                        px, py = wrng.randrange(2, T - 6, 4), wrng.randrange(2, T - 6, 4)
                        s.fill(gfx.shade(th["wall_top"], wrng.choice((0.9, 0.94, 1.06))), (x + px, ty + py, 4, 4))
                    if r == 0 or self.grid[r - 1][c] not in SOLID_H:
                        pygame.draw.line(s, gfx.shade(th["wall_top"], 1.25), (x + 1, ty + 1), (x + T - 2, ty + 1))
                    fy = MAXH - hh + T
                    lc = gfx.shade(th["wall"], 0.62)
                    if self.theme_key == "alley":
                        for k in range(0, hh, 5):
                            pygame.draw.line(s, lc, (x, fy + k), (x + T, fy + k))
                            off = 8 if (k // 5) % 2 else 0
                            for bx in range(off, T, 16):
                                pygame.draw.line(s, lc, (x + bx, fy + k), (x + bx, fy + k + 5))
                    if self.theme_key == "kitchen":
                        pygame.draw.rect(s, (60, 130, 170), (x, fy + hh - 6, T, 3))
                elif ch == "D":
                    i = 2
                    self._block(s, x + (i if self.grid[r][c - 1] != "D" else 0), MAXH - hh + i,
                                T - (i if self.grid[r][c - 1] != "D" else 0) - (i if self.grid[r][c + 1] != "D" else 0),
                                T - i * 2, hh, (48, 112, 70), (40, 90, 58))
                elif ch == "c":
                    col = [(200, 50, 50), (60, 110, 200), (230, 230, 230), (40, 40, 46), (230, 190, 40)][(c // 2 + r) % 5]
                    left = self.grid[r][c - 1] != "c"
                    i0 = 3 if left else 0
                    i1 = 3 if self.grid[r][c + 1] != "c" else 0
                    self._block(s, x + i0, MAXH - hh + 4, T - i0 - i1, T - 8, hh, col)
                    self._block(s, x + (8 if left else 0), MAXH - hh - 7 + 6, T - (8 if left else 0) - (8 if i1 else 0),
                                T - 14, 7, (150, 200, 230))
                elif ch == "k":
                    self._block(s, x, MAXH - hh, T, T, hh, (150, 108, 76), (226, 226, 230))
                elif ch == "p":
                    self._block(s, x + 6, MAXH - hh + 6, T - 12, T - 12, hh, (170, 170, 176))
                    fy = MAXH - hh + T - 6
                    for k in range(0, 8, 4):
                        pygame.draw.rect(s, (230, 190, 40) if k % 8 == 0 else (30, 30, 30), (x + 6, fy + hh - 8 + k, T - 12, 4))
                elif ch == "f":
                    self._block(s, x + 3, MAXH - hh + 3, T - 6, T - 6, hh, (214, 220, 226))
                    pygame.draw.rect(s, (120, 126, 136), (x + T - 10, MAXH - hh + T - 3 + 4, 2, 10))
                elif ch == "l":
                    self._block(s, x + 3, MAXH - hh + 3, T - 6, T - 6, hh, (90, 110, 140))
                    for k in range(3):
                        pygame.draw.line(s, (60, 74, 96), (x + 8, MAXH - hh + T + 2 + k * 3), (x + T - 8, MAXH - hh + T + 2 + k * 3))
                elif ch == "a":
                    self._block(s, x, MAXH - hh, T, T, hh, (150, 156, 164))
                    if self.grid[r][c - 1] == "a" and r > 0 and self.grid[r - 1][c] == "a":
                        pygame.draw.circle(s, (90, 96, 104), (x, MAXH - hh), 11)
                        pygame.draw.circle(s, (60, 66, 74), (x, MAXH - hh), 11, 2)
                elif ch == "s":
                    col = {"alley": (120, 90, 60), "kitchen": (170, 120, 80)}.get(self.theme_key, (140, 140, 136))
                    self._block(s, x + 4, MAXH - hh + 4, T - 8, T - 8, hh, col)
            rows.append(s if any_ else None)
        return rows

    # ------------------------------------------------------------------ combat
    def hurt_enemy(self, e, dmg, ux, uy, knock, knockdown=False, stun=0.0, src="player", heavy=False):
        if e.state == "ko":
            return
        if e.kind == "dummy":
            e.flash = 0.12
            e.wobble = 6 * (1 if ux >= 0 else -1)
            self.say(e.x, e.y - 40, "WHAP!", (255, 230, 120), 0.6)
            return
        if e.armor > 0 and src != "env":
            if dmg <= 1:
                self.say(e.x, e.y - 60, "TINK", (200, 200, 210), 0.6)
                self.sfx("armor", 0.6)
                e.flash = 0.06
                return
            e.armor -= 2 if heavy else 1
            self.say(e.x, e.y - 60, "HAT CRACKED!" if e.armor > 0 else "HAT BROKE!", (242, 200, 46), 0.9)
            self.sfx("armor")
            e.flash = 0.1
            e.armor = max(0, e.armor)
            return
        if e.state == "wallstun":
            dmg *= 2
        e.hp -= dmg
        e.flash = 0.13
        e.hit_flash_hp = 1.2
        self.say(e.x + random.uniform(-6, 6), e.y - 34 * e.sc, str(dmg), (255, 236, 120) if dmg < 3 else (255, 140, 60), 0.7)
        if src == "player":
            e.aggro_t = 6.0
            self.stats["hits"] += 1
        res = 0.45 if e.tp.get("heavy") else 1.0
        e.kx += ux * knock * res
        e.ky += uy * knock * res
        if e.hp <= 0:
            e.state = "ko"
            e.st = 0.0
            e.fx = ux
            self.stats["kos"] += 1
            self.sfx("ko")
            self.burst(e.x, e.y, 18, [(255, 240, 120), (255, 255, 255)], 12, 140, 160)
            if e.held:
                self.drop_thing(e.held, e.x, e.y)
                e.held = None
            left = len(self.live_enemies()) + len(self.pending)
            if left and e.kind != "boss":
                self.say(e.x, e.y - 50, "KO!", (255, 255, 255), 0.9, 26)
            return
        if e.kind == "boss":
            if knockdown and heavy:
                e.state, e.st = "down", 1.2
            elif e.state in ("windup",) and dmg >= 3:
                e.state, e.st = "stagger", 0.25
            return
        if knockdown and not (e.tp.get("heavy") and not heavy):
            e.state, e.st = "down", 1.5
        elif stun > 0:
            e.state, e.st = "stunned", stun
        else:
            e.state, e.st = "stagger", 0.32

    def hurt_player(self, dmg, ux, uy, knock, src=None):
        p = self.player
        if p.iframes > 0 or p.roll_t > 0 or self.outcome:
            return False
        if p.armor > 0:
            p.armor -= 1
            p.iframes = 0.6
            p.flash = 0.1
            self.say(p.x, p.y - 40, "CLONK!" if p.armor else "HAT BROKE!", (242, 200, 46), 0.8)
            self.sfx("armor")
            p.kx += ux * knock * 0.5
            p.ky += uy * knock * 0.5
            return True
        p.hp -= dmg
        p.iframes = 0.9
        p.flash = 0.15
        p.kx += ux * knock
        p.ky += uy * knock
        self.stats["dmg_taken"] += dmg
        self.shake = max(self.shake, 7)
        self.hitstop = max(self.hitstop, 0.06)
        self.sfx("hurt")
        self.burst(p.x, p.y, 20, [(230, 50, 50), (160, 20, 30)], 8, 100, 120)
        if p.search_t > 0:
            p.search_t = 0
            self.say(p.x, p.y - 44, "Interrupted!", (255, 160, 160), 0.7, 18)
        if p.held and p.held.d["heavy"]:
            self.drop_thing(p.held, p.x + ux * 10, p.y + uy * 10)
            p.held = None
            self.say(p.x, p.y - 56, "Dropped it!", (255, 200, 200), 0.7, 18)
        return True

    def hurt_vip(self, v, dmg):
        if self.outcome or v.hp <= 0:
            return
        v.hp -= dmg
        v.flash = 0.12
        v.hurt_t = 0.25
        self.sfx("vhurt", 0.7)
        if random.random() < 0.5:
            self.burst(v.x, v.y, 18, [(230, 60, 60)], 4, 60, 100, 0.4)

    def drop_thing(self, th, x, y):
        x, y = self.free_spot(x, y)
        th.x, th.y = x, y
        th.z = 10.0
        th.vz = 80.0
        self.items.append(th)

    def explode(self, x, y):
        R = 82
        self.sfx("boom")
        self.shake = max(self.shake, 13)
        self.hitstop = max(self.hitstop, 0.07)
        self.burst(x, y, 10, [(255, 220, 90), (255, 140, 40), (230, 60, 30), (90, 90, 90)], 46, 260, 260, 0.8, 4)
        pygame.draw.circle(self.floor, (40, 36, 36), (int(x), int(y)), 26)
        for _ in range(8):
            pygame.draw.circle(self.floor, (52, 46, 44), (int(x + random.uniform(-30, 30)), int(y + random.uniform(-20, 20))), random.randint(4, 10))
        for e in self.live_enemies():
            d = math.hypot(e.x - x, e.y - y)
            if d < R + e.r:
                ux, uy = norm(e.x - x, e.y - y)
                self.hurt_enemy(e, 5 if d < 55 else 3, ux, uy, 340, True, src="env", heavy=True)
                if e.aggro_t <= 0:
                    e.aggro_t = 3
        p = self.player
        d = math.hypot(p.x - x, p.y - y)
        if d < R:
            ux, uy = norm(p.x - x, p.y - y)
            self.hurt_player(2, ux, uy, 320)
        for v in self.vips:
            if math.hypot(v.x - x, v.y - y) < R:
                self.hurt_vip(v, 6)
                self.say(v.x, v.y - 44, "OUCH!", (255, 120, 120), 0.8)
        for it in list(self.items):
            if it.kind == "barrel" and math.hypot(it.x - x, it.y - y) < R:
                self.items.remove(it)
                self.boomq.append([0.18, it.x, it.y])

    def splash(self, x, y):
        self.sfx("splash")
        col = random.choice([(60, 120, 220), (220, 60, 120), (80, 200, 90), (240, 200, 50)])
        for _ in range(9):
            pygame.draw.circle(self.floor, col, (int(x + random.uniform(-26, 26)), int(y + random.uniform(-16, 16))), random.randint(5, 12))
        self.burst(x, y, 12, [col, gfx.shade(col, 0.7)], 24, 160, 140, 0.6, 4)
        for e in self.live_enemies():
            if math.hypot(e.x - x, e.y - y) < 58 + e.r:
                if e.kind == "boss":
                    e.state, e.st = "stunned", 1.4
                else:
                    e.state, e.st = "stunned", 2.8
                e.paint = 2.8
                e.paint_col = col
                self.say(e.x, e.y - 44, "Can't see!", (255, 255, 255), 0.9, 18)

    # ------------------------------------------------------------------ player actions
    def interact_target(self):
        p = self.player
        best, bd = None, 30.0
        for it in self.items:
            if it.z > 4:
                continue
            d = math.hypot(it.x - p.x, it.y - p.y)
            if d < bd + (6 if it.d["heavy"] else 0):
                best, bd = ("item", it), d
        if best:
            return best
        c, r = int(p.x // T), int(p.y // T)
        for dc in (-1, 0, 1):
            for dr in (-1, 0, 1):
                key = (c + dc, r + dr)
                if self.static_loot.get(key):
                    tx = min(max(p.x, key[0] * T), key[0] * T + T)
                    ty = min(max(p.y, key[1] * T), key[1] * T + T)
                    if math.hypot(tx - p.x, ty - p.y) < p.r + 10:
                        return ("tile", key)
        return None

    def prompt(self):
        tgt = self.interact_target()
        if not tgt:
            return None
        kind, obj = tgt
        if kind == "tile":
            return "[E] Search " + TILE_NAMES[self.grid[obj[1]][obj[0]]]
        d = obj.d
        if obj.contents:
            return "[E] Search " + d["name"]
        if d["special"] == "food":
            return "[E] Eat Donut"
        if d["special"] == "armor":
            return "[E] Wear Hard Hat"
        if self.player.held:
            return "[E] Swap for " + d["name"]
        return "[E] Grab " + d["name"]

    def interact(self):
        p = self.player
        tgt = self.interact_target()
        if not tgt:
            return
        kind, obj = tgt
        if kind == "tile":
            p.search_obj = ("tile", obj)
            p.search_t = p.search_total = 0.6
            self.sfx("search")
            return
        it = obj
        d = it.d
        if d["special"] == "food":
            if p.hp < p.maxhp:
                p.hp += 1
                self.items.remove(it)
                self.say(p.x, p.y - 44, "+1 HP", (120, 255, 140), 0.9)
                self.sfx("eat")
            else:
                self.say(p.x, p.y - 44, "Not hungry", (220, 220, 220), 0.7, 18)
            return
        if d["special"] == "armor":
            if p.armor < 2:
                p.armor = 2
                self.items.remove(it)
                self.say(p.x, p.y - 44, "Hard hat on!", (242, 200, 46), 0.9)
                self.sfx("armor", 0.6)
            else:
                self.say(p.x, p.y - 44, "Already wearing one", (220, 220, 220), 0.7, 18)
            return
        if it.contents:
            p.search_obj = ("item", it)
            p.search_t = p.search_total = 0.45
            self.sfx("search")
            return
        self.items.remove(it)
        if p.held:
            self.drop_thing(p.held, p.x - math.cos(p.aim) * 8, p.y - math.sin(p.aim) * 8)
        p.held = it
        p.swing_t = 0
        self.sfx("pickup")

    def finish_search(self):
        p = self.player
        kind, obj = p.search_obj
        p.search_obj = None
        self.stats["searched"] += 1
        self.tflags["searched"] = True
        if kind == "item":
            it = obj
            found = it.contents or []
            it.contents = None
            sx, sy = it.x, it.y
        else:
            loot = self.static_loot.get(obj) or []
            found = [loot.pop()] if loot else []
            sx, sy = obj[0] * T + T / 2, obj[1] * T + T / 2
        if not found:
            self.say(p.x, p.y - 44, "Empty!", (200, 200, 200), 0.8)
            return
        for k in found:
            ax, ay = norm(p.x - sx, p.y - sy)
            th = Thing(k)
            self.drop_thing(th, sx + ax * 18 + random.uniform(-4, 4), sy + ay * 18 + random.uniform(-4, 4))
            th.vz = 150
            self.say(p.x, p.y - 44, "Found: " + th.d["name"] + "!", (140, 230, 255), 1.1, 20)
        self.sfx("pickup")

    def player_attack(self):
        p = self.player
        if p.held is None:
            d = ITEMS["fists"]
        else:
            d = p.held.d
            if d["special"] == "spray" and p.held.charges > 0:
                self.spray()
                return
            if d["melee"] is None:
                self.player_throw()
                return
        p.swing_dur = d["swing"]
        p.swing_t = d["swing"]
        p.swing_done = False
        p.swing_cd = d["swing"] + 0.06

    def spray(self):
        p = self.player
        p.held.charges -= 1
        p.swing_cd = 0.45
        self.sfx("spray")
        ca, sa = math.cos(p.aim), math.sin(p.aim)
        for _ in range(30):
            a = p.aim + random.uniform(-0.45, 0.45)
            s = random.uniform(160, 300)
            self.parts.append(Particle(p.x + ca * 10, p.y + sa * 10, 14, math.cos(a) * s, math.sin(a) * s, 10,
                                       random.uniform(0.3, 0.6), random.choice([(240, 240, 245), (210, 214, 220)]), 5, 0))
        n = 0
        for e in self.live_enemies():
            dx, dy = e.x - p.x, e.y - p.y
            if math.hypot(dx, dy) < 95 + e.r and ang_diff(math.atan2(dy, dx), p.aim) < 0.6:
                e.state, e.st = "stunned", 1.4 if e.kind == "boss" else 2.0
                e.aggro_t = 4
                n += 1
        if n:
            self.say(p.x, p.y - 44, "FWOOSH!", (220, 240, 255), 0.7)
        if p.held.charges <= 0:
            self.say(p.x, p.y - 60, "Empty! (still a club)", (220, 220, 220), 1.0, 18)

    def resolve_melee(self):
        p = self.player
        d = p.held.d if p.held else ITEMS["fists"]
        reach = d["reach"] + 8
        arc = math.radians(d["arc"])
        hits = []
        for e in self.enemies:
            if e.state == "ko":
                continue
            dx, dy = e.x - p.x, e.y - p.y
            dist = math.hypot(dx, dy) - e.r
            if dist <= reach and (dist < 4 or ang_diff(math.atan2(dy, dx), p.aim) <= arc):
                hits.append((dist, e))
        hits.sort(key=lambda h: h[0])
        hits = [e for _, e in hits[:3 if (d["heavy"] or d["arc"] >= 65) else 2]]
        for it in list(self.items):
            if it.kind == "barrel":
                dx, dy = it.x - p.x, it.y - p.y
                if math.hypot(dx, dy) < reach and ang_diff(math.atan2(dy, dx), p.aim) <= arc:
                    self.items.remove(it)
                    self.boomq.append([0.25, it.x, it.y])
                    self.say(it.x, it.y - 30, "uh oh", (255, 180, 80), 0.6, 18)
        ux, uy = math.cos(p.aim), math.sin(p.aim)
        if not hits:
            self.sfx("whoosh")
            return
        for e in hits:
            self.hurt_enemy(e, d["melee"], ux, uy, d["knock"], d["kd"], d["stun"], heavy=d["heavy"])
            if e.kind == "dummy" and p.held:
                self.tflags["melee_dummy"] = True
        self.sfx(d["hit"])
        self.hitstop = max(self.hitstop, 0.07 if d["heavy"] else 0.045)
        self.shake = max(self.shake, 4 if d["heavy"] else 2.5)
        p.focus = min(100, p.focus + 7)
        e0 = hits[0]
        self.burst(e0.x - ux * 6, e0.y - uy * 6, 20, [(255, 255, 255), (255, 230, 140)], 6, 120, 80, 0.3, 2)
        if p.held:
            p.held.dur -= 1
            if p.held.dur <= 0:
                self.break_held()

    def break_held(self):
        p = self.player
        d = p.held.d
        cols = [s[6] for s in d["shape"]]
        self.burst(p.x + math.cos(p.aim) * 16, p.y + math.sin(p.aim) * 12, 16, cols, 14, 140, 150, 0.6, 3)
        if d["glass"]:
            self.sfx("glass")
        else:
            self.sfx("crack")
        if d["breaks_to"]:
            p.held = Thing(d["breaks_to"])
            self.say(p.x, p.y - 48, d["name"] + " broke! Now: " + p.held.d["name"], (255, 210, 150), 1.1, 18)
        else:
            p.held = None
            self.say(p.x, p.y - 48, d["name"] + " broke!", (255, 180, 150), 1.0, 20)

    def player_throw(self):
        p = self.player
        th = p.held
        if th is None:
            return
        d = th.d
        p.held = None
        spd = 320 if d["heavy"] else 480
        rng = 230 if d["heavy"] else 330
        ca, sa = math.cos(p.aim), math.sin(p.aim)
        sx, sy = p.x + ca * 10, p.y + sa * 10
        if self.solid_at(sx, sy):
            sx, sy = p.x, p.y
        self.projs.append(Proj(th, sx, sy, ca * spd, sa * spd, rng / spd, "player", 30 if d["heavy"] else 18))
        p.swing_cd = 0.25
        self.stats["thrown"] += 1
        self.sfx("whoosh", 1.0)

    def throw_from_enemy(self, e, kind, tx, ty):
        th = Thing(kind)
        dx, dy = norm(tx - e.x, ty - e.y)
        d = th.d
        spd = 300 if d["heavy"] else 340
        dist = min(330, math.hypot(tx - e.x, ty - e.y) + 40)
        self.projs.append(Proj(th, e.x + dx * 12, e.y + dy * 12, dx * spd, dy * spd, dist / spd, "enemy", 22))
        self.sfx("whoosh", 0.8)

    # ------------------------------------------------------------------ update
    def update(self, dt, inp):
        dt = min(dt, 1 / 20)
        if self.banner_t > 0:
            self.banner_t -= dt
        if self.outcome:
            self.end_t += dt
            dt *= 0.35 if self.end_t < 1.0 else 1.0
            self._update_fx(dt)
            for e in self.enemies:
                e.kx *= 0.9
                e.ky *= 0.9
                self.move(e, e.kx * dt, e.ky * dt)
            return
        self.shake = max(0.0, self.shake - dt * 30)
        if self.hitstop > 0:
            self.hitstop -= dt
            return
        p = self.player
        want = inp.focus and p.focus > 0
        if want and not self.focus_on:
            self.sfx("roll", 0.5)
        self.focus_on = want
        if want:
            p.focus = max(0.0, p.focus - 42 * dt)
            self.tflags["focus"] += dt
        else:
            p.focus = min(100.0, p.focus + 3 * dt)
        ts = 0.35 if want else 1.0
        wdt = dt * ts
        pdt = dt * (0.7 if want else 1.0)
        self.t += wdt
        if self.active:
            self.time_left -= wdt
            sec = int(self.time_left)
            if sec < 10 and sec != self.last_tick and self.time_left > 0:
                self.last_tick = sec
                self.sfx("tick")
        self.update_player(pdt, inp)
        for e in self.enemies:
            self.update_enemy(e, wdt)
        for v in self.vips:
            self.update_vip(v, wdt)
        self.update_projs(wdt)
        self.update_traps(wdt)
        for b in list(self.boomq):
            b[0] -= wdt
            if b[0] <= 0:
                self.boomq.remove(b)
                self.explode(b[1], b[2])
        if self.active:
            while self.pending and self.pending[0][0] <= self.t:
                _, en = self.pending.pop(0)
                self.enemies.append(en)
                en.aggro_t = 0
                self.burst(en.x, en.y, 4, [(200, 200, 200)], 10, 80, 60)
                self.say(en.x, en.y - 40, "!", (255, 80, 80), 1.0, 30)
                self.banner, self.banner_t = "REINFORCEMENTS!", 2.0
                self.sfx("alert")
        for it in self.items:
            if it.z > 0 or it.vz:
                it.vz -= 600 * wdt
                it.z += it.vz * wdt
                if it.z <= 0:
                    it.z = 0
                    it.vz = 0
        self._update_fx(wdt)
        if self.tutorial:
            self.update_tutorial(dt)
        self.check_end()

    def _update_fx(self, dt):
        for pt in self.parts:
            pt.life -= dt
            pt.x += pt.vx * dt
            pt.y += pt.vy * dt
            pt.vz -= pt.grav * dt
            pt.z += pt.vz * dt
            if pt.z < 0:
                pt.z = 0
                pt.vz *= -0.3
                pt.vx *= 0.6
                pt.vy *= 0.6
        self.parts = [pt for pt in self.parts if pt.life > 0]
        if len(self.parts) > 700:
            self.parts = self.parts[-700:]
        for tx in self.texts:
            tx[4] -= dt
            tx[1] -= 26 * dt
        self.texts = [tx for tx in self.texts if tx[4] > 0]
        for rg in self.rings:
            rg[3] -= dt
        self.rings = [rg for rg in self.rings if rg[3] > 0]

    def update_player(self, dt, inp):
        p = self.player
        p.iframes -= dt
        p.roll_cd -= dt
        p.swing_cd -= dt
        p.flash -= dt
        if inp.ax or inp.ay:
            p.aim = math.atan2(inp.ay, inp.ax)
        p.fx, p.fy = math.cos(p.aim), math.sin(p.aim)
        mvx, mvy = norm(inp.mx, inp.my)
        # knockback
        p.kx *= 0.0001 ** dt
        p.ky *= 0.0001 ** dt
        self.move(p, p.kx * dt, p.ky * dt)
        if p.roll_t > 0:
            p.roll_t -= dt
            p.phase += dt * 22
            self.move(p, p.rdx * 360 * dt, p.rdy * 360 * dt)
            return
        if inp.roll and p.roll_cd <= 0:
            if mvx or mvy:
                p.rdx, p.rdy = mvx, mvy
            else:
                p.rdx, p.rdy = p.fx, p.fy
            p.roll_t = 0.28
            p.roll_cd = 0.7
            p.search_t = 0
            p.swing_t = 0
            self.tflags["rolled"] = True
            self.sfx("roll")
            return
        if p.search_t > 0:
            if mvx or mvy:
                p.search_t = 0
                p.search_obj = None
            else:
                p.search_t -= dt
                p.phase += dt * 10
                if p.search_t <= 0:
                    self.finish_search()
                return
        heavy = p.held is not None and p.held.d["heavy"]
        spd = 158 * (0.74 if heavy else 1.0) * (0.55 if p.swing_t > 0 else 1.0)
        if mvx or mvy:
            ox, oy = p.x, p.y
            self.move(p, mvx * spd * dt, mvy * spd * dt)
            self.tflags["moved"] += math.hypot(p.x - ox, p.y - oy)
            p.phase += dt * 13
            p.moving = True
        else:
            p.moving = False
        if p.swing_t > 0:
            p.swing_t -= dt
            if not p.swing_done and p.swing_t <= p.swing_dur * 0.6:
                p.swing_done = True
                self.resolve_melee()
        if inp.attack and p.swing_t <= 0 and p.swing_cd <= 0:
            self.player_attack()
        elif inp.throw and p.held and p.swing_t <= 0 and p.swing_cd <= 0:
            self.player_throw()
        if inp.use:
            self.interact()
        if inp.drop and p.held:
            self.drop_thing(p.held, p.x + p.fx * 12, p.y + p.fy * 12)
            p.held = None

    # ------------------------------------------------------------------ enemies
    def enemy_target(self, e):
        p = self.player
        alive_v = [v for v in self.vips if v.hp > 0]
        if e.aggro_t > 0 or not alive_v:
            return p
        if e.kind == "scav" and e.held:
            return p
        if e.kind == "thrower" and e.ammo > 0:
            return p
        if e.pref_player:
            return p
        return min(alive_v, key=lambda v: math.hypot(v.x - e.x, v.y - e.y))

    def steer(self, e, tx, ty, dt, speed_mul=1.0, stop=0.0):
        e.nav_t -= dt
        if e.nav_t <= 0:
            e.nav_t = random.uniform(0.1, 0.16)
            e.nav = self.nav_dir(e.x, e.y, tx, ty, e.r)
        dx, dy = e.nav
        # separation from other enemies
        sx = sy = 0.0
        for o in self.enemies + [self.player] + self.vips:
            if o is e or o.state in ("ko", "dummy"):
                continue
            ddx, ddy = e.x - o.x, e.y - o.y
            dd = ddx * ddx + ddy * ddy
            lim = (e.r + o.r + 6) ** 2
            if 0.01 < dd < lim:
                k = 1 - dd / lim
                inv = 1 / math.sqrt(dd)
                sx += ddx * inv * k
                sy += ddy * inv * k
        mx, my = norm(dx + sx * 1.2, dy + sy * 1.2)
        sp = e.speed * speed_mul * (0.6 if e.paint > 0 else 1.0)
        if math.hypot(tx - e.x, ty - e.y) > stop:
            self.move(e, mx * sp * dt, my * sp * dt)
            e.moving = True
            e.phase += dt * 12 * (e.speed / 90)
            e.fx, e.fy = norm(dx, dy) if (dx or dy) else (e.fx, e.fy)
        else:
            e.moving = False

    def face(self, e, tx, ty):
        fx, fy = norm(tx - e.x, ty - e.y)
        if fx or fy:
            e.fx, e.fy = fx, fy

    def update_enemy(self, e, dt):
        e.flash -= dt
        e.cd -= dt
        e.aggro_t -= dt
        e.special_cd -= dt
        e.charge_cd -= dt
        e.hit_flash_hp -= dt
        e.paint -= dt
        e.wobble *= 0.001 ** dt
        damp = 0.002 ** dt
        e.kx *= damp
        e.ky *= damp
        if abs(e.kx) + abs(e.ky) > 1:
            self.move(e, e.kx * dt, e.ky * dt)
        if e.state in ("ko", "dummy"):
            e.st += dt
            return
        if e.state == "dormant":
            e.phase += dt * 6
            v = self.vips[0]
            self.face(e, v.x, v.y)
            if random.random() < dt * 0.8:
                v.hurt_t = 0.25
                self.sfx("punch", 0.25)
            return
        if e.state in ("down", "stunned", "stagger", "wallstun"):
            e.st -= dt
            e.moving = False
            if e.st <= 0:
                e.state = "move"
                e.cd = max(e.cd, 0.3)
            return
        tgt = self.enemy_target(e)
        if e.state == "windup":
            e.st -= dt
            tg = e.strike_tgt or tgt
            self.face(e, tg.x, tg.y)
            if e.st <= 0:
                self.enemy_strike(e, tg)
                e.state, e.st = "recover", e.tp["recover"]
            return
        if e.state == "recover":
            e.st -= dt
            if e.st <= 0:
                e.state = "move"
                e.cd = e.tp["cd"] * random.uniform(0.8, 1.3)
            return
        if e.kind == "boss" and self.boss_logic(e, tgt, dt):
            return
        if e.state == "throwwind":
            e.st -= dt
            p = self.player
            self.face(e, p.x, p.y)
            if e.st <= 0:
                lead = 0.25
                self.throw_from_enemy(e, e.throw_with, p.x + p.kx * 0.0, p.y)
                e.state, e.st = "recover", 0.45
            return
        # scavengers grab weapons off the floor
        if e.kind in ("scav", "thrower") and (not e.held if e.kind == "scav" else e.ammo == 0):
            want = None
            bd = 230.0 if e.kind == "scav" else 160.0
            for it in self.items:
                if it.contents or it.z > 2:
                    continue
                if e.kind == "thrower" and it.kind not in ("bottle", "brick", "broken_bottle"):
                    continue
                if e.kind == "scav" and (it.d["special"] in ("food", "armor", "trap") or it.kind == "barrel"):
                    continue
                d = math.hypot(it.x - e.x, it.y - e.y)
                if d < bd:
                    want, bd = it, d
            if want is not None:
                if bd < e.r + 8:
                    self.items.remove(want)
                    if e.kind == "scav":
                        e.held = want
                        self.say(e.x, e.y - 40, "Mine!", (220, 160, 255), 0.8, 18)
                    else:
                        e.ammo += 1
                    return
                self.steer(e, want.x, want.y, dt)
                return
        # throwers keep their distance and lob bottles at you
        if e.kind == "thrower" and e.ammo > 0:
            p = self.player
            d = math.hypot(p.x - e.x, p.y - e.y)
            if d < 290 and e.cd <= 0 and self.los(e.x, e.y, p.x, p.y):
                e.state, e.st = "throwwind", 0.5
                e.throw_with = "bottle"
                e.ammo -= 1
                e.cd = 1.4
                return
            if d < 120:
                ax, ay = norm(e.x - p.x, e.y - p.y)
                self.steer(e, e.x + ax * 60, e.y + ay * 60, dt, 0.9)
            elif d > 240:
                self.steer(e, p.x, p.y, dt)
            else:
                e.moving = False
                self.face(e, p.x, p.y)
            return
        # scavengers throw heavy loot at you
        if e.kind == "scav" and e.held and e.held.d["heavy"]:
            p = self.player
            d = math.hypot(p.x - e.x, p.y - e.y)
            if 50 < d < 220 and e.cd <= 0 and self.los(e.x, e.y, p.x, p.y):
                th = e.held
                e.held = None
                dx, dy = norm(p.x - e.x, p.y - e.y)
                self.projs.append(Proj(th, e.x + dx * 12, e.y + dy * 12, dx * 300, dy * 300, (d + 30) / 300, "enemy", 30))
                e.state, e.st = "recover", 0.6
                self.sfx("whoosh")
                return
        dist = math.hypot(tgt.x - e.x, tgt.y - e.y) - tgt.r - e.r
        if dist <= e.reach and e.cd <= 0:
            e.state, e.st = "windup", e.tp["windup"] * (0.85 if tgt is self.player else 1.0)
            e.strike_tgt = tgt
            return
        if dist > e.reach * 0.6:
            self.steer(e, tgt.x, tgt.y, dt)
        else:
            e.moving = False
            self.face(e, tgt.x, tgt.y)

    def enemy_strike(self, e, tgt):
        dist = math.hypot(tgt.x - e.x, tgt.y - e.y) - tgt.r - e.r
        ux, uy = norm(tgt.x - e.x, tgt.y - e.y)
        if dist > e.reach + 10:
            self.sfx("whoosh", 0.5)
            return
        bonus = 0
        if e.held:
            bonus = 1 if (e.held.d["melee"] or 0) >= 3 else 0
        if tgt is self.player:
            if self.hurt_player(e.dmg + bonus, ux, uy, 200 if e.tp.get("heavy") else 140):
                self.sfx(e.held.d["hit"] if e.held else "punch")
        else:
            self.hurt_vip(tgt, e.vdmg + bonus)
            self.sfx("punch", 0.5)
        if e.held:
            e.held.dur -= 1
            if e.held.dur <= 0:
                cols = [s[6] for s in e.held.d["shape"]]
                self.burst(e.x, e.y, 16, cols, 8, 100, 100)
                if e.held.d["breaks_to"]:
                    e.held = Thing(e.held.d["breaks_to"])
                else:
                    e.held = None

    def boss_logic(self, e, tgt, dt):
        p = self.player
        dp = math.hypot(p.x - e.x, p.y - e.y)
        if e.state == "slamwind":
            e.st -= dt
            if e.st <= 0:
                R = 88
                self.sfx("thud")
                self.sfx("boom", 0.4)
                self.shake = max(self.shake, 10)
                self.burst(e.x, e.y, 2, [(160, 150, 140), (120, 110, 100)], 30, 220, 120, 0.6, 4)
                if math.hypot(p.x - e.x, p.y - e.y) < R + p.r:
                    ux, uy = norm(p.x - e.x, p.y - e.y)
                    self.hurt_player(2, ux, uy, 380)
                for v in self.vips:
                    if math.hypot(v.x - e.x, v.y - e.y) < R + v.r:
                        self.hurt_vip(v, 4)
                for o in self.live_enemies():
                    if o is not e and math.hypot(o.x - e.x, o.y - e.y) < R + o.r:
                        ux, uy = norm(o.x - e.x, o.y - e.y)
                        self.hurt_enemy(o, 3, ux, uy, 300, True, src="env", heavy=True)
                e.state, e.st = "recover", 0.9
            return True
        if e.state == "chargewind":
            e.st -= dt
            self.face(e, p.x, p.y)
            e.cdir = (e.fx, e.fy)
            if e.st <= 0:
                e.state, e.st = "charge", 1.3
            return True
        if e.state == "charge":
            e.st -= dt
            e.phase += dt * 24
            e.moving = True
            dx, dy = e.cdir
            if self.hit_wall_moving(e, dx * 350 * dt, dy * 350 * dt):
                e.state, e.st = "wallstun", 2.4
                self.sfx("thud")
                self.sfx("clang")
                self.shake = max(self.shake, 12)
                self.say(e.x, e.y - 70, "DAZED! (double damage)", (255, 230, 120), 1.6, 22)
                self.burst(e.x + dx * 14, e.y + dy * 10, 20, [(200, 200, 200), (150, 150, 150)], 18, 140, 140)
                return True
            if math.hypot(p.x - e.x, p.y - e.y) < e.r + p.r + 6:
                self.hurt_player(2, dx, dy, 420)
            for o in self.live_enemies():
                if o is not e and math.hypot(o.x - e.x, o.y - e.y) < e.r + o.r + 4:
                    self.hurt_enemy(o, 3, dx, dy, 360, True, src="env", heavy=True)
            if e.st <= 0:
                e.state, e.st = "recover", 0.6
            return True
        if "summon" in e.moves:
            e.summon_t -= dt
            if e.summon_t <= 0 and len(self.live_enemies()) < 5:
                e.summon_t = 20
                for _ in range(2):
                    for _try in range(40):
                        c, r = random.choice((1, W - 2)), random.randint(1, H - 2)
                        if not self.solid(c, r):
                            break
                    en = Enemy(random.choice(("thug", "runner")), c * T + T / 2, r * T + T / 2)
                    self.pending.insert(0, (self.t - 1, en))
                    self.total_enemies += 1
                self.say(e.x, e.y - 80, "GET HIM, BOYS!", (255, 120, 120), 1.4, 24)
        if "slam" in e.moves and e.special_cd <= 0 and dp < 92:
            e.state, e.st = "slamwind", 0.9
            e.special_cd = 4.5
            self.rings.append([e.x, e.y, 88, 0.9, 0.9])
            return True
        if "charge" in e.moves and e.charge_cd <= 0 and 110 < dp < 340 and self.clear_path(e.x, e.y, p.x, p.y, e.r * 0.8) \
                and (tgt is p or random.random() < dt * 0.5):
            e.state, e.st = "chargewind", 0.7
            e.charge_cd = 5.5
            self.say(e.x, e.y - 70, "!!", (255, 80, 80), 0.7, 30)
            return True
        if "throw" in e.moves and e.special_cd <= 0 and 120 < dp < 320 and self.los(e.x, e.y, p.x, p.y):
            e.state, e.st = "throwwind", 0.55
            e.throw_with = e.throw_kind
            e.special_cd = 3.6 if "summon" in e.moves else 2.8
            return True
        return False

    def update_vip(self, v, dt):
        v.flash -= dt
        v.hurt_t -= dt
        v.kx *= 0.01 ** dt
        v.ky *= 0.01 ** dt
        if v.hp <= 0:
            return
        if self.panic and self.active:
            near = [e for e in self.live_enemies() if math.hypot(e.x - v.x, e.y - v.y) < 75]
            if near and v.hurt_t < 0:
                e = min(near, key=lambda o: math.hypot(o.x - v.x, o.y - v.y))
                ax, ay = norm(v.x - e.x, v.y - e.y)
                tx, ty = v.x + ax * 80, v.y + ay * 80
                d = self.nav_dir(v.x, v.y, tx, ty, v.r)
                self.move(v, d[0] * 70 * dt, d[1] * 70 * dt)
                v.state = "run"
                v.phase += dt * 14
                v.fx, v.fy = ax, ay
                return
        v.state = "cower"

    # ------------------------------------------------------------------ projectiles
    def update_projs(self, dt):
        for pr in list(self.projs):
            pr.t += dt
            pr.spin += dt * 14
            nx, ny = pr.x + pr.vx * dt, pr.y + pr.vy * dt
            if self.solid_at(nx, ny):
                ux, uy = norm(pr.vx, pr.vy)
                self.projs.remove(pr)
                self.proj_land(pr, bool(pr.hits), pr.x - ux * 4, pr.y - uy * 4)
                continue
            pr.x, pr.y = nx, ny
            k = min(1.0, pr.t / pr.life)
            pr.z = pr.z0 * (1 - k) + math.sin(math.pi * k) * 14
            if pr.owner == "player":
                tgts = [e for e in self.enemies if e.state != "ko"] + [v for v in self.vips if v.hp > 0]
            else:
                tgts = [self.player]
            done = False
            for tg in tgts:
                if tg in pr.hits:
                    continue
                if math.hypot(tg.x - pr.x, tg.y - pr.y) <= tg.r + 8:
                    pr.hits.add(tg)
                    self.proj_hit(pr, tg)
                    sp = pr.thing.d["special"]
                    if sp == "pierce" and len(pr.hits) < 3:
                        continue
                    self.projs.remove(pr)
                    self.proj_land(pr, True, pr.x, pr.y)
                    done = True
                    break
            if not done and pr.t >= pr.life:
                self.projs.remove(pr)
                self.proj_land(pr, bool(pr.hits), pr.x, pr.y)

    def proj_hit(self, pr, tg):
        d = pr.thing.d
        ux, uy = norm(pr.vx, pr.vy)
        if d["special"] in ("explode", "splash", "trap"):
            return
        if tg is self.player:
            if self.hurt_player(2 if d["heavy"] else 1, ux, uy, 180):
                self.sfx(d["hit"])
            return
        if isinstance(tg, VIP):
            dmg = max(1, d["throw"] // 2) * 2
            self.hurt_vip(tg, dmg)
            self.stats["ff"] += 1
            self.say(tg.x, tg.y - 44, "OOPS! Wrong guy!", (255, 140, 140), 1.0, 20)
            self.sfx(d["hit"])
            return
        if tg.kind == "dummy":
            self.tflags["throw_dummy"] = True
        self.hurt_enemy(tg, d["throw"], ux, uy, d["knock"] * 1.2 + 80, d["heavy"] or d["kd"], d["stun"] + 0.3,
                        heavy=d["heavy"])
        self.sfx(d["hit"])
        self.hitstop = max(self.hitstop, 0.05)
        self.shake = max(self.shake, 5 if d["heavy"] else 3)
        self.player.focus = min(100, self.player.focus + 8)

    def proj_land(self, pr, hit, x, y):
        th = pr.thing
        d = th.d
        sp = d["special"]
        if sp == "explode":
            self.explode(x, y)
            return
        if sp == "splash":
            self.splash(x, y)
            return
        if sp == "trap":
            self.traps.append([x, y, 0.0])
            return
        if d["glass"]:
            self.sfx("glass", 0.8)
            self.burst(x, y, 6, [(130, 205, 140), (64, 150, 78), (220, 255, 230)], 14, 110, 90, 0.5, 2)
            for _ in range(5):
                pygame.draw.rect(self.floor, (110, 180, 120), (int(x + random.uniform(-12, 12)), int(y + random.uniform(-8, 8)), 2, 2))
            return
        if not hit:
            self.sfx("thud", 0.5)
        if hit:
            th.dur -= 1
        if th.contents:
            for k in th.contents:
                t2 = Thing(k)
                self.drop_thing(t2, x + random.uniform(-14, 14), y + random.uniform(-10, 10))
                t2.vz = 140
            self.say(x, y - 30, "Stuff spilled out!", (140, 230, 255), 0.9, 18)
            th.contents = None
        if th.dur <= 0:
            cols = [s[6] for s in d["shape"]]
            self.burst(x, y, 8, cols, 12, 120, 120, 0.6, 3)
            self.sfx("crack", 0.7)
            if d["breaks_to"]:
                self.drop_thing(Thing(d["breaks_to"]), x, y)
            return
        self.drop_thing(th, x, y)

    def update_traps(self, dt):
        for tr in list(self.traps):
            tr[2] += dt
            for e in self.live_enemies():
                if math.hypot(e.x - tr[0], e.y - tr[1]) < e.r + 7 and e.state not in ("down",):
                    e.state, e.st = "down", 1.8
                    e.kx += e.fx * 120
                    e.ky += e.fy * 120
                    self.say(e.x, e.y - 40, "SLIP!", (255, 240, 120), 0.9)
                    self.sfx("slip")
                    self.traps.remove(tr)
                    break

    # ------------------------------------------------------------------ tutorial + end
    TUT = [
        "Move with W A S D (or the arrow keys).",
        "Walk to the BOTTLE and press E to grab it.",
        "LEFT CLICK to swing it. Smack the punching bag!",
        "Things break! Stand by the TRASH CAN and press E to search it.",
        "A pipe! Press E to grab it. Pipes last a long time.",
        "RIGHT CLICK throws what you're holding. Throw the pipe at the bag!",
        "Press SPACE to dodge-roll. You can't be hit mid-roll.",
        "Hold SHIFT to THINK FAST - time slows down for a moment.",
        "Dave is getting jumped! Grab whatever you can and SAVE HIM!",
    ]

    def tutorial_done(self, step):
        f = self.tflags
        p = self.player
        return [
            lambda: f["moved"] > 90,
            lambda: p.held is not None and p.held.kind in ("bottle", "broken_bottle"),
            lambda: f.get("melee_dummy"),
            lambda: f.get("searched"),
            lambda: p.held is not None and p.held.kind == "pipe",
            lambda: f.get("throw_dummy"),
            lambda: f.get("rolled"),
            lambda: f["focus"] > 0.5,
            lambda: False,
        ][step]()

    def update_tutorial(self, dt):
        if self.tstep >= len(self.TUT) - 1:
            return
        if self.tutorial_done(self.tstep):
            self.tstep += 1
            self.tmsg_t = 0.0
            self.sfx("select")
            if self.tstep == len(self.TUT) - 1:
                self.active = True
                for e in self.enemies:
                    if e.state == "dormant":
                        e.state = "move"
                        e.cd = 1.0
                self.banner, self.banner_t = "THINK FAST!", 2.2
                self.sfx("start")
        self.tmsg_t += dt

    def tut_text(self):
        if not self.tutorial:
            return None
        return self.TUT[min(self.tstep, len(self.TUT) - 1)]

    def check_end(self):
        if self.outcome:
            return
        p = self.player
        if p.hp <= 0:
            self.lose("You got knocked out!")
            return
        for v in self.vips:
            if v.hp <= 0:
                self.lose(v.name + " got knocked out!")
                return
        if self.active and self.time_left <= 0:
            self.time_left = 0
            self.lose("Out of time!")
            return
        if self.active and not self.pending and not self.live_enemies():
            self.outcome = "win"
            self.reason = "Everybody's down!"
            self.sfx("win")
            self.banner, self.banner_t = None, 0

    def lose(self, why):
        self.outcome = "lose"
        self.reason = why
        self.sfx("lose")

    def stars(self):
        if self.outcome != "win":
            return 0
        s = 1
        if all(v.hp >= v.maxhp * 0.5 for v in self.vips):
            s += 1
        if self.time_left >= self.time_total * 0.4:
            s += 1
        return s

    # ------------------------------------------------------------------ drawing
    def draw(self, surf, fx_overlay=True):
        sx = sy = 0
        if self.shake > 0:
            sx = random.uniform(-self.shake, self.shake) * 0.5
            sy = random.uniform(-self.shake, self.shake) * 0.5
        ox, oy = int(sx), int(sy) + OY
        surf.fill(self.theme["bg"])
        surf.blit(self.floor, (ox, oy))
        t = self.t
        # floor layer: traps, rings, shadows
        for tr in self.traps:
            gfx.shape(surf, ITEMS["banana"]["shape"], tr[0] + ox, tr[1] + oy)
        for rg in self.rings:
            k = 1 - rg[3] / rg[4]
            col = (255, 60, 60) if int(t * 12) % 2 else (255, 160, 60)
            pygame.draw.circle(surf, col, (int(rg[0] + ox), int(rg[1] + oy)), int(rg[2]), 2)
            pygame.draw.circle(surf, (255, 80, 60), (int(rg[0] + ox), int(rg[1] + oy)), max(2, int(rg[2] * k)), 1)
        actors = [self.player] + self.vips + self.enemies
        for a in actors:
            if a.state == "ko":
                continue
            gfx.shadow(surf, a.x + ox, a.y + oy + 1, int(10 * a.sc), int(5 * a.sc))
        for it in self.items:
            gfx.shadow(surf, it.x + ox, it.y + oy + 2, 9, 4, 60)
        for pr in self.projs:
            gfx.shadow(surf, pr.x + ox, pr.y + oy + 2, 6, 3, 60)
        # sorted world
        dl = []
        for r in range(H):
            if self.rows[r] is not None:
                dl.append(((r + 1) * T - 0.5, 0, r))
        for it in self.items:
            dl.append((it.y, 1, it))
        for a in actors:
            dl.append((a.y - (30 if a.state == "ko" else 0), 2, a))
        for pr in self.projs:
            dl.append((pr.y, 3, pr))
        dl.sort(key=lambda d: (d[0], d[1]))
        near = self.interact_target() if not self.outcome else None
        near_obj = near[1] if near and near[0] == "item" else None
        for _, kind, obj in dl:
            if kind == 0:
                surf.blit(self.rows[obj], (ox, obj * T - MAXH + oy))
            elif kind == 1:
                bob = 0
                gfx.shape(surf, obj.d["shape"], obj.x + ox, obj.y + oy, obj.z + bob, flash=False, sc=ISC)
                if obj is near_obj and int(t * 6) % 2 == 0:
                    pygame.draw.rect(surf, (255, 255, 255), (int(obj.x + ox - 10), int(obj.y + oy - 30 - obj.z), 20, 2))
                if obj.contents and obj is not near_obj:
                    gfx.text(surf, "?", obj.x + ox, obj.y + oy - 38, 18, (140, 230, 255), "center")
            elif kind == 2:
                self.draw_actor(surf, obj, ox, oy)
            else:
                pr = obj
                gfx.shape(surf, pr.thing.d["shape"], pr.x + ox, pr.y + oy, pr.z, sc=ISC)
        # searchable static hints
        if near and near[0] == "tile":
            c, r = near[1]
            gfx.text(surf, "?", c * T + T / 2 + ox, r * T + oy - 26, 20, (140, 230, 255), "center")
        # particles
        for pt in self.parts:
            k = pt.life / pt.max
            s = max(1, int(pt.size * (0.5 + 0.5 * k)))
            surf.fill(pt.col, (int(pt.x + ox - s / 2), int(pt.y + oy - pt.z - s / 2), s, s))
        if self.dark:
            self.draw_dark(surf, ox, oy)
        for tx in self.texts:
            gfx.text(surf, tx[2], tx[0] + ox, tx[1] + oy, tx[6], tx[3], "center")
        # interaction prompt
        if not self.outcome and self.player.search_t <= 0:
            pmt = self.prompt()
            if pmt:
                p = self.player
                gfx.text(surf, pmt, p.x + ox, p.y + oy + 16, 18, (255, 255, 255), "midtop")
        if fx_overlay and self.focus_on:
            ov = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            ov.fill((40, 90, 200, 46))
            surf.blit(ov, (0, 0))
            pygame.draw.rect(surf, (120, 190, 255), (0, 0, SCREEN_W, SCREEN_H), 4)

    def draw_dark(self, surf, ox, oy):
        if self.light is None:
            R = 150
            img = pygame.Surface((R * 2, R * 2), pygame.SRCALPHA)
            for i in range(R, 0, -3):
                a = int(225 * (1 - (1 - i / R) ** 1.6)) if i < R else 225
                pygame.draw.circle(img, (0, 0, 0, 225 - a), (R, R), i)
            self.light = img
            sm = pygame.transform.smoothscale(img, (R, R))
            self.light_small = sm
        dark = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        dark.fill((4, 4, 14, 212))
        p = self.player
        L = self.light
        dark.blit(L, (int(p.x + ox - L.get_width() / 2), int(p.y + oy - 14 - L.get_height() / 2)), special_flags=pygame.BLEND_RGBA_SUB)
        for v in self.vips:
            Ls = self.light_small
            dark.blit(Ls, (int(v.x + ox - Ls.get_width() / 2), int(v.y + oy - 14 - Ls.get_height() / 2)), special_flags=pygame.BLEND_RGBA_SUB)
        for pr in self.projs:
            Ls = self.light_small
            dark.blit(Ls, (int(pr.x + ox - Ls.get_width() / 2), int(pr.y + oy - Ls.get_height() / 2)), special_flags=pygame.BLEND_RGBA_SUB)
        surf.blit(dark, (0, 0))

    def draw_actor(self, surf, a, ox, oy):
        x, y = a.x + ox, a.y + oy
        t = self.t
        if isinstance(a, Player):
            p = a
            flash = p.flash > 0
            if p.iframes > 0 and not flash and int(t * 20) % 2 == 0 and p.roll_t <= 0:
                return
            pose = "roll" if p.roll_t > 0 else "stand"
            arm = 0.0
            if p.swing_t > 0:
                arm = 1.0
            hat = (242, 200, 46) if p.armor > 0 else None
            held_behind = p.fy < -0.3
            if p.held and not p.held.d["heavy"] and held_behind and pose != "roll":
                self.draw_held(surf, p, x, y)
            gfx.person(surf, x, y, p.look, p.fx, p.fy, p.phase, p.moving, pose, flash, VIS, arm, hat)
            if p.held and pose != "roll" and (p.held.d["heavy"] or not held_behind):
                self.draw_held(surf, p, x, y)
            if p.search_t > 0:
                k = 1 - p.search_t / max(0.01, p.search_total)
                pygame.draw.rect(surf, (20, 20, 24), (int(x - 16), int(y - 52), 32, 6))
                pygame.draw.rect(surf, (140, 230, 255), (int(x - 15), int(y - 51), int(30 * k), 4))
                gfx.text(surf, "Searching...", x, y - 66, 16, (200, 240, 255), "center")
            return
        if isinstance(a, VIP):
            v = a
            dim = 0.75 if v.hp <= 0 else 1.0
            jx = random.uniform(-1.5, 1.5) if v.hurt_t > 0 else 0
            if v.hp <= 0:
                gfx.person(surf, x, y, v.look, 1, 0, 0, False, "ko", False, VIS)
            elif v.state == "run":
                gfx.person(surf, x, y, v.look, v.fx, v.fy, v.phase, True, "stand", v.flash > 0, 0.95 * VIS, 0.6)
            else:
                gfx.person(surf, x + jx, y, v.look, 0, 1, 0, False, "cower", v.flash > 0, 0.95 * VIS)
            if v.hp > 0:
                k = max(0.0, v.hp / v.maxhp)
                bx, by = int(x - 16), int(y - 50)
                pygame.draw.rect(surf, (20, 20, 24), (bx - 1, by - 1, 34, 6))
                col = (90, 220, 110) if k > 0.5 else ((240, 200, 60) if k > 0.25 else (240, 70, 60))
                pygame.draw.rect(surf, col, (bx, by, int(32 * k), 4))
                if v.hurt_t > 0 and int(t * 10) % 2:
                    gfx.text(surf, "HELP!", x, y - 64, 18, (255, 120, 120), "center")
            return
        e = a
        if e.kind == "dummy":
            gfx.dummy(surf, x, y, e.flash > 0, e.wobble)
            return
        flash = e.flash > 0
        if e.state == "ko":
            k = min(1.0, e.st / 1.5)
            gfx.person(surf, x, y, e.look, e.fx, 0, 0, False, "ko", flash, e.sc * VIS, dim=1.0 - 0.25 * k)
            return
        if e.state == "down":
            gfx.person(surf, x, y, e.look, e.fx, 0, 0, False, "down", flash, e.sc * VIS)
            gfx.stars(surf, x, y - 16 * e.sc, t)
            return
        arm = 0.0
        if e.state in ("windup", "slamwind", "throwwind", "chargewind"):
            tot = {"windup": e.tp["windup"], "slamwind": 0.9, "throwwind": 0.55, "chargewind": 0.7}[e.state]
            arm = 1 - max(0, e.st) / tot
        jitter = 0
        if e.state == "wallstun":
            jitter = math.sin(t * 40) * 1.5
        hat = (242, 200, 46) if e.armor > 0 else None
        gfx.person(surf, x + jitter, y, e.look, e.fx, e.fy, e.phase, e.moving, "stand", flash, e.sc * VIS, arm, hat,
                   paint=e.paint_col if e.paint > 0 else None)
        if e.held:
            ang = math.atan2(e.fy, e.fx) - (1.0 * arm)
            if e.held.d["heavy"]:
                gfx.shape(surf, e.held.d["shape"], x, y, 37 * e.sc, sc=ISC)
            else:
                gfx.held_stick(surf, x + math.cos(ang) * 10 * e.sc, y - 15 * e.sc + math.sin(ang) * 5, ang, e.held.d["held"], flash)
        if e.state in ("stunned", "wallstun"):
            gfx.stars(surf, x, y - 42 * e.sc, t, 3, (200, 230, 255))
        top = y - 42 * e.sc
        if e.state in ("windup", "throwwind", "chargewind", "slamwind"):
            gfx.text(surf, "!", x, top - 16, 30, (255, 60, 50) if e.strike_tgt is self.player or e.kind == "boss" or e.state == "throwwind" else (255, 170, 60), "center")
        if e.kind != "boss" and e.hit_flash_hp > 0 and e.hp > 0:
            k = e.hp / e.maxhp
            pygame.draw.rect(surf, (20, 20, 24), (int(x - 11), int(top - 4), 22, 4))
            pygame.draw.rect(surf, (240, 80, 60), (int(x - 10), int(top - 3), int(20 * k), 2))

    def draw_held(self, surf, p, x, y):
        d = p.held.d
        if d["heavy"]:
            gfx.shape(surf, d["shape"], x, y, 37, sc=ISC)
            return
        ang = p.aim
        if p.swing_t > 0:
            k = 1 - p.swing_t / p.swing_dur
            k = k * k * (3 - 2 * k)
            ang = p.aim - 1.25 + 2.5 * k
            # swing trail
            if 0.2 < k < 0.95:
                L = d["held"][0] + 10
                pts = []
                for i in range(6):
                    a2 = p.aim - 1.25 + 2.5 * k * i / 5
                    pts.append((x + math.cos(a2) * (L + 4), y - 15 + math.sin(a2) * (L + 4) * 0.72))
                if len(pts) > 1:
                    pygame.draw.lines(surf, (255, 255, 255), False, pts, 2)
        hx = x + math.cos(ang) * 10
        hy = y - 15 + math.sin(ang) * 6
        gfx.held_stick(surf, hx, hy, ang, d["held"], p.flash > 0)

    def draw_hud(self, surf):
        p = self.player
        pygame.draw.rect(surf, (16, 16, 22), (0, 0, SCREEN_W, OY))
        pygame.draw.line(surf, (60, 60, 74), (0, OY - 1), (SCREEN_W, OY - 1))
        for i in range(p.maxhp):
            gfx.heart(surf, 10 + i * 20, 5, i < p.hp)
        for i in range(p.armor):
            gfx.heart(surf, 10 + (p.maxhp + i) * 20, 5, True, True)
        # focus meter
        pygame.draw.rect(surf, (30, 30, 40), (10, 21, 98, 6))
        fcol = (120, 200, 255) if not self.focus_on else (200, 240, 255)
        pygame.draw.rect(surf, fcol, (11, 22, int(96 * p.focus / 100), 4))
        gfx.text(surf, "SHIFT", 112, 18, 14, (120, 160, 200))
        # held
        hx = 160
        if p.held:
            d = p.held.d
            gfx.shape(surf, d["shape"], hx + 12, 22, 0, sc=0.9)
            gfx.text(surf, d["name"], hx + 30, 3, 18, (255, 255, 255))
            if d["special"] == "spray":
                gfx.text(surf, "spray x%d" % p.held.charges, hx + 30, 17, 14, (200, 230, 255))
            elif d["melee"] is not None:
                for i in range(p.held.dur):
                    pygame.draw.rect(surf, (240, 200, 80), (hx + 31 + i * 7, 20, 5, 6))
            else:
                gfx.text(surf, "throw it!", hx + 30, 17, 14, (255, 200, 140))
        else:
            gfx.text(surf, "Fists", hx + 30, 3, 18, (180, 180, 190))
            gfx.text(surf, "grab something!", hx + 30, 17, 14, (150, 150, 160))
        # timer
        tl = max(0, self.time_left)
        tcol = (255, 255, 255)
        if tl < 10 and self.active and int(tl * 4) % 2 == 0:
            tcol = (255, 80, 70)
        ts = "%d:%02d" % (int(tl) // 60, int(tl) % 60)
        if not self.active:
            ts = "READY"
        gfx.text(surf, ts, SCREEN_W // 2, 16, 34, tcol, "center")
        # vips
        x = 560
        for v in self.vips:
            k = max(0, v.hp / v.maxhp)
            gfx.text(surf, v.name, x, 2, 16, (255, 240, 160))
            pygame.draw.rect(surf, (30, 30, 36), (x, 17, 120, 9))
            col = (90, 220, 110) if k > 0.5 else ((240, 200, 60) if k > 0.25 else (240, 70, 60))
            pygame.draw.rect(surf, col, (x + 1, 18, int(118 * k), 7))
            x += 130
        left = len(self.live_enemies()) + len(self.pending)
        gfx.text(surf, "Enemies: %d" % left, SCREEN_W - 10, 8, 20, (255, 150, 140), "topright")
        if self.boss and self.boss.state != "ko":
            b = self.boss
            k = max(0, b.hp / b.maxhp)
            pygame.draw.rect(surf, (16, 16, 22), (230, 40, 500, 22))
            pygame.draw.rect(surf, (60, 20, 20), (240, 50, 480, 8))
            pygame.draw.rect(surf, (220, 50, 40), (240, 50, int(480 * k), 8))
            if b.armor > 0:
                for i in range(b.armor):
                    pygame.draw.rect(surf, (242, 200, 46), (240 + i * 14, 44, 10, 4))
            gfx.text(surf, b.name.upper(), SCREEN_W // 2, 40, 16, (255, 200, 190), "midtop")
        tt = self.tut_text()
        if tt:
            box = pygame.Surface((SCREEN_W - 120, 40), pygame.SRCALPHA)
            box.fill((10, 10, 16, 210))
            surf.blit(box, (60, SCREEN_H - 52))
            col = (255, 230, 120) if self.tstep < len(self.TUT) - 1 else (255, 120, 110)
            gfx.text(surf, tt, SCREEN_W // 2, SCREEN_H - 32, 24, col, "center")
            gfx.text(surf, "%d/%d" % (min(self.tstep + 1, len(self.TUT)), len(self.TUT)), 70, SCREEN_H - 47, 14, (150, 150, 160))
        if self.banner and self.banner_t > 0:
            img = gfx.vtext(self.banner, 4, (255, 90, 70))
            r = img.get_rect(center=(SCREEN_W // 2, 150))
            surf.blit(img, r)
