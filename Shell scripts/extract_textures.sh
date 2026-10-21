#!/bin/sh
# Extract wall textures from a Wolfenstein 3D installation. Needs ImageMagick.
#
# Usage: ./extract_textures.sh [options] [DIR [WL1|WL3|WL6]]
#   -s, --scale N   write the images N times bigger (default 1)
#       --smooth    interpolate when scaling instead of nearest neighbour
#
# The PNGs are written at their original 64x64 size, one flat colour per pixel,
# with no resampling at all. To get a bigger, still pixel-perfect version use
# -s/--scale, which multiplies by an integer factor with nearest neighbour;
# --smooth switches the scaling to interpolation instead (the images are then
# no longer pixel-perfect).
#
# DIR is the directory holding the game data files, the second positional
# argument the file extension of the game version (WL6 for the registered
# version, WL1 for shareware, WL3 for the older registered version). Without
# them the current directory and the default extension are used. Output is
# written to "textures" next to this script, no matter where it is run from.

set -u

scale=1
smooth=0
game_dir="."
extension=""
positional=0

usage() {
	echo "Usage: ./extract_textures.sh [-s N] [--smooth] [DIR [WL1|WL3|WL6]]" >&2
}

while [ $# -gt 0 ]
do
	case $1 in
	-s|--scale)
		if [ $# -lt 2 ]; then
			echo "Error: $1 needs an argument." >&2
			usage
			exit 2
		fi
		scale=$2
		shift 2
		;;
	--smooth)
		smooth=1
		shift
		;;
	-h|--help)
		usage
		exit 0
		;;
	-*)
		echo "Error: unknown option $1." >&2
		usage
		exit 2
		;;
	*)
		positional=$((positional + 1))
		case $positional in
		1) game_dir=$1 ;;
		2) extension=$1 ;;
		*) echo "Error: too many arguments." >&2; usage; exit 2 ;;
		esac
		shift
		;;
	esac
done

case $scale in
''|*[!0-9]*)
	echo "Error: --scale needs a positive whole number." >&2
	usage
	exit 2
	;;
esac
if [ "$scale" -lt 1 ]; then
	echo "Error: --scale needs a positive whole number." >&2
	usage
	exit 2
fi

script_dir=$(cd "$(dirname "$0")" && pwd) || exit 1
out_dir="$script_dir/textures"

# Descriptive names for the individual assets, one "index<TAB>name" pair per
# line. The index is kept as a zero-padded prefix so that sorted listings are
# still in the original order.
names_file="$script_dir/names/textures.txt"

asset_name() {
	id=$1
	fallback=$2
	name=""
	if [ -f "$names_file" ]; then
		name=$(awk -v i="$id" '$1 == i { print $2; exit }' "$names_file")
	fi
	printf '%03d_%s' "$id" "${name:-$fallback}"
}

mkdir -p "$out_dir" || exit 1
cd "$game_dir" || exit 1

# Call the extractor, forwarding the optional -ext argument in front so that it
# is processed before the extraction option itself.
wolf() {
	if [ -n "$extension" ]; then
		"$script_dir/wolf3dextract" -ext "$extension" "$@"
	else
		"$script_dir/wolf3dextract" "$@"
	fi
}

# ImageMagick 7 renamed "convert" to "magick"; accept either.
if command -v magick >/dev/null 2>&1; then
	imgtool=magick
elif command -v convert >/dev/null 2>&1; then
	imgtool=convert
else
	echo "Error: ImageMagick not found (need \"magick\" or \"convert\")." >&2
	exit 1
fi

# Scaling options for ImageMagick, empty by default so the original pixels are
# copied unchanged. The variable is intentionally unquoted at the call site so
# that an empty value expands to no arguments at all.
resize_args=""
if [ "$scale" -gt 1 ]; then
	if [ "$smooth" -eq 1 ]; then
		resize_args="-resize ${scale}00%"
	else
		resize_args="-filter point -resize ${scale}00%"
	fi
fi

for i in $(seq 0 105)
do
	out="$out_dir/$(asset_name "$i" texture).png"
	wolf -tex "$i" \
		| "$script_dir/vga2ppm" --transposed \
		| "$imgtool" /dev/stdin $resize_args "$out"
done
