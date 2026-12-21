"""Think Fast - every sound is synthesized at startup (no audio files)."""
import math
import random

import pygame

try:
    import numpy as np
except Exception:  # game still runs silently without numpy
    np = None

SR = 22050


def _t(d):
    return np.arange(int(SR * d)) / SR


def _noise(d, rng):
    return rng.uniform(-1, 1, int(SR * d))


def _lp(x, a):
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc += a * (x[i] - acc)
        y[i] = acc
    return y


def _sweep(f0, f1, d):
    t = _t(d)
    f = f0 * (f1 / f0) ** (t / d)
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def _square(f, d):
    t = _t(d)
    return np.sign(np.sin(2 * np.pi * f * t))


def _norm(x, peak=0.9):
    m = np.max(np.abs(x)) or 1
    return x / m * peak


def _cat(*parts):
    return np.concatenate(parts)


class Audio:
    def __init__(self, enabled=True):
        self.ok = False
        self.snd = {}
        self.music = {}
        self.vol = 0.75
        self.music_vol = 0.32
        self.music_on = True
        self.cur_music = None
        self.chan = None
        if not enabled or np is None:
            return
        try:
            pygame.mixer.pre_init(SR, -16, 2, 512)
            pygame.mixer.init()
            self.freq, _, self.ch = pygame.mixer.get_init()
            pygame.mixer.set_num_channels(24)
        except Exception:
            return
        self.ok = True
        try:
            self._build()
        except Exception as ex:  # never let audio kill the game
            print("audio build failed:", ex)
            self.ok = False

    def _mk(self, a, peak=0.9):
        a = _norm(np.asarray(a, dtype=np.float64), peak)
        if self.freq != SR:
            n = int(len(a) * self.freq / SR)
            a = np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a)
        a = (np.clip(a, -1, 1) * 30000).astype(np.int16)
        if self.ch == 2:
            a = np.ascontiguousarray(np.column_stack([a, a]))
        return pygame.sndarray.make_sound(a)

    def _build(self):
        rng = np.random.default_rng(7)
        S = {}

        def env_exp(d, k):
            return np.exp(-_t(d) * k)

        # whoosh
        d = 0.17
        n = _noise(d, rng)
        S["whoosh"] = [_lp(n, 0.12) * np.sin(np.pi * _t(d) / d)]
        S["whoosh"][0] = S["whoosh"][0]
        # punch (3 pitches)
        S["punch"] = []
        for p in (1.0, 0.85, 1.15):
            d = 0.14
            body = _sweep(150 * p, 50 * p, d) * env_exp(d, 26)
            click = _lp(_noise(d, rng), 0.45) * env_exp(d, 90) * 0.7
            S["punch"].append(body + click)
        # thud
        d = 0.28
        S["thud"] = [_sweep(85, 38, d) * env_exp(d, 13) + _lp(_noise(d, rng), 0.15) * env_exp(d, 22) * 1.4]
        # clang (2 tunings)
        S["clang"] = []
        for p in (1.0, 1.12):
            d = 0.7
            t = _t(d)
            x = sum(a * np.sin(2 * np.pi * f * p * t) for f, a in
                    ((523, 1.0), (1187, 0.6), (1840, 0.5), (2690, 0.35), (3410, 0.25)))
            x = x * np.exp(-t * 7) + _noise(d, rng) * np.exp(-t * 120) * 0.8
            S["clang"].append(x)
        # glass
        d = 0.45
        t = _t(d)
        n = _noise(d, rng)
        x = (n - _lp(n, 0.3)) * np.exp(-t * 22)
        for _ in range(10):
            st = rng.uniform(0, 0.28)
            f = rng.uniform(2500, 6500)
            x += np.where(t > st, np.sin(2 * np.pi * f * (t - st)) * np.exp(-(t - st) * 32), 0) * 0.5
        S["glass"] = [x]
        # wood crack
        d = 0.22
        S["crack"] = [_lp(_noise(d, rng), 0.55) * env_exp(d, 38) + np.sin(2 * np.pi * 190 * _t(d)) * env_exp(d, 30) * 0.7]
        # explosion
        d = 1.1
        t = _t(d)
        S["boom"] = [_lp(_noise(d, rng), 0.05) * np.exp(-t * 3.5) * 3 + np.sin(2 * np.pi * 46 * t) * np.exp(-t * 5)]
        # pickup
        S["pickup"] = [_cat(_square(660, 0.05) * 0.5, _square(990, 0.07) * 0.5 * env_exp(0.07, 20))]
        # search rustle
        d = 0.42
        t = _t(d)
        n = _lp(_noise(d, rng), 0.3)
        S["search"] = [n * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 11 * t))) * 0.8]
        # player hurt
        S["hurt"] = [np.sign(_sweep(260, 120, 0.24)) * env_exp(0.24, 8) * 0.6]
        # vip hurt ("oof")
        S["vhurt"] = [(_sweep(420, 240, 0.16) * 0.8 + np.sign(_sweep(420, 240, 0.16)) * 0.2) * env_exp(0.16, 12)]
        # enemy KO
        ko = []
        for f in (520, 390, 260, 150):
            ko.append(_square(f, 0.07) * 0.45)
        S["ko"] = [_cat(*ko)]
        # win / lose jingles
        S["win"] = [_cat(*[_square(f, 0.11) * 0.4 * env_exp(0.11, 6) for f in (523, 659, 784)],
                         _square(1047, 0.42) * 0.4 * env_exp(0.42, 4))]
        S["lose"] = [_cat(*[_square(f, 0.2) * 0.4 * env_exp(0.2, 5) for f in (392, 330, 262)],
                          _square(130, 0.5) * 0.45 * env_exp(0.5, 3))]
        S["tick"] = [np.sin(2 * np.pi * 1500 * _t(0.035)) * env_exp(0.035, 70)]
        # extinguisher spray
        d = 0.5
        n = _noise(d, rng)
        S["spray"] = [(n - _lp(n, 0.2)) * np.minimum(1, (d - _t(d)) * 8)]
        # banana slip
        d = 0.45
        S["slip"] = [_cat(np.sin(2 * np.pi * np.cumsum(np.linspace(300, 1100, int(SR * 0.18))) / SR),
                          np.sin(2 * np.pi * np.cumsum(np.linspace(1100, 180, int(SR * 0.27))) / SR)) * 0.6]
        # paint splash
        d = 0.3
        S["splash"] = [_lp(_noise(d, rng), 0.2) * env_exp(d, 10) * 1.5 + _sweep(320, 110, d) * env_exp(d, 12) * 0.5]
        # reinforcements alert
        S["alert"] = [_cat(_square(880, 0.09) * 0.4, np.zeros(int(SR * 0.04)), _square(660, 0.12) * 0.4)]
        S["select"] = [_square(880, 0.04) * 0.35 * env_exp(0.04, 30)]
        S["start"] = [_cat(*[_square(f, 0.08) * 0.4 for f in (392, 523, 784)],
                           _square(1047, 0.25) * 0.4 * env_exp(0.25, 6))]
        S["roll"] = [_lp(_noise(0.2, rng), 0.25) * np.sin(np.pi * _t(0.2) / 0.2) * 0.6]
        S["armor"] = [np.sin(2 * np.pi * 1800 * _t(0.25)) * env_exp(0.25, 14) + np.sin(2 * np.pi * 2650 * _t(0.25)) * env_exp(0.25, 20)]
        S["eat"] = [_cat(_lp(_noise(0.06, rng), 0.4), np.zeros(int(SR * 0.04)), _lp(_noise(0.06, rng), 0.4),
                         _square(784, 0.08) * 0.3, _square(1175, 0.12) * 0.3)]
        vols = {"whoosh": 0.35, "glass": 0.6, "boom": 1.0, "pickup": 0.45, "search": 0.5, "tick": 0.5,
                "spray": 0.5, "select": 0.4, "roll": 0.4, "clang": 0.55, "crack": 0.7, "ko": 0.5}
        for k, lst in S.items():
            self.snd[k] = [self._mk(a) for a in lst]
            for s in self.snd[k]:
                s.set_volume(self.vol * vols.get(k, 0.8))
        for i in range(5):
            self.music[i] = self._mk(self._song(i, False), 0.8)
        self.music["boss"] = self._mk(self._song(5, True), 0.8)
        self.music["menu"] = self._mk(self._song(6, False, calm=True), 0.8)

    def _song(self, idx, boss=False, calm=False):
        rng = random.Random(idx * 31 + 5)
        bpm = 150 if boss else (96 if calm else 124 + idx * 4)
        step = 60 / bpm / 4
        n_steps = 64
        L = int(SR * step * n_steps)
        out = np.zeros(L + SR)
        roots = [45, 47, 43, 48, 44, 40, 50][idx % 7]
        prog = [0, -4, -2, -5] if not calm else [0, 5, 3, 7]

        def note(m):
            return 440 * 2 ** ((m - 69) / 12)

        def put(i, sig):
            a = int(i * step * SR)
            out[a:a + len(sig)] += sig

        kick = _sweep(110, 40, 0.18) * np.exp(-_t(0.18) * 18)
        snare = np.random.default_rng(idx).uniform(-1, 1, int(SR * 0.14)) * np.exp(-_t(0.14) * 25)
        hat = np.random.default_rng(idx + 9).uniform(-1, 1, int(SR * 0.03)) * np.exp(-_t(0.03) * 90)
        bass_pat = [0, 0, 12, 0, 0, 7, 0, 12] if not calm else [0, None, 7, None, 12, None, 7, None]
        lead_scale = [0, 3, 5, 7, 10, 12]
        for i in range(n_steps):
            bar = i // 16
            root = roots + prog[bar]
            if not calm:
                if i % 4 == 0:
                    put(i, kick * 0.9)
                if i % 8 == 4:
                    put(i, snare * 0.45)
                if boss and i % 16 in (10, 14):
                    put(i, kick * 0.6)
            if i % 2 == 0:
                put(i, hat * (0.12 if calm else 0.18))
            if i % 2 == 0:
                b = bass_pat[(i // 2) % 8]
                if b is not None:
                    d = step * 2 * 0.9
                    f = note(root + b - 12)
                    sig = (np.sign(np.sin(2 * np.pi * f * _t(d))) * 0.5 + np.sin(2 * np.pi * f * _t(d)) * 0.5)
                    put(i, sig * np.exp(-_t(d) * 6) * (0.18 if calm else 0.25))
            if (i % 4 == 2 and rng.random() < (0.35 if not boss else 0.6)) or (calm and i % 8 == 0):
                m = root + 24 + rng.choice(lead_scale)
                d = step * (3 if calm else 1.6)
                f = note(m)
                sig = np.sin(2 * np.pi * f * _t(d)) + 0.3 * np.sin(4 * np.pi * f * _t(d))
                put(i, sig * np.exp(-_t(d) * 5) * 0.13)
        # fold the tail back into the start so the loop is seamless
        tail = out[L:]
        out = out[:L]
        out[:len(tail)] += tail
        return out

    def play(self, name, vol=1.0):
        if not self.ok:
            return
        lst = self.snd.get(name)
        if not lst:
            return
        s = random.choice(lst)
        ch = s.play()
        if ch is not None and vol != 1.0:
            ch.set_volume(max(0.0, min(1.0, vol)))

    def play_music(self, key):
        if not self.ok:
            return
        if key == self.cur_music:
            return
        self.cur_music = key
        if self.chan:
            self.chan.fadeout(300)
            self.chan = None
        if not self.music_on or key is None:
            return
        snd = self.music.get(key)
        if snd:
            snd.set_volume(self.music_vol)
            self.chan = snd.play(loops=-1, fade_ms=400)

    def toggle_music(self):
        self.music_on = not self.music_on
        k = self.cur_music
        self.cur_music = None
        if self.music_on:
            self.play_music(k)
        else:
            if self.chan:
                self.chan.fadeout(200)
            self.chan = None
            self.cur_music = k
