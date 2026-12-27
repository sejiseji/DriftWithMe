#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
mkdir -p pyodide
for f in pyodide.js pyodide-lock.json pyodide.asm.mjs pyodide.asm.wasm python_stdlib.zip; do
  curl -fL --retry 2 "https://cdn.jsdelivr.net/pyodide/v314.0.4/full/$f" -o "pyodide/$f"
done
wheel=pyxel-2.9.9-cp311-abi3-emscripten_5_0_3_wasm32.whl
curl -fL --retry 2 "https://cdn.jsdelivr.net/gh/kitao/pyxel@2.9.9/wasm/$wheel" -o "$wheel"
