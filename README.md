# keyboard

自作キーボードと、その周りの道具の制作用リポジトリ。作品ごとにディレクトリを分けている。

| ディレクトリ | 中身 |
|---|---|
| [macjis/](macjis/) | macjis（MacBook 風 JIS 配列 81 キー、Kailh Choc V1、XIAO nRF52840 Plus、ZMK、無線）。仕様と設計の判断は [macjis/docs/spec.md](macjis/docs/spec.md)、生成のスクリプト（配列 → 基板・ケース・キーキャップ・ZMK）は [macjis/scripts/](macjis/scripts/) |
| [ulpsplit/](ulpsplit/) | 薄型の分割キーボード（左右 36 キー、PG1316S） |
| [adjsplit/](adjsplit/) | 列のズレを調整できる分割キーボード |
| [touchpad3x3/](touchpad3x3/) | 3×3 のタッチ液晶パッドの試作 |
| [firmware/](firmware/) | 全作品の ZMK の設定（GitHub Actions でビルド） |
| [article/](article/) | 制作記。作品ごとのディレクトリ（macjis の「制作」の節は [article/macjis/制作.md](article/macjis/制作.md)） |
| [workshop/](workshop/) | キーボード以外の道具（机の仕切り入れ、Gridfinity） |
| [skills/](skills/) | 下のスキル |

## 自分のキーボードを作るためのスキル

このリポジトリの経験を、ほかの人が Claude Code と話しながら自分のキーボードを基板から作れるようにまとめたスキルが [skills/diy-keyboard/](skills/diy-keyboard/) にあります。配列は自由で、分割や別の部品にも使える指針です（分割はこのリポジトリでは作っていないため、確かめていない指針です）。

```bash
npx skills add imaimai17468/keyboard
```

入れたら、Claude Code に「自作キーボードを基板から作りたい」のように話しかけてください。
