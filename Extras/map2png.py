#!/usr/bin/env python3
"""Render a Wolfenstein 3D map to a PNG image using the extracted textures.

The input is a plane as produced by the extractor, for example the output of

    ./wolf3dextract -lm 1 1 0 > Maps/e1_l1_m0.w3dmap

which is a 64x64 grid of little-endian 16-bit tile values (plane 0, the walls,
doors and floors). The textures are read from the directory that
`extract_textures.sh` writes to.

Only walls that border a room, corridor or door are drawn; the solid rock that
fills the rest of a Wolfenstein 3D level is left dark, because it is never
visible in the game. Use --all-walls to draw every tile.

Each tile is drawn at its texture's native 64x64 by default, so the output is
4096x4096 and not a single texel is dropped or resampled. Pass -s N to get a
smaller preview; N is applied with nearest neighbour.

Usage:
    map2png.py Maps/e1_l1_m0.w3dmap -o e1l1.png
    map2png.py Maps/e1_l1_m0.w3dmap --textures ../"Shell scripts"/textures -s 16

Requires Pillow (pip install pillow).
"""

import argparse
import glob
import os
import struct
import sys

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    sys.exit("Error: this script needs Pillow (pip install pillow).")

TILE = 64          # textures are 64x64 texels
MAPSIZE = 64       # Wolfenstein 3D maps are always 64x64 tiles
DOORWALL = 98      # first door texture, must match DOORWALL in WL_DRAW.C
VOID_COLOR = (12, 12, 16)  # solid rock that no room touches


def load_plane(path):
    """Read a plane dump into a list of MAPSIZE*MAPSIZE tile values."""
    data = open(path, "rb").read()
    expected = MAPSIZE * MAPSIZE * 2
    if len(data) != expected:
        sys.exit(f"Error: {path} is {len(data)} bytes, expected {expected} "
                 f"(a 64x64 plane of 16-bit values).")
    return struct.unpack("<%dH" % (MAPSIZE * MAPSIZE), data)


class Textures:
    """Look up texture images by their VSWAP chunk number."""

    def __init__(self, directory):
        self.directory = directory
        self.cache = {}
        if not os.path.isdir(directory):
            sys.exit(f"Error: texture directory \"{directory}\" not found, run "
                     f"extract_textures.sh first.")

    def __getitem__(self, chunk):
        if chunk not in self.cache:
            # The extraction scripts prefix every file with the chunk number,
            # followed by a descriptive name; fall back to the plain name.
            matches = sorted(glob.glob(os.path.join(
                self.directory, f"{chunk:03d}_*.png")))
            if not matches:
                plain = os.path.join(self.directory, f"texture_{chunk}.png")
                matches = [plain] if os.path.exists(plain) else []
            if not matches:
                sys.exit(f"Error: no texture for chunk {chunk} in "
                         f"\"{self.directory}\".")
            self.cache[chunk] = Image.open(matches[0]).convert("RGB")
        return self.cache[chunk]


def wall_chunk(tile):
    """VSWAP chunk of a wall tile, per SetupWalls() in WL_MAIN.C.

    Each wall value has two textures: an even one for the north/south facing
    sides and the following odd one (the "dark" variant) for east/west.
    """
    return (tile - 1) * 2


def door_chunk(tile):
    """VSWAP chunk of a door tile, per the door page selection in WL_DRAW.C."""
    if tile in (100, 101):
        return DOORWALL + 4          # elevator door
    if 92 <= tile <= 97:
        return DOORWALL + 6          # gold and silver locked doors
    return DOORWALL                  # ordinary door


def is_wall(tile):
    """Walls, including the elevator switch tile (21)."""
    return 1 <= tile <= 63


def is_door(tile):
    """Door tiles, ordinary, locked and elevator doors."""
    return 90 <= tile <= 101


def is_open(tile):
    """Tiles you can walk through: empty space, doors and area (room) tiles."""
    return tile == 0 or is_door(tile) or 106 <= tile < 144


def borders_open_space(plane, x, y):
    """Whether a wall tile has a walkable tile next to one of its four sides."""
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nx, ny = x + dx, y + dy
        if 0 <= nx < MAPSIZE and 0 <= ny < MAPSIZE:
            if is_open(plane[ny * MAPSIZE + nx]):
                return True
    return False


def floor_color(tile):
    """False colour for a walkable tile.

    Wolfenstein 3D has no floor textures; the value of a walkable tile is the
    area (room) code used by the AI. Shading by that code makes the rooms
    visible without pretending to be a texture.
    """
    if tile < 107:
        return (36, 36, 40)
    shade = 30 + ((tile - 107) * 5) % 45
    return (shade, shade, shade + 4)


def render(plane, textures, tile_size, shade_floors=True, all_walls=False):
    width = height = MAPSIZE * tile_size
    image = Image.new("RGB", (width, height))

    for y in range(MAPSIZE):
        for x in range(MAPSIZE):
            tile = plane[y * MAPSIZE + x]
            if is_wall(tile):
                # Most of a Wolfenstein 3D level is filled with wall tiles,
                # including the solid rock that can never be seen. Only draw a
                # wall when it borders a room, corridor or door; the rest is
                # left as void so the actual layout stands out.
                if all_walls or borders_open_space(plane, x, y):
                    patch = textures[wall_chunk(tile)]
                else:
                    patch = Image.new("RGB", (TILE, TILE), VOID_COLOR)
            elif is_door(tile):
                patch = textures[door_chunk(tile)]
            else:
                # 0 and 106..143 are walkable, anything else is not a valid
                # wall value and is drawn as floor as well.
                patch = Image.new("RGB", (TILE, TILE),
                                  floor_color(tile) if shade_floors
                                  else (36, 36, 40))
            if tile_size != TILE:
                patch = patch.resize((tile_size, tile_size), Image.NEAREST)
            image.paste(patch, (x * tile_size, y * tile_size))

    return image


def main():
    parser = argparse.ArgumentParser(
        description="Render a Wolfenstein 3D map plane with the extracted "
                    "wall textures.")
    parser.add_argument("map", help="plane file written by `wolf3dextract -lm`")
    parser.add_argument("-o", "--output",
                        help="PNG to write (default: the map name with .png)")
    parser.add_argument("-t", "--textures", default="textures",
                        help="directory with the extracted textures "
                             "(default: ./textures)")
    parser.add_argument("-s", "--scale", type=int, default=TILE,
                        help="pixels per tile (default: %d, the textures' "
                             "native size, so every texel is kept)" % TILE)
    parser.add_argument("--flat-floor", action="store_true",
                        help="do not shade the floors by their area code")
    parser.add_argument("--all-walls", action="store_true",
                        help="draw every wall tile, including the solid rock "
                             "that no room touches")
    args = parser.parse_args()

    if args.scale < 1:
        parser.error("--scale must be a positive whole number")

    output = args.output or os.path.splitext(args.map)[0] + ".png"
    plane = load_plane(args.map)
    image = render(plane, Textures(args.textures), args.scale,
                   not args.flat_floor, args.all_walls)
    image.save(output)
    print(output)


if __name__ == "__main__":
    main()
