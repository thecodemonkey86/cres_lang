#!/bin/sh
# Baut crescc ohne Rust aus dem eingecheckten C-Startpunkt (Meilenstein M8).
#
#   cres-compiler/bootstrap/bootstrap.sh [--check-seed]
#
# 1. Stufe 0: bootstrap/crescc.c mit der C-Laufzeit übersetzen.
# 2. Stufe 0 übersetzt den Compiler aus dem Quelltext (C-Code gen1, Stufe 1).
# 3. Stufe 1 übersetzt ihn noch einmal (gen2). Fixpunkt: gen1 und gen2 sind gleich.
#    Ist gen1 gleich dem Startpunkt, wird Stufe 1 nicht neu übersetzt (gleicher C-Code).
# Mit --check-seed muss außerdem gen1 gleich dem Startpunkt sein (er ist aktuell).
# Ergebnis: cres-compiler/build/crescc. Der C-Compiler ist $CC, sonst cc.
set -eu

here=$(cd "$(dirname "$0")" && pwd)
compiler=$(dirname "$here")
root=$(dirname "$compiler")
runtime="$compiler/runtime"
build="$compiler/build"
cc=${CC:-cc}
flags="-std=c17 -O2 -D_POSIX_C_SOURCE=200809L -pthread"

check_seed=0
if [ "${1:-}" = "--check-seed" ]; then
    check_seed=1
fi

mkdir -p "$build/stage0" "$build/stage1"

echo "Stage 0: building the seed with $cc"
# shellcheck disable=SC2086
"$cc" $flags -I "$runtime" "$here/crescc.c" "$runtime/cres_rt.c" -lm -ldl -o "$build/stage0/crescc"

echo "Stage 1: the seed compiles cres-compiler"
"$build/stage0/crescc" c --release "$root/cresc/std" "$compiler" "$build/gen1.c"
if cmp -s "$here/crescc.c" "$build/gen1.c"; then
    # Gleicht gen1 dem Startpunkt, entstünde Stufe 1 aus demselben C-Code wie Stufe 0;
    # Stufe 0 dient dann als Stufe 1, Stufe 2 prüft weiterhin den Fixpunkt.
    echo "gen1 equals the seed; stage 0 serves as stage 1"
    cp "$build/stage0/crescc" "$build/stage1/crescc"
else
    # shellcheck disable=SC2086
    "$cc" $flags -I "$runtime" "$build/gen1.c" "$runtime/cres_rt.c" -lm -ldl -o "$build/stage1/crescc"
fi

echo "Stage 2: stage 1 compiles cres-compiler again"
"$build/stage1/crescc" c --release "$root/cresc/std" "$compiler" "$build/gen2.c"

if ! cmp -s "$build/gen1.c" "$build/gen2.c"; then
    echo "No fixpoint: stage 1 and stage 2 generated different C code" >&2
    exit 1
fi
echo "Fixpoint reached: stage 1 and stage 2 generate the same C code."

if ! cmp -s "$here/crescc.c" "$build/gen1.c"; then
    if [ "$check_seed" = 1 ]; then
        echo "The seed bootstrap/crescc.c is out of date; refresh it with" >&2
        echo "  cres-compiler/build/crescc c --release cresc/std cres-compiler cres-compiler/bootstrap/crescc.c" >&2
        cp "$build/stage1/crescc" "$build/crescc"
        exit 1
    fi
    echo "Note: the seed differs from the current compiler (refresh bootstrap/crescc.c)."
else
    echo "The seed is up to date."
fi

cp "$build/stage1/crescc" "$build/crescc"
echo "Built $build/crescc"
