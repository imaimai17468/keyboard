// touchpad 段階A の確認用スケッチ
//
// 部品: XIAO RP2040 + Waveshare 3.5inch RPi LCD (G)（ST7796S + XPT2046 抵抗膜、秋月 131296）
// 確かめること:
//   1. 抵抗膜タッチの圧力で「なぞる」と「押す」を分けられるか（log 1 で CSV を出す）
//   2. 押してから USB でキーを送るまでの遅れ（stat で表示）
//   3. 画面を書き換えている最中もタッチを読み続けられるか（stress 1 / stress 2）
// 振動子（D1）の出力も入れてある。段階Aでは何もつながなくてよい。
//
// ボード: Raspberry Pi Pico/RP2040 (earlephilhower) → Seeed XIAO RP2040, USB Stack: Pico SDK
// ライブラリ: LovyanGFX
// シリアル: 115200bps、改行区切りのコマンド（help で一覧）

#include <Arduino.h>
#include <EEPROM.h>
#include <Keyboard.h>
#include <Mouse.h>
#include <hardware/pwm.h>
#include <hardware/clocks.h>
#include <pico/time.h>

#define LGFX_USE_V1
#include <LovyanGFX.hpp>
#include "types.h"

// ---- 配線（XIAO のピン名 → RP2040 の GPIO 番号） --------------------------
//  液晶モジュールの 40 ピンは Raspberry Pi のピン番号で書いてある
static constexpr int PIN_SCLK   = 2;   // D8  → 40ピンの 23番 (SCLK)
static constexpr int PIN_MOSI   = 3;   // D10 → 19番 (MOSI)
static constexpr int PIN_MISO   = 4;   // D9  → 21番 (MISO)
static constexpr int PIN_LCD_CS = 1;   // D7  → 24番 (LCD_CS)
static constexpr int PIN_LCD_DC = 0;   // D6  → 15番 (LCD_DC)
static constexpr int PIN_LCD_RST= 7;   // D5  → 13番 (LCD_RST)
static constexpr int PIN_TP_CS  = 6;   // D4  → 26番 (TP_CS)
static constexpr int PIN_TP_IRQ = 29;  // D3  → 11番 (TP_IRQ、触れると L)
static constexpr int PIN_LCD_BL = 28;  // D2  → 12番 (LCD_BL)
static constexpr int PIN_LRA    = 27;  // D1  → 振動子を駆動するトランジスタのゲート（段階B）
//  電源: XIAO の 5V → 4番 (5V)、GND → 6番

static constexpr int SPI_HOST = 0;     // SPI0（GPIO 2/3/4）
static constexpr uint32_t TP_FREQ = 2000000;  // XPT2046 は 2MHz まで

// ---- 画面の割り付け（横長 480×320） ---------------------------------------
// 表示部 74.04 × 49.56 mm → 6.48 px/mm。キーは 19 mm = 123 px 幅、高さは 320/3
static constexpr int SCR_W = 480, SCR_H = 320;
static constexpr int KEY_W = 123, KEY_H = 106;
static constexpr int KEYS_W = KEY_W * 3;          // 369 px
static constexpr int STRIP_X = KEYS_W + 6;         // 少し隙間を空けてドラッグの帯
static constexpr int STRIP_W = SCR_W - STRIP_X;
static const uint8_t KEYCODES[9] = { KEY_F13, KEY_F14, KEY_F15, KEY_F16, KEY_F17,
                                     KEY_F18, KEY_F19, KEY_F20, KEY_F21 };

// ---- LovyanGFX の設定 -----------------------------------------------------
class LGFX : public lgfx::LGFX_Device {
  lgfx::Panel_ST7796 _panel;
  lgfx::Bus_SPI _bus;
  lgfx::Light_PWM _light;
public:
  LGFX() {
    { auto c = _bus.config();
      c.spi_host = SPI_HOST; c.spi_mode = 0;
      c.freq_write = 40000000; c.freq_read = 8000000;
      c.pin_sclk = PIN_SCLK; c.pin_mosi = PIN_MOSI; c.pin_miso = PIN_MISO; c.pin_dc = PIN_LCD_DC;
      _bus.config(c); _panel.setBus(&_bus); }
    { auto c = _panel.config();
      c.pin_cs = PIN_LCD_CS; c.pin_rst = PIN_LCD_RST; c.pin_busy = -1;
      c.panel_width = 320; c.panel_height = 480;
      c.offset_rotation = 0;
      c.readable = false;      // MISO はタッチと共用。液晶からは読まない
      c.invert = true;         // 色が反転して見えたら false にする
      c.rgb_order = false;     // 赤と青が入れ替わって見えたら true にする
      c.bus_shared = true;     // 描画のたびに SPI を取り直す（タッチと共用するため）
      _panel.config(c); }
    { auto c = _light.config();
      c.pin_bl = PIN_LCD_BL; c.invert = false; c.freq = 20000; c.pwm_channel = 0;
      _light.config(c); _panel.setLight(&_light); }
    setPanel(&_panel);
  }
};
static LGFX lcd;

// ---- 調整できる値（シリアルのコマンドで変える） ---------------------------
struct Settings {
  uint32_t magic;
  // 校正: raw の軸 A が画面の X、軸 B が画面の Y
  bool swap;          // true なら A = raw Y, B = raw X
  int32_t a0, a1;     // 画面 x=30 と x=450 のときの raw A
  int32_t b0, b1;     // 画面 y=30 と y=290 のときの raw B
  int32_t pressTh;    // 抵抗値がこれより小さくなったら「押した」
  int32_t releaseTh;  // これより大きくなったら「離した」
  int32_t lraFreq;    // 振動の周波数 [Hz]
  int32_t lraCycles;  // 1 回に鳴らす周期の数
};
static constexpr uint32_t MAGIC = 0x54503031;  // "TP01"
static Settings S;

static void defaults() {
  S = { MAGIC, false, 0, 0, 0, 0, 350, 500, 150, 3 };
}

// ---- XPT2046 を読む ---------------------------------------------------------

static uint16_t xptRead(uint8_t cmd, int n) {
  // 同じ測定を n 回して中央値を返す。cmd を送って 2 バイト読む
  uint16_t v[7];
  for (int i = 0; i < n; i++) {
    uint8_t d[3] = { cmd, 0, 0 };
    lgfx::spi::readBytes(SPI_HOST, d, 3);
    v[i] = ((d[1] << 8) | d[2]) >> 3;
  }
  for (int i = 1; i < n; i++)  // 挿入ソート
    for (int j = i; j > 0 && v[j - 1] > v[j]; j--) { uint16_t t = v[j]; v[j] = v[j - 1]; v[j - 1] = t; }
  return v[n / 2];
}

static TouchSample readTouch() {
  TouchSample t{};
  if (digitalRead(PIN_TP_IRQ)) return t;  // 触れていない
  lgfx::spi::beginTransaction(SPI_HOST, TP_FREQ, 0);
  digitalWrite(PIN_TP_CS, LOW);
  t.z1 = xptRead(0xB1, 5);
  t.z2 = xptRead(0xC1, 5);
  t.x  = xptRead(0xD1, 5);
  t.y  = xptRead(0x91, 5);
  uint8_t off[3] = { 0x80, 0, 0 };        // 最後に省電力へ戻し、IRQ を有効にする
  lgfx::spi::readBytes(SPI_HOST, off, 3);
  digitalWrite(PIN_TP_CS, HIGH);
  lgfx::spi::endTransaction(SPI_HOST);

  if (t.z1 < 30 || t.x < 50 || t.x > 4050 || t.y < 50 || t.y > 4050) return TouchSample{};
  t.down = true;
  // R = Rx * X/4096 * (Z2/Z1 - 1)
  t.r = (int32_t)(400.0f * t.x / 4096.0f * ((float)t.z2 / t.z1 - 1.0f));
  if (S.a1 != S.a0 && S.b1 != S.b0) {
    int32_t a = S.swap ? t.y : t.x, b = S.swap ? t.x : t.y;
    t.sx = 30 + (a - S.a0) * 420 / (S.a1 - S.a0);
    t.sy = 30 + (b - S.b0) * 260 / (S.b1 - S.b0);
  } else { t.sx = t.sy = -1; }
  return t;
}

// ---- 振動子（150 Hz の方形波を数周期だけ出す） -----------------------------
static uint lraSlice;
static volatile bool lraOn = false;

static int64_t lraStop(alarm_id_t, void*) {
  pwm_set_enabled(lraSlice, false);
  gpio_set_function(PIN_LRA, GPIO_FUNC_SIO);
  gpio_put(PIN_LRA, 0);
  lraOn = false;
  return 0;
}

static void lraSetup() {
  gpio_init(PIN_LRA); gpio_set_dir(PIN_LRA, GPIO_OUT); gpio_put(PIN_LRA, 0);
  lraSlice = pwm_gpio_to_slice_num(PIN_LRA);
}

static void lraBuzz() {
  if (lraOn || S.lraFreq <= 0 || S.lraCycles <= 0) return;
  uint32_t sys = clock_get_hz(clk_sys);
  float div = (float)sys / ((float)S.lraFreq * 65536.0f);
  if (div < 1.0f) div = 1.0f;
  uint32_t wrap = (uint32_t)((float)sys / (div * S.lraFreq)) - 1;
  pwm_set_clkdiv(lraSlice, div);
  pwm_set_wrap(lraSlice, wrap);
  pwm_set_gpio_level(PIN_LRA, (wrap + 1) / 2);  // デューティ 50%
  pwm_set_counter(lraSlice, 0);
  gpio_set_function(PIN_LRA, GPIO_FUNC_PWM);
  lraOn = true;
  pwm_set_enabled(lraSlice, true);
  add_alarm_in_us((uint64_t)S.lraCycles * 1000000ULL / S.lraFreq, lraStop, nullptr, true);
}

// ---- 描画 --------------------------------------------------------------------
static void drawKey(int i, bool pressed) {
  int cx = (i % 3) * KEY_W, cy = (i / 3) * KEY_H;
  lcd.fillRect(cx + 2, cy + 2, KEY_W - 4, KEY_H - 4, pressed ? TFT_ORANGE : TFT_DARKGREY);
  lcd.setTextColor(TFT_WHITE);
  lcd.setTextDatum(lgfx::middle_center);
  lcd.setFont(&fonts::Font4);
  char s[8]; snprintf(s, sizeof s, "F%d", 13 + i);
  lcd.drawString(s, cx + KEY_W / 2, cy + KEY_H / 2);
}

static void drawStrip(int marker) {
  lcd.fillRect(STRIP_X, 0, STRIP_W, SCR_H, TFT_NAVY);
  if (marker >= 0) lcd.fillRect(STRIP_X, marker - 4, STRIP_W, 8, TFT_CYAN);
}

static void drawAll() {
  lcd.fillScreen(TFT_BLACK);
  for (int i = 0; i < 9; i++) drawKey(i, false);
  drawStrip(-1);
}

// ---- 校正（3 点を順に押す） ------------------------------------------------
static void waitTouchAvg(int px, int py, int32_t& rx, int32_t& ry) {
  lcd.fillScreen(TFT_BLACK);
  lcd.setTextColor(TFT_WHITE); lcd.setTextDatum(lgfx::middle_center); lcd.setFont(&fonts::Font2);
  lcd.drawString("Press the cross firmly", SCR_W / 2, SCR_H / 2);
  lcd.drawLine(px - 12, py, px + 12, py, TFT_RED);
  lcd.drawLine(px, py - 12, px, py + 12, TFT_RED);
  while (readTouch().down) delay(5);         // 前のタッチが離れるのを待つ
  int64_t sx = 0, sy = 0; int n = 0;
  while (n < 32) {
    TouchSample t = readTouch();
    if (t.down) { sx += t.x; sy += t.y; n++; }
    delay(5);
  }
  rx = sx / n; ry = sy / n;
  while (readTouch().down) delay(5);
}

static void calibrate() {
  int32_t tlx, tly, trx, try_, blx, bly;
  S.a0 = S.a1 = S.b0 = S.b1 = 0;              // 校正中は座標変換を止める
  waitTouchAvg(30, 30, tlx, tly);
  waitTouchAvg(450, 30, trx, try_);
  waitTouchAvg(30, 290, blx, bly);
  // 左上→右上で大きく変わった raw の軸が、画面の X
  S.swap = abs(try_ - tly) > abs(trx - tlx);
  if (!S.swap) { S.a0 = tlx; S.a1 = trx; S.b0 = tly; S.b1 = bly; }
  else         { S.a0 = tly; S.a1 = try_; S.b0 = tlx; S.b1 = blx; }
  EEPROM.put(0, S); EEPROM.commit();
  Serial.printf("cal: swap=%d a0=%ld a1=%ld b0=%ld b1=%ld\n", S.swap, S.a0, S.a1, S.b0, S.b1);
  drawAll();
}

// ---- 状態と計測 -------------------------------------------------------------
enum Region { R_NONE, R_KEY, R_STRIP };
static bool logOn = false;
static int stressMode = 0;     // 0: なし, 1: 帯を細切れに書き換え, 2: 帯を一度に書き換え
static Region region = R_NONE;
static int keyIdx = -1;
static bool keyDown = false;
static int32_t dragLastY = -1, dragAcc = 0;
static uint32_t tTouchStart = 0;     // 触れた最初のサンプルの時刻 [us]
// 統計
static uint32_t nPress = 0, latSum = 0, latMax = 0;       // 触れ始めてから押した判定になるまで [us]（指の押し込み時間を含む）
static uint32_t sendSum = 0, sendMax = 0;                  // Keyboard.press にかかった時間 [us]
static uint32_t gapMax = 0, readMax = 0, lastSample = 0;   // サンプル間隔の最大、1回の読み取り時間の最大 [us]
static int stressY = 0;

static void resetStats() { nPress = latSum = latMax = sendSum = sendMax = gapMax = readMax = 0; }

static void printStats() {
  Serial.printf("press=%lu  first-contact->press avg=%lu max=%lu us  Keyboard.press() avg=%lu max=%lu us  sample gap max=%lu us  read max=%lu us\n",
                nPress, nPress ? latSum / nPress : 0, latMax, nPress ? sendSum / nPress : 0, sendMax, gapMax, readMax);
}

static void help() {
  Serial.println(
    "log 1|0       CSV を出す: t_us,x,y,z1,z2,r,sx,sy,region,key_down\n"
    "press N       押したとみなす抵抗のしきい値（今: 小さいほど強く押す必要）\n"
    "release N     離したとみなす抵抗のしきい値（press より大きくする）\n"
    "freq N        振動の周波数 Hz\n"
    "cycles N      振動の周期の数\n"
    "buzz          振動を 1 回鳴らす\n"
    "stress 0|1|2  画面の書き換えを続ける（1: 細切れ, 2: 一度に）\n"
    "stat          遅れの統計 / reset で消す\n"
    "cal           校正をやり直す\n"
    "show          今の設定 / save で保存");
}

static void showSettings() {
  Serial.printf("press=%ld release=%ld freq=%ld cycles=%ld swap=%d a0=%ld a1=%ld b0=%ld b1=%ld\n",
                S.pressTh, S.releaseTh, S.lraFreq, S.lraCycles, S.swap, S.a0, S.a1, S.b0, S.b1);
}

static void handleSerial() {
  static char buf[48]; static int len = 0;
  while (Serial.available()) {
    char c = Serial.read();
    if (c != '\n' && c != '\r') { if (len < (int)sizeof buf - 1) buf[len++] = c; continue; }
    if (!len) continue;
    buf[len] = 0; len = 0;
    char cmd[16] = {0}; long v = 0;
    int n = sscanf(buf, "%15s %ld", cmd, &v);
    String k(cmd);
    if (k == "log" && n == 2) logOn = v;
    else if (k == "press" && n == 2) S.pressTh = v;
    else if (k == "release" && n == 2) S.releaseTh = v;
    else if (k == "freq" && n == 2) S.lraFreq = v;
    else if (k == "cycles" && n == 2) S.lraCycles = v;
    else if (k == "buzz") lraBuzz();
    else if (k == "stress" && n == 2) { stressMode = v; if (!v) drawStrip(-1); }
    else if (k == "stat") printStats();
    else if (k == "reset") resetStats();
    else if (k == "cal") calibrate();
    else if (k == "save") { EEPROM.put(0, S); EEPROM.commit(); Serial.println("saved"); }
    else if (k == "show") showSettings();
    else help();
    if (k != "log" && k != "stat") showSettings();
  }
}

// ---- 本体 --------------------------------------------------------------------
void setup() {
  Serial.begin(115200);
  Keyboard.begin();
  Mouse.begin();
  pinMode(PIN_TP_CS, OUTPUT); digitalWrite(PIN_TP_CS, HIGH);
  pinMode(PIN_TP_IRQ, INPUT_PULLUP);
  lraSetup();

  EEPROM.begin(256);
  EEPROM.get(0, S);
  if (S.magic != MAGIC) defaults();

  lcd.init();
  lcd.setRotation(1);   // 横長。上下が逆なら 3 にする
  lcd.setBrightness(200);

  if (S.a0 == S.a1 || S.b0 == S.b1) calibrate();
  else drawAll();
  lastSample = micros();
}

static void releaseKey() {
  if (keyDown) { Keyboard.release(KEYCODES[keyIdx]); drawKey(keyIdx, false); }
  keyDown = false;
}

void loop() {
  handleSerial();

  uint32_t t0 = micros();
  TouchSample t = readTouch();
  uint32_t t1 = micros();
  readMax = max(readMax, t1 - t0);
  gapMax = max(gapMax, t0 - lastSample);
  lastSample = t0;

  if (!t.down) {
    if (region != R_NONE) {
      releaseKey();
      if (region == R_STRIP && !stressMode) drawStrip(-1);
      region = R_NONE; keyIdx = -1; dragLastY = -1; dragAcc = 0;
    }
  } else {
    if (region == R_NONE && t.sx >= 0) {
      // 触れた瞬間の場所で、キーか帯かを決める（なぞって移っても変えない）
      tTouchStart = t0;
      if (t.sx < KEYS_W) {
        region = R_KEY;
        keyIdx = constrain(t.sy / KEY_H, 0, 2) * 3 + constrain(t.sx / KEY_W, 0, 2);
      } else {
        region = R_STRIP;
        dragLastY = t.sy;
      }
    }
    if (region == R_KEY) {
      if (!keyDown && t.r < S.pressTh) {
        uint32_t ts = micros();
        Keyboard.press(KEYCODES[keyIdx]);
        uint32_t te = micros();
        lraBuzz();
        keyDown = true;
        uint32_t lat = te - tTouchStart;
        nPress++; latSum += lat; latMax = max(latMax, lat);
        sendSum += te - ts; sendMax = max(sendMax, te - ts);
        drawKey(keyIdx, true);
      } else if (keyDown && t.r > S.releaseTh) {
        releaseKey();
      }
    } else if (region == R_STRIP) {
      dragAcc += t.sy - dragLastY;
      dragLastY = t.sy;
      // 20 px なぞるごとに 1 目盛りスクロール（下になぞると下へ）
      while (dragAcc >= 20) { Mouse.move(0, 0, -1); dragAcc -= 20; }
      while (dragAcc <= -20) { Mouse.move(0, 0, 1); dragAcc += 20; }
      if (!stressMode) drawStrip(constrain(t.sy, 0, SCR_H - 1));
    }
  }

  if (logOn && t.down) {
    Serial.printf("%lu,%ld,%ld,%ld,%ld,%ld,%ld,%ld,%d,%d\n",
                  t0, t.x, t.y, t.z1, t.z2, t.r, t.sx, t.sy, (int)region, (int)keyDown);
  }

  if (stressMode == 1) {          // 16 行ずつ書き換え、その合間にタッチを読む
    lcd.fillRect(STRIP_X, stressY, STRIP_W, 16, (stressY / 16) & 1 ? TFT_MAGENTA : TFT_GREEN);
    stressY = (stressY + 16) % SCR_H;
  } else if (stressMode == 2) {   // 帯を一度に塗る
    static bool f = false; f = !f;
    lcd.fillRect(STRIP_X, 0, STRIP_W, SCR_H, f ? TFT_MAGENTA : TFT_GREEN);
  }
}
