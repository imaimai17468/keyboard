# ファジースキンなしで側面をなめらかに刷る（2026-12-16 に調べた）

Perlin のファジースキンで刷ったキーキャップも、利用者が見て層が積み重なった凸凹に見えた。そこで、ファジースキンをかけずに側面をできるだけなめらかに刷る設定を調べた。手元は Bambu Lab P2S、0.4 mm ノズル、PLA（Bambu PLA Basic）、テクスチャ PEI の板。

## 資料に書いてあること

- 継ぎ目を目立たなくする方法として、壁を 3 周にする、ノズルの温度を少し上げる、外壁を遅く刷る、を挙げている（Bambu Lab Wiki の継ぎ目のページ）
- Classic の壁は線の幅が一定で 1 層に継ぎ目が 1 つなので、面の仕上がりがよい。Arachne は線が途切れて継ぎ目が増えることがある（Bambu Lab Wiki の壁の作り方のページ）
- 継ぎ目の置き方は 4 通りある。Aligned はとがった角を選び、前の層の継ぎ目に近い所に置く。Back は後ろに置く（Bambu Lab Wiki の Seam settings）
- Scarf seam は継ぎ目を斜めに重ねて目立たなくするが、外壁に小さな欠けが出た、糸を引いたという報告がある（Bambu Lab のフォーラム）。今回は使わない
- 天面を上にして刷るキーキャップでは層の線が目立ち、0.2 mm ノズルにすると少し減る。0.2 mm ノズルでは層 0.08 mm、内壁などを 60 mm/s に落として刷った（Craig Andrews の製作記）

## Bambu の 0.08 mm High Quality の設定（P2S、Bambu Studio の system の設定ファイル）

層 0.08 mm、外壁 60 mm/s、外壁の加速度 2000 mm/s²、内壁 120 mm/s、張り出しで速さを落とす。

## スライスして比べた結果（Bambu Studio 2.9）

外壁 40 mm/s・加速度 1000 mm/s²、内壁 80 mm/s、移動で外壁の上を通らない、を共通にした。

| 壁の作り方 | 壁 | 継ぎ目 | 側面の壁の中のすき間を埋める線 | 外の面の線が切れた層 | 継ぎ目の角 |
|---|---|---|---|---|---|
| Classic | 3 周 | Aligned | 3832 mm | 0 | 2 か所（途中の高さで移る） |
| Classic | 3 周 | Back | 3832 mm | 0 | 1 か所 |
| Arachne | 3 周 | Aligned | 7 mm | 15 | 2 か所 |
| Arachne | 3 周 | Back | 7 mm | 15 | 1 か所 |

- 側面の壁（厚さ 1.5 mm、刷る向きで 18° 傾く）には、外の面と中の空洞の面の線のあいだに、線 1 本に足りないすき間が残る。Classic ではそこをジグザグの線で埋める。この線は外壁より先に刷る内側の線で、外の面には出ない
- Classic のまま内壁の線の幅を 0.36〜0.40 mm に変えても、すき間を埋める線は 700〜900 mm 残った
- Arachne はすき間を埋める線が無くなるが、15 の層で外の面の線が 2 本に切れ、継ぎ目が増える
- いまの設定（層 0.12 mm、外壁 60 mm/s）でも、外壁の速さはどの層も 60 mm/s で一定だった。層ごとに速さが変わってむらになっているわけではない

## 決めた設定（params.py の SMOOTH_）

Classic、壁 3 周、継ぎ目は Back、層 0.08 mm、外壁 40 mm/s・加速度 1000 mm/s²、内壁 80 mm/s、移動で外壁の上を通らない。ノズルの温度は PLA Basic の設定の 220 ℃ のまま（上げる幅の根拠が無い）。
Bambu Studio 2.9 で 19 分 35 秒、1.08 g。外の面の線はすべての層で切れ目のない 1 本、外壁の速さはすべて 40 mm/s、継ぎ目は全層で同じ角に並ぶ。

## 刷ってから確かめること

- 側面の層の線がファジースキンをかけて刷ったものより目立たないか
- 継ぎ目の角の縦の線の見え方
- 十字の溝のきつさが層 0.12 mm で刷ったものと変わらないか

## 出典

- Bambu Lab Wiki, Seam settings: https://wiki.bambulab.com/en/software/bambu-studio/Seam
- Bambu Lab Wiki, Seam（印刷の質）: https://wiki.bambulab.com/en/filament-acc/filament/print-quality/seam
- Bambu Lab Wiki, Introduction to wall generator: https://wiki.bambulab.com/en/software/bambu-studio/wall-generator
- Bambu Lab Forum, Scarf seams will cause small chips on outer walls: https://forum.bambulab.com/t/scarf-seams-will-cause-small-chips-on-outer-walls/155926
- Bambu Lab Forum, PSA: Tune Your Cooling Settings for PLA/PETG to Reduce Layer Lines: https://forum.bambulab.com/t/psa-tune-your-cooling-settings-for-pla-petg-to-reduce-layer-lines/168975
- Craig Andrews, 3D Printing High Quality Keycaps: https://candrews.integralblue.com/2024/03/3d-printing-high-quality-keycaps
