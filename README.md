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

このリポジトリの作品で得た経験を、Claude Code と話しながら自分のキーボードを基板から作れるようにまとめたスキルが [skills/diy-keyboard/](skills/diy-keyboard/) にあります。配列や部品は自由で、作品ごとの名前や寸法は入れていません。

- 仕様 → 部品 → 配列とマトリクス → 基板 → ケース・キーキャップ → ファーム → 発注 → 組み立ての 8 段階で進め、段階ごとに次へ進む条件を決めています
- 部品の選び方（キーボード用の部品はまず遊舎工房・ふもっふのお店で探す）、ケースのすき間と誤差、CAD で全部組んで衝突を確かめてから見せる進め方、3D で見せる方法も入っています
- [lessons.md](skills/diy-keyboard/references/lessons.md) に、作った物と設計の途中で起きた失敗と、その防ぎ方をまとめています

組み立てまで実物で確かめたのは macjis（一体型）と ulpsplit（無線の分割）です。adjsplit は CAD の段階で、有線の分割についての指針はまだ実物で確かめていません。

```bash
npx skills add imaimai17468/keyboard
```

入れたら、Claude Code に「自作キーボードを基板から作りたい」のように話しかけてください。このリポジトリの中では `.claude/skills/` から読まれるので、入れなくても使えます。
