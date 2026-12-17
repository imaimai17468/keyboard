# 球面のくぼみのキーキャップを FDM で刷る方法（2026-12-15）

刷ったままの見た目で、くぼみに積層痕を出さない方法を調べた（磨きや塗装はしない。利用者の条件）。

- くぼみは造形板に着けられないので、天面を下にして刷れない。天面を上にすると、くぼみに層の段が輪になって出る。0.2 mm のノズルで段は目立たなくなる（Craig Andrews、Adafruit）
- 45° に傾けて刷ると、くぼみが壁の線で作られ、0.2 mm のノズルで段がほとんど見えないという報告がある。サポートが要る（Craig Andrews）
- OrcaSlicer 2.4 から入った Z contouring（ZAA）は、上向きの曲面と斜面で、線の途中の Z を元の形の面に沿わせる。下向きの曲面は対象外。Bambu Studio には無い（OrcaSlicer Wiki）
- 軸は層を横切らない向きのほうが強い。十字の溝の周りの壁の線を 3〜4 本にする（dmote-keycap）

資料は次のとおり。

- https://candrews.integralblue.com/2024/03/3d-printing-high-quality-keycaps
- https://learn.adafruit.com/3dprinted-custom-keycaps/3d-printing
- https://cljdoc.org/d/dmote-keycap/dmote-keycap/0.8.0/doc/printing-advice
- https://www.orcaslicer.com/wiki/print_settings/quality/quality_settings_z_contouring

OrcaSlicer 2.5.3 のコマンドラインは、Bambu Studio が書いた 3MF を読めなかった（終了コード -24: ファイルの形式が新しすぎる、`--allow-newer-file` で -18: 3MF の設定の値が合わない）。STL と、Bambu Studio のシステムの設定を inherits をたどって平らにした JSON（機械・刷り方・材料）を渡すとスライスできた。

## 側面の積層痕を刷ったまま消す方法（2026-12-15）

見つからなかった。アイロンはノズルが下を向いているので上の面にしかかけられない（Bambu Lab と Anycubic の解説）。ZAA も上を向いた面だけが対象。
減らす方法は、層を薄くする、外壁を遅く刷る、継ぎ目をそろえる、0.2 mm のノズル、外壁を先に刷る、Flow Dynamics Calibration。
隠す方法は、マットの PLA と、ファジースキン（外壁の線を細かく揺らし、揺らす幅が層の線のむらより大きいと層の線がほとんど見えなくなる）。

- https://wiki.bambulab.com/en/software/bambu-studio/parameter/ironing
- https://forum.bambulab.com/t/ironing-walls/55781
- https://3dx.info/beyond-layer-height-a-comprehensive-guide-to-eliminating-visible-layer-lines-for-smooth-finishes/
- https://www.orcaslicer.com/wiki/print_settings/others/others_settings_fuzzy_skin
- https://www.hackster.io/news/you-can-now-add-fuzzy-skin-to-the-top-surfaces-of-your-3d-prints-fdb0aa1df178

