#!/usr/bin/env python3
"""Report what a Wolfenstein 3D level contains.

The walls, doors and floors live in plane 0, the actors, items and the player
start in plane 1. `extract_maps.sh` writes both as `_m0.w3dmap` and
`_m1.w3dmap`; pass either the shared prefix or one of the files:

    level_info.py "Shell scripts/Maps/e1_l1"
    level_info.py "Shell scripts/Maps/e1_l1_m1.w3dmap" --json

The thing numbers and their meanings are taken from ScanInfoPlane() in
WL_GAME.C and the sprite constants in WL_DEF.H, so this is exactly what the
game would spawn, including the skill level an actor appears on.
"""

import argparse
import json
import struct
import sys
from math import isqrt
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_NAMES = ROOT / "Shell scripts" / "names"

# Plane 0: doors. Even tiles run north/south (you walk through east/west),
# odd ones run east/west. (tile - 90) / 2 is the lock.
DOOR_LOCKS = {
    0: "normal",
    1: "gold key",
    2: "silver key",
    3: "lock 3 (unused)",
    4: "lock 4 (unused)",
    5: "elevator",
}
DOOR_TEXTURES = {0: 98, 1: 104, 2: 104, 3: 104, 4: 104, 5: 102}

# Plane 1: the four player start tiles, facing north, east, south and west.
PLAYER_STARTS = {19: "north", 20: "east", 21: "south", 22: "west"}
PUSHWALL = 98
EXIT_TRIGGER = 99
DEAD_GUARD = 124

# Enemy groups: first "standing" tile, name, base sprite index. The "+4" tiles
# are the patrolling version, and the same actor appears again at +36/+72 for
# medium and hard difficulty (mutants use +18/+36).
ENEMY_GROUPS = [
    (108, "guard", 50),
    (116, "officer", 238),
    (126, "SS guard", 138),
    (134, "dog", 99),
    (216, "mutant", 187),
]

BOSSES = {
    160: ("Fake Hitler", 321),
    178: ("Hitler", 334),
    179: ("General Fettgesicht", 396),
    196: ("Dr. Schabbs", 307),
    197: ("Gretel Grosse", 385),
    214: ("Hans Grosse", 296),
    215: ("Otto Giftmacher", 360),
}

GHOSTS = {
    224: ("Blinky", 288),
    225: ("Clyde", 292),
    226: ("Pinky", 290),
    227: ("Inky", 294),
}

# 90-97 are patrol points (eight directions). The original engine ignores
# them; ECWolf and source ports that support patrol routes use them.
PATROL_POINTS = {
    90: "east", 91: "northeast", 92: "north", 93: "northwest",
    94: "west", 95: "southwest", 96: "south", 97: "southeast",
}

FACINGS = ["east", "north", "west", "south"]


def load_table(directory, filename):
    """Read an index<TAB>name table, if it exists."""
    path = Path(directory) / filename
    names = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(None, 1)
            if len(parts) == 2:
                names[int(parts[0])] = parts[1]
    return names


def load_names(directory):
    """Read the sprite name table, if it exists."""
    return load_table(directory, "sprites.txt")


def load_textures(directory):
    """Read the texture name table, if it exists."""
    return load_table(directory, "textures.txt")


def load_plane(path):
    """Read a plane dump and return (values, width, height)."""
    data = Path(path).read_bytes()
    if len(data) % 2:
        sys.exit(f"Error: {path} is not a plane of 16-bit values.")
    count = len(data) // 2
    side = isqrt(count)
    if side * side != count:
        sys.exit(f"Error: {path} holds {count} tiles, which is not a square.")
    return struct.unpack("<%dH" % count, data), side, side


def resolve_planes(target):
    """Accept a level prefix, either plane, and return (m0, m1, name)."""
    path = Path(target)
    name = path.stem
    if name.endswith(("_m0", "_m1", "_m2")):
        name = name[:-3]
    prefix = path.with_name(name)
    return (
        prefix.with_name(prefix.name + "_m0.w3dmap"),
        prefix.with_name(prefix.name + "_m1.w3dmap"),
        prefix.name,
    )


def enemy_table():
    """Map every thing value to (name, stance, facing, skill, sprite)."""
    table = {}
    for base, name, sprite in ENEMY_GROUPS:
        offsets = ([(0, "any"), (18, "medium+"), (36, "hard")]
                   if name == "mutant"
                   else [(0, "any"), (36, "medium+"), (72, "hard")])
        for offset, skill in offsets:
            for direction in range(4):
                table[base + offset + direction] = (
                    name, "stand", FACINGS[direction], skill, sprite)
                table[base + offset + 4 + direction] = (
                    name, "patrol", FACINGS[direction], skill, sprite)
    for thing, (name, sprite) in BOSSES.items():
        table[thing] = (name, "boss", "-", "any", sprite)
    for thing, (name, sprite) in GHOSTS.items():
        table[thing] = (name, "ghost", "-", "any", sprite)
    return table


def sprite_label(names, index):
    name = names.get(index)
    return f"{index:03d}_{name}" if name else f"{index:03d}"


def texture_label(names, chunk):
    name = names.get(chunk)
    return f"{chunk:03d}_{name}" if name else f"{chunk:03d}"


def collect(walls, things, width, height, sprite_names, texture_names):
    """Turn the two planes into a dictionary describing the level."""
    enemies = enemy_table()
    info = {
        "width": width,
        "height": height,
        "player_starts": [],
        "enemies": [],
        "items": [],
        "doors": [],
        "pushwalls": [],
        "markers": [],
        "exit_triggers": [],
        "unknown": [],
    }

    for y in range(height):
        for x in range(width):
            tile = walls[y * width + x]
            if 90 <= tile <= 101:
                lock = (tile - 90) // 2
                info["doors"].append({
                    "x": x,
                    "y": y,
                    "thing": tile,
                    "orientation": "north-south" if tile % 2 == 0 else "east-west",
                    "lock": DOOR_LOCKS[lock],
                    "texture": texture_label(texture_names, DOOR_TEXTURES[lock]),
                })

    for y in range(height):
        for x in range(width):
            thing = things[y * width + x]
            if thing == 0:
                continue
            if thing in PLAYER_STARTS:
                info["player_starts"].append({
                    "x": x, "y": y, "facing": PLAYER_STARTS[thing],
                })
            elif 23 <= thing <= 70:
                index = thing - 21
                info["items"].append({
                    "x": x, "y": y, "thing": thing,
                    "name": sprite_names.get(index, "static"),
                    "sprite": sprite_label(sprite_names, index),
                })
            elif thing in enemies:
                name, stance, facing, skill, sprite = enemies[thing]
                info["enemies"].append({
                    "x": x, "y": y, "thing": thing, "name": name,
                    "stance": stance, "facing": facing, "skill": skill,
                    "sprite": sprite_label(sprite_names, sprite),
                })
            elif thing == PUSHWALL:
                tile = walls[y * width + x]
                chunk = 2 * (tile - 1) if 1 <= tile <= 63 else None
                info["pushwalls"].append({
                    "x": x, "y": y, "thing": thing,
                    "wall": texture_label(texture_names, chunk)
                    if chunk is not None else None,
                })
            elif thing == EXIT_TRIGGER:
                info["exit_triggers"].append({"x": x, "y": y, "thing": thing})
            elif thing == DEAD_GUARD:
                info["items"].append({
                    "x": x, "y": y, "thing": thing,
                    "name": "dead guard", "sprite": sprite_label(sprite_names, 95),
                })
            elif thing in PATROL_POINTS:
                info["markers"].append({
                    "x": x, "y": y, "thing": thing,
                    "name": "patrol point",
                    "facing": PATROL_POINTS[thing],
                })
            else:
                info["unknown"].append({"x": x, "y": y, "thing": thing})

    for key in ("player_starts", "enemies", "items", "doors", "pushwalls",
                "markers", "exit_triggers", "unknown"):
        info[key].sort(key=lambda entry: (entry["y"], entry["x"]))
    return info


def print_table(rows, columns):
    widths = [max(len(str(row[i])) for row in rows + [columns])
              for i in range(len(columns))]
    fmt = "  " + "  ".join("{:<%d}" % w for w in widths)
    print(fmt.format(*columns))
    for row in rows:
        print(fmt.format(*row))


def report(name, info):
    total = (len(info["enemies"]) + len(info["items"]) +
             len(info["player_starts"]) + len(info["pushwalls"]) +
             len(info["markers"]) + len(info["exit_triggers"]) +
             len(info["unknown"]))
    print(f"{name}: {info['width']}x{info['height']}, {total} things, "
          f"{len(info['doors'])} doors")

    if info["player_starts"]:
        print("\nPlayer start")
        for start in info["player_starts"]:
            print(f"  ({start['x']}, {start['y']}) facing {start['facing']}")

    if info["enemies"]:
        print(f"\nEnemies ({len(info['enemies'])})")
        print_table(
            [[e["x"], e["y"], e["thing"], e["name"], e["stance"], e["facing"],
              e["skill"], e["sprite"]] for e in info["enemies"]],
            ["x", "y", "thing", "name", "stance", "facing", "skill", "sprite"])

    if info["items"]:
        print(f"\nItems and decorations ({len(info['items'])})")
        print_table(
            [[i["x"], i["y"], i["thing"], i["name"], i["sprite"]]
             for i in info["items"]],
            ["x", "y", "thing", "name", "sprite"])

    if info["doors"]:
        print(f"\nDoors ({len(info['doors'])})")
        print_table(
            [[d["x"], d["y"], d["orientation"], d["lock"], d["texture"]]
             for d in info["doors"]],
            ["x", "y", "orientation", "lock", "texture"])

    if info["pushwalls"]:
        print(f"\nPushwalls ({len(info['pushwalls'])})")
        print_table(
            [[p["x"], p["y"], p["wall"]] for p in info["pushwalls"]],
            ["x", "y", "wall"])

    if info["exit_triggers"]:
        print(f"\nExit triggers ({len(info['exit_triggers'])})")
        for trigger in info["exit_triggers"]:
            print(f"  ({trigger['x']}, {trigger['y']})")

    if info["markers"]:
        print(f"\nPatrol points ({len(info['markers'])})")
        print_table(
            [[m["x"], m["y"], m["thing"], m["facing"]] for m in info["markers"]],
            ["x", "y", "thing", "facing"])

    if info["unknown"]:
        print(f"\nUnknown things ({len(info['unknown'])})")
        print_table([[u["x"], u["y"], u["thing"]] for u in info["unknown"]],
                    ["x", "y", "thing"])


def main():
    parser = argparse.ArgumentParser(
        description="Report the player start, enemies, items, doors and "
                    "pushwalls of a Wolfenstein 3D level.")
    parser.add_argument("map", help="level prefix or one of its .w3dmap planes")
    parser.add_argument("--names", default=str(DEFAULT_NAMES),
                        help="directory with the name tables "
                             "(default: Shell scripts/names)")
    parser.add_argument("--json", action="store_true",
                        help="print machine-readable JSON instead of tables")
    args = parser.parse_args()

    walls_path, things_path, name = resolve_planes(args.map)
    for path in (walls_path, things_path):
        if not path.exists():
            sys.exit(f"Error: {path} not found, run extract_maps.sh first.")

    walls, width, height = load_plane(walls_path)
    things, things_width, things_height = load_plane(things_path)
    if (width, height) != (things_width, things_height):
        sys.exit("Error: the two planes have different sizes.")

    info = collect(walls, things, width, height,
                   load_names(args.names), load_textures(args.names))

    if args.json:
        print(json.dumps(dict(info, name=name), indent=2))
    else:
        report(name, info)


if __name__ == "__main__":
    main()
