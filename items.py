"""Think Fast - every improvised weapon in the game.

Fields (all optional except name):
  melee   damage when swung (None = left click throws it instead)
  dur     hits before it breaks
  throw   damage when it hits something after a throw
  reach   swing reach in px      swing  swing time (s)     arc  half-angle of the swing (deg)
  knock   knockback px/s         kd     knocks enemies flat  stun  extra stun seconds
  heavy   carried over your head, slower, thrown hits knock enemies down
  glass   shatters when thrown   breaks_to  what's left in your hand when it breaks
  hit     sound when it connects
  special spray | explode | splash | trap | pierce | food | armor
  container  can be searched (contents rolled from LOOT)
  shape   voxels (dx, dy, z, w, d, h, color), back to front
  held    (length, width, color, tip) how it's drawn in one hand
"""

GREEN = (64, 150, 78)
GLASS = (130, 205, 140)
GRAY = (150, 156, 166)
DGRAY = (88, 92, 102)
STEEL = (190, 196, 206)
BROWN = (146, 98, 56)
DBROWN = (98, 64, 38)
ORANGE = (238, 122, 32)
WHITE = (236, 236, 236)
RED = (200, 52, 48)
YELLOW = (242, 200, 46)
BLACK = (36, 36, 42)
BRICK = (172, 72, 52)
PINK = (236, 128, 176)

ITEMS = {
    "fists": dict(name="Fists", melee=1, reach=20, swing=0.2, arc=55, knock=70, hit="punch"),

    "bottle": dict(name="Bottle", melee=2, dur=1, throw=3, reach=24, swing=0.24, arc=55, knock=80,
                   glass=True, breaks_to="broken_bottle", hit="glass",
                   held=(11, 3, GREEN, "neck"),
                   shape=[(0, 0, 0, 4, 4, 7, GREEN), (0, 0, 7, 2, 2, 4, GLASS)]),
    "broken_bottle": dict(name="Broken Bottle", melee=3, dur=2, throw=2, reach=22, swing=0.22, arc=50,
                          knock=60, glass=True, hit="glass", held=(8, 3, GREEN, "jag"),
                          shape=[(0, 0, 0, 4, 4, 5, GREEN)]),
    "brick": dict(name="Brick", melee=2, dur=3, throw=4, reach=22, swing=0.3, arc=55, knock=120, hit="thud",
                  held=(6, 6, BRICK, None), shape=[(0, 0, 0, 9, 5, 5, BRICK)]),
    "pipe": dict(name="Pipe", melee=3, dur=7, throw=3, reach=34, swing=0.32, arc=60, knock=130, hit="clang",
                 held=(22, 3, GRAY, None), shape=[(0, 0, 0, 18, 3, 3, GRAY)]),
    "plank": dict(name="Plank", melee=2, dur=4, throw=2, reach=36, swing=0.34, arc=75, knock=120, hit="crack",
                  held=(24, 4, BROWN, None), shape=[(0, 0, 0, 20, 5, 3, BROWN)]),
    "bat": dict(name="Bat", melee=3, dur=6, throw=2, reach=34, swing=0.3, arc=62, knock=150, hit="crack",
                held=(20, 4, (200, 160, 100), "knob"), shape=[(0, 0, 0, 17, 4, 4, (200, 160, 100))]),
    "cone": dict(name="Traffic Cone", melee=1, dur=4, throw=1, reach=24, swing=0.24, arc=60, knock=160,
                 stun=0.6, hit="thud", held=(10, 6, ORANGE, "cone"),
                 shape=[(0, 0, 0, 10, 9, 2, BLACK), (0, 0, 2, 6, 6, 5, ORANGE), (0, 0, 7, 4, 4, 4, WHITE),
                        (0, 0, 11, 2, 2, 3, ORANGE)]),
    "sign": dict(name="Street Sign", melee=3, dur=5, throw=3, reach=40, swing=0.38, arc=70, knock=170,
                 hit="clang", held=(26, 3, GRAY, "sign"),
                 shape=[(0, 0, 0, 22, 3, 2, GRAY), (11, 0, 0, 6, 8, 2, RED)]),
    "shovel": dict(name="Shovel", melee=3, dur=6, throw=3, reach=38, swing=0.34, arc=65, knock=150,
                   hit="clang", held=(24, 3, BROWN, "spade"),
                   shape=[(0, 0, 0, 16, 3, 3, BROWN), (10, 0, 0, 6, 7, 2, GRAY)]),
    "wrench": dict(name="Wrench", melee=3, dur=8, throw=3, reach=26, swing=0.26, arc=55, knock=120,
                   hit="clang", held=(13, 3, STEEL, "jaw"), shape=[(0, 0, 0, 12, 3, 3, STEEL), (6, 0, 0, 3, 6, 3, STEEL)]),
    "chair": dict(name="Chair", melee=3, dur=2, throw=3, reach=30, swing=0.45, arc=70, knock=180, kd=True,
                  heavy=True, breaks_to="chair_leg", hit="crack",
                  shape=[(-4, -4, 0, 2, 2, 8, DBROWN), (4, -4, 0, 2, 2, 8, DBROWN), (-4, 4, 0, 2, 2, 8, DBROWN),
                         (4, 4, 0, 2, 2, 8, DBROWN), (0, 0, 8, 12, 11, 2, BROWN), (0, -5, 10, 12, 2, 9, BROWN)]),
    "chair_leg": dict(name="Chair Leg", melee=2, dur=3, throw=2, reach=26, swing=0.24, arc=55, knock=100,
                      hit="crack", held=(13, 3, DBROWN, None), shape=[(0, 0, 0, 12, 3, 3, DBROWN)]),
    "trashcan": dict(name="Trash Can", melee=2, dur=3, throw=4, reach=30, swing=0.5, arc=65, knock=200, kd=True,
                     heavy=True, container=True, hit="clang",
                     shape=[(0, 0, 0, 13, 11, 14, (120, 128, 136)), (0, 0, 14, 15, 13, 2, (96, 102, 110)),
                            (0, 0, 16, 4, 3, 2, (96, 102, 110))]),
    "crate": dict(name="Crate", melee=2, dur=2, throw=4, reach=30, swing=0.5, arc=65, knock=200, kd=True,
                  heavy=True, container=True, breaks_to="plank", hit="crack",
                  shape=[(0, 0, 0, 15, 13, 13, (178, 128, 72)), (0, 0, 13, 15, 13, 1, (150, 104, 58))]),
    "toolbox": dict(name="Toolbox", melee=2, dur=3, throw=4, reach=26, swing=0.45, arc=60, knock=180, kd=True,
                    heavy=True, container=True, hit="clang",
                    shape=[(0, 0, 0, 14, 8, 8, RED), (0, 0, 8, 6, 2, 3, BLACK)]),
    "barrel": dict(name="Explosive Barrel", throw=5, heavy=True, special="explode", hit="boom",
                   shape=[(0, 0, 0, 12, 11, 15, RED), (0, 0, 6, 12.5, 11.5, 3, YELLOW), (0, 0, 15, 12, 11, 1, (150, 40, 36))]),
    "tire": dict(name="Tire", melee=2, dur=4, throw=3, reach=28, swing=0.42, arc=65, knock=160, kd=True,
                 heavy=True, special="pierce", hit="thud",
                 shape=[(0, 0, 0, 16, 14, 5, BLACK), (0, 0, 5, 7, 6, 0.5, (70, 70, 76))]),
    "extinguisher": dict(name="Fire Extinguisher", melee=2, dur=4, throw=3, reach=24, swing=0.3, arc=55,
                         knock=120, special="spray", charges=3, hit="clang", held=(12, 6, RED, "nozzle"),
                         shape=[(0, 0, 0, 6, 6, 13, RED), (0, 0, 13, 3, 3, 3, BLACK)]),
    "pan": dict(name="Frying Pan", melee=3, dur=9, throw=2, reach=28, swing=0.28, arc=60, knock=140, stun=0.5,
                hit="clang", held=(12, 3, BLACK, "pan"),
                shape=[(-6, 0, 0, 8, 3, 2, BLACK), (3, 0, 0, 11, 10, 3, (52, 52, 60))]),
    "pot": dict(name="Pot", melee=3, dur=6, throw=3, reach=26, swing=0.32, arc=60, knock=140, hit="clang",
                held=(9, 3, STEEL, "pot"), shape=[(0, 0, 0, 12, 11, 9, STEEL), (8, 0, 6, 4, 2, 2, BLACK)]),
    "cleaver": dict(name="Cleaver", melee=4, dur=3, throw=3, reach=24, swing=0.24, arc=50, knock=90, hit="clang",
                    held=(10, 3, BLACK, "blade"), shape=[(-4, 0, 0, 6, 3, 2, BLACK), (3, 0, 0, 8, 7, 2, STEEL)]),
    "rolling_pin": dict(name="Rolling Pin", melee=2, dur=7, throw=2, reach=28, swing=0.26, arc=60, knock=170,
                        stun=0.3, hit="thud", held=(16, 5, (214, 176, 120), None),
                        shape=[(0, 0, 0, 17, 5, 5, (214, 176, 120))]),
    "tray": dict(name="Serving Tray", melee=2, dur=4, throw=3, reach=30, swing=0.26, arc=75, knock=130,
                 hit="clang", held=(14, 3, STEEL, "tray"), shape=[(0, 0, 0, 16, 12, 1, STEEL)]),
    "paint": dict(name="Paint Can", melee=1, dur=1, throw=2, special="splash", reach=22, swing=0.25, arc=50,
                  knock=60, hit="splash", held=(6, 8, (60, 120, 220), None),
                  shape=[(0, 0, 0, 9, 8, 9, (220, 220, 225)), (0, 0, 9, 9, 8, 1, (60, 120, 220))]),
    "banana": dict(name="Banana Peel", throw=0, special="trap", hit="slip",
                   shape=[(0, 0, 0, 8, 6, 2, YELLOW), (3, 0, 2, 3, 3, 1, (120, 90, 30))]),
    "donut": dict(name="Donut", special="food",
                  shape=[(0, 0, 0, 10, 9, 3, (200, 140, 80)), (0, 0, 3, 9, 8, 1, PINK)]),
    "hardhat": dict(name="Hard Hat", special="armor",
                    shape=[(0, 0, 0, 12, 10, 2, YELLOW), (0, 0, 2, 9, 8, 4, YELLOW)]),
}

DEFAULTS = dict(melee=None, dur=3, throw=2, reach=24, swing=0.25, arc=55, knock=90, kd=False, stun=0,
                heavy=False, glass=False, breaks_to=None, hit="punch", special=None, container=False,
                charges=0, shape=[(0, 0, 0, 6, 6, 6, GRAY)], held=(10, 3, GRAY, None))

for _k, _d in ITEMS.items():
    for _f, _v in DEFAULTS.items():
        _d.setdefault(_f, _v)
    _d["kind"] = _k


def idef(kind):
    return ITEMS[kind]


def is_weapon(kind):
    """Something you can actually fight with (melee or throw)."""
    d = ITEMS[kind]
    return d["special"] not in ("food", "armor")


# what's inside things you search
LOOT = {
    "trashcan": ["bottle", "bottle", "pipe", "banana", "brick", "donut", "chair_leg", "bottle"],
    "crate": ["plank", "bat", "brick", "bottle", "pipe", "hardhat", "paint", "wrench"],
    "toolbox": ["wrench", "wrench", "pipe", "hardhat", "shovel"],
    "D": ["pipe", "bottle", "plank", "bat", "banana", "sign", "brick", "donut"],     # dumpster
    "f": ["donut", "bottle", "pan", "cleaver", "rolling_pin", "banana", "pot"],     # fridge
    "l": ["bat", "hardhat", "extinguisher", "wrench", "donut", "shovel"],           # locker
}

# loose items per theme, with weights
THEME_ITEMS = {
    "alley": {"bottle": 5, "brick": 3, "plank": 3, "pipe": 2, "cone": 2, "chair": 2, "trashcan": 3,
              "crate": 2, "banana": 1, "sign": 1, "bat": 1},
    "garage": {"pipe": 3, "cone": 3, "tire": 3, "wrench": 2, "extinguisher": 2, "barrel": 2, "bottle": 2,
               "brick": 1, "trashcan": 2, "toolbox": 1},
    "kitchen": {"pan": 3, "pot": 2, "cleaver": 2, "rolling_pin": 2, "tray": 3, "bottle": 3, "chair": 2,
                "extinguisher": 1, "banana": 2, "trashcan": 1, "crate": 1},
    "site": {"pipe": 3, "wrench": 2, "brick": 4, "plank": 3, "hardhat": 1, "paint": 2, "barrel": 2,
             "toolbox": 2, "crate": 2, "shovel": 2, "cone": 2},
    "roof": {"pipe": 2, "bottle": 3, "brick": 2, "plank": 2, "chair": 2, "barrel": 2, "paint": 1, "tire": 1,
             "extinguisher": 1, "crate": 2, "trashcan": 2, "bat": 1, "banana": 1},
}
