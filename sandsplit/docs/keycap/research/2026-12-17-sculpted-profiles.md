# 市販の段のあるキーキャップの行ごとの高さと傾き

調べた日: 2026-12-17。分割キーボードに合わせて行や列ごとに高さと形を変えるため、変える範囲の出発点にする値を集めた。

## 出典
- メーカーの図面で確かめられたのは SA（Signature Plastics）だけだった。図面は第三者のリポジトリにある写し（[SAFamily.pdf](https://raw.githubusercontent.com/getclacking/SA-profile-keys-3D-models/master/SAFamily.pdf)）。
- ほかは KeyV2（キーキャップを作る OpenSCAD のライブラリー、[rsheldiii/KeyV2](https://github.com/rsheldiii/KeyV2)。2026-12-16 のコミットの master）の値。作者は MT3 を不完全な複製と書いている。
- KAT は行ごとの値が見つからなかった。

## KeyV2 の値の読み方
- 高さ（`$total_depth`）は、くぼみを彫る前の、下の端からキートップの面の中心までの高さ（[settings.scad](https://raw.githubusercontent.com/rsheldiii/KeyV2/master/src/settings.scad)）。
- 傾き（`$top_tilt`）は、負の値で奥の縁が高くなり、キートップが打つ人の方を向く（[key.scad](https://raw.githubusercontent.com/rsheldiii/KeyV2/master/src/key.scad) の回し方から読んだ。ソースに書かれた文ではない）。こちらの `parts.Shape` の傾きは、+ でキートップが手前を向くので、符号が逆になる。
- 行の番号は、1 が数字の行、2 が QWERTY、3 がホーム（ASDF）、4 が ZXCV、5 が一番下の行（[60_percent/default.scad](https://raw.githubusercontent.com/rsheldiii/KeyV2/master/src/layouts/60_percent/default.scad)）。

## 行ごとの値（KeyV2 の符号のまま）

| 形 | くぼみ | 行 1 | 行 2 | 行 3 | 行 4 | 行 5 | 出典 |
|---|---|---|---|---|---|---|---|
| SA | 球面、0.85 mm | 14.89 mm、−13° | 12.925 mm、−7° | 12.5 mm、0° | 12.925 mm、+7° | — | 傾きは SP の図面と KeyV2、高さは KeyV2（[sa.scad](https://raw.githubusercontent.com/rsheldiii/KeyV2/master/src/key_profiles/sa.scad)） |
| Cherry | 円筒、0.65 mm | 9.8 mm、0° | 7.45 mm、2.5° | 6.55 mm、5° | 7.35 mm、11.5° | 行 4 と同じ | KeyV2（[cherry.scad](https://raw.githubusercontent.com/rsheldiii/KeyV2/master/src/key_profiles/cherry.scad)）。どの行からも 0.6 mm 引く |
| OEM | 円筒、1.0 mm | 9.45 mm、1° | 9.0 mm、6° | 9.25 mm、9° | 9.25 mm、10° | 11.2 mm、−3° | KeyV2（[oem.scad](https://raw.githubusercontent.com/rsheldiii/KeyV2/master/src/key_profiles/oem.scad)）。どの行からも 1.2 mm 引く |
| MT3 | 球面、1.2 mm | 13.1 mm、−6° | 10.7 mm、−6° | 10.7 mm、6° | 11.6 mm、12° | 11.6 mm、0° | KeyV2（[mt3.scad](https://raw.githubusercontent.com/rsheldiii/KeyV2/master/src/key_profiles/mt3.scad)）。行 0 は 14.7 mm、−12.5° |

- SA の下の端は 18.42 mm、天面は 12.7 mm（SP の図面）。
- SA の行 3 の高さは SP の図面では 11.73 mm。KeyV2 の 12.5 mm からくぼみの深さ 0.85 mm を引くと約 11.65 mm で、ほぼ合う。
- Cherry の高さは二次資料の [keysfusion](https://keysfusion.com/blog/keycap-guides/what-is-cherry-profile/) では 9.81 / 7.85 / 7.22 / 8.59 mm で、行 2 から下が KeyV2 と最大 1.2 mm 違う。どちらも測った位置が分からない。
- 平らな形の比較: DSA は 7.39 mm（[Deskthority](https://deskthority.net/wiki/Signature_Plastics_DSA_family)。出典は書かれていない）。XDA は KeyV2 で 10.3 mm、くぼみは球面で 1.3 mm（[xda.scad](https://raw.githubusercontent.com/rsheldiii/KeyV2/master/src/key_profiles/xda.scad)）。

## 範囲を決めるのに使ったこと
- 高さは Cherry の低い行（引いたあとで約 6〜7 mm）から、SA と MT3 の数字の行（約 15 mm）まで。
- 傾きの大きさは SA の数字の行の 13° が最大。行によって向きが逆になる。
- くぼみの深さは 0.65〜1.3 mm。くぼみの形は、SA・MT3・XDA が球面、Cherry・OEM が円筒（Cherry は keysfusion では球面と書かれている）。
