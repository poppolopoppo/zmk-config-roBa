#!/usr/bin/env bash
set -euo pipefail
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
plasma="${XDG_DATA_HOME:-$HOME/.local/share}/plasma"
build="$(mktemp -d)"
trap 'rm -rf "$build"' EXIT

widgets=(org.bek.keybeacon)
if [[ ${1:-} == --with-easyeffects ]]; then
    widgets+=(org.bek.eeprofile)
fi

cmake -S "$here/native" -B "$build" -DCMAKE_BUILD_TYPE=Release
cmake --build "$build" --parallel
cmake --install "$build" --prefix "$build/stage"

# Replace the plugin by rename: a running Plasma may still map the old inode.
dest="$plasma/org/bek/desktop"
mkdir -p "$dest"
for file in "$build/stage/org/bek/desktop/"*; do
    tmp=$(mktemp "$dest/.install.XXXXXX")
    install -m644 "$file" "$tmp"
    mv -f "$tmp" "$dest/${file##*/}"
done
for id in "${widgets[@]}"; do
    mkdir -p "$plasma/plasmoids/$id"
    cp -R "$here/plasmoid/$id/." "$plasma/plasmoids/$id/"
done
echo "Reload Plasma to activate changes: systemctl --user restart plasma-plasmashell.service"
