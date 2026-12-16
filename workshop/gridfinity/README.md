# 工具棚（Gridfinity の引き出し）

幅 40 × 奥行 30 × 高さ 30 cm の棚 2 段に、3D 印刷の引き出しを 2 列ずつ置く計画（2026-11-30）。プリンターは Bambu Lab P2S（友達から譲ってもらう予定）、収納は 0.6 mm ノズル・PLA。

- 配置と 3D の完成図: `index.html`（Artifact: https://claude.ai/artifact/BrdLTZnUUWer1aHPPv2BLt）
- 引き出しの枠は MakerWorld の Gridfinity Modular Drawer Generator（https://makerworld.com/en/models/1873804）の Customize で作った
  - 上の枠（浅い引き出し 2 段）: Columns 4・Rows 5・Tiers 2・Units 10・Gridfinity Lid 1 → `Gridfinity引き出し_上の枠_4x5_2段x10u.3mf`
  - 下の枠（深い引き出し 1 段）: Columns 4・Rows 5・Tiers 1・Units 20・Gridfinity Lid 1 → `Gridfinity引き出し_下の枠_4x5_1段x20u.3mf`
  - 測った外寸はどちらも 167.4 × 209.4 × 145.6 mm。2 列で幅 335 mm、2 つ重ねて最大 291 mm
- 未確認: 引き出しの中に Gridfinity の箱が何マス入るか（3 × 4 マスの見込み）、重ねた実際の高さ、印刷時間と材料の量（Bambu Studio で確かめる）
- 引き出しの中の箱の配置は Gridfinity Layout Tool（https://gridfinitylayouttool.com/）に「Drawer shallow」「Drawer deep」として作った（4 × 5 マス前提。3 × 4 に直す必要あり。データはブラウザ（Dia）の中だけ）

## Bambu Studio で刷る（2026-12-07）

`make_plates.py` が、書き出した 3MF（組んだ姿の 1 つの形）を部品に分け、P2S の板に並べたプロジェクトの 3MF を `workshop/build/gridfinity/` に作る。

```
.venv/bin/python workshop/gridfinity/make_plates.py
```

- 置き方は作者の答え（MakerWorld の質問欄）のとおり: 枠・引き出し・天面の土台・段の仕切り板は立てて、取っ手の輪だけ前の面を下に寝かせる。サポートは無し
- 設定は元の 3MF のまま（P2S、0.4 mm ノズル、Bambu PLA Basic、0.20mm Standard、Textured PEI）
- Bambu Studio のコマンドライン（`--slice 0`）で、どの板もスライスでき、部品が板に収まることを確かめた

| ファイル | 板 | 時間 | PLA |
|---|---|---|---|
| 上の枠（浅い 2 段）1 組 | 枠と取っ手 2、引き出し × 2、天面の土台、段の仕切り板（5 枚） | 約 15 時間 20 分 | 756 g |
| 下の枠（深い 1 段）1 組 | 枠と取っ手 1、引き出し、天面の土台（3 枚） | 約 12 時間 55 分 | 647 g |

棚 2 段に 2 列ずつで、どちらも 4 組ずつ: 約 113 時間、PLA 約 5.6 kg（0.4 mm ノズル）。

- MakerWorld の感想欄に、引き出しがきついという声がある（すき間 0.2 mm。生成ツールは 0.4 mm に広げた版に更新済みと書かれている）。本番の前に 1 組だけ刷って、引き出しの出し入れを確かめる

## ソケットビット立て（2026-12-07）

CONTYU のソケットビット（1/4 インチの六角軸、全長 65 mm、6〜19 mm の 10 本、Amazon B0DWLD2QN1）を、六角軸を下にして立てる 3 × 1 マス・高さ 3u の箱。`socket_bits.py` が `workshop/build/gridfinity/ソケットビット立て_3x1x3u.3mf` を作る（Bambu Studio のコマンドラインでスライスでき、約 1 時間 3 分、PLA 38 g）。

- 太いビットを奥、細いビットを手前に組にして 5 列に並べる（19・6 / 17・7 / 15・8 / 14・10 / 13・12）。最初の 2 × 2 マスの案より床が 1 マス少ない
- 六角の穴は二面幅 6.7 mm（6.35 + 0.35）、深さ 14 mm。穴の、箱の中央の側にサイズの数字を彫る
- 穴の間隔は、実物を測らずに ISO 2725-1:2017 の外径の上限（d1 max）とすき間 1.5 mm で決めた。ソケットビットは規格の外なので、太すぎて隣と当たるなら `D1` の値を直して作り直す
- 立てると上の端が約 72 mm になるので、深い引き出しに入れる
