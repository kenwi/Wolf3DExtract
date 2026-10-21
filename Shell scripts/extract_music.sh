#!/bin/sh
# Extract music tracks from a Wolfenstein 3D installation.
#
# Usage: ./extract_music.sh /path/to/wolf3d/data [WL1|WL3|WL6]
#
# The first argument is the directory holding the Wolfenstein 3D data files, the
# optional second one the file extension of the game version (WL6 for the
# registered version, WL1 for shareware, WL3 for the older registered version).
# Without arguments the current directory and the default extension are used.
#
# Output is written to "Music" next to this script, no matter where the script
# is run from.

set -u

game_dir="${1:-.}"
extension="${2:-}"

script_dir=$(cd "$(dirname "$0")" && pwd) || exit 1
out_dir="$script_dir/Music"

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

for i in $(seq 0 26)
do
	wolf -mus "$i" >"$out_dir/music_$i.wlf"
done
