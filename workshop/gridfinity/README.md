# 工具棚（Gridfinity の引き出し）

幅 40 × 奥行 30 × 高さ 30 cm の棚 2 段に、3D 印刷の引き出しを 2 列ずつ置く計画（2026-11-30）。プリンターは Bambu Lab P2S（友達から譲ってもらう予定）、収納は 0.6 mm ノズル・PLA。

- 配置と 3D の完成図: `index.html`（Artifact: https://claude.ai/artifact/EPiLzdD5o788ugSXZnh1vx）
- 引き出しの枠は MakerWorld の Gridfinity Modular Drawer Generator（https://makerworld.com/en/models/1873804）の Customize で作った
  - 上の枠（浅い引き出し 2 段）: Columns 4・Rows 5・Tiers 2・Units 10・Gridfinity Lid 1 → `Gridfinity引き出し_上の枠_4x5_2段x10u.3mf`
  - 下の枠（深い引き出し 1 段）: Columns 4・Rows 5・Tiers 1・Units 20・Gridfinity Lid 1 → `Gridfinity引き出し_下の枠_4x5_1段x20u.3mf`
  - 測った外寸はどちらも 167.4 × 209.4 × 145.6 mm。2 列で幅 335 mm、2 つ重ねて最大 291 mm
- 未確認: 引き出しの中に Gridfinity の箱が何マス入るか（3 × 4 マスの見込み）、重ねた実際の高さ、印刷時間と材料の量（Bambu Studio で確かめる）
- 引き出しの中の箱の配置は Gridfinity Layout Tool（https://gridfinitylayouttool.com/）に「Drawer shallow」「Drawer deep」として作った（4 × 5 マス前提。3 × 4 に直す必要あり。データはブラウザ（Dia）の中だけ）
