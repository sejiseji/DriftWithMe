#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
: "${RUSTC:=rustc}"
for name in kernel ground_kernel; do
  if [ "$name" = kernel ]; then native=libmap_cull.so; web=map_cull.wasm; else native=libground_project.so; web=ground_project.wasm; fi
  "$RUSTC" --edition=2021 -O -C strip=symbols -C panic=abort --crate-type=cdylib "$name.rs" -o "$native"
  "$RUSTC" --edition=2021 -O -C strip=symbols -C panic=abort --crate-type=cdylib --target wasm32-unknown-unknown "$name.rs" -o "$web"
done
