# Extras

Small helpers that are not part of the extractor itself. They work on the files
the shell scripts produce.

## map2png.py

Renders a level's wall plane to a PNG, using the textures from
`extract_textures.sh`. It can also draw the things plane on top, so the same
picture shows the enemies, items and pushwalls. This is handy for checking that
a level was extracted correctly, or for getting an overview of the maps before
looking at them in the game.

Extract a map first, then render it:

    cd "Shell scripts"
    ../Source/wolf3dextract -lm 1 1 0 > Maps/e1_l1_m0.w3dmap
    ../Extras/map2png.py Maps/e1_l1_m0.w3dmap -o e1l1.png

### Drawing the things plane

Pass `--overlay` to draw everything from the things plane: enemy sprites framed
by the difficulty they spawn on, item and decoration sprites, and an orange
cross over each pushwall. The `_m1` plane that belongs to the map is found
automatically, and the sprites come from the `sprites` directory written by
`extract_sprites.sh`:

    ../Extras/map2png.py Maps/e1_l1_m0.w3dmap --overlay -o e1l1_things.png

Use `-s` for a smaller preview:

    ../Extras/map2png.py Maps/e1_l1_m0.w3dmap --overlay -s 8 -o e1l1_things_small.png

The frame colours are explained in a legend below the map:

| Colour        | Meaning                       |
|---------------|-------------------------------|
| green         | spawns on any difficulty      |
| yellow        | medium and hard               |
| red           | hard only                     |
| orange cross  | pushwall (secret)             |

Draw only what you need with `--enemies`, `--items` or `--pushwalls`, and pass
several to combine them. `--no-legend` removes the strip below the map:

    ../Extras/map2png.py Maps/e1_l1_m0.w3dmap --enemies -o e1l1_enemies.png
    ../Extras/map2png.py Maps/e1_l1_m0.w3dmap --items --pushwalls -o e1l1_items.png
    ../Extras/map2png.py Maps/e1_l1_m0.w3dmap --enemies --no-legend -o e1l1_enemies_plain.png

If the things plane or the sprites live somewhere else, name them explicitly:

    ../Extras/map2png.py Maps/e1_l1_m0.w3dmap \
        --things Maps/e1_l1_m1.w3dmap --sprites sprites --overlay \
        -o e1l1_things.png

The overlay reads the same thing table as `level_info.py`, so that script must
sit next to `map2png.py`. Pass `--center` to push sprites and their difficulty
frames up half a tile so their feet sit at the tile centre, matching where
things stand in 3D:

    ../Extras/map2png.py Maps/e1_l1_m0.w3dmap --overlay --center -o e1l1_centered.png

Patrol points are not drawn; `level_info.py` lists them if you need to see
which enemies patrol.

Options:

* `-t`, `--textures DIR` – where the textures are (default: `./textures`).
* `-s`, `--scale N` – pixels per tile. The default is 64, the native size of
  a texture, so the image is 4096 × 4096 and every texel is preserved; use a
  smaller N for a preview (scaling is nearest neighbour).
* `-o`, `--output FILE` – PNG to write (default: the map file with `.png`).
* `--flat-floor` – do not shade floors by their area code.
* `--all-walls` – also draw the solid rock that no room touches.
* `--overlay` – draw enemies, items and pushwalls.
* `--enemies` – draw enemy sprites, framed by spawn difficulty.
* `--items` – draw item and decoration sprites.
* `--pushwalls` – mark pushwalls with an orange cross.
* `--things FILE` – things plane to read (default: the map's `_m1` sibling).
* `--sprites DIR` – where the sprites are (default: `./sprites`).
* `--no-legend` – do not add the colour legend below the map.
* `--center` – push sprites and their frames up half a tile so their feet sit
  at the tile centre, matching their 3D position.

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
the same data as a machine-readable document; redirect it to keep a copy:

    ../Extras/level_info.py Maps/e1_l1 --json > e1_l1.json

The JSON document has `width`, `height` and `name`, plus one array per kind
(`player_starts`, `enemies`, `items`, `doors`, `pushwalls`, `markers`,
`exit_triggers` and `unknown`), so another program can read the level without
parsing the text report.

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
