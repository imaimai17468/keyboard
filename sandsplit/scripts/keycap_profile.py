"""sandsplit のキーごとの天面の形（keycap_parts.Shape に渡す数字）。

分類（利用者が決めた。指の使い方から決め、Karasawa の分類は写していない）:
- 段: 上段は指を伸ばして指の腹で押すので、天面を手前に向ける（奥の縁を高く）。下段は指を曲げて指先で押すので、奥に向ける
  （手前の縁を高く）。ホームは指を置くだけなので、いちばん低くする。指で押すキーは全部、左右にくぼませる（円筒）
- 列: 小指は短いので全段を高くし、外の縁を上げる。内側の列は人差し指が横へ伸びて押すので、内の縁を上げて止まりにする
- 親指: 中央がホーム（利用者が決めた）。中央は左右の縁を上げてくぼませ、外側（指の列に近い方）と内側は、ホームから動く先の縁を上げる。
  3 つとも天面を手前に向ける
- 右手は左右の縁を入れ替える（手前と奥はそのまま）

数字は試し刷りで詰める前の値（2026-12-17 に見直し、利用者が了承した）。高さは天面の中心で測る（keycap_params.SCULPT_HEIGHT の範囲）。
"""
from __future__ import annotations

HOME_H = 7.5          # ホームの高さ（今までの平らな版と同じ）
TOP_UP = 1.0          # 上段をホームより高くする分（市販品では 0〜0.9 mm。列のズレで指の長さの違いは前後で吸収している）
BOTTOM_UP = 0.8       # 下段をホームより高くする分
PINKY_UP = 1.0        # 小指の列を高くする分
DISH = 0.6            # 指で押すキーの左右のくぼみ（左右の縁を上げた円筒。Cherry の円筒のくぼみ 0.65 mm に近い）。
                      # 球面ではなく円筒にするのは、列のズレがある配列で指を段の間で縦に滑らせる動きを止めないため
ROLE_RIM = 1.0        # 役割のある側の縁（小指の外、内側の列の内、親指の動く先）。keycap_params.SCULPT_RIM の上限
THUMB_H = 7.5
THUMB_HOME_RIM = 0.6  # 親指のホームの両方の縁
THUMB_BACK_RIM = 0.3  # 親指の外側・内側の、動く先と反対の縁

FB_FACE_USER = "tilted"                          # 奥で反り上がる（天面が手前を向く）
FB_FACE_BACK = (1.0, 0.35, 0.0, -0.15, -0.2)     # FB_FACE_USER を前後に入れ替えた形（天面が奥を向く）
FB_THUMB = (-0.5, -0.25, 0.0, 0.25, 0.5)         # 手前を低く奥を高く、まっすぐ（親指は手前の下から来て、指の腹の横で押す。利用者が入れると決めた）

ROWS = {0: ("top", TOP_UP, FB_FACE_USER), 1: ("home", 0.0, "normal"), 2: ("bottom", BOTTOM_UP, FB_FACE_BACK)}

# 左手の形。rim_l は左（-x）の縁、rim_r は右（+x）の縁。左手では小指が左、内側の列と親指の内側が右
CLASSES: dict[str, dict] = {}
for _row, (_name, _up, _fb) in ROWS.items():
    CLASSES[f"{_name}_pinky"] = dict(height=HOME_H + _up + PINKY_UP, fb=_fb, rim_l=ROLE_RIM, rim_r=DISH)
    CLASSES[_name] = dict(height=HOME_H + _up, fb=_fb, rim_l=DISH, rim_r=DISH)
    CLASSES[f"{_name}_inner"] = dict(height=HOME_H + _up, fb=_fb, rim_l=DISH, rim_r=ROLE_RIM)
CLASSES["thumb_outer"] = dict(height=THUMB_H, fb=FB_THUMB, rim_l=ROLE_RIM, rim_r=THUMB_BACK_RIM)
CLASSES["thumb_home"] = dict(height=THUMB_H, fb=FB_THUMB, rim_l=THUMB_HOME_RIM, rim_r=THUMB_HOME_RIM)
CLASSES["thumb_inner"] = dict(height=THUMB_H, fb=FB_THUMB, rim_l=THUMB_BACK_RIM, rim_r=ROLE_RIM)


def key_class(key: dict) -> str:
    """layout.generate のキーの分類の名前。"""
    if key["row"] == 3:
        return ("thumb_outer", "thumb_home", "thumb_inner")[key["col"] - 2]
    name = ROWS[key["row"]][0]
    return {0: f"{name}_pinky", 4: f"{name}_inner"}.get(key["col"], name)


def mirror(kw: dict) -> dict:
    out = {k: v for k, v in kw.items() if k not in ("rim_l", "rim_r")}
    if kw.get("rim_r", 0):
        out["rim_l"] = kw["rim_r"]
    if kw.get("rim_l", 0):
        out["rim_r"] = kw["rim_l"]
    return out


def shape_kwargs(key: dict, side: str) -> dict:
    kw = CLASSES[key_class(key)]
    return dict(kw) if side == "left" else mirror(kw)
