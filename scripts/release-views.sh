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
        echo "virtuoso/$file ../techfile/$file"
    done
}

case "$1" in
layout)
    # Keep the pinned archive intact. Its nested library now lives beside
    # model/ and techfile/, so libInitCustomExit.il can use ../model directly.
    stage=$2
    mv -T -- "$stage/virtuoso" "$stage/nested"
    cp -a -- "$stage/nested/icsprout55" "$stage/virtuoso"
    sed 's|^DEFINE icsprout55 \./icsprout55$|DEFINE icsprout55 .|' \
        "$stage/nested/cds.lib" > "$stage/virtuoso/cds.lib"
    links | while read -r path target; do
        ln -sfnT -- "$target" "$stage/$path"
    done
    ;;
install)
    stage=$2
    links | while read -r path target; do
        [ "$(readlink "$stage/$path")" = "$target" ] || conflict "$path"
    done

    # An older installation has a different cds.lib. Check it with the
    # complete nested tree just before replacing that directory.
    upgrade=false
    if [ ! -L virtuoso ] && [ -d virtuoso/icsprout55 ]; then
        upgrade=true
    fi

    # Check parents before children so a local symlink cannot redirect a write.
    # An existing directory can contain optional CCS libraries and user files.
    (cd "$stage" && find IP pv techfile virtuoso -print) > "$stage/paths"
    while IFS= read -r path; do
        if [ "$upgrade" = true ] && [ "$path" = virtuoso/cds.lib ]; then
            continue
        fi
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

    if [ "$upgrade" = true ]; then
        diff -qr --no-dereference "$stage/nested" virtuoso || conflict virtuoso
        mv -T -- virtuoso "$stage/previous"
        mv -T -- "$stage/virtuoso" virtuoso || {
            mv -T -- "$stage/previous" virtuoso
            exit 1
        }
    fi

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
