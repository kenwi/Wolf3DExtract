# Extras

Small helpers that are not part of the extractor itself. They work on the files
the shell scripts produce.

## map2png.py

Renders a level's wall plane to a PNG, using the textures from
`extract_textures.sh`. This is handy for checking that a level was extracted
correctly, or for getting an overview of the maps before looking at them in the
game.

Extract a map first, then render it:

    cd "Shell scripts"
    ../Source/wolf3dextract -lm 1 1 0 > Maps/e1_l1_m0.w3dmap
    ../Extras/map2png.py Maps/e1_l1_m0.w3dmap -o e1l1.png

Options:

* `-t`, `--textures DIR` – where the textures are (default: `./textures`).
* `-s`, `--scale N` – pixels per tile. The default is 64, the native size of
  a texture, so the image is 4096 × 4096 and every texel is preserved; use a
  smaller N for a preview (scaling is nearest neighbour).
* `-o`, `--output FILE` – PNG to write (default: the map file with `.png`).
* `--flat-floor` – do not shade floors by their area code.
* `--all-walls` – also draw the solid rock that no room touches.

Walls use the same texture pair the game picks in `SetupWalls()`: the even VSWAP
chunk for north/south faces, the following odd one for east/west faces. Doors
use the ordinary, locked or elevator door texture according to their tile value.
Floors have no texture in Wolfenstein 3D, so they are drawn as a flat colour
shaded by the tile's area code; that makes the individual rooms visible.

A Wolfenstein 3D level is mostly filled with wall tiles, including the solid
rock that surrounds the rooms and can never be seen. Only walls that touch a
room, corridor or door are drawn, so the stone texture appears where it really
exists in the level instead of covering the whole map. The rest of the rock is
left dark; `--all-walls` restores the old behaviour and draws every tile.

The script needs [Pillow](https://python-pillow.org) (`pip install pillow`).

## level_info.py

Reads a level's two planes and reports what is on them: the player start, every
enemy (with its facing and the difficulty it appears on), the items and
decorations, doors, pushwalls and the unused patrol points.

The planes are written by `extract_maps.sh` (`Maps/e1_l1_m0.w3dmap` holds the
walls and doors, `Maps/e1_l1_m1.w3dmap` the things). Give the tool either the
shared prefix or one of the files:

    ../Extras/level_info.py Maps/e1_l1
    ../Extras/level_info.py Maps/e1_l1_m1.w3dmap --json

The text output groups things by kind and ends with anything the tool does not
recognise, so unknown values stand out instead of being hidden. `--json` prints
the same data as a machine-readable document.

The thing numbers come from `ScanInfoPlane()` in id's `WL_GAME.C`, so the names,
facings and skill levels match what the game spawns:

* 19–22 – player start, facing north, east, south and west.
* 23–70 – static items and decorations; sprite index is `thing - 21`.
* 90–97 – patrol points (eight directions), ignored by the original engine but
  used by ECWolf and other source ports.
* 98 – pushwall; the wall texture comes from plane 0 at the same tile.
* 99 – exit trigger at the end of the castle.
* 108–259 – guards, officers, SS, dogs and mutants, standing or patrolling, in
  the any/medium/hard difficulty variants (`+36`/`+72`, or `+18`/`+36` for
  mutants).
* 124 – dead guard.
* 160, 178, 179, 196, 197, 214, 215 – the bosses.
* 224–227 – the Pac-Man ghosts.

Names for the sprites come from `Shell scripts/names/sprites.txt`; pass
`--names DIR` if you keep the tables somewhere else.
