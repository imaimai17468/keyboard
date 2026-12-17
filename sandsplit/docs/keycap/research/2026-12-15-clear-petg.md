# 透明の PETG をできるだけ透けるように刷る（2026-12-15 に調べた）

eSUN PETG+ の透明で、ファジースキンなしのキーキャップを刷るための設定を調べた。手元は Bambu Lab P2S、0.4 mm ノズル、テクスチャ PEI の板。

## 透けにくくなる原因

- 線と線の境目、線の間の空気のすき間、湿気の泡が光を散らす。層ごとに線の向きが変わると、境目が増えて白く濁る（Bambu Lab Wiki、Hackaday）
- PLA は結晶が光を曲げるが、PETG は結晶を作らないので、PETG の方が透けやすい（Bambu Lab Wiki）
- 厚いほど、形が込み入るほど透けにくい（Bambu Lab Wiki、Flashforge）

## 調べた設定

| 項目 | Bambu Lab Wiki（0.4 mm ノズル） | CNC Kitchen（PETG で比べた結果） | ほか |
|---|---|---|---|
| ファン | すべて止める | 0 %（30 % でも透けた） | Flashforge、QIDI も止める |
| ノズルの温度 | 高くする | 230 ℃（215〜250 ℃ を比べ、見た目は 220 ℃ が最もよかった） | Snapmaker は範囲の上の端 |
| 流量 | 少し上げる | 102 %（91〜105 % を比べ、上げるほど透けた） | |
| 層の高さ | 0.1 mm | 0.12 mm | |
| 線の幅 | 0.5 mm | 0.50 mm | |
| 壁 | 1 周 | 1 周 | |
| 上と下の面の層 | 0 | 0 | |
| 埋める線 | 100 %、向きは 0° か 90° | 100 %、aligned rectilinear、0° | |
| 速さ | すべて 20 mm/s | 15 mm/s（5〜60 mm/s を比べた） | Flashforge は 30 mm/s |
| ノズルの径 | 0.8 mm を勧める（線の数が減る） | | |
| 材料 | 刷る前に乾かす | 湿気の細かい泡で白くなる | |

## eSUN PETG+ の値

eSUN の製品ページ（esun3d.com）は自動の取得を断られて読めなかった。販売店 3DJake の eSUN PETG+ Clear のページの値を使った。

- 刷る温度 230〜250 ℃、板の温度 75〜90 ℃
- 熱で変形する温度 約 75 ℃
- 長く置いたあとは 60 ℃ で 8 時間以上乾かす

Bambu Studio 2.9 に eSUN PETG+ の材料の設定は無い（eSUN は PLA+ だけ）。Generic PETG @BBL P2S を元にした（ノズル 255 ℃、板 70 ℃、流量 0.95、ファン 40〜90 %）。

## Bambu の 0.8 mm ノズルの設定ファイル（2026-12-15 に読んだ）

Bambu Lab Wiki の「petg_-_transparent_parameters_-_0.8_mm_nozzle.3mf」（利用者の了承をもらってダウンロードした）。X1C の 0.8 mm ノズル、0.40mm Standard を元にしている。

| 項目 | 値 |
|---|---|
| 層の高さ | 0.2 mm（最初の層も 0.2 mm） |
| 線の幅 | すべて 0.82 mm |
| 壁、上と下の面の層 | 1 周、0、0 |
| 埋める線 | 100 %、aligned rectilinear、0° |
| 速さ | 外壁・内壁・埋める線・最初の層・すき間・橋渡し 20 mm/s、張り出しで速さを落とさない |
| ノズルの温度 | 270 ℃（材料は Bambu PETG Basic を元にした設定） |
| 流量 | 1.01 |
| ファン | 部品のファン 0 %、補助ファン 0 %、張り出しのファンは 90 % のまま |
| 材料の引き戻し | 0.2 mm |
| 板 | Engineering Plate、70 ℃ |

ノズルの温度は eSUN PETG+ の範囲（230〜250 ℃）を超えるので使わなかった。張り出しのファンは Bambu Lab Wiki の本文（ファンをすべて止める）に合わせて 0 % にした。

## 決めた設定（gadgets/keycap/params.py の CLEAR_）

- ノズル 250 ℃（eSUN の範囲の上の端）、板 80 ℃（範囲の中ほど）
- 流量 1.01（Bambu の 0.8 mm ノズルの設定の値）
- 0.8 mm ノズル（Bambu Lab Wiki が勧める。利用者が持っていて、透けやすい方を選んだ）
- 層 0.20 mm（最初の層も）、線の幅 0.82 mm、材料の引き戻し 0.2 mm、張り出しで速さを落とさない（Bambu の 0.8 mm ノズルの設定の値）、壁 1 周、上と下の面の層 0、埋める線 100 %（aligned rectilinear、0°、層ごとに回さない）
- すべての線 20 mm/s
- 部品を冷やすファンと補助ファンを止める
- 軸の直径を 5.9 mm にした（0.8 mm ノズルの線 1 本より肉を厚くするため。spec.md の記録）

スライスすると（Bambu Studio 2.9）、7 分 2 秒、1.28 g（0.4 mm ノズル、層 0.10 mm、線の幅 0.50 mm のときは 24 分 44 秒、1.10 g）。刷る間に部品のファンは回らず、押し出す線の速さは 20 mm/s を超えず、埋める線はすべて 0° の向きだった。
埋める線を rectilinear にすると、スライスが失敗した。

## 天面に艶を出す平らな板（2026-12-15 に Amazon で調べた）

利用者は平らな板を持っていない。Amazon で P2S に合う、片面が平らな PEI の両面の板を探した。どれも型番は書かれていない。

| 商品 | ASIN | 価格 | 在庫 | 出荷と販売 | 書かれていること |
|---|---|---|---|---|---|
| UniTak3D 両面 PEI ビルドプレート（光沢面 + 凹凸面、A1/P2S/X2D 用、257 × 257 mm） | B0C5JCJMV7 | ¥3,399 | 在庫あり | 出荷 Amazon、販売 UniTak3D-JP | プレートの識別コード付き、平らな面は 200 ℃ まで、多くの場合接着剤は要らない |
| IdeaFormer IR3 両面 金色 スムース PEI + テクスチャー PEI（258 × 258 mm） | B0FPFQ1D4X | ¥3,299 | 在庫あり | 出荷 Amazon、販売 Ideaformer-3D | P2S に対応、平らな面は 200 ℃ まで。識別コードは書かれていない |

P2S は刷り始めに板の種類を読む（G-code の M972 S19）。識別コードの書かれた UniTak3D を勧める。商品ページのレビューに、識別コードの読み取りでエラーが出ることがあると書かれていた。

## 刷ったら確かめること

- 天面は板に着くので、テクスチャ PEI の粒が写ってつや消しになる。平らな板で刷れば天面に艶が出る見込み（確かめていない）
- 十字の溝のきつさ（PETG は PLA と縮み方が違う）

## 出典（2026-12-15 に読んだ）

- Bambu Lab Wiki「Printing Tips for Translucent PLA/PETG」 https://wiki.bambulab.com/en/knowledge-sharing/transparent-petg
- Hackaday「How To Print PETG As Transparently As Possible」（2025-11-29） https://hackaday.com/2025/11/29/how-to-print-petg-as-transparently-as-possible
- CNC Kitchen「Transparent FDM 3D prints are clearly stronger」 https://www.cnckitchen.com/blog/transparent-fdm-3d-prints-are-clearly-stronger
- 3DJake「eSUN PETG+ Clear」 https://www.3djake.com/esun/petg-clear-7
- 検索の結果の要約で読んだもの（本文は読んでいない）: Snapmaker、Flashforge の PETG の手引き、QIDI Wiki
