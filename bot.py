"""Think Fast - a simple autopilot. Used by --selftest to play every level and by the title screen demo."""
import math

from game import Inp, norm, VIP
from items import ITEMS


def dist(a, b):
    return math.hypot(a.x - b.x, a.y - b.y)


class Bot:
    def __init__(self):
        self.t = 0.0
        self.use_cd = 0.0

    def go(self, g, inp, tx, ty):
        p = g.player
        dx, dy = g.nav_dir(p.x, p.y, tx, ty, p.r)
        inp.mx, inp.my = dx, dy

    def aim(self, g, inp, tx, ty):
        p = g.player
        inp.ax, inp.ay = norm(tx - p.x, ty - p.y)

    def __call__(self, g, dt):
        self.t += dt
        self.use_cd -= dt
        inp = Inp()
        p = g.player
        if g.outcome:
            return inp
        if p.search_t > 0:
            return inp
        if g.tutorial and g.tstep < len(g.TUT) - 1:
            return self.tutorial(g, inp)
        enemies = g.live_enemies()
        if not enemies:
            return inp
        # dodge a punch that's about to land on us
        for e in enemies:
            if e.state in ("windup", "slamwind", "chargewind", "charge") and p.roll_cd <= 0:
                if (e.strike_tgt is p or e.kind == "boss") and dist(e, p) < 52 + e.r + (40 if e.kind == "boss" else 0):
                    inp.mx, inp.my = norm(p.x - e.x, p.y - e.y)
                    if not inp.mx and not inp.my:
                        inp.mx = 1
                    inp.roll = True
                    return inp
        vips = [v for v in g.vips if v.hp > 0]

        def threat(e):
            dv = min((dist(e, v) for v in vips), default=999)
            return min(dv * 1.0, dist(e, p) * 0.9) + (60 if e.state == "down" else 0)

        tgt = min(enemies, key=threat)
        if tgt.kind == "boss" and tgt.state == "wallstun":
            pass
        # eat if hurt
        if p.hp <= 3:
            food = [it for it in g.items if it.kind == "donut" and math.hypot(it.x - p.x, it.y - p.y) < 160]
            if food:
                it = min(food, key=lambda i: math.hypot(i.x - p.x, i.y - p.y))
                return self.fetch(g, inp, it)
        need = p.held is None or (p.held.d["melee"] is None and p.held.d["special"] is None)
        if need:
            best, bd = None, 1e9
            for it in g.items:
                if it.z > 4:
                    continue
                d = it.d
                if d["special"] == "food" or (d["special"] == "armor" and p.armor > 0):
                    continue
                if d["special"] == "trap":
                    continue
                if it.kind == "barrel" and min((dist(tgt, v) for v in vips), default=999) < 120:
                    continue
                dd = math.hypot(it.x - p.x, it.y - p.y)
                if it.contents:
                    dd += 40
                if dd < bd:
                    best, bd = it, dd
            if best is not None and bd < 300:
                return self.fetch(g, inp, best)
        self.aim(g, inp, tgt.x, tgt.y)
        d = dist(p, tgt)
        held = p.held.d if p.held else ITEMS["fists"]
        throwy = p.held is not None and (held["heavy"] or held["melee"] is None)
        if throwy:
            vip_in_way = any(self.near_line(p, tgt, v, 22) for v in vips)
            if d < 190 and g.los(p.x, p.y, tgt.x, tgt.y) and not vip_in_way:
                inp.throw = True
                return inp
            self.go(g, inp, tgt.x, tgt.y)
            return inp
        if held["special"] == "spray" and p.held.charges > 0 and d < 80:
            inp.attack = True
            return inp
        if d - tgt.r < held["reach"] + 2:
            inp.attack = True
            # strafe a little to avoid trading hits
            if tgt.state == "windup":
                inp.mx, inp.my = norm(p.x - tgt.x, p.y - tgt.y)
            return inp
        self.go(g, inp, tgt.x, tgt.y)
        return inp

    def near_line(self, a, b, c, rad):
        ax, ay = b.x - a.x, b.y - a.y
        L2 = ax * ax + ay * ay
        if L2 < 1:
            return False
        t = max(0, min(1, ((c.x - a.x) * ax + (c.y - a.y) * ay) / L2))
        px, py = a.x + ax * t, a.y + ay * t
        return math.hypot(c.x - px, c.y - py) < rad

    def fetch(self, g, inp, it):
        p = g.player
        d = math.hypot(it.x - p.x, it.y - p.y)
        if d < 22 and self.use_cd <= 0:
            inp.use = True
            self.use_cd = 0.25
            return inp
        self.go(g, inp, it.x, it.y)
        self.aim(g, inp, it.x, it.y)
        return inp

    def tutorial(self, g, inp):
        p = g.player
        s = g.tstep
        dm = g.dummy
        if s == 0:
            inp.mx = 1
            return inp
        if s == 1:
            b = [it for it in g.items if it.kind == "bottle"]
            return self.fetch(g, inp, b[0]) if b else inp
        if s == 2:
            self.aim(g, inp, dm.x, dm.y)
            if dist(p, dm) < 30:
                inp.attack = True
            else:
                self.go(g, inp, dm.x, dm.y)
            return inp
        if s == 3:
            c = [it for it in g.items if it.contents]
            return self.fetch(g, inp, c[0]) if c else inp
        if s == 4:
            c = [it for it in g.items if it.kind == "pipe"]
            return self.fetch(g, inp, c[0]) if c else inp
        if s == 5:
            if p.held is None or p.held.kind != "pipe":
                c = [it for it in g.items if it.kind == "pipe"]
                return self.fetch(g, inp, c[0]) if c else inp
            self.aim(g, inp, dm.x, dm.y)
            if dist(p, dm) < 140 and g.los(p.x, p.y, dm.x, dm.y):
                inp.throw = True
            else:
                self.go(g, inp, dm.x, dm.y)
            return inp
        if s == 6:
            inp.mx = -1
            inp.roll = True
            return inp
        if s == 7:
            inp.focus = True
            return inp
        return inp
