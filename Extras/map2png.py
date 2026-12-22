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

The things plane can be drawn on top as well: use --enemies for the actor
sprites, --items for the pickups and decorations, --pushwalls to mark the
secret walls, or --overlay for all three. Enemies get a coloured frame telling
you which difficulty they spawn on, and a legend is added below the map. Pass
--center to push sprites and their frames up half a tile so their feet sit at
the tile centre, matching their position in 3D.

Usage:
    map2png.py Maps/e1_l1_m0.w3dmap -o e1l1.png
    map2png.py Maps/e1_l1_m0.w3dmap --overlay -o e1l1_things.png
    map2png.py Maps/e1_l1_m0.w3dmap --overlay --center -o e1l1_centered.png
    map2png.py Maps/e1_l1_m0.w3dmap --textures ../"Shell scripts"/textures -s 16

Requires Pillow (pip install pillow).
"""

import argparse
import glob
import os
import struct
import sys

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # pragma: no cover
    sys.exit("Error: this script needs Pillow (pip install pillow).")

try:
    import level_info
except ImportError:  # pragma: no cover
    level_info = None

TILE = 64          # textures are 64x64 texels
MAPSIZE = 64       # Wolfenstein 3D maps are always 64x64 tiles
DOORWALL = 98      # first door texture, must match DOORWALL in WL_DRAW.C
VOID_COLOR = (12, 12, 16)  # solid rock that no room touches

# Sprites are palette images whose entry 0 is the magenta background; the
# game never uses that colour for artwork.
MAGENTA = (153, 0, 137)

# Frame colours for the difficulty an enemy spawns on, and for pushwalls.
SKILL_COLORS = {
    "any": (80, 210, 110),
    "medium+": (240, 205, 60),
    "hard": (235, 65, 65),
}
PUSHWALL_COLOR = (255, 150, 40)
LEGEND_BACKGROUND = (20, 20, 24)
LEGEND_TEXT = (230, 230, 230)


def load_plane(path):
    """Read a plane dump into a list of MAPSIZE*MAPSIZE tile values."""
    data = open(path, "rb").read()
    expected = MAPSIZE * MAPSIZE * 2
    if len(data) != expected:
        sys.exit(f"Error: {path} is {len(data)} bytes, expected {expected} "
                 f"(a 64x64 plane of 16-bit values).")
    return struct.unpack("<%dH" % (MAPSIZE * MAPSIZE), data)


def things_path_for(map_path):
    """The things plane that belongs to a wall plane, e.g. e1_l1_m0 -> _m1."""
    base = os.path.splitext(map_path)[0]
    for suffix in ("_m0", "_m1", "_m2"):
        if base.endswith(suffix):
            base = base[:-len(suffix)]
            break
    return base + "_m1.w3dmap"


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


class Sprites:
    """Look up sprite images by their VSWAP sprite number."""

    def __init__(self, directory):
        self.directory = directory
        self.cache = {}
        if not os.path.isdir(directory):
            sys.exit(f"Error: sprite directory \"{directory}\" not found, run "
                     f"extract_sprites.sh first.")

    def __getitem__(self, index):
        if index not in self.cache:
            matches = sorted(glob.glob(os.path.join(
                self.directory, f"{index:03d}_*.png")))
            if not matches:
                plain = os.path.join(self.directory, f"{index:03d}_sprite.png")
                matches = [plain] if os.path.exists(plain) else []
            if not matches:
                sys.exit(f"Error: no sprite {index} in \"{self.directory}\".")
            self.cache[index] = load_sprite(matches[0])
        return self.cache[index]


def load_sprite(path):
    """Load a sprite and turn its magenta background into transparency.

    The extraction script writes the VSWAP sprites as palette images and uses
    palette entry 0 for the magenta background. That entry is never part of the
    artwork, so making it alpha 0 removes both the border and the holes inside
    the sprite.
    """
    image = Image.open(path)
    if image.mode == "P":
        palette = image.getpalette()
        background = tuple(palette[:3]) if palette else MAGENTA
    else:
        background = MAGENTA

    image = image.convert("RGBA")
    pixels = image.load()
    for y in range(image.height):
        for x in range(image.width):
            red, green, blue, _ = pixels[x, y]
            if (red, green, blue) == background:
                pixels[x, y] = (0, 0, 0, 0)
    return image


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


def frame_width(tile_size):
    """How thick a skill or pushwall frame should be, in pixels."""
    return max(1, min(4, tile_size // 16))


def draw_frame(image, x, y, tile_size, color):
    """Draw a coloured frame around one map tile."""
    ImageDraw.Draw(image).rectangle(
        (x, y, x + tile_size - 1, y + tile_size - 1),
        outline=color, width=frame_width(tile_size))


def draw_pushwall(image, x, y, tile_size):
    """Mark a pushwall tile with an orange frame and a cross."""
    draw = ImageDraw.Draw(image)
    width = frame_width(tile_size)
    draw.rectangle((x, y, x + tile_size - 1, y + tile_size - 1),
                   outline=PUSHWALL_COLOR, width=width)
    draw.line((x, y, x + tile_size - 1, y + tile_size - 1),
              fill=PUSHWALL_COLOR, width=width)
    draw.line((x + tile_size - 1, y, x, y + tile_size - 1),
              fill=PUSHWALL_COLOR, width=width)


def overlay_things(image, things, tile_size, sprites, draw_enemies,
                   draw_items, draw_pushwalls, center=False):
    """Draw the things plane on top of the rendered map.

    `sprites` is a Sprites instance. Enemies get a frame in the colour of the
    difficulty they spawn on; pushwalls are marked instead of drawn because
    they are walls, not sprites. With `center` the sprites and their frames
    are pushed up half a tile so their feet sit at the tile centre, matching
    where things stand in 3D.
    """
    image = image.convert("RGBA")
    enemies = level_info.enemy_table() if draw_enemies else {}
    shift = tile_size // 2 if center else 0

    for y in range(MAPSIZE):
        for x in range(MAPSIZE):
            thing = things[y * MAPSIZE + x]
            if thing == 0:
                continue

            if draw_pushwalls and thing == level_info.PUSHWALL:
                draw_pushwall(image, x * tile_size, y * tile_size, tile_size)
                continue

            if draw_items and 23 <= thing <= 70:
                sprite_index = thing - 21
            elif draw_items and thing == level_info.DEAD_GUARD:
                sprite_index = 95
            elif draw_enemies and thing in enemies:
                sprite_index = enemies[thing][4]
            else:
                continue

            sprite = sprites[sprite_index]
            if tile_size != TILE:
                sprite = sprite.resize((tile_size, tile_size), Image.NEAREST)

            # Wolfenstein 3D places a thing at the centre of its tile on the
            # floor. The sprite images have their feet on the bottom row, so
            # with --center they are pushed up half a tile to put that base
            # at the tile centre, where the thing stands in 3D. The difficulty
            # frame moves with the sprite.
            dest_x = x * tile_size
            dest_y = y * tile_size - shift
            if dest_y < 0:
                sprite = sprite.crop((0, -dest_y, sprite.width,
                                      sprite.height))
                dest_y = 0
            image.alpha_composite(sprite, (dest_x, dest_y))

            if draw_enemies and thing in enemies:
                skill = enemies[thing][3]
                draw_frame(image, x * tile_size,
                           y * tile_size - shift, tile_size,
                           SKILL_COLORS[skill])

    return image


def add_legend(image, entries, tile_size):
    """Append a strip below the map that explains the frame colours."""
    image = image.convert("RGBA")
    height = max(20, min(48, tile_size))
    canvas = Image.new("RGBA", (image.width, image.height + height),
                       LEGEND_BACKGROUND + (255,))
    canvas.alpha_composite(image, (0, 0))

    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(size=max(10, height * 2 // 3))
    square = int(getattr(font, "size", height // 2))
    middle = image.height + height // 2
    x = 10

    for color, label in entries:
        draw.rectangle((x, middle - square // 2,
                        x + square, middle + square // 2), fill=color + (255,))
        x += square + 6
        draw.text((x, middle), label, fill=LEGEND_TEXT, font=font, anchor="lm")
        x += int(draw.textlength(label, font=font)) + 22

    return canvas.convert("RGB")


def render(plane, textures, tile_size, shade_floors=True, all_walls=False,
           things=None, sprites=None, draw_enemies=False, draw_items=False,
           draw_pushwalls=False, center=False):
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

    if things is None or not (draw_enemies or draw_items or draw_pushwalls):
        return image

    image = overlay_things(image, things, tile_size, sprites,
                           draw_enemies, draw_items, draw_pushwalls, center)
    return image.convert("RGB")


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
    parser.add_argument("--things",
                        help="things plane to draw (default: the map's "
                             "_m1.w3dmap sibling)")
    parser.add_argument("--sprites", default="sprites",
                        help="directory with the extracted sprites "
                             "(default: ./sprites)")
    parser.add_argument("--overlay", action="store_true",
                        help="draw enemies, items and pushwalls")
    parser.add_argument("--enemies", action="store_true",
                        help="draw enemy sprites, framed by their difficulty")
    parser.add_argument("--items", action="store_true",
                        help="draw item and decoration sprites")
    parser.add_argument("--pushwalls", action="store_true",
                        help="mark the secret pushwalls")
    parser.add_argument("--no-legend", action="store_true",
                        help="do not add the frame colour legend below the map")
    parser.add_argument("--center", action="store_true",
                        help="push sprites up half a tile so their feet sit "
                             "at the tile centre, matching their 3D position")
    args = parser.parse_args()

    if args.scale < 1:
        parser.error("--scale must be a positive whole number")

    draw_enemies = args.overlay or args.enemies
    draw_items = args.overlay or args.items
    draw_pushwalls = args.overlay or args.pushwalls

    output = args.output or os.path.splitext(args.map)[0] + ".png"
    plane = load_plane(args.map)

    things = None
    sprites = None
    if draw_enemies or draw_items or draw_pushwalls:
        if level_info is None:
            parser.error("level_info.py is needed to read the things plane")
        things_path = args.things or things_path_for(args.map)
        if not os.path.exists(things_path):
            sys.exit(f"Error: things plane \"{things_path}\" not found; pass "
                     f"--things or run extract_maps.sh first.")
        things = load_plane(things_path)
        sprites = Sprites(args.sprites)

    image = render(plane, Textures(args.textures), args.scale,
                   not args.flat_floor, args.all_walls,
                   things, sprites, draw_enemies, draw_items, draw_pushwalls,
                   args.center)

    if (draw_enemies or draw_pushwalls) and not args.no_legend:
        entries = []
        if draw_enemies:
            entries.extend([
                (SKILL_COLORS["any"], "any difficulty"),
                (SKILL_COLORS["medium+"], "medium and up"),
                (SKILL_COLORS["hard"], "hard only"),
            ])
        if draw_pushwalls:
            entries.append((PUSHWALL_COLOR, "pushwall"))
        image = add_legend(image, entries, args.scale)

    image.save(output)
    print(output)


if __name__ == "__main__":
    main()
