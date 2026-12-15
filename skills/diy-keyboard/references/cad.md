# CAD で組んで見せる

ケース・台・キーキャップなどの立体は、Python の CAD（build123d）で配列の mm 座標から生成し、基板やスイッチと一緒に組んで確かめ、3D で見せます。実例のスクリプトは `scripts/gen_assembly.py`（macjis）と `ulpsplit/scripts/`（ulpsplit）にあります。

## 環境

- リポジトリの `.venv`（uv で作った Python 3.12、build123d 0.13.0）を使い、`.venv/bin/python` で動かします。
- 基板の 3D は、KiCad の `kicad-cli` で書き出したもの（配線・パッド・シルク・部品入り）を使います（macjis の `gen_assembly.py`）。
- 座標は mm、z が上です。どの部品も同じ座標で置き、手で書き写した数値を使いません。

## 組んで確かめる

- 基板、スイッチ、ネジ、インサート、コネクタ、ケーブル、マイコン、モジュールまで、寸法どおりの立体として置きます。スイッチのように細部が要らない物は、外形の箱で十分です。
- 動く部品は、動く範囲の両端（いちばん上といちばん下など）に置いた組み合わせも作ります。
- 形の条件（肉が残る、ネジがインサートにかかる、など）は pytest で確かめます（`ulpsplit/tests/test_case.py`）。部品どうしがぶつからないことは、2 つの立体の共通部分の体積が 0 であることで確かめます（この確かめ方は、まだ実例がありません）。

## 3D で見せる（Artifact）

- glTF は、build123d（OCC）の書き出しで底面が表示されなかったので、STL と、部品の置き方・色を書いた `scene.json` で書き出します（`ulpsplit/scripts/export_3d.py`）。
- Artifact は GLB をそのまま配信できません。ulpsplit では STL を base64 のテキストにして、ページと一緒に publish しました（`ulpsplit/docs/artifact/3d/`）。ビューアは three.js r147 の STLLoader と OrbitControls です（`ulpsplit/scripts/viewer.html`）。
- macjis では glTF の JSON で配り、ビューアの側で GLB に組み直しました。容量は gltf-transform で頂点を量子化して減らしました。
- 部品ごとに表示を切り替えられるようにします（SKILL.md の「話し方」）。
- ページの元ファイルは、一時フォルダではなくリポジトリに置きます（例: `ulpsplit/docs/artifact/`）。一時フォルダは消えるので、次に直せなくなります。
