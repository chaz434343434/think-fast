# THINK FAST

Someone is getting beat up and you have seconds to save them. Grab anything around you,
like bottles, pipes, trash cans, chairs, frying pans or explosive barrels, and fight your way through.
It's a top-down 2D brawler drawn entirely out of voxel cubes.

**Play:** download `ThinkFast.exe` from the [latest release](../../releases/latest), or get it with the
[CC Game Launcher](https://github.com/chaz434343434/cc-game-launcher). It updates itself.
From source: double-click `Play Think Fast.bat` (or `py -3.9 thinkfast.py`).
Release: `py -3.9 release.py 1.0.1 "What changed"`.

## Controls
| Key | Action |
|---|---|
| WASD / arrows | move |
| Mouse | aim |
| Left click / J | swing what you hold (or punch) |
| Right click / K | throw what you hold |
| E | grab / search / swap / eat / wear |
| Space | dodge-roll (invincible) |
| Hold Shift | THINK FAST: slow time (meter) |
| Q | drop   ·   R restart   ·   Esc pause   ·   M music   ·   F11 fullscreen |

## Levels
50 levels across five areas: The Alleys, Parking Garage, The Kitchen, Construction Site and Rooftops.
Level 1 is the tutorial. Every 10th level is a boss: Big Knuckles, Axle, Chef Cleaver, Foreman Rusty and The Kingpin.
Some levels add twists: reinforcements arrive mid-fight, the lights go out, there are two people to protect,
there's barely anything to pick up, or the person you're protecting panics and runs around.

You lose if you go down, they go down, or the clock runs out.
Stars: 1 for winning, 2 if they kept over half their HP, 3 if you also finished with 40% of the time left.
Progress is saved to `%APPDATA%\ThinkFast\save.json`.

## Files
- `thinkfast.py` - menus, level select, save file, self-test
- `game.py` - the simulation: player, enemies + AI, bosses, items, combat, drawing
- `items.py` - every weapon / container / pickup, loot tables, per-area item mixes
- `levels.py` - tutorial map + seeded generator for levels 2-50, bosses, modifiers, tips
- `gfx.py` - voxel drawing (cubes, people, voxel text)
- `audio.py` - all sound effects + music synthesized at startup (numpy)
- `bot.py` - autopilot used by the self-test and the title-screen demo

## Testing
`py -3.9 thinkfast.py --selftest out_dir` runs headless (no window). It checks that every level's spawns are
reachable, has the autopilot play all 50 levels plus the tutorial, and saves screenshots of levels and menus.
