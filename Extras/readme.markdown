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
