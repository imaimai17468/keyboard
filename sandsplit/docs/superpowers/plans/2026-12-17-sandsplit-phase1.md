# sandsplit 第 1 期（未確認の調査・配列・外形・CAD で組んで比べる）Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 設計書の未確認を調べ、配列・マトリクス・外形を元データから生成し、全部の部品を CAD で組んで衝突がないことを確かめ、Corne と Toucan に大きさ・厚さを数字で比べた 3D ページを作る。基板の配線、ファーム、発注は第 2 期以降。

**Architecture:** `sandsplit/` に ulpsplit と同じ形（`data/` の JSON → `scripts/` の生成 → `build/`、`tests/` の pytest）で作る。`keys.json` が唯一の元データで、外形・プレート・底板・基板の外形・CAD の部品の位置はここから作る。部品の立体は build123d で作り、共通部分の体積で衝突を確かめる。

**Tech Stack:** Python 3.12（リポジトリの `.venv`、uv）、build123d、pytest、three.js r147（3D ページ）

**Spec:** `sandsplit/docs/superpowers/specs/2026-12-17-sandsplit-design.md`

## Global Constraints

- 片手 5 列 × 3 段 ＋ 親指 3 キー。キーの間隔 19.05 mm（MX）
- 列のズレの初期値は QMK crkbd `LAYOUT_split_3x5_3`: 小指 0.3u・薬指 0.1u・中指 0・人差し指 0.1u・内側 0.2u（中指を基準に手前へ、1u = 19.05 mm）。Task 1 で Corne の基板の値が取れたらそちらに置き換える
- MX ホットスワップ。プレートの上面から基板の上面まで 5.0 mm、プレート 1.5 mm（FR-4）、底板 FR-4
- マイコン Seeed XIAO nRF52840 Plus（21 × 17.8 mm）を左右に 1 つずつ。無線
- トラックパッド Azoteq TPS43（40.3 × 43.3 × 2.03 mm、縦向き）。液晶 Waveshare 1.9 インチ（28.8 × 52.36 mm、表示部 23.10 × 43.12 mm、厚さ未確認・仮 4.0 mm）
- 液晶の側が central、トラックパッドの側が peripheral。液晶はステータス表示だけ、タッチはつながない
- 基板・プレート・底板は左右で 1 種類の設計データ。基板は裏返して使う。モジュールは作るときに一度決めたらそのまま（ピンヘッダー）
- プレートは 1 種類。両方のモジュールが入る穴を開け、モジュールごとの枠をはめる。モジュールの上面はプレートの上面にそろえる
- ネジは M2。キーとキーの間に置かず、外周に置く。底板より下に出すのはゴム足だけ
- 別々に作る部品どうしのすき間は片側 0.4 mm 以上（スキルの case.md）
- 部品の寸法・ピン・ZMK の対応は、出典を書いて示す。分からないものは「未確認」と書く
- 文書とコメントは日本語。比喩を使わない。「電線」ではなく「配線」

## Review Focus

1. 右手側（左右反転）でも、キーキャップどうし・キーキャップと外形のすき間が左手側と同じに保たれる → Task 2・3 で右手側も同じ検査をする
2. 液晶の側とトラックパッドの側の両方の組み合わせで衝突がない（片方だけ確かめて終わらない） → Task 5 で両方を検査する
3. 液晶の厚さが仮の 4.0 mm より厚くても、上面をプレートにそろえたまま収まる余裕があるか → Task 5 で 5.0 mm でも衝突しないことを確かめる
4. ネジの柱が外形の内側に収まり、どのキーキャップからも離れている（キーの間に入らない） → Task 3 で検査する
5. Task 1 で ZMK が peripheral 側のトラックパッドに対応していないと分かった場合、そのまま先へ進まない → Task 1 の最後の手順で止めて使う人に相談する

---

### Task 1: 未確認の調査

**Files:**
- Create: `sandsplit/docs/research.md`

**Interfaces:**
- Produces: `research.md` の表（項目・値・出典 URL・調べた日）。Task 2〜6 はここの値を使う

- [ ] **Step 1: 次の項目を調べ、表に書く**（出典は 2 つ以上。食い違いはそのまま書く）
  - Corne（foostan/crkbd）の基板データから、5 列（外側の 1 列を除く）の各列のズレ（mm）と、親指 3 キーの位置と角度
  - Corne の片手の外形（縦・横）と、MX のサンドイッチ型で組んだときの厚さ（底からプレートの上面、キーキャップの上面）
  - beekeeb Toucan の片手の外形と厚さ（商品ページ）
  - 1.9 インチ液晶の厚さと消費電流（バックライトを点けたとき・消したとき）
  - XIAO nRF52840 Plus で使えるピンの一覧（Seeed の資料と ZMK の `seeeduino_xiao_ble` の定義を照らす）
  - ZMK の分割で、peripheral 側のトラックパッド（ポインティングデバイス）が使えるか、使える版
  - 電池の候補（遊舎工房か秋月で買える LiPo、厚さ・幅・長さ・容量）
- [ ] **Step 2: 確かめる**: 表のすべての行に値か「未確認（理由）」と、出典が入っている
- [ ] **Step 3: ZMK の行が「使えない」または「未確認」なら、ここで止めて使う人に相談する**（設計書の決まり）
- [ ] **Step 4: Commit**

```bash
git add sandsplit/docs/research.md
git commit -m "sandsplit: research the open items (Corne coordinates, Toucan size, LCD thickness and current, XIAO Plus pins, ZMK peripheral pointing, battery)"
```

### Task 2: 配列（keys.json）

**Files:**
- Create: `sandsplit/data/layout_params.json`, `sandsplit/scripts/layout.py`, `sandsplit/tests/conftest.py`, `sandsplit/tests/test_layout.py`

**Interfaces:**
- Consumes: Task 1 の Corne の列のズレと親指の値
- Produces: `generate(params: dict, side: str) -> list[dict]`。キーは `{"id": str, "col": int, "row": int, "x_mm": float, "y_mm": float, "rot_deg": float}`（左手側が基準、x 右向き・y 下向き、列 0 が小指、row 3 が親指）。`side="right"` は x を反転し回転の符号を反転する。`keycap_corners(key: dict, cap_mm: float = 18.0) -> list[tuple[float, float]]`

`conftest.py` は ulpsplit と同じく `scripts/` を `sys.path` に入れる。

- [ ] **Step 1: 失敗するテストを書く**

```python
def test_counts():
    keys = generate(PARAMS, "left")
    assert len(keys) == 18
    assert sum(k["row"] == 3 for k in keys) == 3

def test_pitch_and_stagger():
    keys = {(k["col"], k["row"]): k for k in generate(PARAMS, "left")}
    assert keys[(1, 0)]["x_mm"] - keys[(0, 0)]["x_mm"] == pytest.approx(19.05)
    for c in range(5):
        assert keys[(c, 0)]["y_mm"] - keys[(2, 0)]["y_mm"] == pytest.approx(PARAMS["col_stagger_mm"][c])

@pytest.mark.parametrize("side", ["left", "right"])
def test_keycaps_do_not_overlap(side):  # 18.0 mm のキーキャップどうしが 0.5 mm 以上離れる
    ...

def test_right_is_mirror():
    l, r = generate(PARAMS, "left"), generate(PARAMS, "right")
    for a, b in zip(l, r):
        assert b["x_mm"] == pytest.approx(-a["x_mm"]) and b["rot_deg"] == pytest.approx(-a["rot_deg"])
```

- [ ] **Step 2: 走らせて失敗を確かめる**: `.venv/bin/python -m pytest sandsplit/tests/test_layout.py -q` → FAIL（`layout` が無い）
- [ ] **Step 3: `layout_params.json`（Task 1 の値）と `generate` を書く。** `main` は `build/layout/keys_left.json` と `keys_right.json` を書き出す
- [ ] **Step 4: 走らせて通ることを確かめる**: 同じコマンド → PASS
- [ ] **Step 5: Commit**（`sandsplit: layout params and keys.json generator`）

### Task 3: マトリクスとピン、外形とネジの位置

**Files:**
- Create: `sandsplit/scripts/matrix.py`, `sandsplit/scripts/outline.py`, `sandsplit/tests/test_matrix.py`, `sandsplit/tests/test_outline.py`

**Interfaces:**
- Consumes: `generate`、`keycap_corners`（Task 2）、Task 1 の XIAO のピン一覧
- Produces:
  - `assign(keys: list[dict]) -> list[dict]`（各キーに `"mrow"`, `"mcol"` を足す。6 列 × 3 行）
  - `MODULE_SIGNALS: list[str]`（トラックパッドと液晶の信号の和: `VCC, GND, SDA, SCL, TP_INT, TP_RST, SCK, MOSI, LCD_CS, LCD_DC, LCD_RST, LCD_BL`）
  - `pin_budget(xiao_pins: list[str]) -> dict`（マトリクス 9 本 ＋ モジュールの信号（電源を除く）が収まるか。`{"used": int, "available": int, "ok": bool}`）
  - `module_window() -> tuple[float, float]`（両モジュールが入る穴の内寸。各モジュールの外形 ＋ 片側 0.4 mm の、幅と高さの大きい方）
  - `outline(keys: list[dict], side: str) -> list[tuple[float, float]]`（キーキャップの外側 ＋ 余白 2.0 mm と、モジュールの区画を包む外形。角は丸める）
  - `screw_points(keys: list[dict], side: str) -> list[tuple[float, float]]`（外周の M2 の位置。6 本以上）

- [ ] **Step 1: 失敗するテストを書く**

```python
def test_matrix_unique():
    keys = assign(generate(PARAMS, "left"))
    assert len({(k["mrow"], k["mcol"]) for k in keys}) == 18

def test_pins_fit():
    assert pin_budget(XIAO_PINS)["ok"]  # XIAO_PINS は research.md の一覧から

def test_module_window_fits_both():
    w, h = module_window()
    assert w >= 40.3 + 0.8 and h >= 52.36 + 0.8

@pytest.mark.parametrize("side", ["left", "right"])
def test_keycaps_inside_outline(side):  # すべてのキーキャップの角が外形の内側で 2.0 mm 以上離れる
    ...

@pytest.mark.parametrize("side", ["left", "right"])
def test_screws_not_between_keys(side):  # 柱（φ4.5）がどのキーキャップとも重ならず、外形の内側に 1.0 mm 以上残る
    ...
```

- [ ] **Step 2: 走らせて失敗を確かめる**: `.venv/bin/python -m pytest sandsplit/tests/test_matrix.py sandsplit/tests/test_outline.py -q` → FAIL
- [ ] **Step 3: 実装する。** モジュールの区画は人差し指の内側の列の右（左手側）に置き、縦は列の範囲に収める。`pin_budget` が `ok=False` なら、マトリクスを直接つなぐ数に変えず、ここで止めて使う人に相談する
- [ ] **Step 4: 走らせて通ることを確かめる** → PASS
- [ ] **Step 5: Commit**（`sandsplit: matrix, pin budget, outline and screw positions`）

### Task 4: 部品の立体と高さ

**Files:**
- Create: `sandsplit/scripts/parts.py`, `sandsplit/scripts/stackup.py`, `sandsplit/tests/test_stackup.py`

**Interfaces:**
- Produces:
  - `parts.py`: `mx_switch(z_pcb_top, z_plate_top)`, `keycap(z_plate_top)`, `hotswap_socket()`, `xiao()`, `trackpad_tps43()`, `lcd_module(t: float = 4.0)`, `battery(l, w, t)`, `spacer_m2(h)`, `screw_m2(length)`。adjsplit の `parts.py` の同じ名前の関数から写し、寸法は Task 1 の値で直す
  - `stackup.py`: `zlevels(battery_t: float, lcd_t: float) -> dict`（`bottom0, bottom1, pcb0, pcb1, plate0, plate1, module_top`。底板 1.6、基板 1.6、プレート 1.5、プレートの上面 = 基板の上面 + 5.0、`module_top == plate1`）

- [ ] **Step 1: 失敗するテストを書く**

```python
def test_mx_spacing():
    z = zlevels(battery_t=4.5, lcd_t=4.0)
    assert z["plate1"] - z["pcb1"] == pytest.approx(5.0)
    assert z["module_top"] == pytest.approx(z["plate1"])

def test_socket_clears_bottom():  # ホットスワップソケット（基板の裏）と底板のすき間 0.5 mm 以上
    ...
```

- [ ] **Step 2: 走らせて失敗を確かめる** → FAIL
- [ ] **Step 3: 実装する。** 電池と XIAO の置き場所（基板の裏の底板との間か、モジュールの区画の下か）は、Task 5 の衝突検査が通り、厚さがいちばん小さくなる方にする
- [ ] **Step 4: 走らせて通ることを確かめる** → PASS
- [ ] **Step 5: Commit**（`sandsplit: part models and z levels`）

### Task 5: CAD で組んで衝突を確かめる

**Files:**
- Create: `sandsplit/scripts/assembly.py`, `sandsplit/tests/test_assembly.py`

**Interfaces:**
- Consumes: Task 2〜4 のすべて
- Produces: `build_half(side: str, module: str, lcd_t: float = 4.0) -> list[Part]`（`Part = (name, shape, color, category)`。module は `"lcd"` か `"pad"`）、`collisions(parts) -> list[tuple[str, str, float]]`（共通部分の体積 > 0.001 mm³ の組。はまる組み合わせは許す一覧で除く）

- [ ] **Step 1: 失敗するテストを書く**

```python
def test_check_detects_overlap():  # わざと重ねた 2 つの箱が衝突として出る
    ...

@pytest.mark.parametrize("side,module", [("left", "lcd"), ("right", "pad"), ("left", "pad"), ("right", "lcd")])
def test_no_collisions(side, module):
    assert collisions(build_half(side, module)) == []

def test_thicker_lcd_still_fits():
    assert collisions(build_half("left", "lcd", lcd_t=5.0)) == []
```

- [ ] **Step 2: 走らせて失敗を確かめる** → FAIL
- [ ] **Step 3: 実装する。** 部品: 底板、スペーサー、ネジ、基板（外形 = `outline`）、ソケット、スイッチ、キーキャップ、プレート（スイッチの穴 14.0 角 ＋ モジュールの穴 `module_window`）、モジュールの枠、モジュール、XIAO、電池、ゴム足
- [ ] **Step 4: 走らせて通ることを確かめる**: `.venv/bin/python -m pytest sandsplit/tests/test_assembly.py -q` → PASS
- [ ] **Step 5: Commit**（`sandsplit: full CAD assembly with collision checks for both module sides`）

### Task 6: 大きさの比較と 3D ページ

**Files:**
- Create: `sandsplit/scripts/export_viewer.py`, `sandsplit/scripts/viewer.html`, `sandsplit/docs/artifact/index.html`（生成物）, `sandsplit/docs/spec.md`

**Interfaces:**
- Consumes: `build_half`、`research.md` の Corne と Toucan の値
- Produces: `size_table() -> list[dict]`（`{"name", "w_mm", "d_mm", "h_plate_mm", "h_cap_mm"}`。sandsplit と Corne と Toucan）

- [ ] **Step 1: `size_table` を書き、`.venv/bin/python sandsplit/scripts/export_viewer.py` で表を出す**
- [ ] **Step 2: 3D ページを作る。** adjsplit の viewer の作り（STL を base64 で埋め込み、three.js r147、部品の種類ごとの表示切り替え、広い画面はサイドバー・スマホはドロワー）を使い、スライダーは付けない（動く部品が無い）。サイドバーに大きさの比較の表と、液晶の側・トラックパッドの側の切り替えを置く
- [ ] **Step 3: 確かめる**: 1280 px の幅（ダーク）と 390 px の幅（ライト）で自分のブラウザで表示し、`~/.claude/ui-design.md` に照らす
- [ ] **Step 4: `spec.md` に段階 1・3 の関門の結果（決めたこと・理由・未確認）と、大きさの比較を書く。** 電池のもちは、research.md の液晶の消費電流と、8 時間打つあいだ液晶は打っている間だけ点け 30 秒で消す条件で計算して書く
- [ ] **Step 5: Commit**（`sandsplit: size comparison with Corne and Toucan, 3D page, spec with stage 1 and 3 gates`）
- [ ] **Step 6: 3D ページを Artifact で公開し、使う人に大きさの比較と一緒に見せる。** 縦が Corne より大きい、横が Toucan より明らかに広い、厚さが Corne より明らかに厚い、のどれかに当たれば、そのことを先に書く
