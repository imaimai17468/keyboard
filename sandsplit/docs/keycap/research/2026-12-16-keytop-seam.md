# キートップの線の跡と継ぎ目の対策（2026-12-16 に調べた）

平らな PEI の板で刷ると、キートップ（最初の層）に線の跡が見え、側面の継ぎ目もはっきり見えた（利用者）。よく挙がる対策を検索で調べた。

## 継ぎ目

- スカーフの継ぎ目は Bambu Studio 1.9 から入った機能で、多くの場合に継ぎ目を目立ちにくくする。Bambu Studio は形を見てスカーフをかけるかを決める機能を持つ（https://wiki.bambulab.com/en/software/bambu-studio/Seam ）
- 鋭い角のある形では継ぎ目を角に置くとほぼ見えなくなる（Prusa、https://help.prusa3d.com/article/seam-position ）。鋭い角では従来の継ぎ目がよいという書き込みもある（https://makerworld.com/models/211686 ）
- 既定の設定のスカーフがふつうの継ぎ目より 3 倍ほど悪く出たという報告がある（https://forum.bambulab.com/t/scarf-joints-doesnt-seam-to-always-work/157900 ）
- このキーキャップでは継ぎ目を角に置いたまま、スカーフにせず、継ぎ目のすき間（seam_gap）を比べる

## キートップの線の跡

- P2S の平らな板で、触るとなめらかだが線が見えるという相談のスレッドがある（https://forum.bambulab.com/t/seeking-glass-smooth-first-layer-on-p2s-smooth-to-touch-but-visually-lined/225731 ）。最初の層の材料の量と、最初の層のノズルの温度を上げると良くなるが、継ぎ目の無い一枚の面にはならないという返信がある。最初の層の材料の量を 1.03 より上げると質が落ちたという書き込みもある
- 最初の層のノズルの高さ（Z オフセット）を少しずつ下げて良くなったという報告が多い（https://forum.bambulab.com/t/did-you-know-this-about-z-offset/217112 ）
- 後から磨くなどしないと、最初の層の線は完全には消えないという意見がある
- 1 回に 1 つの値だけを変えて試すよう勧められている
- 最初の層を遅く刷ることと、外形に沿った輪で埋めることは、今回の検索では主な対策として出てこなかった

## Bambu Studio 2.9 で分かったこと

- スカーフの継ぎ目は刷り方の設定（seam_slope_type）に加えて、材料の設定を上書きする設定（override_filament_scarf_seam_setting = 1）を入れないと G-code に入らなかった
- 最初の層の速さ（initial_layer_speed、initial_layer_infill_speed）は部品ごとの設定では効かなかった。最初の層の材料の量（initial_layer_flow_ratio）、最初の層の埋め方（bottom_surface_pattern）、継ぎ目のすき間（seam_gap）は部品ごとに効いた
- 最初の層のノズルの高さを変える設定の欄は無い。P2S のスタートの G-code が板の種類ごとに G29.1 Z で補正し、平らな PEI の板（板の温度 89 ℃ 以下）では Z0.03、テクスチャ PEI では Z0.01 にしている。テクスチャ PEI で板の温度が 89 ℃ を超えるときは Z-0.02 で、スタートの G-code の注釈はこれを「ノズルを下げる」と書いている
