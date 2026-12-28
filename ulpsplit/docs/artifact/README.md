# ulpsplit の Artifact の元ファイル

https://claude.ai/artifact/6Hk9mu186gdiEj7XGqEYQM（2026-12-19 に作り直した。前の URL は開けなくなっていた） の元。`3d/` は 3D 表示用のモデル（STL を base64 にしたもの）と配置（scene.json）。更新するときはこの `index.html` を直して、同じ URL に publish し直す。

`index.html` は doctype から始まる 1 つの HTML 文書にしておく（publish の道具は外側を付けない）。publish するときは `3d/` の全ファイルも一緒に送る。`index.html` だけだと、3D 表示が前の形のまま残る。
