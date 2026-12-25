#!/bin/sh
# Run from the repository root. Only the Makefile's verified archives are staged.
set -eu

conflict() {
    echo "Local file or link differs: $1. Move it aside before retrying." >&2
    exit 1
}

# The targets live in Git, outside the staged directories. Check the links
# themselves instead of dereferencing them during installation or removal.
links() {
    for file in display.drf icsprout55.layermap techfile.tf; do
        echo "virtuoso/icsprout55/$file ../../techfile/$file"
    done
    echo 'virtuoso/model ../model'
}

case "$1" in
install)
    stage=$2
    links | while read -r path target; do
        [ "$(readlink "$stage/$path")" = "$target" ] || conflict "$path"
    done

    # Check parents before children so a local symlink cannot redirect a write.
    # An existing directory can contain optional CCS libraries and user files.
    (cd "$stage" && find IP pv techfile virtuoso -print) > "$stage/paths"
    while IFS= read -r path; do
        if [ -L "$path" ]; then
            [ -L "$stage/$path" ] &&
                [ "$(readlink "$path")" = "$(readlink "$stage/$path")" ] || conflict "$path"
        elif [ -e "$path" ] && [ -L "$stage/$path" ]; then
            conflict "$path"
        elif [ -d "$path" ]; then
            [ -d "$stage/$path" ] || conflict "$path"
        elif [ -e "$path" ]; then
            [ -f "$path" ] && [ -f "$stage/$path" ] &&
                cmp -s "$stage/$path" "$path" || conflict "$path"
        fi
    done < "$stage/paths"

    # Move whole missing subtrees. Entries below them now exist and are skipped.
    while IFS= read -r path; do
        if [ ! -e "$path" ] && [ ! -L "$path" ]; then
            mv -nT -- "$stage/$path" "$path"
        fi
    done < "$stage/paths"
    ;;
clean)
    # Check the installed subset before removing anything. Leave unlisted
    # content alone, including custom cells, extracted PDFs and working files.
    sums=$2
    temp=$(mktemp -d)
    trap 'rm -rf "$temp"' EXIT
    root=$(pwd -P)
    for list in release-files release-ccs-lib-files release-analog-files; do
        while read -r hash path; do
            [ -e "$path" ] || [ -L "$path" ] || continue
            [ -f "$path" ] && [ ! -L "$path" ] &&
                [ "$(readlink -f "$path")" = "$root/$path" ] || conflict "$path"
            echo "$hash  $path"
        done < "$sums/$list.sha256"
    done > "$temp/files"
    if [ -s "$temp/files" ]; then
        sha256sum --check --quiet "$temp/files"
    fi
    links | while read -r path target; do
        [ -L "$path" ] || continue
        [ "$(readlink "$path")" = "$target" ] || conflict "$path"
        [ "$(readlink -f "$(dirname "$path")")" = "$root/$(dirname "$path")" ] || conflict "$path"
        echo "$path"
    done > "$temp/links"
    cut -c 67- "$temp/files" >> "$temp/links"
    xargs -r -d '\n' rm -f -- < "$temp/links"
    # Prune only directories that held a managed path, deepest first.
    awk '{ while (sub("/[^/]+$", "")) print }' "$temp/links" |
        LC_ALL=C sort -ru | xargs -r -d '\n' rmdir --ignore-fail-on-non-empty --
    ;;
*) exit 2 ;;
esac
