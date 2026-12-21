"""Think Fast - the 50 levels.

Level 1 is the hand-built tutorial. Levels 2-50 are generated from a fixed seed per level, so
every level is always the same map. Every 10th level is a boss fight.
"""
import random
from collections import deque

from items import THEME_ITEMS, LOOT, idef

T = 32          # tile size in px
W = 30          # map width in tiles
H = 19          # map height in tiles
NUM_LEVELS = 50

# solid tiles and how tall their voxel block is
SOLID_H = {"#": 20, "D": 15, "c": 14, "k": 11, "p": 28, "f": 26, "l": 26, "a": 16, "s": 9}
# static things you can search, and how many times
SEARCH_TILES = {"D": 2, "f": 2, "l": 1}
TILE_NAMES = {"D": "Dumpster", "f": "Fridge", "l": "Locker"}

THEMES = {
    "alley": dict(title="The Alleys", floor=(66, 66, 76), floor2=(60, 60, 70), wall=(122, 70, 56),
                  wall_top=(150, 92, 74), bg=(24, 22, 30), music=0),
    "garage": dict(title="Parking Garage", floor=(96, 96, 100), floor2=(90, 90, 94), wall=(128, 128, 136),
                   wall_top=(158, 158, 166), bg=(26, 26, 30), music=1),
    "kitchen": dict(title="The Kitchen", floor=(178, 178, 188), floor2=(150, 126, 128), wall=(206, 204, 192),
                    wall_top=(232, 230, 220), bg=(30, 24, 22), music=2),
    "site": dict(title="Construction Site", floor=(126, 98, 66), floor2=(118, 92, 62), wall=(152, 152, 144),
                 wall_top=(178, 178, 170), bg=(30, 26, 20), music=3),
    "roof": dict(title="Rooftops", floor=(58, 60, 70), floor2=(54, 56, 66), wall=(96, 96, 108),
                 wall_top=(120, 120, 134), bg=(12, 12, 24), music=4),
}

NAMES = {
    2: "Wrong Turn", 3: "Dumpster Row", 4: "Bottle Lane", 5: "Neon Alley", 6: "Rat Run",
    7: "Fire Escape", 8: "Backdoor Brawl", 9: "Last Call", 10: "Big Knuckles",
    11: "Level B2", 12: "Fender Bender", 13: "Oil Slick", 14: "Lights Out", 15: "Valet Gone Wrong",
    16: "Ticket Booth", 17: "Echo Chamber", 18: "Ramp Rush", 19: "Pay at Exit", 20: "Axle",
    21: "Rush Hour", 22: "Order Up", 23: "Hot Pans", 24: "Walk-in Freezer", 25: "Food Fight",
    26: "Dish Pit", 27: "Too Many Cooks", 28: "Grease Fire", 29: "Closing Time", 30: "Chef Cleaver",
    31: "Hard Hat Area", 32: "Rebar Rumble", 33: "Cement Mixer", 34: "Scaffolding", 35: "Lunch Break",
    36: "Wet Paint", 37: "Danger Zone", 38: "Overtime", 39: "Demolition", 40: "Foreman Rusty",
    41: "Up the Stairs", 42: "AC Units", 43: "Satellite Row", 44: "Water Tower", 45: "Blackout",
    46: "Helipad", 47: "Skylight", 48: "Storm Clouds", 49: "The Edge", 50: "The Kingpin",
}

# skin, shirt, pants, hair
VIP_LOOKS = [
    dict(skin=(232, 190, 150), shirt=(250, 214, 60), pants=(70, 90, 150), hair=(110, 70, 40)),
    dict(skin=(150, 105, 70), shirt=(240, 240, 240), pants=(60, 60, 70), hair=(30, 24, 20)),
    dict(skin=(240, 205, 175), shirt=(200, 120, 200), pants=(110, 80, 120), hair=(220, 220, 225)),
    dict(skin=(196, 150, 110), shirt=(90, 200, 220), pants=(50, 70, 110), hair=(60, 40, 30)),
    dict(skin=(110, 76, 52), shirt=(250, 150, 60), pants=(80, 80, 90), hair=(20, 18, 16)),
    dict(skin=(226, 178, 140), shirt=(120, 200, 110), pants=(140, 110, 80), hair=(200, 150, 60)),
]
VIP_NAMES = ["Dave", "Grandma Rose", "Mr. Fig", "Lil' Tim", "Officer Pudding", "Aunt Linda", "Gary",
             "The Mailman", "Professor Beans", "Coach Wendell", "Pizza Guy", "Ms. Patel", "Uncle Ray",
             "Tiny Tony", "Nurse Joy", "Old Man Hollis", "Kevin", "Barista Bea", "Your Landlord", "Chuck"]

BOSSES = {
    10: dict(name="Big Knuckles", hp=34, moves=("slam", "charge"),
             look=dict(skin=(210, 160, 120), shirt=(150, 30, 30), pants=(40, 40, 50), hair=(20, 20, 20), band=(250, 210, 60))),
    20: dict(name="Axle", hp=40, moves=("charge", "throw"), throw_kind="tire",
             look=dict(skin=(170, 120, 85), shirt=(60, 70, 140), pants=(40, 40, 46), hair=(70, 50, 30), band=(240, 120, 30))),
    30: dict(name="Chef Cleaver", hp=42, moves=("slam", "throw"), throw_kind="cleaver",
             look=dict(skin=(236, 196, 160), shirt=(240, 240, 240), pants=(50, 50, 56), hair=(240, 240, 240), band=(200, 40, 40))),
    40: dict(name="Foreman Rusty", hp=44, moves=("slam", "charge"), armor=5,
             look=dict(skin=(200, 140, 100), shirt=(240, 140, 30), pants=(60, 80, 130), hair=(150, 70, 30), band=(242, 200, 46))),
    50: dict(name="The Kingpin", hp=48, moves=("slam", "charge", "throw", "summon"), throw_kind="bottle",
             look=dict(skin=(226, 186, 150), shirt=(30, 30, 36), pants=(30, 30, 36), hair=(10, 10, 10), band=(220, 190, 60))),
}

MODS = {}
for _n in (6, 9, 13, 16, 18, 22, 25, 27, 29, 32, 34, 36, 39, 42, 44, 46, 48, 49):
    MODS.setdefault(_n, []).append("waves")
for _n in (14, 17, 43, 45, 47, 49):
    MODS.setdefault(_n, []).append("dark")
for _n in (8, 19, 26, 35, 41, 48):
    MODS.setdefault(_n, []).append("two")
for _n in (23, 33, 38, 44):
    MODS.setdefault(_n, []).append("scarce")
for _n in (12, 21, 28, 37, 46):
    MODS.setdefault(_n, []).append("panic")

MOD_TEXT = {
    "waves": "Reinforcements are on the way.",
    "dark": "The lights are out. Stay close.",
    "two": "TWO people need saving!",
    "scarce": "Slim pickings. Search everything.",
    "panic": "{vip} panics and runs around.",
}

TIPS = [
    "Trash cans and crates often hide something better inside.",
    "Hit an enemy and they come after YOU instead. Pull them off!",
    "Heavy things (crates, chairs, trash cans) knock enemies flat.",
    "Careful! Thrown stuff can hit the person you're protecting.",
    "Explosive barrels hurt EVERYONE nearby. Aim well.",
    "Banana peels make enemies slip. Throw one in their path.",
    "A paint can splash blinds everybody it hits.",
    "Hold SHIFT to slow time when it gets crazy.",
    "A hard hat blocks two hits.",
    "Throwers pick bottles up to reload. Grab them first!",
    "Scavengers (purple) steal weapons off the floor.",
    "A thrown weapon that misses can be picked up again.",
    "Fire extinguishers spray a cloud that stuns everyone in front of you.",
    "Watch for the red ! - that's a punch coming. Roll away with SPACE.",
    "Donuts heal one heart.",
    "Bosses that charge get dazed if they hit a wall.",
    "Press R to restart instantly.",
]


def theme_for(n):
    return ("alley", "garage", "kitchen", "site", "roof")[min(4, (n - 1) // 10)]


def center(c, r):
    return (c * T + T / 2, r * T + T / 2)


def empty_grid():
    g = [["."] * W for _ in range(H)]
    for c in range(W):
        g[0][c] = g[H - 1][c] = "#"
    for r in range(H):
        g[r][0] = g[r][W - 1] = "#"
    return g


def rect(g, c, r, w, h, ch):
    for rr in range(r, r + h):
        for cc in range(c, c + w):
            if 1 <= cc < W - 1 and 1 <= rr < H - 1:
                g[rr][cc] = ch


def bfs(g, start):
    dist = {start: 0}
    q = deque([start])
    while q:
        c, r = q.popleft()
        for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nc, nr = c + dc, r + dr
            if 0 <= nc < W and 0 <= nr < H and g[nr][nc] == "." and (nc, nr) not in dist:
                dist[(nc, nr)] = dist[(c, r)] + 1
                q.append((nc, nr))
    return dist


def keep_largest_region(g):
    seen = set()
    best = set()
    for r in range(H):
        for c in range(W):
            if g[r][c] == "." and (c, r) not in seen:
                reg = set(bfs(g, (c, r)))
                seen |= reg
                if len(reg) > len(best):
                    best = reg
    for r in range(H):
        for c in range(W):
            if g[r][c] == "." and (c, r) not in best:
                g[r][c] = "s" if r not in (0, H - 1) else "#"


def gen_grid(theme, rng):
    g = empty_grid()

    def free(c, r):
        return 1 <= c < W - 1 and 1 <= r < H - 1 and g[r][c] == "."

    if theme == "alley":
        for _ in range(rng.randint(3, 5)):
            w, d = rng.randint(2, 4), rng.randint(2, 4)
            c = rng.randint(4, W - 4 - w)
            if rng.random() < 0.5:
                rect(g, c, 1, w, d, "#")
            else:
                rect(g, c, H - 1 - d, w, d, "#")
        for _ in range(rng.randint(2, 3)):
            c = rng.randint(2, W - 4)
            r = 1 if rng.random() < 0.5 else H - 2
            if free(c, r) and free(c + 1, r):
                g[r][c] = g[r][c + 1] = "D"
        for _ in range(rng.randint(2, 4)):
            c, r = rng.randint(3, W - 4), rng.randint(3, H - 4)
            if free(c, r):
                g[r][c] = "s"
    elif theme == "garage":
        for r in (4, 9, 14):
            for c in range(3, W - 2, 6):
                if rng.random() < 0.85:
                    g[r][c] = "p"
        for _ in range(rng.randint(6, 9)):
            c, r = rng.randint(2, W - 4), rng.randint(2, H - 3)
            if all(free(cc, rr) for cc in range(c - 1, c + 3) for rr in range(r - 1, r + 2)):
                g[r][c] = g[r][c + 1] = "c"
    elif theme == "kitchen":
        for _ in range(rng.randint(2, 3)):
            c = rng.randint(2, W - 3)
            if free(c, 1):
                g[1][c] = "f"
        for _ in range(rng.randint(3, 5)):
            w = rng.randint(3, 6)
            c, r = rng.randint(3, W - 3 - w), rng.randint(3, H - 4)
            if all(free(cc, rr) for cc in range(c - 1, c + w + 1) for rr in range(r - 1, r + 2)):
                rect(g, c, r, w, 1, "k")
    elif theme == "site":
        for _ in range(rng.randint(5, 8)):
            L = rng.randint(2, 5)
            c, r = rng.randint(3, W - 4), rng.randint(3, H - 4)
            if rng.random() < 0.5:
                rect(g, c, r, L, 1, "#")
            else:
                rect(g, c, r, 1, L, "#")
        for _ in range(rng.randint(3, 6)):
            c, r = rng.randint(2, W - 3), rng.randint(2, H - 3)
            if free(c, r):
                g[r][c] = "s"
        for _ in range(rng.randint(1, 2)):
            c = rng.randint(2, W - 3)
            if free(c, 1):
                g[1][c] = "l"
    else:  # roof
        for _ in range(rng.randint(3, 5)):
            c, r = rng.randint(2, W - 4), rng.randint(2, H - 4)
            if all(free(cc, rr) for cc in range(c - 1, c + 3) for rr in range(r - 1, r + 3)):
                rect(g, c, r, 2, 2, "a")
        for _ in range(rng.randint(3, 5)):
            c, r = rng.randint(2, W - 3), rng.randint(2, H - 3)
            if free(c, r):
                g[r][c] = "s"
        if rng.random() < 0.6:
            c = rng.randint(2, W - 3)
            if free(c, H - 2):
                g[H - 2][c] = "l"
    keep_largest_region(g)
    return g


def roster(n, rng, count):
    pool = [("thug", 6)]
    if n >= 4:
        pool.append(("runner", 3))
    if n >= 7:
        pool.append(("brute", 2))
    if n >= 12:
        pool.append(("thrower", 2))
    if n >= 16:
        pool.append(("scav", 2))
    tot = sum(w for _, w in pool)
    out = ["thug"]
    brutes = 0
    while len(out) < count:
        x = rng.uniform(0, tot)
        for k, w in pool:
            x -= w
            if x <= 0:
                break
        if k == "brute":
            if brutes >= max(1, count // 4):
                k = "thug"
            else:
                brutes += 1
        out.append(k)
    rng.shuffle(out)
    return out


def pick_item(theme, rng, light=False):
    pool = THEME_ITEMS[theme]
    keys = [k for k in pool if not light or (not idef(k)["heavy"] and idef(k)["special"] in (None, "spray"))]
    tot = sum(pool[k] for k in keys)
    x = rng.uniform(0, tot)
    for k in keys:
        x -= pool[k]
        if x <= 0:
            return k
    return keys[-1]


def contents_for(kind, rng):
    if not idef(kind)["container"]:
        return None
    return [rng.choice(LOOT[kind])]


def tutorial():
    g = empty_grid()
    rect(g, 15, 1, 1, 5, "#")
    rect(g, 15, 13, 1, 5, "#")
    rect(g, 1, 1, 3, 2, "#")
    rect(g, 1, 16, 4, 2, "#")
    g[1][20] = g[1][21] = "D"
    g[17][24] = g[17][25] = "D"
    g[12][7] = "s"
    items = [
        dict(kind="bottle", pos=center(6, 9)),
        dict(kind="trashcan", pos=center(12, 13), contents=["pipe"]),
        dict(kind="plank", pos=center(18, 4)),
        dict(kind="brick", pos=center(19, 14)),
        dict(kind="cone", pos=center(17, 10)),
        dict(kind="chair", pos=center(27, 5)),
        dict(kind="donut", pos=center(4, 15)),
    ]
    return dict(
        n=1, name="Think Fast 101", theme="alley", tutorial=True,
        grid=["".join(row) for row in g],
        player=center(3, 9),
        vips=[dict(pos=center(23, 9), name="Dave", look=0)],
        enemies=[dict(kind="thug", pos=center(22, 8), t=0), dict(kind="thug", pos=center(24, 10), t=0)],
        dummy=center(10, 6),
        items=items, time=90, vip_hp=40, mods=[],
        tip="Follow the instructions at the bottom of the screen.",
    )


def build(n):
    if n == 1:
        return tutorial()
    rng = random.Random(n * 7919 + 13)
    theme = theme_for(n)
    boss = BOSSES.get(n)
    mods = list(MODS.get(n, []))

    if boss:
        count = 2 + n // 12
    else:
        count = min(12, 3 + n // 5 + (1 if n >= 25 else 0))
    if "two" in mods:
        count += 1
    count = min(count, 13)

    for _attempt in range(200):
        g = gen_grid(theme, rng)
        free = [(c, r) for r in range(1, H - 1) for c in range(1, W - 1) if g[r][c] == "."]
        fset = set(free)
        open8 = [(c, r) for (c, r) in free
                 if all((c + dc, r + dr) in fset for dc in (-1, 0, 1) for dr in (-1, 0, 1))]
        cand = [(c, r) for (c, r) in open8 if 9 <= c <= 21 and 5 <= r <= 13]
        if not cand:
            continue
        vip = rng.choice(cand)
        vd = bfs(g, vip)
        pc = [cell for cell in open8 if 10 <= vd.get(cell, 0) <= 17]
        if not pc:
            continue
        pl = rng.choice(pc)
        vips = [vip]
        if "two" in mods:
            c2 = [cell for cell in open8 if 6 <= vd.get(cell, 0) <= 10 and abs(cell[0] - pl[0]) + abs(cell[1] - pl[1]) >= 7]
            if not c2:
                continue
            vips.append(rng.choice(c2))
        break
    pd = bfs(g, pl)
    used = set([pl] + vips)

    def take(cands):
        cands = [cell for cell in cands if cell not in used]
        if not cands:
            cands = [cell for cell in free if cell not in used]
        cell = rng.choice(cands)
        used.add(cell)
        return cell

    def jit(cell):
        x, y = center(*cell)
        return (x + rng.uniform(-6, 6), y + rng.uniform(-6, 6))

    kinds = roster(n, rng, count)
    wave_n = int(round(count * 0.4)) if "waves" in mods else 0
    enemies = []
    near_n = max(2, int(round((count - wave_n) * 0.6)))
    for i, k in enumerate(kinds):
        if i < wave_n:
            edge = [cell for cell in free if (cell[0] in (1, W - 2) or cell[1] in (1, H - 2)) and pd.get(cell, 0) >= 9]
            t = 16 + 14 * (i % 2) + rng.uniform(0, 4)
            enemies.append(dict(kind=k, pos=jit(take(edge)), t=t))
        elif i < wave_n + near_n:
            v = vips[i % len(vips)]
            vdd = bfs(g, v)
            near = [cell for cell in free if 1 <= vdd.get(cell, 99) <= 2]
            enemies.append(dict(kind=k, pos=jit(take(near)), t=0))
        else:
            far = [cell for cell in free if vd.get(cell, 0) >= 3 and pd.get(cell, 0) >= 7]
            enemies.append(dict(kind=k, pos=jit(take(far)), t=0))
    if boss:
        near = [cell for cell in free if 2 <= vd.get(cell, 99) <= 3]
        enemies.insert(0, dict(kind="boss", pos=center(*take(near)), t=0, boss=n))

    # items
    n_items = 10 + rng.randint(0, 3) - n // 15
    n_cont = 2 + rng.randint(0, 1)
    if "scarce" in mods:
        n_items = 4
        n_cont = 4
    items = []
    starters = [cell for cell in free if 1 <= pd.get(cell, 99) <= 4]
    for _ in range(2):
        items.append(dict(kind=pick_item(theme, rng, light=True), pos=jit(take(starters))))
    cont_kinds = [k for k in THEME_ITEMS[theme] if idef(k)["container"]] or ["crate"]
    spread = [cell for cell in free if vd.get(cell, 0) >= 2 and pd.get(cell, 0) >= 2]
    for _ in range(n_cont):
        k = rng.choice(cont_kinds)
        items.append(dict(kind=k, pos=center(*take(spread)), contents=contents_for(k, rng)))
    while len(items) < n_items + n_cont:
        k = pick_item(theme, rng)
        if "scarce" in mods and idef(k)["container"]:
            continue
        items.append(dict(kind=k, pos=jit(take(spread)), contents=contents_for(k, rng)))

    names = rng.sample(VIP_NAMES, len(vips))
    looks = rng.sample(range(len(VIP_LOOKS)), len(vips))
    vip_hp = 60 if boss else 36 + 5 * count
    time = 160 if boss else min(150, 55 + 8 * count)
    if "dark" in mods:
        time += 10
    return dict(
        n=n, name=NAMES[n], theme=theme, tutorial=False,
        grid=["".join(row) for row in g],
        player=center(*pl),
        vips=[dict(pos=center(*v), name=nm, look=lk) for v, nm, lk in zip(vips, names, looks)],
        enemies=enemies, items=items, time=time, vip_hp=vip_hp, mods=mods,
        boss=boss["name"] if boss else None,
        tip=TIPS[(n * 5) % len(TIPS)],
    )
