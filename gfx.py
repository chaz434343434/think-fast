"""Think Fast - voxel drawing helpers (everything is little shaded cubes)."""
import math
import pygame

WHITE = (255, 255, 255)
_fonts = {}
_shadow_cache = {}
_vtext_cache = {}
_text_cache = {}


def font(size, bold=True):
    key = (size, bold)
    if key not in _fonts:
        f = pygame.font.Font(None, size)
        f.set_bold(bold)
        _fonts[key] = f
    return _fonts[key]


def text(s, msg, x, y, size=22, col=WHITE, anchor="topleft", shadow=True):
    key = (msg, size, col, shadow)
    img = _text_cache.get(key)
    if img is None:
        f = font(size)
        fg = f.render(msg, True, col)
        if shadow:
            img = pygame.Surface((fg.get_width() + 2, fg.get_height() + 2), pygame.SRCALPHA)
            img.blit(f.render(msg, True, (0, 0, 0)), (2, 2))
            img.blit(fg, (0, 0))
        else:
            img = fg
        if len(_text_cache) > 600:
            _text_cache.clear()
        _text_cache[key] = img
    r = img.get_rect(**{anchor: (int(x), int(y))})
    s.blit(img, r)
    return r


def shade(c, f):
    return (max(0, min(255, int(c[0] * f))), max(0, min(255, int(c[1] * f))), max(0, min(255, int(c[2] * f))))


def mix(a, b, t):
    return (int(a[0] + (b[0] - a[0]) * t), int(a[1] + (b[1] - a[1]) * t), int(a[2] + (b[2] - a[2]) * t))


def vox(s, cx, cy, z, w, d, h, col, flash=False, outline=True):
    """A cube whose footprint is centred on (cx, cy), lifted z px off the ground, h px tall."""
    if flash:
        col = WHITE
    x = int(round(cx - w / 2))
    w = max(1, int(round(w)))
    d = max(1, int(round(d)))
    h = max(0, int(round(h)))
    ty = int(round(cy - d / 2 - z - h))
    if h > 0:
        pygame.draw.rect(s, shade(col, 0.74), (x, ty + d, w, h))
    pygame.draw.rect(s, shade(col, 1.14), (x, ty, w, d))
    if outline and w > 3:
        pygame.draw.rect(s, shade(col, 0.42), (x, ty, w, d + h), 1)


def shape(s, voxels, x, y, z=0, flash=False, sc=1.0, dim=1.0):
    for (dx, dy, dz, w, d, h, col) in voxels:
        if dim != 1.0:
            col = shade(col, dim)
        vox(s, x + dx * sc, y + dy * sc, z + dz * sc, w * sc, d * sc, h * sc, col, flash)


def shadow(s, x, y, rw, rh=None, alpha=80):
    rh = rh or max(3, rw // 2)
    key = (int(rw), int(rh), alpha)
    img = _shadow_cache.get(key)
    if img is None:
        img = pygame.Surface((key[0] * 2, key[1] * 2), pygame.SRCALPHA)
        pygame.draw.ellipse(img, (0, 0, 0, alpha), img.get_rect())
        _shadow_cache[key] = img
    s.blit(img, (int(x - key[0]), int(y - key[1])))


def person(s, x, y, look, fx, fy, phase=0.0, moving=False, pose="stand", flash=False, sc=1.0,
           arm=0.0, hat=None, dim=1.0, paint=None):
    """Blocky person with feet at (x, y). arm 0..1 raises the arms (wind-up)."""
    skin, shirt, pants, hair = look["skin"], look["shirt"], look["pants"], look["hair"]
    if dim != 1.0:
        skin, shirt, pants, hair = (shade(c, dim) for c in (skin, shirt, pants, hair))
    S = sc
    if pose in ("down", "ko"):
        _lying(s, x, y, skin, shirt, pants, hair, fx, flash, S, pose, look.get("band"))
        return
    if pose == "roll":
        k = math.sin(phase)
        vox(s, x, y, 0, 13 * S, 10 * S, 11 * S, shirt, flash)
        vox(s, x + k * 4 * S, y, 6 * S + abs(k) * 3, 8 * S, 6 * S, 6 * S, skin if k > 0 else hair, flash)
        return
    bob = abs(math.sin(phase)) * 1.5 * S if moving else 0
    lg = math.sin(phase) * 3 * S if moving else 0
    crouch = 7 * S if pose == "cower" else 0
    # legs
    legs = []
    for i, sg in ((0, -1), (1, 1)):
        o = lg if i == 0 else -lg
        legs.append((y + o * fy * 0.6, x + sg * 3 * S + o * fx * 0.8))
    legs.sort()
    for ly, lx in legs:
        vox(s, lx, ly, 0, 4 * S, 3 * S, max(2, 8 * S - crouch), pants, flash)
    tz = 8 * S - crouch + bob
    vox(s, x, y, tz, 12 * S, 6 * S, 11 * S, shirt, flash)
    if paint:
        vox(s, x + 2 * S, y + 1, tz + 6 * S, 6 * S, 6.5 * S, 4 * S, paint, False, False)
    hz = 19 * S - crouch + bob
    # arms
    for sg in (-1, 1):
        if pose == "cower":
            az = hz + 4 * S
            ax = x + sg * 5 * S
        else:
            lift = arm * (8 * S if sg == (1 if fx >= 0 else -1) else 3 * S)
            az = tz + 1 * S + lift
            ax = x + sg * 8 * S
        vox(s, ax, y, az + 3 * S, 3 * S, 3 * S, 7 * S, shirt, flash)
        vox(s, ax, y, az, 3 * S, 3 * S, 3 * S, skin, flash)
    # head
    vox(s, x, y, hz, 10 * S, 8 * S, 9 * S, skin, flash)
    if fy < -0.45:
        vox(s, x, y, hz + 2 * S, 10.4 * S, 8.4 * S, 7 * S, hair, flash)
    vox(s, x, y, hz + 9 * S, 10 * S, 8 * S, 2 * S, hair, flash)
    band = look.get("band")
    if band and hat is None:
        vox(s, x, y, hz + 6 * S, 10.6 * S, 8.6 * S, 2 * S, band if not flash else WHITE, False)
    if hat:
        vox(s, x, y, hz + 9 * S, 12 * S, 10 * S, 2 * S, hat, flash)
        vox(s, x, y, hz + 11 * S, 9 * S, 7 * S, 3 * S, hat, flash)
    if fy > -0.45 and not flash:
        ey = int(y - hz - 5 * S + 3 * S)
        e = (2 * S) if S >= 1 else 2
        ex = x + fx * 2.5 * S
        col = (20, 20, 26)
        if abs(fx) > 0.75:
            pygame.draw.rect(s, col, (int(ex + fx * 1.5 * S - e / 2), ey, int(e), int(e)))
        else:
            pygame.draw.rect(s, col, (int(ex - 3 * S), ey, int(e), int(e)))
            pygame.draw.rect(s, col, (int(ex + 1 * S), ey, int(e), int(e)))


def _lying(s, x, y, skin, shirt, pants, hair, fx, flash, S, pose, band):
    dr = 1 if fx >= 0 else -1
    if pose == "ko":
        skin, shirt, pants, hair = (shade(c, 0.7) for c in (skin, shirt, pants, hair))
    vox(s, x - dr * 10 * S, y, 0, 9 * S, 7 * S, 4 * S, pants, flash)
    vox(s, x, y, 0, 11 * S, 9 * S, 5 * S, shirt, flash)
    vox(s, x + dr * 10 * S, y, 0, 8 * S, 8 * S, 6 * S, skin, flash)
    vox(s, x + dr * 14 * S, y, 0, 2 * S, 8 * S, 6 * S, hair, flash)
    if pose == "ko" and not flash:
        ex = int(x + dr * 10 * S)
        ey = int(y - 6 * S - 4 * S)
        for o in (-2, 2):
            cx = ex + o * S
            pygame.draw.line(s, (20, 20, 26), (cx - 1, ey - 1), (cx + 1, ey + 1))
            pygame.draw.line(s, (20, 20, 26), (cx - 1, ey + 1), (cx + 1, ey - 1))


def stars(s, x, y, t, n=3, col=(255, 230, 80)):
    for i in range(n):
        a = t * 5 + i * math.tau / n
        sx = x + math.cos(a) * 10
        sy = y + math.sin(a) * 4
        pygame.draw.rect(s, col, (int(sx) - 1, int(sy) - 1, 3, 3))


def dummy(s, x, y, flash=False, wobble=0.0):
    vox(s, x, y, 0, 14, 12, 3, (60, 60, 66), flash)
    vox(s, x + wobble, y, 3, 4, 4, 8, (90, 90, 96), flash)
    vox(s, x + wobble * 1.6, y, 9, 12, 10, 18, (176, 70, 46), flash)
    vox(s, x + wobble * 1.6, y, 15, 12.6, 10.6, 2, (230, 210, 160), flash)
    vox(s, x + wobble * 2, y, 27, 9, 8, 7, (200, 170, 120), flash)


def held_stick(s, hx, hy, ang, spec, flash=False):
    L, wd, col, tip = spec
    if flash:
        col = WHITE
    ca, sa = math.cos(ang), math.sin(ang) * 0.72
    ex, ey = hx + ca * L, hy + sa * L
    pygame.draw.line(s, shade(col, 0.5), (hx, hy + 1), (ex, ey + 1), wd + 1)
    pygame.draw.line(s, col, (hx, hy), (ex, ey), wd)
    if tip == "pan":
        pygame.draw.circle(s, (50, 50, 58), (int(ex + ca * 5), int(ey + sa * 5)), 6)
        pygame.draw.circle(s, (90, 90, 100), (int(ex + ca * 5), int(ey + sa * 5)), 6, 1)
    elif tip == "pot":
        vox(s, ex + ca * 5, ey + 4, 0, 10, 8, 7, (190, 196, 206), flash)
    elif tip == "blade":
        pygame.draw.circle(s, (200, 205, 215), (int(ex + ca * 3), int(ey + sa * 3)), 5)
    elif tip == "cone":
        pygame.draw.polygon(s, (238, 122, 32), [(hx, hy - 6), (hx - 4, hy + 3), (hx + 4, hy + 3)])
    elif tip in ("jaw", "spade", "sign", "tray"):
        c2 = (210, 52, 48) if tip == "sign" else (190, 196, 206)
        r = 6 if tip in ("sign", "tray") else 4
        pygame.draw.rect(s, c2, (int(ex - r), int(ey - r), r * 2, r * 2))
        pygame.draw.rect(s, shade(c2, 0.5), (int(ex - r), int(ey - r), r * 2, r * 2), 1)
    elif tip == "nozzle":
        pygame.draw.line(s, (30, 30, 34), (ex, ey), (ex + ca * 6, ey + sa * 6), 2)
    elif tip == "knob":
        pygame.draw.circle(s, shade(col, 0.8), (int(ex), int(ey)), 3)


def vtext(msg, px=4, col=(255, 200, 60), size=16):
    """Text built out of voxels (cached)."""
    key = (msg, px, col, size)
    if key in _vtext_cache:
        return _vtext_cache[key]
    f = pygame.font.Font(None, size)
    f.set_bold(True)
    m = f.render(msg, False, (255, 255, 255))
    mw, mh = m.get_size()
    depth = max(2, px // 2 + 1)
    out = pygame.Surface((mw * px + 2, mh * px + depth + 2), pygame.SRCALPHA)
    top = shade(col, 1.15)
    side = shade(col, 0.6)
    edge = shade(col, 0.35)
    for yy in range(mh):
        for xx in range(mw):
            if m.get_at((xx, yy))[0] > 100:
                pygame.draw.rect(out, side, (xx * px, yy * px + depth, px, px))
    for yy in range(mh):
        for xx in range(mw):
            if m.get_at((xx, yy))[0] > 100:
                pygame.draw.rect(out, top, (xx * px, yy * px, px, px))
                if xx == 0 or m.get_at((xx - 1, yy))[0] <= 100:
                    pygame.draw.line(out, edge, (xx * px, yy * px), (xx * px, yy * px + px - 1))
                if yy == 0 or m.get_at((xx, yy - 1))[0] <= 100:
                    pygame.draw.line(out, shade(col, 1.45), (xx * px, yy * px), (xx * px + px - 1, yy * px))
    _vtext_cache[key] = out
    return out


def heart(s, x, y, full=True, armor=False):
    col = (232, 52, 60) if full else (70, 40, 46)
    if armor:
        col = (242, 200, 46)
    pat = ["01100110", "11111111", "11111111", "01111110", "00111100", "00011000"]
    for r, row in enumerate(pat):
        for c, ch in enumerate(row):
            if ch == "1":
                pygame.draw.rect(s, col, (x + c * 2, y + r * 2, 2, 2))
    if full:
        pygame.draw.rect(s, shade(col, 1.4), (x + 2, y + 2, 2, 2))
