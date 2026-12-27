#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
: "${RUSTC:=rustc}"
"$RUSTC" --edition=2021 -O -C strip=symbols -C panic=abort --crate-type=cdylib kernel.rs -o libmap_cull.so
"$RUSTC" --edition=2021 -O -C strip=symbols -C panic=abort --crate-type=cdylib --target wasm32-unknown-unknown kernel.rs -o map_cull.wasm
