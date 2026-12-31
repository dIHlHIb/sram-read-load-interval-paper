#!/bin/sh
set -eu
: "${PACKAGES:?Set PACKAGES}" "${MATHLIB_ROOT:?Set MATHLIB_ROOT}"
export LEAN_NUM_THREADS=1
build=$(mktemp -d "$PWD/.transport.XXXXXXXX")
trap 'rm -f "$build/Chain.olean" "$build/Chain.lean" "$build/Transport.lean" "$build/Checked.lean"; rmdir "$build"' EXIT
cp "$PACKAGES/sram-read-restore-cycle/Chain.lean" "$build/"
cp "$PACKAGES/voltage-time-comparator-certificate/Checked.lean" "$build/"
cp "$(dirname "$0")/Transport.lean" "$build/"
export LEAN_PATH="$build:$MATHLIB_ROOT/.lake/build/lib/lean"
for lib in "$MATHLIB_ROOT"/.lake/packages/*/.lake/build/lib/lean; do LEAN_PATH="$LEAN_PATH:$lib"; done
cd "$build"
"${LEAN:-lean}" -j1 -DwarningAsError=true -o Chain.olean Chain.lean
"${LEAN:-lean}" -j1 -DwarningAsError=true Transport.lean
"${LEAN:-lean}" -j1 -DwarningAsError=true Checked.lean
