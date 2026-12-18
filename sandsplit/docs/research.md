# sandsplit 未確認の調査（第 1 期 Task 1）

調べた日: 2026-12-17。座標は y が手前向き（KiCad と同じ）。「未確認」は資料に値が無かったもので、推定していない。

## Corne（foostan/crkbd）の配列

基準は中指の列のホームの段のスイッチの中心。

| 列 | v4.1 基板のズレ (mm) | v3 基板のズレ (mm) | QMK `LAYOUT_split_3x5_3` |
|---|---|---|---|
| 小指 | +7.144（0.375u） | +7.125 | 0.3u = 5.715 |
| 薬指 | +2.381（0.125u） | +2.375 | 0.1u = 1.905 |
| 中指 | 0 | 0 | 0 |
| 人差し指 | +2.381（0.125u） | +2.375 | 0.1u = 1.905 |
| 人差し指の内側 | +4.763（0.25u） | +4.75 | 0.2u = 3.81 |

- QMK の値は表示用の概算で、基板と合わない。**このキーボードは v4.1 の基板の値を使う**（キーの間隔も v4 と同じ 19.05）
- 出典: [v4.1 kicad_pcb](https://raw.githubusercontent.com/foostan/crkbd/main/pcbs/corne-cherry/hotswap/corne-cherry.kicad_pcb)、[v3 kicad_pcb](https://raw.githubusercontent.com/foostan/crkbd/v3-final/corne-cherry/pcb/corne-cherry.kicad_pcb)、[QMK info.json](https://raw.githubusercontent.com/qmk/qmk_firmware/master/keyboards/crkbd/info.json)

### 親指 3 キー（中指のホームからの位置、回転は上から見て時計回り）

| キー | v4.1 (dx, dy) / 回転 | v3 (dx, dy) / 回転 | Corne の大きさ |
|---|---|---|---|
| 外側 | (9.525, 42.863) / 0° | (9.5, 41.0) / 0° | 1u |
| 中央 | (30.340, 45.039) / 11.94° | (30.5, 43.75) / 15° | 1u |
| 内側 | (52.181, 47.120) / 23.88° | (52.75, 47.5) / 30° | 1.5u（縦長） |

- v3 と v4 で角度が違う。**v4.1 の値を使い、3 つとも 1u にする**（設計書で作る人に任されている。キーキャップの種類を 1 つに減らすため）
- 出典: 上の 2 つの kicad_pcb

### 片手の外形と厚さ

| 項目 | 値 | 出典 |
|---|---|---|
| v4 の 3x5 プレートの外形 | 116.11 × 94.30 mm | [plates/3x5 plate-bottom](https://raw.githubusercontent.com/foostan/crkbd/main/plates/3x5/pcb/plate-bottom.kicad_pcb) |
| v4 の 3x6 プレートの外形 | 135.15 × 94.30 mm | [plates/3x6 plate-bottom](https://raw.githubusercontent.com/foostan/crkbd/main/plates/3x6/pcb/plate-bottom.kicad_pcb) |
| 底板の下面からプレートの上面まで（MX、v3 のサンドイッチ型） | 10.7 mm（1.6 + スペーサー 7.5 + 1.6） | 計算。スペーサー 7.5 は [v3 組み立て手順](https://github.com/foostan/crkbd/blob/main/docs/corne-cherry/v3/buildguide_jp.md)、板厚 1.6 は [v4 組み立て手順](https://github.com/foostan/crkbd/blob/main/docs/corne-cherry/v4/buildguide_jp.md) |
| キーキャップの上面まで | 未確認（資料が無い）。比べるときは同じキーキャップ（このキーボードの CAD の DSA）を載せたとして計算する | — |

- 外形の寸法は線の端点から測ったので、角の丸みの分だけ 1 mm 未満ずれることがある

## beekeeb Toucan

| 項目 | 値 | 出典 |
|---|---|---|
| 左手（液晶）の幅 | 142 mm | [商品ページの寸法画像](https://cdn.shopify.com/s/files/1/0745/6636/9587/files/toucan_details_2.jpg)（[商品ページ](https://shop.beekeeb.com/products/toucan-wireless-piantor-wireless-split-keyboard-with-touchpad)） |
| 右手（トラックパッド）の幅 | 161 mm | 同上 |
| 奥行き | 93 mm（右手） | 同上。左手は未確認 |
| ケースの縁 / トラックパッドの部分 / キーキャップの上面 | 8 / 13 / 17 mm | 同上 |
| スイッチ | Kailh Choc（ロープロファイル）、キーの間隔 約 17 mm、42 キー | [beekeeb](https://beekeeb-com-astro.pages.dev/toucan-keyboard) |

- Toucan は Choc でキーの間隔が狭く、MX のこのキーボードと同じ条件ではない。横幅は「モジュールを付けた分割キーボードの例」として比べる

## 1.9 インチ液晶（Waveshare）

| 項目 | 値 | 出典 |
|---|---|---|
| タッチ版の外形 | 28.80 × 52.36 mm（ガラス）、基板 26.60 × 51.00、表示部 23.10 × 43.12 | [寸法図](https://www.waveshare.com/w/upload/6/62/600px-1.9inch-Touch-LCD-details-size.jpg)、[秋月 131295](https://akizukidenshi.com/catalog/g/g131295/) |
| タッチ版の厚さ | **未確認**（Wiki、寸法図、秋月、製品ページのどれにも無い。3D データも無い） | — |
| タッチ無し版の厚さ | 液晶と基板で 4.6 mm、裏のコネクタ（MX1.25）込みで 7.0 mm | [公式 STEP](https://files.waveshare.com/upload/9/98/1.9inch_LCD_Module_3D.zip) を読み込んで測った値（出典 1 つ） |
| 電流（タッチ無し版） | 最大 40 mA @3.3 V（バックライトの内訳は無い） | [Wiki 1.9inch LCD Module](https://www.waveshare.com/wiki/1.9inch_LCD_Module)（出典 1 つ） |
| 電流（タッチ版） | 未確認 | — |
| 液晶の IC だけ | 表示 6.0 mA、スリープ 0.015 mA（typ、資料は ST7789T3、載っているのは V2） | [ST7789T3](https://files.waveshare.com/wiki/common/ST7789T3_SPEC_V1.0.pdf) p.39 |
| バックライト | LCD_BL でトランジスタを入り切り、LED に 6.8 Ω。LED の Vf が無く電流は計算できない | [回路図](https://files.waveshare.com/wiki/1.9inch_Touch_LCD/1.9inch_Touch_LCD_Schematic.pdf) |
| ピン（タッチ版） | VCC, GND, DIN(MOSI), CLK, CS, DC, RST, BL, TP_SDA, TP_SCL, TP_RST, TP_IRQ（SH1.0 12P） | [Wiki 1.9inch Touch LCD](https://www.waveshare.com/wiki/1.9inch_Touch_LCD) |

- **CAD の仮の厚さは 4.6 mm に上げる**（タッチ版はタッチ無し版より薄くはならないため、4.0 は薄すぎる）。5.0 mm でも収まるかを確かめる。裏のコネクタの分（2.4 mm）は、基板のモジュールの下に穴を開けて逃がす
- 電池の計算には、根拠のある最大 40 mA を使う（多めに見積もる側）

## XIAO nRF52840 Plus

| 項目 | 値 | 出典 |
|---|---|---|
| 外形 | 21 × 17.8 mm | [Core Electronics](https://core-electronics.com.au/seeed-studio-xiao-nrf52840-plus.html)、[CNX](https://www.cnx-software.com/2025/01/13/seeed-studio-xiao-plus-series-adds-more-gpio-castellated-holes/) |
| ピン | D0–D19 の 20 本（D11–D19 は裏の 1.27 mm ピッチのパッド） | [Seeed Wiki](https://wiki.seeedstudio.com/XIAO_BLE/)、[Zephyr](https://docs.zephyrproject.org/latest/boards/seeed/xiao_nrf52840_plus/doc/index.html) |
| D0–D10 | P0.02, P0.03, P0.28, P0.29, P0.04, P0.05, P1.11, P1.12, P1.13, P1.14, P1.15 | 同上 |
| D11–D19 | P0.15, P0.19, P1.01, P0.09(NFC1), P0.10(NFC2), P0.31, P1.03, P1.05, P1.07 | 同上（2 つで一致） |
| 使えないピン | D16（電池の電圧をはかる分圧器につながる） | 同上 |
| 条件付きのピン | D14, D15（`nfct-pins-as-gpios` を設定すれば GPIO） | 同上 |
| ZMK のボード | Plus 用の定義は無い。v0.3 までは `seeeduino_xiao_ble`、main は `xiao_ble//zmk`。D11–D19 は `&gpio0` / `&gpio1` で直接指定する（実機では未確認） | [ZMK boards/seeed](https://github.com/zmkfirmware/zmk/tree/main/app/boards/seeed/xiao_ble)、[ZMK ブログ 2025-12-09](https://zmk.dev/blog/2025/12/09/zephyr-4-1) |

- 使えるピンは D16 を除く 19 本（D14, D15 を含む）

## ZMK の分割で peripheral 側のトラックパッド

| 項目 | 値 | 出典 |
|---|---|---|
| 使えるか | **使える**。両側に `zmk,input-split` を置き、peripheral 側の移動を central 側で入力として出す | [zmk.dev pointing](https://zmk.dev/docs/development/hardware-integration/pointing) |
| 使える版 | v0.2.0（2025-03-01）から。PR #2477（2024-12-10 にマージ） | [PR #2477](https://github.com/zmkfirmware/zmk/pull/2477)、[リリース](https://github.com/zmkfirmware/zmk/releases) |
| TPS43 のドライバ | ZMK の外のモジュール: [AYM1607/zmk-driver-azoteq-iqs5xx](https://github.com/AYM1607/zmk-driver-azoteq-iqs5xx)（TPS43/TPS65 で動いた報告あり）、[stelmakhdigital/zmk_driver_azoteq](https://github.com/stelmakhdigital/zmk_driver_azoteq)（peripheral 側で input-split を使う例あり）。main（Zephyr 4.1）でビルドできるかは未確認 | GitHub |
| central 側の液晶の表示 | レイヤー、出力、WPM は central だけ。peripheral 側は自分の電池と接続の状態だけ | [widgets/Kconfig](https://github.com/zmkfirmware/zmk/blob/main/app/src/display/widgets/Kconfig) |
| 触っていないときに消す | `ZMK_IDLE_TIMEOUT` の既定 30000 ms。ST7789V のドライバは消すとき DISPOFF を送るだけで BL ピンを切らない。BL を切るには BL を ZMK の backlight（PWM）につなぎ `ZMK_BACKLIGHT_AUTO_OFF_IDLE` を使う（未検証） | [app/Kconfig](https://github.com/zmkfirmware/zmk/blob/main/app/Kconfig)、[display Kconfig](https://github.com/zmkfirmware/zmk/blob/main/app/src/display/Kconfig) |

- 設計書の条件（液晶の側を central、トラックパッドの側を peripheral）は ZMK の機能としては満たせる。第 2 期で、使う ZMK の版（v0.3 か main）とドライバの組み合わせを決め、ビルドして確かめる
- **AYM1607 のドライバの README は、TPS43/TPS65 を生産終了（EOL）と書いている**。いま買えても、作り直すときに手に入らない可能性がある

## トラックパッドの付け方（TPS43）

| 項目 | 値 | 出典 |
|---|---|---|
| カバーの貼り方 | 触る面全体の大きさの 3M の両面テープ（裏紙付き）が付いてくる。カバーは空気が入らないようにテープで貼る | [ProxSense I2C trackpad datasheet](https://www.mouser.lt/datasheet/3/931/1/proxsense_i2c_trackpad_datasheet.pdf) |
| カバーの厚さ | 最大 3 mm、1 mm で最も良く動く（v1.06）。古い版は 0.2〜1.2 mm | 同上 |
| カバー付きの型 | -S は 0.2 mm の Mylar をメーカーが両面テープで貼った型（TPS65 の資料）。厚さは 2.03 ＋ 0.2 | [TPS65-201A-S](https://datasheet.chipsmall.com/TPS65-201A-S/102179.pdf) |
| TPS43-201A-S の在庫 | DigiKey で Active、在庫あり（2026-12-18） | [DigiKey](https://www.digikey.ca/en/products/detail/azoteq-pty-ltd/TPS43-201A-S/7164940) |
| 取り付け穴 | 資料には見つからない（位置は別の STEP ファイルにあるとされ、未確認） | — |
| ほかの例 | MNT Reform は TPS65 のガラス付きの型をアルミのケースにはめ、ガラスの 3 辺をゴムで受ける | [MNT Reform Capacitive Trackpad](https://shop.mntre.com/products/mnt-reform-capacitive-trackpad-module) |

## 乾電池まわりの部品（秋月）

| 部品 | 値 | 出典 |
|---|---|---|
| 電池ボックス 単 3 × 1 本 ピン（使う） | BH-311-1P24。57 × 17 × 14 mm（商品ページ）、上から入れる。50 円、在庫あり（2026-12-18） | [秋月 100308](https://akizukidenshi.com/catalog/g/g100308/) |
| 電池ボックス 単 4 × 1 本 ピン（前の案） | BH-411-4P24。50.0 × 12.0 × 13.0 mm、上から入れる。ピン φ0.8 × 24、間隔 44.8。50 円、在庫あり（2026-12-18） | [秋月 102670](https://akizukidenshi.com/catalog/g/g102670/)、[寸法図](https://akizukidenshi.com/goodsaffix/BH-411-4P24.pdf) |
| 3.3V 出力昇圧 DCDC コンバーター | AE-XCL102D333CR-G（Torex XCL102）。入力 0.9〜3.3 V、出力 3.2〜3.4 V、最大 0.31 A（入力 3.0 V）、0.13 A（入力 1.5 V）。基板 10 × 7.5 mm。300 円、在庫あり | [秋月 113066](https://akizukidenshi.com/catalog/g/g113066/)、[説明書](https://akizukidenshi.com/goodsaffix/AE-XCL102D333CR-G_20260209.pdf) |
| ほかの昇圧モジュール | HT7733A の DIP 品（105720、入力 0.7〜3.3 V、0.2 A、520 円）。HT7733A の SOT-23 単体は販売終了。XC9306（昇降圧）は入力 2.5 V からで、乾電池 2 本の終わりまで使えない | [秋月 105720](https://akizukidenshi.com/catalog/g/g105720/)、[AE-XC9306-3V3](https://akizukidenshi.com/goodsaffix/AE-XC9306-3V3.pdf) |
| ショットキーダイオード | SS2040FL（40 V 2 A、20 個入り） | [秋月 102073](https://akizukidenshi.com/catalog/g/g102073/) |
| 電池の接点（ばね） | 秋月では見つからない。タカチの IT シリーズなどがあるが例外になる | [タカチ 電池端子](https://www.takachi-el.co.jp/assets/attachments/images/battery%20contacts_battey%20snaps%202022-2024.pdf) |
| XIAO の 3V3 に外から入れる | Seeed の資料では 3V3 は出力。フォーラムでは、USB・5V・BAT がつながっていなければ 3.3 V を入れてよいとの回答。中のレギュレーターは TLV733P とする投稿がある（変わったとの投稿もある） | [Seeed Wiki](https://wiki.seeedstudio.com/XIAO_BLE/)、[フォーラム 1](https://forum.seeedstudio.com/t/board-supplied-3-3v-power-vs-usb/260195)、[フォーラム 2](https://forum.seeedstudio.com/t/where-can-i-find-the-part-number-for-the-ldo-on-xiao-nrf52840/265098) |

## 電池

| 項目 | 値 | 出典 |
|---|---|---|
| 遊舎工房 | 単体の LiPo は売っていない（商品一覧 562 品とサイト内検索） | [shop.yushakobo.jp](https://shop.yushakobo.jp/) |
| 秋月電子 | 単体の LiPo は売っていない（充電池のカテゴリにあるのは MS 二次電池、NiMH、NiCd） | [充電池](https://akizukidenshi.com/catalog/c/cchargbat/) |

- 買う先はキーボードの店にも秋月にも無いので**例外**。第 2 期で店と型番を示して了承をとる
- CAD では仮に 403040（厚さ 4.0 × 30 × 40 mm、500 mAh 前後の一般的な大きさ）を置く。必要な容量は下の計算から決める

## ZMK の消費電流（公式の見積もりのデータ、nice!nano）

| 項目 | 値 |
|---|---|
| central 待機 | 490 µA ＋ つないでいる端末 1 台ごとに 23 µA |
| central のキーを押している間 | 380 µA |
| peripheral 待機 | 20 µA |
| peripheral のキーを押している間 | 365 µA |
| 見積もりの前提 | 押している時間 2%、電池の効率 0.85 |

出典: [power.js](https://github.com/zmkfirmware/zmk/blob/main/docs/src/data/power.js)、[power-estimate.js](https://github.com/zmkfirmware/zmk/blob/main/docs/src/components/power-estimate.js)。XIAO の値は無い（Seeed Wiki は待機 5 µA 未満とだけ書く）。

## 液晶のある他のキーボードの電源

| やり方 | 例 | 値 | 出典 |
|---|---|---|---|
| 電気をほとんど使わない液晶（メモリ液晶）を使う | nice!view（Sharp LS011B7DH03、1.08 インチ、白黒 160×68） | 10 µA 未満（typ） | [splitkb FAQ](https://docs.splitkb.com/product-guides/nice-view/frequently-asked-questions) |
| 液晶を USB につないだ受信機（ドングル）に載せ、キーボード本体には載せない | Prospector（カラー液晶のドングル。左右の半分は peripheral になる） | 液晶の電気は USB から | [carrefinho/prospector](https://relatedrepos.com/gh/carrefinho/prospector)、[ZMK ドングル](https://zmk.dev/docs/hardware-integration/dongle) |
| 触らない間は画面を消す | ZMK の既定 | 30 秒で idle になり画面を消す（CONFIG_ZMK_IDLE_TIMEOUT） | [ZMK low power states](https://zmk.dev/docs/features/low-power-states) |
| 光るもの（RGB、OLED）は電池では使わない | splitkb の nice!nano と Halcyon の案内 | OLED より nice!view を勧める | [nice!nano FAQ](https://docs.splitkb.com/product-guides/nice-nano/frequently-asked-questions)、[Halcyon](https://docs.splitkb.com/product-guides/halcyon-series/using/using-wireless) |

- カラー液晶をキーボード本体に載せて電池で長く動かしている例は、見つからなかった

## 電気をほとんど使わない表示器の候補

| 項目 | nice!view | Waveshare 1.54 インチ電子ペーパー（白黒） |
|---|---|---|
| 方式 | メモリ液晶（Sharp LS011B7DH03） | 電子ペーパー |
| 画素 | 160×68（1.08 インチ） | 200×200（表示部 27.6×27.6 mm） |
| 大きさ | 36×14×2.9 mm | 基板 48×33 mm、画面だけ 37.32×31.8×1.05 mm |
| 電気 | 10 µA 未満（typ） | 書き換え中 26.4 mW、待機 0.01 µA 未満 |
| 書き換え | 30 Hz | 全体 2 秒、部分 0.3 秒 |
| ピン | 3 線の SPI（MOSI、SCK、CS）と電源 | DIN、CLK、CS、DC、RST、BUSY と電源 |
| ZMK | 公式に対応 | 電子ペーパーは「試験的」（Corne-ish Zen 用に追加） |
| 秋月・遊舎工房・ふもっふ | どこにも無い（2026-12-18、遊舎工房 565 品とふもっふ 539 品の一覧、秋月の検索） | どこにも無い |
| 出典 | [nice!view](https://nicekeyboards.com/docs/nice-view/) | [Waveshare Wiki](https://www.waveshare.com/wiki/1.54inch_e-Paper_Module_Manual)、[ZMK displays](https://zmk.dev/docs/features/displays) |

- どちらも光らない（反射型）ので、暗い所では見えない。タッチは無い
- 秋月の表示器で電気の少ないものは、2.7 インチのメモリ液晶（LS027B4DH01、62.8×42.82 mm、5 V）だけで、単体は販売終了。評価キット（106875）は在庫あり
