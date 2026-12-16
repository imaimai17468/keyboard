# 超薄型 ULP 分割キーボード 第 1 期（部品の確認・厚さ・配列・マトリクス）の実装計画

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 部品の寸法と入手性を出典つきで確かめ、それをもとに厚さの見積もり、片側 18 キーの人間工学的な配列、iPad mini に収まる外形、マトリクスとピンの割り当てを生成する。ここまでを使う人に確かめてもらう（diy-keyboard の段階 1〜3 の関門）。

**Architecture:** 確かめた寸法は `ulpsplit/data/parts.json` だけに書く（値ごとに出典と確かめた日を付ける）。後のスクリプトはすべてこのファイルを読む。配列はパラメータ（列のずらし量、扇形の角度、親指の位置）から生成した `keys.json` を唯一の元データにする。基板・ケース・キーキャップ・ファームは第 2 期以降、このファイルから作る。

**Tech Stack:** Python 3.12（`.venv`）、pytest、SVG と PDF の出力（PDF は 1:1 印刷用）。KiCad と build123d は第 2 期から使う。

**Spec:** `ulpsplit/docs/superpowers/specs/2026-11-29-ulp-split-design.md`

**この計画の範囲:** 第 1 期だけを扱う。基板・ケース・キーキャップ・ファーム・発注（段階 4〜7）は、Task 1 で確かめる値（ULP のパッドの形、キーキャップの取り付け、電池の寸法）しだいで中身が変わる。だから、第 1 期の関門を通ってから別の計画にする。

## Global Constraints

- 置き場所: このリポジトリの `ulpsplit/` の下に置く（scripts / data / tests / docs / build）。macjis のファイルは変えない。`.venv` と `scripts/kicad_python.sh` は使い回してよい
- 部品は AGENTS.md に従う: PCBA の部品は JLCPCB の Basic Parts で、LCSC に在庫が豊富なもの。手で半田付けする部品は秋月電子に在庫があるもの。小さい部品は PCBA に任せる
- 了承済みの例外: CHERRY MX ULP（PCBA で工場に付けてもらう。Basic Parts ではない）、XIAO nRF52840 系
- 使う人は表面実装の部品を自分で付けない。手で半田付けするのは XIAO と電池の線だけ
- スイッチは CHERRY MX ULP **Tactile**。キーは 36 個（片側は 5 列 × 3 段 ＋ 親指 3 個）
- つないだ外形は iPad mini（保護フィルムあり、ケースなし）の外形に合わせる。片側はその半分
- 樹脂どうしのすき間は片側 0.4 mm 以上。100 mm を超える部品は長さの 0.5% の膨らみを見込む
- 確かめていない値を、確かめた値として使わない。`parts.json` の値には必ず `source` と `checked` を付ける。確かめられなかった値は `"source": "未確認"` とし、スクリプトはその値を使うときに警告を出す
- 注文と支払いはしない

## Review Focus

1. **`parts.json` に未確認の値が残ったまま配列や厚さを出してしまう** → 未確認の値を使うと、スクリプトが標準エラーに `未確認:` で始まる警告を出す。テスト `test_unverified_value_warns`（Task 2）
2. **キーの外形が iPad の半分には収まっても、ケースの壁・合わせ目の凸凹・XIAO・電池の分を引くと収まらない** → 外形の判定は、壁と凸凹を引いた内側の領域で行う。テスト `test_fit_uses_inner_area_after_walls_and_joint`（Task 4）
3. **扇形に回したキーどうしが角で重なる、またはキーキャップ同士のすき間が足りない** → 回した後の外形で重なりと最小のすき間を判定する。テスト `test_rotated_keys_keep_min_gap`（Task 3）
4. **左右を鏡写しにしたとき、マトリクスやピンの対応まで鏡になって、ファームの左右が食い違う** → 右側のキーにも左と同じ (row, col) の規則を当て、ピンは左右で同じにする。テスト `test_right_half_uses_same_pins_and_mirrored_columns`（Task 5）
5. **閉じたときにキーキャップがフィルムに当たる** → 厚さの計算で、ふちの高さを「キーキャップの天面＋すき間」から求める。テスト `test_rim_clears_keycap_with_film`（Task 2）

---

### Task 1: 部品の値と入手性を出典つきで確かめる

**Files:**
- Create: `ulpsplit/data/parts.json`
- Create: `ulpsplit/docs/parts.md`（部品表: 型番・店・在庫・値段・Basic か Extended か・出典 URL・確かめた日）
- Create: `ulpsplit/docs/spec.md`（設計書の「決まったこと」を確定事項として写す。AGENTS.md の例外 2 つと、了承をもらったことを書く）

**Interfaces:**
- Produces: `parts.json` の形。各部品のキーの下に、寸法の名前ごとに `{"value": <mm の数>, "source": "<URL / データシート名と頁 / 実測>", "checked": "YYYY-MM-DD"}` を置く。必ず入れる部品と寸法の名前:
  - `ulp`: `body_w`, `body_d`, `height_above_pcb`（キーキャップを除くスイッチの高さ）, `travel`, `footprint_w`, `footprint_d`, `reflow_peak_c`
  - `keycap`: `w`, `d`, `top_above_switch`（スイッチの天面からキーキャップの天面まで）, `pitch_x`, `pitch_y`
  - `xiao`: `w`, `l`, `h_total`（USB-C の口を含む）, `usb_inset`（基板の端から USB の口の面まで）
  - `battery`: `w`, `l`, `t`
  - `pcb`: `t`
  - `ipad`: `w`, `h`, `t`, `corner_r`
  - `film`: `t`
  - `magnet`: `d`, `t`
  - `case`: `floor_t`, `wall_t`, `rim_gap`（キーキャップの天面とフィルムのすき間）, `joint_clear`（0.4 以上）
- Produces: `parts.md` の「決まらないと先に進めない項目」の節。ULP を JLCPCB に渡す方法の結論を、「部品の調達で取り寄せられる」「自分で送る」「どちらも不可 → 設計書の代わりの道へ」のどれかで書く

- [ ] **Step 1: ULP Tactile を調べる。** CHERRY の公式ショップ、`pashutk/Cherry_MX_ULP`、ほかの販売店で、型番・値段・在庫を確かめる。データシートの寸法・パッドの形・リフローの温度を、2 つ以上の出典で照らし合わせる。食い違う所は `parts.md` に並べて書く。キーキャップの取り付け図が公開されていなければ、「CHERRY に問い合わせが要る」と書き、問い合わせの文面の案を添える
- [ ] **Step 2: JLCPCB に ULP をどう渡せるかを調べる。** JLCPCB のヘルプにある部品の調達（Global Sourcing）と、部品の持ち込み（Consigned Parts）の条件・費用・日数を確かめる。Basic Parts ではない部品の追加料金も確かめる。分からない所は、問い合わせの文面の案を書く
- [ ] **Step 3: ほかの部品を調べる。**
  - ダイオード: LCSC の番号・Basic か・在庫。macjis の 1N4148W が Basic なら第一候補にする
  - XIAO nRF52840（Plus でない方）と Plus: 寸法と高さ。どちらにするかは Task 5 のピンの数で決める
  - 薄型 LiPo: 秋月電子の在庫と厚さ。1 日ほど持つ容量を下限にする
  - 磁石: 薄いネオジム磁石。秋月電子の在庫
  - iPad mini: Apple の公式の仕様で寸法と角の丸みを確かめる。手元の型も確かめる。縁の磁石の位置と、画面を消したり点けたりする磁気センサーの位置を、公開資料（Apple のアクセサリー設計ガイドラインなど）で調べる。見つからなければ「未確認」とし、組み立てのときに方位磁針のアプリや磁石で探す手順を `parts.md` に書く
  - 保護フィルム: 貼る製品が決まっていなければ「未確認」とし、使う人に厚さを聞く
- [ ] **Step 4: `parts.json` と `parts.md` を書く。** 確かめられなかった値は `"source": "未確認"` にする
- [ ] **Step 5: 確かめる。** `python3 -I -c "import json;d=json.load(open('ulpsplit/data/parts.json'));print(sum(1 for p in d.values() for v in p.values() if v['source']=='未確認'))"` で、未確認の値の数が出る。その数と中身を `parts.md` の冒頭に書く
- [ ] **Step 6: 使う人に部品表を見せる（関門）。** ULP の入手と JLCPCB への渡し方が駄目だったら、設計書の代わりの道（持ち込み → 手で付けられる薄いスイッチ）を提案し、決めてもらう。了承をもらうまで Task 3 以降に進まない（Task 2 は進めてよい）
- [ ] **Step 7: Commit**

```bash
git add ulpsplit/data/parts.json ulpsplit/docs/parts.md ulpsplit/docs/spec.md
git commit -m "ulpsplit: verified parts table and spec"
```

### Task 2: 部品の値の読み込みと、厚さの見積もり

**Files:**
- Create: `ulpsplit/scripts/parts.py`
- Create: `ulpsplit/scripts/stackup.py`
- Create: `ulpsplit/tests/test_parts.py`, `ulpsplit/tests/test_stackup.py`
- Create: `ulpsplit/tests/fixtures/parts_min.json`（テスト用。全部の値に出典を付け、`ulp.height_above_pcb` だけ未確認にしたもの）

**Interfaces:**
- Produces: `load_parts(path: Path) -> dict[str, dict[str, float]]`。値だけの辞書を返す。未確認の値を読むと、標準エラーに `未確認: <部品>.<寸法>` を 1 行出す
- Produces: `stackup(p: dict[str, dict[str, float]]) -> dict[str, float]`。キーは `key_stack`（pcb.t + ulp.height_above_pcb + keycap.top_above_switch）、`xiao_stack`、`battery_stack`、`inner`（この 3 つのうち一番大きい値）、`rim_top`（key_stack + case.rim_gap + film.t）、`total`（case.floor_t + max(inner, rim_top)）
- CLI: `.venv/bin/python ulpsplit/scripts/stackup.py ulpsplit/data/parts.json` で、各値を mm で 1 行ずつ出す

- [ ] **Step 1: pytest を入れる。** `.venv/bin/python -m pip install pytest` を実行し、`.venv/bin/python -m pytest --version` が通ることを確かめる
- [ ] **Step 2: 失敗するテストを書く**

```python
def test_unverified_value_warns(capsys):
    p = load_parts(FIX / "parts_min.json")
    assert "未確認: ulp.height_above_pcb" in capsys.readouterr().err
    assert isinstance(p["ulp"]["height_above_pcb"], float)

def test_inner_is_max_not_sum():
    s = stackup(P)  # P: テスト内の辞書。key_stack=4.0, xiao_stack=3.6, battery_stack=3.0 になる値
    assert s["inner"] == pytest.approx(4.0)

def test_rim_clears_keycap_with_film():
    s = stackup(P)  # case.rim_gap=0.5, film.t=0.3
    assert s["rim_top"] == pytest.approx(s["key_stack"] + 0.5 + 0.3)
    assert s["total"] == pytest.approx(P["case"]["floor_t"] + max(s["inner"], s["rim_top"]))
```

- [ ] **Step 3: テストが失敗することを確かめる。** `.venv/bin/python -m pytest ulpsplit/tests -v` で ImportError になる
- [ ] **Step 4: `parts.py` と `stackup.py` を書く。** `xiao_stack` は pcb.t + xiao.h_total（XIAO は基板の表に載せる）、`battery_stack` は battery.t ＋ 0.3（電池の下の絶縁のテープと、膨らみの分）
- [ ] **Step 5: テストが通ることを確かめる。** 同じコマンドで 3 件 PASS
- [ ] **Step 6: 本番の `parts.json` で実行する。** 出てきた `total` を `ulpsplit/docs/spec.md` の「厚さの目標」に書く。一番厚い物（key / xiao / battery）がどれかも書く
- [ ] **Step 7: Commit**

```bash
git add ulpsplit/scripts/parts.py ulpsplit/scripts/stackup.py ulpsplit/tests ulpsplit/docs/spec.md
git commit -m "ulpsplit: parts loader and thickness stackup"
```

### Task 3: 片側 18 キーの配列を生成する

**Files:**
- Create: `ulpsplit/scripts/layout.py`
- Create: `ulpsplit/data/layout_params.json`
- Create: `ulpsplit/tests/test_layout.py`

**Interfaces:**
- Consumes: `load_parts`（Task 2）。`keycap.pitch_x`, `keycap.pitch_y`, `keycap.w`, `keycap.d`
- Produces: `layout_params.json` の形: `{"col_stagger_mm": [5 個], "col_splay_deg": [5 個], "thumb": [{"dx_mm", "dy_mm", "rot_deg"} を 3 個], "min_gap_mm": 1.0}`。初期値は列のずらし `[0, 2.5, 5.0, 2.5, -2.0]`（小指から人差し指の外側へ）、扇形 `[0, 0, 0, 0, 0]`
- Produces: `generate(params: dict, parts: dict, side: str) -> list[dict]`。side は `"left"` か `"right"`。各キーは `{"id": int, "side": str, "col": int, "row": int, "kind": "main"|"thumb", "x_mm": float, "y_mm": float, "rot_deg": float}`。row 0〜2 は main、row 3 は thumb。右は左を x について鏡写しにしたもの
- Produces: `keys.json`（`{"left": [...], "right": [...]}`）、プレビューの `layout.svg`、1:1 印刷用の `layout_1to1.pdf`（A4、縁に 50 mm の目盛りを入れる）。CLI: `.venv/bin/python ulpsplit/scripts/layout.py ulpsplit/data/layout_params.json ulpsplit/data/parts.json ulpsplit/build/layout`

- [ ] **Step 1: 失敗するテストを書く**

```python
def test_left_has_18_keys_5x3_plus_3_thumbs():
    ks = generate(PARAMS, PARTS, "left")
    assert len(ks) == 18
    assert sum(k["kind"] == "thumb" for k in ks) == 3
    assert {(k["col"], k["row"]) for k in ks if k["kind"] == "main"} == {(c, r) for c in range(5) for r in range(3)}

def test_rotated_keys_keep_min_gap():
    params = {**PARAMS, "col_splay_deg": [8, 6, 3, 0, -3]}
    ks = generate(params, PARTS, "left")
    assert min_keycap_gap(ks, PARTS) >= params["min_gap_mm"]  # 回した後の長方形どうしの最短距離

def test_right_is_mirror_of_left():
    l, r = generate(PARAMS, PARTS, "left"), generate(PARAMS, PARTS, "right")
    for a, b in zip(l, r):
        assert b["x_mm"] == pytest.approx(-a["x_mm"]) and b["y_mm"] == pytest.approx(a["y_mm"])
        assert b["rot_deg"] == pytest.approx(-a["rot_deg"])
```

- [ ] **Step 2: テストが失敗することを確かめる。** `.venv/bin/python -m pytest ulpsplit/tests/test_layout.py -v`
- [ ] **Step 3: `generate` と `min_keycap_gap(keys, parts) -> float` を書く。** 最短距離は、回した長方形の 4 つの角を shapely を使わずに求め、辺と辺の距離の最小にする（新しい依存を増やさない）。PDF は matplotlib が `.venv` にあれば使い、無ければ SVG を 1:1 で出して、印刷の手順を `ulpsplit/docs/spec.md` に書く
- [ ] **Step 4: テストが通ることを確かめる。** 同じコマンドで 3 件 PASS
- [ ] **Step 5: Commit**

```bash
git add ulpsplit/scripts/layout.py ulpsplit/data/layout_params.json ulpsplit/tests/test_layout.py
git commit -m "ulpsplit: parametric 18-key half layout"
```

### Task 4: iPad mini の半分に収まるかを判定する

**Files:**
- Create: `ulpsplit/scripts/outline.py`
- Create: `ulpsplit/tests/test_outline.py`

**Interfaces:**
- Consumes: `load_parts`（Task 2）、`generate`（Task 3）
- Produces: `half_outline(parts: dict, orientation: str) -> tuple[float, float]`。orientation が `"upright"` なら (ipad.w / 2, ipad.h)、`"rotated"`（持ち歩くときに 90° 回す）なら (ipad.h, ipad.w / 2)。単位 mm、(幅, 奥行き)
- Produces: `inner_area(parts: dict, orientation: str) -> tuple[float, float]`。壁（case.wall_t × 2）を引き、合わせ目の側だけ凸凹の分（`JOINT_DEPTH_MM = 2.0` ＋ case.joint_clear）を幅から引いた値。凸凹の深さはこのファイルの定数にする（作り手の判断）
- Produces: `check_fit(keys: list[dict], parts: dict, orientation: str) -> dict`。返り値は `{"fits": bool, "key_bbox": (w, d), "free_for_xiao_battery": (w, d), "reason": str}`。キーの外形の囲み（回した後）に加えて、XIAO と電池の置き場所（キーの外の、横か上の帯）が内側の領域に入るかを判定する
- CLI: `.venv/bin/python ulpsplit/scripts/outline.py ulpsplit/build/layout/keys.json ulpsplit/data/parts.json` で、2 つの向きそれぞれの判定を出す

- [ ] **Step 1: 失敗するテストを書く**

```python
def test_half_outline_orientations():
    assert half_outline(PARTS, "upright") == pytest.approx((PARTS["ipad"]["w"] / 2, PARTS["ipad"]["h"]))
    assert half_outline(PARTS, "rotated") == pytest.approx((PARTS["ipad"]["h"], PARTS["ipad"]["w"] / 2))

def test_fit_uses_inner_area_after_walls_and_joint():
    w, d = inner_area(PARTS, "upright")
    assert w == pytest.approx(PARTS["ipad"]["w"] / 2 - 2 * PARTS["case"]["wall_t"] - (2.0 + PARTS["case"]["joint_clear"]))

def test_keys_that_only_fit_raw_outline_are_rejected():
    keys = keys_with_bbox(width=PARTS["ipad"]["w"] / 2 - 0.5)  # 外形には入るが、壁を引くと入らない
    assert check_fit(keys, PARTS, "upright")["fits"] is False
```

- [ ] **Step 2: テストが失敗することを確かめる。** `.venv/bin/python -m pytest ulpsplit/tests/test_outline.py -v`
- [ ] **Step 3: `outline.py` を書く**
- [ ] **Step 4: テストが通ることを確かめる。** 3 件 PASS
- [ ] **Step 5: 本番の値で 2 つの向きを判定する。** 両方入るなら、キーの外の場所が広い方をおすすめとして `ulpsplit/docs/spec.md` に書く。どちらも入らなければ、`layout_params.json` の扇形や親指の位置を見直す
- [ ] **Step 6: Commit**

```bash
git add ulpsplit/scripts/outline.py ulpsplit/tests/test_outline.py ulpsplit/docs/spec.md
git commit -m "ulpsplit: fit check against iPad mini half outline"
```

### Task 5: マトリクスとピンを割り当てる

**Files:**
- Create: `ulpsplit/scripts/matrix.py`
- Create: `ulpsplit/tests/test_matrix.py`

**Interfaces:**
- Consumes: `keys.json`（Task 3）
- Produces: `assign(keys: list[dict]) -> list[dict]`。各キーに `matrix_row`（0〜3）と `matrix_col`（0〜4）を付ける。main は (row, col) をそのまま使う。thumb は matrix_row 3 にし、親指の 3 個を matrix_col 1〜3 に置く。右側も同じ規則にする（col は左右とも、内側を 4 として数える）
- Produces: `ROW_PINS: list[str]`（4 本）と `COL_PINS: list[str]`（5 本）。XIAO nRF52840（Plus でない方）の縁の D0〜D10 から選ぶ。nRF の番号は `scripts/matrix.py` の `XIAO` の表から取り、出典の行をコメントに写す。左右で同じピンを使う。ダイオードは col2row
- Produces: `matrix.json`（`{"left": [...], "right": [...], "row_pins": [...], "col_pins": [...]}`）

- [ ] **Step 1: 失敗するテストを書く**

```python
def test_each_key_has_unique_cell():
    ks = assign(LEFT)
    cells = [(k["matrix_row"], k["matrix_col"]) for k in ks]
    assert len(set(cells)) == 18

def test_pins_fit_xiao_edge_and_avoid_reserved():
    assert len(ROW_PINS) == 4 and len(COL_PINS) == 5
    assert set(ROW_PINS + COL_PINS) <= {f"D{i}" for i in range(11)}
    assert len(set(ROW_PINS + COL_PINS)) == 9

def test_right_half_uses_same_pins_and_mirrored_columns():
    l, r = assign(LEFT), assign(RIGHT)
    for a, b in zip(l, r):
        assert (a["matrix_row"], a["matrix_col"]) == (b["matrix_row"], b["matrix_col"])
```

- [ ] **Step 2: テストが失敗することを確かめる。** `.venv/bin/python -m pytest ulpsplit/tests/test_matrix.py -v`
- [ ] **Step 3: `matrix.py` を書く。** 9 本で足りるので、XIAO は Plus でない方にする。理由は、裏の追加パッドを使わないことと、macjis で起きた D17 の取り違え（lessons の 1）を避けられること。これを `ulpsplit/docs/spec.md` に書く
- [ ] **Step 4: テストが通ることを確かめる。** 3 件 PASS
- [ ] **Step 5: Commit**

```bash
git add ulpsplit/scripts/matrix.py ulpsplit/tests/test_matrix.py ulpsplit/docs/spec.md
git commit -m "ulpsplit: 4x5 matrix and XIAO pin assignment"
```

### Task 6: 1:1 で印刷して手を置いてもらい、第 1 期の関門を通す

**Files:**
- Modify: `ulpsplit/data/layout_params.json`（使う人の感想に合わせる）
- Modify: `ulpsplit/docs/spec.md`

- [ ] **Step 1: まとめて実行するスクリプトを書く。** `ulpsplit/scripts/build_phase1.sh` で stackup → layout → outline → matrix を順に実行する。全部の出力が `ulpsplit/build/` に出て、最後に厚さの合計と、2 つの向きの判定が出る
- [ ] **Step 2: プレビューを見せる。** `orca file open ulpsplit/build/layout/layout.svg` で開き、`layout_1to1.pdf` を印刷する手順（拡大縮小なし、目盛りの 50 mm を定規で測る）を伝える
- [ ] **Step 3: 使う人に手を置いてもらう。** 列のずらし、扇形、親指の位置の感想を聞き、`layout_params.json` を直して Step 1 からやり直す。良いと言われるまで繰り返す
- [ ] **Step 4: 関門を確かめる。** `ulpsplit/docs/spec.md` に次が書かれていること: 確定事項（設計書と Task 1 の部品）、厚さの目標と一番厚い物、配列の最終のパラメータ、持ち歩くときの向き、マトリクスとピン、未確認で残っている値と確かめる時期。`.venv/bin/python -m pytest ulpsplit/tests -v` が全部 PASS すること
- [ ] **Step 5: Commit**

```bash
git add ulpsplit/scripts/build_phase1.sh ulpsplit/data/layout_params.json ulpsplit/docs/spec.md
git commit -m "ulpsplit: phase 1 gate — layout approved"
```

## 第 2 期以降（第 1 期の関門のあとで、別の計画にする）
- 基板: ULP のフットプリント（Task 1 で確かめた値）、左右の基板の生成、自動配線、DRC、JLCPCB の PCBA 用の BOM と部品の位置のファイル
- ケース: 外形、凸凹の合わせ目、磁石の穴、ふちのパッド、USB-C の穴（13 × 7 mm 以上、口は外側の面から 1 mm 以内）、はまる所の一覧
- キーキャップ: ULP の取り付けの形、軸のはまり具合の試作
- ファーム: ZMK の分割（central と peripheral）、キーマップ（英数・かなは親指）
- 発注と組み立て
