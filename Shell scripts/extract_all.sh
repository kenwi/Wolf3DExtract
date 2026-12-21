#!/bin/sh
# Extract everything from a Wolfenstein 3D installation.
#
# Usage: ./extract_all.sh [options] [DIR [WL1|WL3|WL6]]
#   -s, --scale N   write sprites, pictures and textures N times bigger
#       --smooth    interpolate that scaling instead of nearest neighbour
#
# Runs every extract_*.sh script in this directory one after the other, with the
# same arguments. DIR is the directory holding the game data files, the second
# positional argument the extension of the game version (WL6 for the registered
# version, WL1 for shareware, WL3 for the older registered version). Without
# them the current directory and the default extension are used.
#
# Output is written to the subdirectories next to these scripts, the game's own
# directory is never touched. A failing step does not stop the remaining ones; a
# summary of the failures is printed at the end and the exit status is non-zero
# if anything went wrong.

set -u

scale=1
smooth=0
game_dir="."
extension=""
positional=0

usage() {
	echo "Usage: ./extract_all.sh [-s N] [--smooth] [DIR [WL1|WL3|WL6]]" >&2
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

# Only the image scripts understand these, everything else works on raw data.
image_opts=""
if [ "$scale" -gt 1 ]; then
	image_opts="-s $scale"
	if [ "$smooth" -eq 1 ]; then
		image_opts="$image_opts --smooth"
	fi
fi

ext="${extension:-WL6}"
script_dir=$(cd "$(dirname "$0")" && pwd) || exit 1

# Check up front that this really is a Wolfenstein 3D installation, otherwise
# every step below would fail once per extracted asset.
missing=""
for file in MAPHEAD GAMEMAPS VSWAP VGAGRAPH VGAHEAD VGADICT AUDIOHED AUDIOT
do
	[ -f "$game_dir/$file.$ext" ] || missing="$missing $file.$ext"
done

if [ -n "$missing" ]; then
	printf 'Error: %s does not contain Wolfenstein 3D %s data.\n' \
		"$game_dir" "$ext" >&2
	printf 'Missing:%s\n' "$missing" >&2
	printf 'Pass the directory holding the game files, and for anything other\n' >&2
	printf 'than the registered version its extension (WL1 or WL3).\n' >&2
	exit 2
fi

log=$(mktemp) || exit 1
trap 'rm -f "$log"' EXIT INT TERM HUP

# Run every extract_*.sh script in this directory except this one, so that new
# extraction scripts are picked up automatically.
total=0
failed=""
for path in "$script_dir"/extract_*.sh
do
	step=${path##*/}
	if [ "$step" = "extract_all.sh" ]; then
		continue
	fi

	# $image_opts is intentionally unquoted so that it expands to nothing when
	# no scaling was requested.
	case $step in
	extract_pics.sh|extract_sprites.sh|extract_textures.sh)
		opts=$image_opts
		;;
	*)
		opts=""
		;;
	esac

	total=$((total + 1))
	printf '%-24s' "${step%.sh}"
	if "$path" $opts "$game_dir" "$extension" >/dev/null 2>"$log"; then
		echo " ok"
	else
		echo " FAILED"
		# Only show the start of the log: a failing step usually repeats the
		# same error for every asset it tries to extract.
		sed -n '1,6p' "$log" | sed 's/^/    /'
		if [ "$(wc -l <"$log")" -gt 6 ]; then
			printf '    ... (%s more lines)\n' \
				"$(( $(wc -l <"$log") - 6 ))"
		fi
		failed="$failed ${step%.sh}"
	fi
done

if [ "$total" -eq 0 ]; then
	printf 'Error: no extract_*.sh scripts found in %s.\n' "$script_dir" >&2
	exit 1
fi

if [ -n "$failed" ]; then
	printf '\n%s of %s steps failed:%s\n' \
		"$(echo $failed | wc -w)" "$total" "$failed" >&2
	exit 1
fi

echo
echo "All extractions finished. Results are in $script_dir."
