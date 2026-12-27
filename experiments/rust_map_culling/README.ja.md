# DriftWithMe マップ判定 Rust/WASM 試作

## 目的・対象

既存ゲームの描画・移動・当たり判定・ゲーム進行を変更せず、毎フレームの静的マップ表示候補（チャンクの8頂点を投影してビューポートと比較）だけを一括計算する。参照は公開リポジトリ `sejiseji/DriftWithMe` のコミット `aa227d4139e3597186e8e79b9a383a656aea9c27`。標準マップは144チャンク、145静的オブジェクト。既存の描画順・候補IDの順序・浮動小数点の評価順・クリッピングと境界の不等号を維持。

3方式を同条件で比較した。
- original: 現行の `WorldData.query_visible_static_objects`。
- python_batch: カメラ係数を1回だけ計算して確保済みチャンク座標を評価する純Python版。
- rust/wasm: 同じ係数とチャンクをRustで一括評価。ネイティブはctypes、WebはPyodide→JS→WASM→Python。配列の転送、戻り値の処理、元のオブジェクト順で復元する時間を含む。

## 結果（中央値、ms）

|通常アフィン画角|現行|Python一括|Rust/WASM|
|---|---:|---:|---:|
|Linux 領域判定|3.301|0.743|0.053|
|Linux 描画命令生成|3.991|1.454|0.826|
|Linux Pyxel実描画|11.333|7.971|7.341|
|Chromium 領域判定|8.2|2.1|0.3|
|Chromium 描画命令生成|12.35|4.8|2.9|
|Chromium Pyxel実描画|32.3|23.5|21.7|

|透視投影画角|現行|Python一括|Rust/WASM|
|---|---:|---:|---:|
|Linux 領域判定|6.719|0.836|0.065|
|Linux 描画命令生成|8.279|2.001|1.180|
|Linux Pyxel実描画|14.695|8.149|7.319|
|Chromium 領域判定|20.6|2.6|0.3|
|Chromium 描画命令生成|23.25|5.9|3.5|
|Chromium Pyxel実描画|38.0|20.9|17.3|

実マップ候補および描画命令（順序、ID、depth、layer bias、atmosphere strength、統計値）は720カメラ姿勢で全一致（Native / Chromium）。Linux headless Pyxel 200フレーム、Chromium headless Pyxel WASM 100フレームでそれぞれ3方式の画素SHA256が一致（方式間の同一環境内一致。OS間の同一画素を主張するものではない）。
既存回帰テスト65件合格。アダプターが呼ばれた4件は元の判定と比較。

## 解釈

通常画角のブラウザ実描画中央値は約33%短縮。純Python最適化だけでも大きく改善し、Rust/WASMでさらに約1.8ms短縮できた。ブラウザの領域判定は約27倍だがゲーム全体は27倍にはならない。60Hzの目安16.67msをブラウザ実描画中央値でまだ上回る。p95は `browser_draw_results.json` を参照。実UI操作、端末描画合成、入力・物理更新、描画のfps、iPhone Safari実機は未検査。クラウドLinux上の結果でありMacやiPhoneの速度を保証しない。

`map_cull.wasm` は約20KiB。追加依存はPython標準ライブラリ、Web標準のWebAssemblyのみ。Rustのビルドツールは開発時のみ。実装を採用するなら、マップ更新時にバッファ再作成、WASM読込失敗時のPython版へのフォールバック、実機Safari計測を必須にする。衝突・経路探索・群れ計算は今回の変更対象外。

## 再現（隔離したチェックアウト）

Linux x86_64 / Python 3.12.16 / Rust 1.101.0 / Pyxel 2.9.9 / Chromium 158 / Pyodide 314.0.4 で実施。元ゲームは変更せず、別のディレクトリに試作ソースを展開する。

```sh
git clone https://github.com/sejiseji/DriftWithMe.git /tmp/drift-rust-trial
git -C /tmp/drift-rust-trial checkout aa227d4139e3597186e8e79b9a383a656aea9c27
python3 -m venv /tmp/drift-bench-venv
/tmp/drift-bench-venv/bin/pip install pyxel==2.9.9 pytest playwright
rustup target add wasm32-unknown-unknown
bash build.sh
export PYTHONPATH=/tmp/drift-rust-trial/src
/tmp/drift-bench-venv/bin/python benchmark.py
SDL_AUDIODRIVER=dummy /tmp/drift-bench-venv/bin/python full_draw.py
/tmp/drift-bench-venv/bin/python extra_cases.py
bash prepare_browser_deps.sh
/tmp/drift-bench-venv/bin/python prepare_browser.py /tmp/drift-rust-trial
# CHROMIUMは起動可能なChromium実行ファイルの絶対パス
CHROMIUM=/path/to/chromium /tmp/drift-bench-venv/bin/python run_browser.py
CHROMIUM=/path/to/chromium /tmp/drift-bench-venv/bin/python run_browser.py browser_draw.html browser_draw_results.json
```

この試作ZIPにはゲーム本体・元ゲーム素材・外部ランタイム・ネイティブ共有ライブラリを同梱していない。ローカルの既存ソースを再利用し、公式配布のランタイムを取得して再現する。Webの接続はサンプルHTML内のみ。本番のエントリポイント・GitHub Pagesは未変更。結果JSONは比較の生データ。

追加の地形検査：6種類の週別実マップ（6月3/4週・7月1〜4週）と、同じ実マップの576チャンク密度試験で計3,024条件。通常・透視、近遠クリッピング、ビューポートサイズ、画面マージンの変化で元判定との一致を確認。
