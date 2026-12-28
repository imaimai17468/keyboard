# 部品表（ulpsplit）

## PG1316S 版（2026-11-30）

| 部品 | 型番・必要数 | 調達状況 |
|---|---|---|
| スイッチ | Kailh CPG1316S01D02-01、作動力 25 gf、36 個＋予備 | modulo の「35gf / Bulk」が該当型番。前回確認時は 1,398 個、$0.75/個。テープ入りは末尾 -JZ のため同等性を確認する。JLCPCB C48887637 は Extended、40 個の見積もりは不成立。LCSC には無い（2026-11-30）。**beekeeb の 25gf（同じ型番）5 個 ¥600 を 8 袋買い、自分でリフローする** |
| ダイオード | 1N4148W、SOD-123、36 個 | 遊舎工房「ダイオード - SMDタイプ（100個入り）」A0800DI-02-100、¥220、在庫 50（2026-12-20 にページで確認。ページにパッケージ名は無いが、同じ品を macjis の SOD-123 のパッドに付けた実績がある）。macjis の残り（多くて 19 個）も混ぜて使える。2026-12-20 に JLCPCB の実装をやめ、スイッチと同じステンシルとホットプレートで自分で付けることにした |
| キーキャップ | 透明 PETG で自分で印刷（40 個） | 2026-12-19 に市販品（holykeebs）をやめた。形は `gen_keycap_fdm.py`、寸法は仕様書の 9 章。透明の PETG のフィラメントは使う人が買ってある（2026-12-19） |

- **キーボードの店を先に見た記録（2026-12-19）**: 遊舎工房（公開の全 565 品）とふもっふのおみせ（全 539 品）の一覧に、PG1316S のスイッチもキーキャップも無かった。そのため、スイッチは beekeeb、キーキャップは holykeebs のままにした（キーキャップは同じ日のうちに、透明 PETG を自分で印刷することに変えた）

- **クッション材（2026-12-19、同じ日にやめた）**: 基板の下に敷く 0.5 mm のシートは、遊舎工房・ふもっふに無かった。PORON の 0.5 mm も少量で買える所が見つからなかったため、梱包用の発泡ポリエチレンシート「ミラマット（ミラーマット）」厚さ 0.5 mm にする（[楽天の 500 × 500 mm のカットシート](https://item.rakuten.co.jp/kiripack/mira-wh-1s/)など）。役目は基板とボトムプレートの間の 0.5 mm を埋めることで、押さえる力はトップケースの縁で決まるため、柔らかいシートで足りる。1 枚から左右分を切り出せる。ゴム足（φ10.4）と重ねる磁石（φ3.4）の所に穴を開ける。→ 遊舎工房の品で済ませたいという使う人の希望で、ボトムプレートを PETG で刷り、基板を受ける柱を一体にした。クッション材も JLCPCB のボトムプレートも買わない

- **ゴム足とネジ（2026-12-19）**: ゴム足は同じ日に、使う人の手元にある 3M しっかりつくクッションゴム CS-01（丸形 φ7.9 × 2.2 mm、22 粒）に替え、買わないことにした（片側 8 個で 16 個使う。2026-12-20 に 7 個から増えた）。以下は替える前の記録。遊舎工房で買う。ゴム足は[キーボードフィート 丸型 φ10 × 2 mm](https://shop.yushakobo.jp/products/a0800ur-01-6)（6 個入り ¥132、在庫あり）を 2 袋（片側 6 個で 12 個使う。予備は無い）。ネジは[スリムヘッド小ねじ M2 黒 4 mm](https://shop.yushakobo.jp/products/a0800b2)（10 個入り ¥275、在庫あり）を 1 袋。遊舎工房に皿ねじは無い。スリムヘッドの頭の寸法はページに無く、届いたら測る

[beekeeb のスイッチ](https://shop.beekeeb.com/products/pg1316s-25gf) · [holykeebs のキーキャップ](https://holykeebs.com/products/kailh-pg1316s-keycaps) · [modulo のスイッチ](https://modulo.industries/product/pg1316s-switch/) · [キーキャップ](https://modulo.industries/product/pg1316s-keycap/) · [JLCPCB の部品ページ](https://jlcpcb.com/partdetail/Kailh-CPG1316S01D0201/C48887637)

- **注文済み（2026-12-20）**: XIAO nRF52840 Plus × 2 とスリムヘッド小ねじ M2 黒 4 mm × 1 袋（遊舎工房）、電池 HXJN 302035 × 2、磁石 MGN3015 × 2 袋、ホットプレート TLBZK、クリームはんだ zmart XG-50、シリコンマット KaiYi、フラックス HAKKO FS120（Amazon）、スイッチ PG1316S（beekeeb）、ダイオード 1N4148W 100 個入り（遊舎工房）、JLCPCB の基板（左右をまとめた版、5 枚）とステンシル。これで買う物はすべて注文した
- **届いた（2026-12-28）**: 使う人から、買った物が全部届いたと聞いた（あとから買った φ3 × 2 mm の磁石と銀のネジも含むと受け取った）。トップケースとボトムプレートは、今の形でこれから刷り直す。
- **ネジとインサートを 16 個ずつ使う（2026-12-29）**: 手前に片側 2 本足して、左右で 12 本から 16 本になった。ネジは銀の 50 個入りで足り、インサートは使う人の手元に 16 個ある。
- **ネジを銀に替える（2026-12-27）**: 奥に 2 本足して 12 本要るようになり、黒の 1 袋（10 本）では足りない。透明なボトムプレートの裏で色が混ざらないよう、遊舎工房の[スリムヘッド小ねじ M2（銀、三価ホワイト）4 mm](https://shop.yushakobo.jp/products/a0800s2)（50 個入り ¥880、在庫あり）を 1 袋買い、12 本とも銀にする。材質は黒と同じ鉄。黒の 10 本は使わない

Elecrow とユニクラフトには購入代行および部品支給で概算を依頼済み。実装に必要な予備数と加熱条件、費用は回答待ち。

## CHERRY 版の調達記録（2026-11-29）

確かめた日: 2026-11-29。寸法の値と出典は `ulpsplit/data/parts.json` が元データ。ここは入手性と、決めることの一覧。

**当時の未確認の値: 6 個**（ulp.reflow_peak_c、battery.w / l / t、magnet.d / t）

## 決まらないと先に進めない項目

1. **（2026-11-29 に解決: 手で半田付けすることにしたので不要）** ULP を JLCPCB に渡す方法 → 「自分で送る（委託）」が結論だった。 JLCPCB の部品調達（Global Sourcing）は、DigiKey に在庫が無く（納期 13 週）、調達できる見込みが薄い。JLCPCB のライブラリにある登録（C9900098333）は在庫 0・購入不可。だから Keeb Supply で買い、香港の倉庫に送る。ただし次の点が未確認で、**JLCPCB への問い合わせが要る**（文面は下）。
   - 海外から送るときの料金。申告額の 2%（最低 $10）か、「50 品目 $70 ＋ $15」か
   - テープに貼られていないばらの部品で受け付けるか。1 個 $0.142 の追加料金がかかるか
   - 機械で載せられるか、手で載せることになるか
   - リフローの温度。CHERRY がプロファイルを公開していない
2. **電池は秋月電子で買えない。** 秋月電子は LiPo を扱っていない。スイッチサイエンスも普通の LiPo は販売終了で、在庫があるのは 24 mAh の超薄型モジュールだけ（BLE の分割には足りない見込み）。AGENTS.md の「手で付ける部品は秋月電子」の例外として、**Amazon の安めの薄型 LiPo を使う（了承済み）**。
3. **磁石も秋月電子に無い。** 磁石は半田付けしないので AGENTS.md の対象外とみなし、モノタロウなどで探す（作り手の判断）。
4. **（2026-11-29 に解決）iPad mini は第 6 世代を中古で買う。** 寸法は A17 Pro と同じ 195.4 × 134.8 × 6.3 mm（https://support.apple.com/en-gb/111886 ）。磁石とセンサーの位置は A17 Pro の寸法図から読んだ値なので、ケースを作る前に第 6 世代の寸法図（https://developer.apple.com/download/files/accessories/dimensional-drawings/ipad-mini-6th-generation.pdf ）で確かめる。 今の Apple の iPad mini は A20 Pro（195.3 × 132.6 × 5.4 mm）。A17 Pro と第 6 世代は 195.4 × 134.8 × 6.3 mm。`parts.json` は A17 Pro の寸法図の値にしてある。

## 部品

| 部品 | 型番 | 買う所 | 値段 | 在庫 | 区分 | 出典 |
|---|---|---|---|---|---|---|
| スイッチ | CHERRY MX ULP Tactile **MX6C-T3NB** | Keeb Supply（ドイツ、日本に発送あり。10〜20 営業日） | 10 個 €7.00（36 個で約 €25.2 ＋送料） | ページのデータ上は在庫あり（数は未確認） | AGENTS.md の例外（了承済み）。手で裏から半田付けする | https://keeb.supply/products/cherry-mx-ulp 、https://keeb.supply/legal/shipping |
| （参考）同上 | 36 個入りキット | CHERRY 公式 | €28.99〜 | 在庫切れ。日本に送らない | — | https://shop.cherry.de/cherry-mx-ulp-tactile-switch-kit.html |
| ダイオード | 1N4148W（SOD-123） | ~~JLCPCB PCBA~~ → 2026-12-20 に実装をやめ、遊舎工房で買って自分でリフローする（上の PG1316S 版の表） | $0.0123 | JLCPCB 4,096,639 / LCSC 2,596,850 | **Basic**（LCSC C81598） | https://jlcpcb.com/partdetail/C81598 |
| マイコン | Seeed **XIAO nRF52840 Plus** × 2（2026-11-29 に変更。Plus でない方は秋月電子 117341、¥1,780、在庫 438） | 遊舎工房 | ¥2,200 | 114 | AGENTS.md の例外（了承済み）。電池パッドの位置に実績がある macjis のフットプリントを使うため | https://shop.yushakobo.jp/products/10946 |
| 電池 | 未定（厚さ 3 mm 前後の LiPo × 2） | 未定 | — | — | 秋月電子に無い（上の 2） | — |
| 磁石 | RHINOCATS 世界最強マグネット 丸型 φ3 × 2 mm（型番 CW032200）× 16（横につなぐ用 8、重ねる用 8）。2026-12-27 に OMO N50 φ3 × 1.5 mm が在庫切れで、使う人がこの品を選んだ。厚さが 0.5 mm 増えるので基板の下を 1.6 mm に広げた。グレードと公差はページに無い。2026-12-20 にハイキューパーツ MGN3015 N52 φ3 × 1.5 mm（10 個入り ¥446 × 2）を買ったが、その 20 個は使い切った | Amazon https://www.amazon.co.jp/dp/B08GP9QBG5 | 200 個入り ¥999（2026-12-27） | 在庫あり（2026-12-27） | 半田付けしない | — |
| キーキャップ | ~~自作（JLC3DP 黒樹脂）~~ → 2026-12-19 から透明 PETG を自分の P2S で印刷（上の PG1316S 版の表） | ~~JLC3DP~~ | — | — | — | 当時は CHERRY の Schnittstelle MX-ULP と ulp_cap.stp を元に作る予定だった |

## ULP の資料の食い違い

- **高さ:** 新しいデータシートは 3.9 mm（Total Height）、旧データシートとデザインガイドラインは 3.5 mm。`parts.json` は厚い方の 3.9 にした。届いたら測る。
- **フットプリント:** CHERRY が公開している図面の寸法（12.2 / 6.4 / 2 mm）が、pashutk のフットプリントのどこに当たるかは未確認。位置決めの穴の間隔は、pashutk では 6.52 mm、図面では 6.4 mm。pashutk のリポジトリの中でも、SMD 版と TH 版でパッドが 0.05〜0.2 mm ずれている。**基板を作る前に、届いたスイッチを測って確かめる**（第 2 期）。
- **キーキャップ:** 裏の突起は高さ 0.38 mm（ガイドライン p.5〜7）。キーキャップの内側の幅は 13.2 mm で、スイッチの 13.08 mm にかぶさる。ガイドラインは全 17 頁のうち 13 頁しか配られていない。

資料（git の管理外）: `ulpsplit/build/ref/cherry/`（データシート、ガイドライン、Schnittstelle、ulp_cap.stp）、`ulpsplit/build/ref/Cherry_MX_ULP/`

## 自作の例（ULP）

Mask（4×6 の分割、厚さ約 6.7 mm、ステンシルとオーブン）、ULP-Dactyl（ヒートガン）、btrfld_ulp（ホットプレート）、mnhTTn（36 キーの分割、基板 0.6 mm は反りに注意）。JLCPCB などの PCBA で ULP を載せた例は見つからなかった。

## iPad mini（A17 Pro）の磁石とセンサー（第 6 世代の図で要確認）

Apple の寸法図 ipad-mini-a17-pro.pdf の 3 枚目から読んだ値。原点は画面側から見て左下、単位 mm。小さな文字を拡大して読んだので、使う前に原本で確かめる。
- ホールセンサー: HES1 (12.54, 45.62)、HES2 (116.59, 40.35)
- 左辺の磁石: y 21.87〜53.84、80.13〜97.72、154.62〜173.58
- 右辺の磁石: y 45.25〜64.10、130.45〜138.48
- 右辺の y 77.72〜117.72 には磁石を置かない（Apple の指定）
- Smart Folio がどの磁石を使うかは未確認

## JLCPCB への問い合わせ（案）

> Hello JLCPCB team,
> I plan a small PCBA order (2 boards, 18 switches each) using the CHERRY MX ULP Tactile key switch, MPN MX6C-T3NB (SMD, approx. 13.1 × 13.6 × 3.9 mm, metal frame, ~0.5 g). It is not in stock in your library (C9900098333 shows 0 stock / not purchasable).
> 1. Can you source MX6C-T3NB via Global Sourcing? If not, I will consign the parts from Japan.
> 2. For consignment from Japan, which fee schedule applies now: the 2 % handling fee (min. USD 10) with a refundable duty/VAT deposit, or "USD 70 per 50 items + USD 15" in the Consignment Terms?
> 3. The switches come loose (not on tape/reel). Is loose packaging accepted, what packaging/labeling do you require, and does the USD 0.142/pc separated-component fee apply?
> 4. Can this part be placed by your SMT line, or will it be placed manually? Is there a feeder/extended-part fee for consigned parts?
> 5. The manufacturer does not publish a reflow profile. Will you use your standard lead-free profile, or should I request a specific peak temperature?
> 6. How long after the parts arrive at your warehouse can they be used in an order?
> Thank you.
