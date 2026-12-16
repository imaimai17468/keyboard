#pragma once
#include <stdint.h>

// Arduino の前処理が関数の宣言を先頭に足すため、型は別のファイルに置く
struct TouchSample {
  bool down;       // 触れている
  int32_t x, y;    // raw の X, Y（0〜4095）
  int32_t z1, z2;
  int32_t r;       // 接触の抵抗（小さいほど強く押している）。X 板 400Ω と仮定した目安
  int32_t sx, sy;  // 画面の座標（校正済みのとき）
};
