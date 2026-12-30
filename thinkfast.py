"""THINK FAST - be resourceful, grab anything, save them before it's too late.

Run:        py -3.9 thinkfast.py
Self-test:  py -3.9 thinkfast.py --selftest out_dir   (headless, no window)
"""
import json
import math
import os
import random
import sys
import time

if "--selftest" in sys.argv:
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import warnings
warnings.filterwarnings("ignore")
import pygame

import cc_crash
import cc_promo
import cc_update
from cc_version import NAME as CC_NAME, VERSION as CC_VERSION
import gfx
from audio import Audio
from bot import Bot
from game import Game, Inp, OY, SCREEN_W, SCREEN_H, norm
from levels import NUM_LEVELS, THEMES, MOD_TEXT, build, theme_for, T, W, H, SOLID_H

TITLE = "THINK FAST"
SAVE_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "ThinkFast")
SAVE_PATH = os.path.join(SAVE_DIR, "save.json")


def load_save():
    try:
        with open(SAVE_PATH, "r", encoding="utf-8") as f:
            s = json.load(f)
        s.setdefault("unlocked", 1)
        s.setdefault("stars", {})
        s.setdefault("best", {})
        return s
    except Exception:
        return {"unlocked": 1, "stars": {}, "best": {}}


def write_save(s):
    try:
        os.makedirs(SAVE_DIR, exist_ok=True)
        tmp = SAVE_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(s, f)
        os.replace(tmp, SAVE_PATH)
    except Exception as ex:
        print("save failed:", ex)


def panel(surf, rect, alpha=215, col=(12, 12, 20)):
    box = pygame.Surface(rect.size, pygame.SRCALPHA)
    box.fill(col + (alpha,))
    surf.blit(box, rect.topleft)
    pygame.draw.rect(surf, (80, 80, 100), rect, 2)


class App:
    def __init__(self, screen, audio, save=None, persist=True):
        self.promo = cc_promo.Promo()
        self.screen = screen
        self.audio = audio
        self.persist = persist
        self.save = save if save is not None else load_save()
        self.state = "title"
        self.menu_i = 0
        self.sel_i = max(0, self.save["unlocked"] - 1)
        self.pause_i = 0
        self.game = None
        self.level_n = 1
        self.t = 0.0
        self.aim_mode = "mouse"
        self.last_move = (1.0, 0.0)
        self.press = dict(attack=False, throw=False, use=False, roll=False, drop=False)
        self.demo = None
        self.demo_bot = Bot()
        self.new_best = False
        self.result_stars = 0
        self.running = True
        self.fullscreen = False
        self._new_demo()

    # ----------------------------------------------------------------- flow
    def _new_demo(self):
        n = random.choice([3, 5, 12, 22, 33, 42])
        self.demo = Game(build(n), None)
        self.demo_bot = Bot()

    def menu_items(self):
        u = min(self.save["unlocked"], NUM_LEVELS)
        first = "Start - Tutorial" if u == 1 else "Continue - Level %d" % u
        return [first, "Level Select", "How to Play", "Quit"]

    def start_level(self, n):
        self.level_n = n
        self.game = Game(build(n), self.audio)
        self.state = "intro"
        self.t = 0.0
        if self.audio:
            if self.game.boss:
                self.audio.play_music("boss")
            else:
                self.audio.play_music(THEMES[self.game.theme_key]["music"])

    def restart(self):
        self.start_level(self.level_n)
        self.state = "play"
        if self.audio:
            self.audio.play("start", 0.6)

    def to_title(self):
        self.state = "title"
        self.game = None
        if self.audio:
            self.audio.play_music("menu")

    def finish(self):
        g = self.game
        self.result_stars = g.stars()
        self.new_best = False
        if g.outcome == "win":
            n = g.n
            sv = self.save
            sv["unlocked"] = max(sv["unlocked"], min(NUM_LEVELS, n + 1) if n < NUM_LEVELS else NUM_LEVELS)
            if n == NUM_LEVELS:
                sv["beaten"] = True
            key = str(n)
            if self.result_stars > sv["stars"].get(key, 0):
                sv["stars"][key] = self.result_stars
                self.new_best = True
            used = g.time_total - g.time_left
            if key not in sv["best"] or used < sv["best"][key]:
                sv["best"][key] = round(used, 2)
            if self.persist:
                write_save(sv)
        self.state = "result"
        self.t = 0.0

    # ----------------------------------------------------------------- input
    def build_inp(self):
        g = self.game
        inp = Inp()
        k = pygame.key.get_pressed()
        mx = (k[pygame.K_d] or k[pygame.K_RIGHT]) - (k[pygame.K_a] or k[pygame.K_LEFT])
        my = (k[pygame.K_s] or k[pygame.K_DOWN]) - (k[pygame.K_w] or k[pygame.K_UP])
        inp.mx, inp.my = float(mx), float(my)
        if mx or my:
            self.last_move = norm(mx, my)
        inp.focus = bool(k[pygame.K_LSHIFT] or k[pygame.K_RSHIFT])
        p = g.player
        if self.aim_mode == "mouse":
            mxp, myp = pygame.mouse.get_pos()
            ax, ay = mxp - p.x, myp - (p.y + OY - 12)
            if abs(ax) + abs(ay) < 1:
                ax = 1
            inp.ax, inp.ay = norm(ax, ay)
        else:
            inp.ax, inp.ay = self.last_move
        inp.attack = self.press["attack"] or pygame.mouse.get_pressed()[0] or bool(k[pygame.K_j])
        inp.throw = self.press["throw"]
        inp.use = self.press["use"]
        inp.roll = self.press["roll"]
        inp.drop = self.press["drop"]
        for key in self.press:
            self.press[key] = False
        return inp

    def handle(self, ev):
        a = self.audio
        if self.state == "title" and self.promo.handle(ev):
            return
        if ev.type == pygame.QUIT:
            self.running = False
            return
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_F11:
            pygame.display.toggle_fullscreen()
            return
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_m and a:
            a.toggle_music()
            return
        st = self.state
        if st == "title":
            items = self.menu_items()
            if ev.type == pygame.KEYDOWN:
                if ev.key in (pygame.K_UP, pygame.K_w):
                    self.menu_i = (self.menu_i - 1) % len(items)
                    a and a.play("select")
                elif ev.key in (pygame.K_DOWN, pygame.K_s):
                    self.menu_i = (self.menu_i + 1) % len(items)
                    a and a.play("select")
                elif ev.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_e):
                    self.menu_pick(self.menu_i)
                elif ev.key == pygame.K_ESCAPE:
                    self.running = False
            elif ev.type == pygame.MOUSEMOTION:
                i = self.menu_hit(ev.pos)
                if i is not None and i != self.menu_i:
                    self.menu_i = i
                    a and a.play("select")
            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                i = self.menu_hit(ev.pos)
                if i is not None:
                    self.menu_pick(i)
        elif st == "howto":
            if ev.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                self.state = "title"
        elif st == "select":
            u = self.save["unlocked"]
            if ev.type == pygame.KEYDOWN:
                d = {pygame.K_LEFT: -1, pygame.K_a: -1, pygame.K_RIGHT: 1, pygame.K_d: 1,
                     pygame.K_UP: -10, pygame.K_w: -10, pygame.K_DOWN: 10, pygame.K_s: 10}.get(ev.key)
                if d:
                    self.sel_i = max(0, min(NUM_LEVELS - 1, self.sel_i + d))
                    a and a.play("select")
                elif ev.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_e):
                    if self.sel_i + 1 <= u:
                        self.start_level(self.sel_i + 1)
                elif ev.key == pygame.K_ESCAPE:
                    self.state = "title"
            elif ev.type == pygame.MOUSEMOTION:
                i = self.sel_hit(ev.pos)
                if i is not None:
                    self.sel_i = i
            elif ev.type == pygame.MOUSEBUTTONDOWN:
                if ev.button == 3:
                    self.state = "title"
                elif ev.button == 1:
                    i = self.sel_hit(ev.pos)
                    if i is not None and i + 1 <= u:
                        self.start_level(i + 1)
        elif st == "intro":
            if (ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE):
                self.to_title()
            elif ev.type == pygame.KEYDOWN or (ev.type == pygame.MOUSEBUTTONDOWN and self.t > 0.3):
                self.state = "play"
                a and a.play("start", 0.6)
        elif st == "play":
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE or ev.key == pygame.K_p:
                    self.state = "pause"
                    self.pause_i = 0
                elif ev.key == pygame.K_r:
                    self.restart()
                elif ev.key == pygame.K_e:
                    self.press["use"] = True
                elif ev.key == pygame.K_SPACE:
                    self.press["roll"] = True
                elif ev.key == pygame.K_q:
                    self.press["drop"] = True
                elif ev.key == pygame.K_j:
                    self.press["attack"] = True
                    self.aim_mode = "keys"
                elif ev.key == pygame.K_k:
                    self.press["throw"] = True
                    self.aim_mode = "keys"
            elif ev.type == pygame.MOUSEBUTTONDOWN:
                self.aim_mode = "mouse"
                if ev.button == 1:
                    self.press["attack"] = True
                elif ev.button == 3:
                    self.press["throw"] = True
            elif ev.type == pygame.MOUSEMOTION:
                if abs(ev.rel[0]) + abs(ev.rel[1]) > 2:
                    self.aim_mode = "mouse"
        elif st == "pause":
            opts = ["Resume", "Restart", "Level Select", "Quit to Title"]
            pick = None
            if ev.type == pygame.KEYDOWN:
                if ev.key in (pygame.K_ESCAPE, pygame.K_p):
                    self.state = "play"
                elif ev.key in (pygame.K_UP, pygame.K_w):
                    self.pause_i = (self.pause_i - 1) % len(opts)
                elif ev.key in (pygame.K_DOWN, pygame.K_s):
                    self.pause_i = (self.pause_i + 1) % len(opts)
                elif ev.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_e):
                    pick = self.pause_i
                elif ev.key == pygame.K_r:
                    pick = 1
            elif ev.type == pygame.MOUSEMOTION:
                i = self.pause_hit(ev.pos)
                if i is not None:
                    self.pause_i = i
            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                pick = self.pause_hit(ev.pos)
            if pick is not None:
                if pick == 0:
                    self.state = "play"
                elif pick == 1:
                    self.restart()
                elif pick == 2:
                    self.sel_i = self.level_n - 1
                    self.state = "select"
                    a and a.play_music("menu")
                else:
                    self.to_title()
        elif st == "result":
            if self.t < 0.4:
                return
            g = self.game
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_r:
                    self.restart()
                elif ev.key == pygame.K_ESCAPE:
                    self.to_title()
                elif ev.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_e):
                    self.result_next()
            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                self.result_next()

    def result_next(self):
        g = self.game
        if g.outcome == "win":
            if g.n >= NUM_LEVELS:
                self.state = "ending"
                self.t = 0
                return
            self.start_level(g.n + 1)
        else:
            self.restart()

    def menu_pick(self, i):
        a = self.audio
        a and a.play("pickup")
        if i == 0:
            self.start_level(min(self.save["unlocked"], NUM_LEVELS))
        elif i == 1:
            self.sel_i = max(0, min(NUM_LEVELS, self.save["unlocked"]) - 1)
            self.state = "select"
        elif i == 2:
            self.state = "howto"
        else:
            self.running = False

    def menu_hit(self, pos):
        for i in range(len(self.menu_items())):
            r = pygame.Rect(0, 0, 340, 40)
            r.center = (SCREEN_W // 2, 330 + i * 50)
            if r.collidepoint(pos):
                return i
        return None

    def sel_rect(self, i):
        c, r = i % 10, i // 10
        return pygame.Rect(95 + c * 80, 120 + r * 92, 70, 62)

    def sel_hit(self, pos):
        for i in range(NUM_LEVELS):
            if self.sel_rect(i).collidepoint(pos):
                return i
        return None

    def pause_hit(self, pos):
        for i in range(4):
            r = pygame.Rect(0, 0, 300, 40)
            r.center = (SCREEN_W // 2, 280 + i * 50)
            if r.collidepoint(pos):
                return i
        return None

    # ----------------------------------------------------------------- update / draw
    def update(self, dt):
        self.t += dt
        st = self.state
        if st in ("title", "select", "howto", "ending"):
            if self.demo:
                self.demo.update(dt, self.demo_bot(self.demo, dt))
                if self.demo.outcome and self.demo.end_t > 2.5:
                    self._new_demo()
        elif st == "play":
            g = self.game
            g.update(dt, self.build_inp())
            if g.outcome and g.end_t > 1.3:
                self.finish()
        elif st == "result":
            self.game.update(dt, Inp())

    def draw(self):
        s = self.screen
        st = self.state
        if st in ("title", "select", "howto", "ending"):
            self.demo.draw(s, False)
            dim = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            dim.fill((8, 8, 16, 175))
            s.blit(dim, (0, 0))
            getattr(self, "draw_" + st)(s)
            if st == "title":
                self.promo.draw(s)
        elif st in ("intro", "play", "pause", "result"):
            g = self.game
            g.draw(s)
            g.draw_hud(s)
            if st == "intro":
                self.draw_intro(s)
            elif st == "pause":
                self.draw_pause(s)
            elif st == "result":
                self.draw_result(s)

    def draw_logo(self, s, y):
        img = gfx.vtext(TITLE, 7, (255, 196, 50), 16)
        wob = math.sin(self.t * 3) * 3
        r = img.get_rect(center=(SCREEN_W // 2, y + wob))
        s.blit(img, r)

    def draw_title(self, s):
        self.draw_logo(s, 150)
        gfx.text(s, "Grab anything. Save them. Don't think too long.", SCREEN_W // 2, 222, 24, (220, 220, 235), "center")
        for i, label in enumerate(self.menu_items()):
            r = pygame.Rect(0, 0, 340, 40)
            r.center = (SCREEN_W // 2, 330 + i * 50)
            on = i == self.menu_i
            panel(s, r, 230 if on else 160, (60, 40, 20) if on else (12, 12, 20))
            gfx.text(s, label, r.centerx, r.centery, 28, (255, 220, 120) if on else (210, 210, 220), "center")
        tot = sum(self.save["stars"].values())
        gfx.text(s, "Stars: %d / %d" % (tot, NUM_LEVELS * 3), SCREEN_W // 2, 560, 20, (255, 220, 120), "center")
        gfx.text(s, "M: music   F11: fullscreen", SCREEN_W // 2, 610, 16, (140, 140, 160), "center")

    def draw_howto(self, s):
        self.draw_logo(s, 70)
        r = pygame.Rect(120, 120, 720, 470)
        panel(s, r)
        lines = [
            ("Someone is getting beat up. You have seconds, not minutes.", (255, 220, 120)),
            ("Look around. EVERYTHING is a weapon.", (255, 220, 120)),
            ("", None),
            ("W A S D / Arrows     Move", None),
            ("Mouse                Aim", None),
            ("Left Click  (or J)   Swing what you're holding (or punch)", None),
            ("Right Click (or K)   Throw what you're holding", None),
            ("E                    Grab / search / swap / eat / wear", None),
            ("Space                Dodge-roll (can't be hit)", None),
            ("Hold Shift           THINK FAST: slow down time", None),
            ("Q                    Drop     R  Restart     Esc  Pause", None),
            ("", None),
            ("Items break after a few hits - keep grabbing new ones.", (180, 220, 255)),
            ("Search trash cans, crates, dumpsters, fridges and lockers.", (180, 220, 255)),
            ("Hitting an enemy makes them come after you instead.", (180, 220, 255)),
            ("Lose if you go down, they go down, or time runs out.", (255, 150, 140)),
        ]
        y = 140
        for txt, col in lines:
            if txt:
                gfx.text(s, txt, 150, y, 22, col or (230, 230, 240))
            y += 27
        gfx.text(s, "press any key", SCREEN_W // 2, 615, 18, (150, 150, 170), "center")

    def draw_select(self, s):
        gfx.text(s, "LEVEL SELECT", SCREEN_W // 2, 30, 44, (255, 200, 70), "midtop")
        u = self.save["unlocked"]
        for row in range(5):
            th = THEMES[theme_for(row * 10 + 1)]
            gfx.text(s, th["title"], 92, 104 + row * 92, 16, (170, 170, 190))
        for i in range(NUM_LEVELS):
            n = i + 1
            r = self.sel_rect(i)
            locked = n > u
            on = i == self.sel_i
            boss = n % 10 == 0
            base = (40, 26, 26) if boss else (22, 22, 32)
            if on:
                base = (80, 56, 24)
            panel(s, r, 235, base)
            if locked:
                gfx.text(s, "%d" % n, r.centerx, r.centery - 6, 26, (90, 90, 100), "center")
                gfx.text(s, "locked", r.centerx, r.bottom - 14, 14, (90, 90, 100), "center")
                continue
            gfx.text(s, "%d" % n, r.centerx, r.centery - 8, 30, (255, 230, 150) if not boss else (255, 140, 120), "center")
            st = self.save["stars"].get(str(n), 0)
            for k in range(3):
                col = (255, 210, 60) if k < st else (70, 70, 80)
                pygame.draw.rect(s, col, (r.centerx - 22 + k * 16, r.bottom - 16, 11, 9))
        if self.sel_i + 1 <= u:
            n = self.sel_i + 1
            lv_name = "Think Fast 101 (Tutorial)" if n == 1 else build_name(n)
            best = self.save["best"].get(str(n))
            info = "Level %d: %s" % (n, lv_name)
            if best is not None:
                info += "    best %.1fs" % best
            gfx.text(s, info, SCREEN_W // 2, 590, 24, (255, 255, 255), "center")
        gfx.text(s, "Enter / click to play    Esc to go back", SCREEN_W // 2, 618, 16, (140, 140, 160), "center")

    def draw_intro(self, s):
        g = self.game
        lv = g.lv
        dim = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 120))
        s.blit(dim, (0, 0))
        r = pygame.Rect(180, 130, 600, 380)
        panel(s, r, 228)
        img = gfx.vtext("LEVEL %d" % lv["n"], 5, (255, 196, 50))
        s.blit(img, img.get_rect(center=(SCREEN_W // 2, 180)))
        gfx.text(s, lv["name"], SCREEN_W // 2, 232, 34, (255, 255, 255), "center")
        gfx.text(s, THEMES[lv["theme"]]["title"], SCREEN_W // 2, 260, 20, (170, 170, 190), "center")
        y = 296
        names = " and ".join(v.name for v in g.vips)
        gfx.text(s, "Protect: " + names, SCREEN_W // 2, y, 26, (255, 230, 120), "center")
        y += 30
        if lv.get("boss"):
            gfx.text(s, "BOSS: " + lv["boss"], SCREEN_W // 2, y, 26, (255, 110, 100), "center")
            y += 28
        gfx.text(s, "%d enemies   -   %d seconds" % (g.total_enemies, int(g.time_total)), SCREEN_W // 2, y, 22, (230, 200, 200), "center")
        y += 30
        for m in g.mods:
            gfx.text(s, "! " + MOD_TEXT[m].format(vip=g.vips[0].name), SCREEN_W // 2, y, 20, (255, 150, 120), "center")
            y += 24
        gfx.text(s, "Tip: " + lv["tip"], SCREEN_W // 2, 452, 18, (170, 220, 255), "center")
        if int(self.t * 2.5) % 2 == 0:
            gfx.text(s, "press any key to start", SCREEN_W // 2, 486, 22, (255, 255, 255), "center")

    def draw_pause(self, s):
        dim = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 150))
        s.blit(dim, (0, 0))
        img = gfx.vtext("PAUSED", 6, (200, 220, 255))
        s.blit(img, img.get_rect(center=(SCREEN_W // 2, 190)))
        for i, label in enumerate(["Resume", "Restart", "Level Select", "Quit to Title"]):
            r = pygame.Rect(0, 0, 300, 40)
            r.center = (SCREEN_W // 2, 280 + i * 50)
            on = i == self.pause_i
            panel(s, r, 230 if on else 160, (60, 40, 20) if on else (12, 12, 20))
            gfx.text(s, label, r.centerx, r.centery, 26, (255, 220, 120) if on else (210, 210, 220), "center")

    def draw_result(self, s):
        g = self.game
        k = min(1.0, self.t * 3)
        dim = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, int(140 * k)))
        s.blit(dim, (0, 0))
        r = pygame.Rect(230, 140, 500, 340)
        panel(s, r, 232)
        if g.outcome == "win":
            img = gfx.vtext("SAVED!", 7, (120, 240, 120))
            s.blit(img, img.get_rect(center=(SCREEN_W // 2, 200)))
            gfx.text(s, g.reason, SCREEN_W // 2, 252, 22, (220, 255, 220), "center")
            for i in range(3):
                on = i < self.result_stars and self.t > 0.25 + i * 0.25
                cx = SCREEN_W // 2 - 60 + i * 60
                col = (255, 210, 60) if on else (60, 60, 70)
                gfx.vox(s, cx, 312, 0, 34, 20, 18, col)
            used = g.time_total - g.time_left
            gfx.text(s, "Time %.1fs    %s HP %d%%" % (used, g.vips[0].name, int(100 * max(0, g.vips[0].hp) / g.vips[0].maxhp)),
                     SCREEN_W // 2, 350, 20, (230, 230, 240), "center")
            gfx.text(s, "star 2: keep them above half HP    star 3: 40%% time left", SCREEN_W // 2, 376, 15, (150, 150, 170), "center")
            if self.new_best:
                gfx.text(s, "NEW BEST!", SCREEN_W // 2, 400, 22, (255, 220, 100), "center")
            nxt = "Enter: next level" if g.n < NUM_LEVELS else "Enter: the end"
            gfx.text(s, nxt + "     R: replay     Esc: menu", SCREEN_W // 2, 448, 20, (255, 255, 255), "center")
        else:
            img = gfx.vtext("TOO SLOW!", 6, (255, 90, 70))
            s.blit(img, img.get_rect(center=(SCREEN_W // 2, 205)))
            gfx.text(s, g.reason, SCREEN_W // 2, 270, 28, (255, 220, 210), "center")
            gfx.text(s, "Tip: " + g.lv["tip"], SCREEN_W // 2, 340, 18, (170, 220, 255), "center")
            gfx.text(s, "R / Enter: try again     Esc: menu", SCREEN_W // 2, 440, 22, (255, 255, 255), "center")

    def draw_ending(self, s):
        self.draw_logo(s, 150)
        gfx.text(s, "YOU BEAT ALL %d LEVELS" % NUM_LEVELS, SCREEN_W // 2, 250, 40, (255, 230, 120), "center")
        gfx.text(s, "The Kingpin is down. The city can breathe.", SCREEN_W // 2, 300, 26, (230, 230, 240), "center")
        tot = sum(self.save["stars"].values())
        gfx.text(s, "Stars: %d / %d" % (tot, NUM_LEVELS * 3), SCREEN_W // 2, 350, 26, (255, 210, 60), "center")
        gfx.text(s, "press Esc", SCREEN_W // 2, 600, 18, (150, 150, 170), "center")

    def run(self):
        clock = pygame.time.Clock()
        if self.audio:
            self.audio.play_music("menu")
        cc_update.start()
        while self.running:
            news = cc_update.poll()
            if news:
                pygame.display.set_caption("%s - %s" % (TITLE, news))
            dt = clock.tick(60) / 1000.0
            for ev in pygame.event.get():
                if self.state == "ending" and ev.type == pygame.KEYDOWN:
                    self.to_title()
                    continue
                self.handle(ev)
            self.update(dt)
            self.draw()
            pygame.display.flip()


_name_cache = {}


def build_name(n):
    if n not in _name_cache:
        from levels import NAMES
        _name_cache[n] = NAMES.get(n, "Level %d" % n)
    return _name_cache[n]


# --------------------------------------------------------------------- self-test
def validate_level(lv):
    from levels import bfs
    g = lv["grid"]
    errs = []
    if len(g) != H or any(len(r) != W for r in g):
        errs.append("bad grid size")
        return errs

    def cell(pos):
        return (int(pos[0] // T), int(pos[1] // T))

    def solid(c):
        return g[c[1]][c[0]] in SOLID_H

    start = cell(lv["player"])
    gl = [list(r) for r in g]
    dist = bfs(gl, start)
    pts = [("player", lv["player"])] + [("vip", v["pos"]) for v in lv["vips"]] + \
          [("enemy " + e["kind"], e["pos"]) for e in lv["enemies"]] + [("item " + i["kind"], i["pos"]) for i in lv["items"]]
    for name, pos in pts:
        c = cell(pos)
        if solid(c):
            errs.append("%s inside a wall at %s" % (name, c))
        elif c not in dist:
            errs.append("%s unreachable at %s" % (name, c))
    return errs


def selftest(outdir):
    os.makedirs(outdir, exist_ok=True)
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
    t0 = time.time()
    audio = Audio(True)
    print("audio ok=%s (%.1fs)" % (audio.ok, time.time() - t0))
    fails = []
    rows = []
    shots = {1, 2, 10, 14, 20, 25, 30, 33, 40, 45, 50}
    dt = 1 / 60
    for n in range(1, NUM_LEVELS + 1):
        lv = build(n)
        errs = validate_level(lv)
        if errs:
            fails.append("L%d: %s" % (n, "; ".join(errs[:4])))
        random.seed(n)
        g = Game(lv, audio if n <= 2 else None, rng_seed=n)
        bot = Bot()
        steps = int((lv["time"] + 40) / dt)
        shot_at = int(4 / dt)
        tut_done_at = None
        for i in range(steps):
            g.update(dt, bot(g, dt))
            if n in shots and i == shot_at:
                g.draw(screen)
                g.draw_hud(screen)
                pygame.image.save(screen, os.path.join(outdir, "level%02d_4s.png" % n))
            if g.tutorial and g.active and tut_done_at is None:
                tut_done_at = g.t
            if g.outcome and g.end_t > 1.0:
                break
        if n in shots:
            g.draw(screen)
            g.draw_hud(screen)
            pygame.image.save(screen, os.path.join(outdir, "level%02d_end.png" % n))
        if n == 1 and tut_done_at is None:
            fails.append("L1: bot never finished the tutorial steps (stuck at step %d)" % g.tstep)
        vhp = min(v.hp / v.maxhp for v in g.vips)
        rows.append((n, lv["name"], len(lv["enemies"]), g.outcome or "timeout", g.reason,
                     g.time_total - g.time_left, vhp, g.player.hp, g.stats["kos"], ",".join(lv["mods"])))
    # menus / screens
    app = App(screen, audio, save={"unlocked": 13, "stars": {"1": 3, "2": 2, "3": 1}, "best": {"1": 40.0}}, persist=False)
    for _ in range(90):
        app.update(dt)
    app.draw()
    pygame.image.save(screen, os.path.join(outdir, "menu_title.png"))
    app.state = "select"
    app.draw()
    pygame.image.save(screen, os.path.join(outdir, "menu_select.png"))
    app.state = "howto"
    app.draw()
    pygame.image.save(screen, os.path.join(outdir, "menu_howto.png"))
    app.start_level(16)
    app.t = 0
    app.draw()
    pygame.image.save(screen, os.path.join(outdir, "menu_intro16.png"))
    app.state = "play"
    for _ in range(60):
        app.update(dt)
    app.game.outcome = "win"
    app.game.reason = "Everybody's down!"
    app.finish()
    app.t = 2
    app.draw()
    pygame.image.save(screen, os.path.join(outdir, "menu_result_win.png"))
    app.restart()
    app.game.lose("Out of time!")
    app.finish()
    app.t = 2
    app.draw()
    pygame.image.save(screen, os.path.join(outdir, "menu_result_lose.png"))
    # report
    wins = sum(1 for r in rows if r[3] == "win")
    print("\n  #  %-18s en  result  %-28s  time   vip%%  php kos mods" % ("name", "reason"))
    for r in rows:
        print("%3d  %-18s %2d  %-6s  %-28s %5.1f  %4d%%  %d  %3d  %s" % (r[0], r[1][:18], r[2], r[3], r[4][:28], r[5], int(r[6] * 100), r[7], r[8], r[9]))
    print("\nbot won %d/%d levels   (%.1fs)" % (wins, NUM_LEVELS, time.time() - t0))
    if fails:
        print("\nFAILURES:")
        for f in fails:
            print("  " + f)
        return 1
    print("SELFTEST OK")
    return 0


def main():
    if "--selftest" in sys.argv:
        i = sys.argv.index("--selftest")
        out = sys.argv[i + 1] if len(sys.argv) > i + 1 else "selftest_out"
        sys.exit(selftest(out))
    pygame.init()
    pygame.display.set_caption(TITLE)
    flags = pygame.SCALED | pygame.RESIZABLE
    try:
        screen = pygame.display.set_mode((SCREEN_W, SCREEN_H), flags, vsync=1)
    except Exception:
        screen = pygame.display.set_mode((SCREEN_W, SCREEN_H), flags)
    audio = Audio(True)
    App(screen, audio).run()
    pygame.quit()


if __name__ == "__main__":
    cc_crash.run(main, CC_NAME, CC_VERSION)
