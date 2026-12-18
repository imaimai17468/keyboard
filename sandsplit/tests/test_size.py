import pytest

from export_viewer import size_table


def test_size_table_rows():
    rows = {r["name"]: r for r in size_table()}
    assert {"sandsplit", "Corne 3x5 MX", "Toucan 液晶側", "Toucan パッド側"} <= set(rows)
    s = rows["sandsplit"]
    assert s["w_mm"] == pytest.approx(144.3, abs=0.1) and s["d_mm"] == pytest.approx(96.9 + 20.0, abs=0.1)   # 奥の電池の溝 20.0 を含む
    assert s["h_plate_mm"] == pytest.approx(11.0) and s["h_cap_mm"] == pytest.approx(11.0 + 7.0 + 7.5)   # ホームのキーキャップの天面の中心
    c = rows["Corne 3x5 MX"]
    assert (c["w_mm"], c["d_mm"], c["h_plate_mm"]) == (116.11, 94.30, 10.7)
    assert c["h_cap_mm"] == pytest.approx(10.7 + 7.0 + 7.5)   # 同じホームのキーキャップを載せたとして計算
    assert rows["Toucan パッド側"]["w_mm"] == 161
