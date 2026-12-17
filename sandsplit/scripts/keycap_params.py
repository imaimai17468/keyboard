"""キーキャップの数字（MX 軸、天面の形を変えられる版）。physical_ai の gadgets/keycap/params.py（コミット 7eb65c0）から、
天面の形を変える版と、それを斜めに刷るのに使う値だけを写した。そこまでの試し刷りの記録は docs/keycap/spec-physical_ai.md、調べたことは docs/keycap/research/。単位は mm。

座標（使う向き）: 軸の向きが z（下の端が z = 0、天面が +z）、x は左右（+x が右）、y は奥。
"""

# 外形（DSA に近い高さと細り方で、天面は平ら。私が決めた）
BASE = 18.0          # 下の端の外形（正方形）。MX の 1u の間隔 19.05 mm に 1 mm ほどのすき間
TOP = 13.0           # 天面の外形
HEIGHT = 7.5         # 下の端から天面まで
CORNER_BASE = 1.5    # 下の端の角の丸み
CORNER_TOP = 2.0     # 天面の角の丸み
WALL = 1.5           # 側面の厚さ
TOP_T = 1.5          # 天板の厚さ

# MX の軸（十字の溝は FDM で細く出る分を見込んだ値。スイッチに差して合わせる）
STEM_D = 5.5         # 軸の円柱の直径
CROSS = (4.15, 1.35)  # 十字の溝の長さと幅（MX の十字は 4.0 × 1.3 ほど。見込みで 0.1〜0.15 mm 太らせた）
STEM_GAP = 0.5       # 軸の下の端を下の端から上げる長さ
CROSS_DEPTH = HEIGHT - TOP_T - STEM_GAP   # 十字の溝の深さ（5.5 mm）。天板の裏まで通す。途中（4.0 mm）で止めると、溝の始まりの高さで
                                          # 軸の中の形が変わり、側面に横線が 1 本出た（利用者が刷って確かめた。刷る向きで天面から 3 mm）
INNER_EDGE_R = 0.0   # 天板の裏と側面の内側の角の丸み（0 で丸めない）。立てて刷ると、1 層の中身が壁だけの輪から天板へ急に変わる高さ
                     # （z 6 mm）に横帯が出た（2026-12-18）。1.0 にしても、1 層で増える断面積は 107 → 149 mm² が 118 → 156 mm² に
                     # なるだけだった。急に増えるのは天板の裏の平らな真ん中が 1 層でまとめて埋まるためで、角を丸めても変わらない
CEIL_DROP = 2.0      # 天板の裏を、壁ぎわほど低い四角すいの山にする量（壁ぎわで天面から TOP_T + CEIL_DROP、真ん中は TOP_T）。
CEIL_HALF = 6.3      # 山の裾の、中心からの距離（x・y の大きい方、mm）。ここから外は CEIL_DROP だけ下げたまま
                     # 天板の裏が平らだと、立てて刷るとき平らな真ん中が 1 層でまとめて埋まり、断面積が 1 層で 73 mm² 増え、その高さ（z 6 mm）
                     # に横帯が出た。山にすると 1 層の増えは 17 mm² になる。天井の傾きは 18°、体積は 20 % 増（2026-12-18 に利用者が決めた）
STEM_FLARE = 1.0     # 軸の付け根（天板の裏）の 45° の広がりの幅（mm）。付け根が直角だと、キーキャップを抜くときに
                     # 付け根から 2 層ほどの所で折れた（利用者）。十字の溝の外（半径 2.75 mm より外）に足すので、溝は変わらない

# ファジースキンなしで側面をなめらかに刷るとき（order/keycap_smooth.3mf。research/2026-12-16-smooth-walls.md）
# Bambu の 0.08 mm High Quality の設定を元に、Wiki の継ぎ目の勧め（壁 3 周、外壁を遅く）と、スライスして比べた結果で決めた
SMOOTH_PRINT_PRESET = "0.08mm High Quality @BBL P2S"   # 層 0.08 mm。これを元に下の値で上書きする
SMOOTH_LAYER = 0.08                 # 設定の層の高さ（検査で使う）
SMOOTH_WALL_LOOPS = 3
SMOOTH_WALL_GENERATOR = "classic"  # 外の面が全層で切れ目のない 1 周になる。arachne は側面の壁のすき間を埋める線が無くなる代わりに、
                                   # 15 の層で外の面の線が切れて継ぎ目が増えた
SMOOTH_SEAM = "back"               # 継ぎ目を全層で同じ角に並べる。aligned は途中の高さで別の角に移った
SMOOTH_OUTER_SPEED = 40            # 外壁の速さ（mm/s）。設定の 60 より遅く
SMOOTH_OUTER_ACCEL = 1000          # 外壁の加速度（mm/s²）。設定の 2000 の半分
SMOOTH_INNER_SPEED = 80            # 内壁の速さ（mm/s）。設定の 120 より遅くし、外壁との速さの差を小さく

# レベリングの範囲を広げるためだけに置く、1 層だけの四角（キーキャップから PAD_OFFSET 離す。帯が薄くなったので置く。利用者が決めた）
TRIAL_PAD = 10.0
PAD_OFFSET = 100.0

# 球面のくぼみの版を、y のまわりに TILT_ANGLE 傾けて刷る版（export.py の tilt、order/keycap_tilt.3mf。利用者が決めた）。
# キートップは +x の斜め上を向き、くぼみは各層の外壁の線で作られる（research/2026-12-15-dish-printing.md の Craig Andrews）。
# 板から浮かせる必要がないので、軸の下の端は本番の形と同じ STEM_GAP だけ上げる。刷り方はなめらかに刷る版と同じで、サポートを足す。
# 軸の下の端は層の上で宙に浮いた所から始まるので、空洞の中の軸にサポートが付く（Bambu Studio の tree(auto)、設定の既定値のまま）。
# G-code は書き換えない（利用者が決めた。0.08 mm の層のままでよい）。Bambu Studio で開いてスライスし、そのまま刷る
TILT_ANGLE = 45
# 下の端の 4 辺の面取り（mm、下の端の面で測った幅。4 辺とも同じ。利用者が決めた）。斜めに置いたとき板に着く 1 辺がこの面で着く。面取りなしでは板に着くのが幅 0.15 mm の線だけで、
# 刷っている途中でブリムごと板から剥がれた（利用者が刷った L_home）。45° に切って、傾けたとき板と平行な面にする。
# 側面の壁の厚さ WALL より大きくすると空洞に届き、板に着く面が 2 本に分かれるので、WALL と同じにする
# 2026-12-17: 面取りはやめた（利用者が決めた）。4 辺を面取りすると、斜めに刷るとき U の字の壁の先が刃のように薄くなり、刷る途中で
# 弧を描いて曲がり、その上を刷るノズルでキーキャップが左右にぐらついた。前にきれいに刷れた斜めの版にも面取りはなかった。
# keycap_parts.sculpted の seat に幅を渡せば、面取りは付けられる
SEAT_CHAMFER = 0.0
TILT_SUPPORT = {"enable_support": "1", "support_type": "tree(auto)"}
# ブリムと本体のすき間を 0 にして、ブリムを本体に溶かしてつなげる（Bambu の既定は 0.1 mm）。すき間があると本体はブリムと
# つながらず、面取りした面（約 27 mm²）だけで板に着き、刷っている途中でブリムを板に残して外れた（利用者が刷った L_home）
# 1 層目を縮める「象の足の補正」（既定 0.15 mm）も 0 にする。本体の 1 層目だけが内側へ縮み、ブリムとの間に 0.13 mm ほどの
# すき間が残った。斜めに刷るとき 1 層目は面取りした面（スイッチに付けると見えない）だけなので、補正は要らない
# 1 枚の板に同じ形を並べるときの間隔（mm、y の向き）。1 個だけだと 1 層が約 4 秒（材料の設定の下限）で、刷った所が冷え切らない
# うちに次の層が重なり、途中で外れた。前にうまく刷れた斜めの版は 2 個並べた板だった。並べるとその数だけ 1 層の時間が延びる
MULTI_PITCH = 30.0
TILT_BRIM = {"brim_object_gap": "0", "elefant_foot_compensation": "0"}

# 行ごとに天面の形を変えるキーキャップ（keycap_parts.Shape、keycap_parts.sculpted）。分割キーボードに合わせて行や列ごとに変える（利用者）。
# 天面は手前から奥への曲線と左右の縁の上げ方で決める 1 つの面で、側面との境目を丸める（利用者が参考に挙げた Karasawa の作り。
# 数字は私が決めた）。高さの範囲は市販の段のあるキーキャップの行ごとの値から決めた（research/2026-12-17-sculpted-profiles.md）
SCULPT_HEIGHT = (6.5, 15.0)   # 天面の中心の高さ。Cherry の低い行（約 6〜7 mm）から SA・MT3 の数字の行（約 15 mm）
SCULPT_RIM = 1.0              # 左右の縁を上げる高さの上限（mm）
# 範囲の端で、本番と同じ刷り方の検査を通るかを見る形（keycap_parts.Shape に渡す数字）。keycap_export.py --range
SCULPT_CHECK = (
    [dict(height=h, fb=f) for h in SCULPT_HEIGHT for f in ("tilted", "thumb", "crest")]
    + [dict(height=h, rim_l=SCULPT_RIM, rim_r=SCULPT_RIM) for h in SCULPT_HEIGHT]
    + [dict(height=h, rim_l=SCULPT_RIM) for h in SCULPT_HEIGHT]
    + [dict(height=h, rim_r=SCULPT_RIM) for h in SCULPT_HEIGHT]
    + [dict(height=15.0, fb="crest", rim_r=SCULPT_RIM), dict(height=6.5, fb="thumb", rim_l=SCULPT_RIM, rim_r=SCULPT_RIM)]
)
