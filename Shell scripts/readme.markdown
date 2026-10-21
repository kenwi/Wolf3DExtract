This directory contains a few handy shell scripts for automating extractions.
The scrips are written for Unix and rely on external programs like ImageMagic,
so they are not portable, but they are simple and adapting them to one's needs
requires only small changes.

Every script takes the directory containing the game's data files as its first
argument and, optionally, the file extension of the game version as its second
one:

    ./extract_maps.sh ~/Games/WOLF3D
    ./extract_textures.sh ~/Games/WOLF3D WL1

Without arguments the current directory and the default extension (WL6) are
used. The scripts expect the extractor programs (wolf3dextract, vga2ppm, snd2wav
and snd2wlf) to sit next to them; build them in `Source` and copy them over. The
extracted files are written to a subdirectory of this directory, no matter where
the script is run from, so the game's own directory is never touched.

To run all of them in one go use `extract_all.sh`; it picks up every
`extract_*.sh` script in this directory, keeps going when a step fails and
reports a summary at the end:

    ./extract_all.sh ~/Games/WOLF3D

Textures, sprites and pictures are written with a descriptive name instead of a
generic one. The extractor's index is kept as a zero-padded prefix so the files
still sort in the original order:

    000_grey_stone.png
    098_door.png
    014_pot.png
    050_brown_soldier_stand_0.png
    087_title_screen.png

The names come from three plain text files in `names`, one `index<TAB>name` pair
per line, taken from id Software's own chunk list and headers:

    names/textures.txt      106 wall textures  (-tex 0..105)
    names/sprites.txt       436 sprites        (-spr 0..435)
    names/pictures.txt      132 pictures       (-pic 3..134)

Edit those files to rename an asset, or delete a line to fall back to the
generic `NNN_texture.png` / `NNN_sprite.png` / `NNN_pic.png` name. Music and
sounds keep their index-only names because id's data gives them no names.

The sprites, pictures and textures are written at their original size with the
original pixels unchanged: one flat colour per pixel, no scaling, no smoothing.
If the images look blurry that is the image viewer scaling them up, so tell it
to use nearest neighbour instead of smoothing. To get a bigger, still perfectly
sharp version, let the scripts do the scaling themselves:

    ./extract_sprites.sh -s 4 ~/Games/WOLF3D        # 4x, nearest neighbour
    ./extract_all.sh -s 2 --smooth ~/Games/WOLF3D   # 2x, interpolated

`--scale N` multiplies the size by a whole number using nearest neighbour, which
keeps every block of N x N pixels a single colour. `--smooth` switches that
scaling to interpolation, which looks softer but is no longer pixel-perfect.
Both options are only understood by `extract_pics.sh`, `extract_sprites.sh` and
`extract_textures.sh`; `extract_all.sh` passes them on to those three.
