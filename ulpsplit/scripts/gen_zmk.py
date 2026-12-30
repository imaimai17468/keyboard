#!/usr/bin/env python3
"""matrix.json から ZMK の分割シールド ulpsplit を生成する。

キーの並び（物理の読み順）は、段 0〜2 ごとに「左の列 0 → 4、右の列 4 → 0」、最後に親指
「左 1 → 3、右 3 → 1」。matrix-transform・physical-layout・keymap の 3 つをこの順に揃える。
右の列はマトリクスでは 5〜9（右の基板の列 c は col-offset 5 で 5 + c）。
ピンは XIAO の端子名（&xiao_d N）で書く。行 D0〜D3、列 D4〜D8（ulpsplit/scripts/matrix.py）。
central は左。

usage: .venv/bin/python ulpsplit/scripts/gen_zmk.py ulpsplit/build/layout/matrix.json firmware/boards/shields/ulpsplit
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from matrix import COL_PINS, ROW_PINS  # noqa: E402

SHIELD = "ulpsplit"
N_COLS = 5
PITCH_MM = 18.0
GAP_U = 2.0  # physical-layout で左右の間に空ける幅（キー何個分）
HEADER = "/* ulpsplit/scripts/gen_zmk.py で生成。直接編集しない */\n"

# キーマップの下書き（物理の読み順で 36 個ずつ）。使う人と決める
# 前提: iPad 側のハードウェアキーボードの配列は US。日本語入力の切り替えは 英数 = LANG2、かな = LANG1
BASE, NUM, NAV = 0, 1, 2
LAYERS = [
    ("base", "BASE", [
        "&kp Q", "&kp W", "&kp E", "&kp R", "&kp T", "&kp Y", "&kp U", "&kp I", "&kp O", "&kp P",
        "&kp A", "&kp S", "&kp D", "&kp F", "&kp G", "&kp H", "&kp J", "&kp K", "&kp L", "&kp SEMI",
        "&mt LCTRL Z", "&mt LALT X", "&kp C", "&kp V", "&kp B", "&kp N", "&kp M", "&kp COMMA", "&mt RALT DOT", "&mt RCTRL FSLH",
        "&mt LCMD LANG2", "&lt NAV ESC", "&mt LSHFT SPACE", "&lt NUM BSPC", "&kp ENTER", "&mt RCMD LANG1",
    ]),
    ("num", "NUM", [
        "&kp N1", "&kp N2", "&kp N3", "&kp N4", "&kp N5", "&kp N6", "&kp N7", "&kp N8", "&kp N9", "&kp N0",
        "&kp EXCL", "&kp AT", "&kp HASH", "&kp DLLR", "&kp PRCNT", "&kp CARET", "&kp AMPS", "&kp STAR", "&kp LPAR", "&kp RPAR",
        "&kp GRAVE", "&kp BSLH", "&kp LBKT", "&kp RBKT", "&kp SQT", "&kp MINUS", "&kp EQUAL", "&kp LBRC", "&kp RBRC", "&kp PIPE",
        "&trans", "&trans", "&trans", "&trans", "&trans", "&trans",
    ]),
    ("nav", "NAV", [
        "&kp TAB", "&bt BT_SEL 0", "&bt BT_SEL 1", "&bt BT_SEL 2", "&bt BT_CLR", "&kp HOME", "&kp PG_DN", "&kp PG_UP", "&kp END", "&kp DEL",
        "&kp LSHFT", "&kp LCTRL", "&kp LALT", "&kp LCMD", "&trans", "&kp LEFT", "&kp DOWN", "&kp UP", "&kp RIGHT", "&kp SQT",
        "&soft_off_hold", "&trans", "&kp C_VOL_DN", "&kp C_VOL_UP", "&kp C_PP", "&kp C_BRI_DN", "&kp C_BRI_UP", "&trans", "&trans", "&bootloader",
        "&trans", "&trans", "&trans", "&trans", "&trans", "&trans",
    ]),
]


# 電源を切る同時押し（2026-12-29、使う人が決めた）。BASE の層の Q（左）と P（右）で、復帰のキーと同じ 2 つ
POWER_COMBO = ("&kp Q", "&kp P")
POWER_COMBO_TIMEOUT_MS = 80  # 右のキーは無線で届くので、ZMK の既定の 50 ms より広げる
POWER_COMBO_IDLE_MS = 150  # 文字を続けて打っている間は同時押しを見ない（Q と P の入力を遅らせない）


def _order(matrix: dict) -> list[tuple[str, dict]]:
    """物理の読み順に (side, key) を並べる。"""
    by = {s: {(k["matrix_row"], k["matrix_col"]): k for k in matrix[s]} for s in ("left", "right")}
    out = []
    for r in range(3):
        out += [("left", by["left"][(r, c)]) for c in range(N_COLS)]
        out += [("right", by["right"][(r, c)]) for c in reversed(range(N_COLS))]
    out += [("left", by["left"][(3, c)]) for c in (1, 2, 3)]
    out += [("right", by["right"][(3, c)]) for c in (3, 2, 1)]
    return out


def transform_entries(matrix: dict) -> list[str]:
    return [f"RC({k['matrix_row']},{k['matrix_col'] + (N_COLS if s == 'right' else 0)})" for s, k in _order(matrix)]


def physical_layout(matrix: dict) -> list[str]:
    """&key_physical_attrs w h x y rot rx ry（1 キー = 100、回転は 1/100 度）。"""
    lx = [k["x_mm"] for k in matrix["left"]]
    rx = [k["x_mm"] for k in matrix["right"]]
    ys = [k["y_mm"] for s in ("left", "right") for k in matrix[s]]
    right_shift = (max(lx) - min(lx)) + (1 + GAP_U) * PITCH_MM - min(rx)
    out = []
    for s, k in _order(matrix):
        cx = k["x_mm"] - min(lx) + (right_shift + min(lx) if s == "right" else 0.0)
        cy = k["y_mm"] - min(ys)
        u = lambda mm: round(mm / PITCH_MM * 100)  # noqa: E731
        x, y = u(cx) , u(cy)
        rot = round(k["rot_deg"] * 100)
        out.append(f"<&key_physical_attrs 100 100 {x} {y} {f'({rot})' if rot < 0 else rot} {x + 50} {y + 50}>")
    return out


def dtsi(matrix: dict) -> str:
    rows = "\n            , ".join(
        f"<&xiao_d {p[1:]} (GPIO_ACTIVE_HIGH | GPIO_PULL_DOWN)>  /* ROW{i} = {p} */" for i, p in enumerate(ROW_PINS))
    entries = transform_entries(matrix)
    lines = [" ".join(entries[i:i + 10]) for i in range(0, 30, 10)] + [" ".join(entries[30:])]
    keys = "\n            , ".join(physical_layout(matrix))
    return HEADER + f"""
#include <dt-bindings/zmk/matrix_transform.h>
#include <physical_layouts.dtsi>

/ {{
    chosen {{
        zmk,kscan = &kscan0;
        zmk,physical-layout = &{SHIELD}_layout;
    }};

    kscan0: kscan {{
        compatible = "zmk,kscan-gpio-matrix";
        wakeup-source;
        diode-direction = "col2row";
        row-gpios
            = {rows}
            ;
    }};

    default_transform: keymap_transform_0 {{
        compatible = "zmk,matrix-transform";
        rows = <{len(ROW_PINS)}>;
        columns = <{2 * N_COLS}>;
        map = <
{chr(10).join(lines)}
        >;
    }};

    {SHIELD}_layout: {SHIELD}_layout {{
        compatible = "zmk,physical-layout";
        display-name = "ulpsplit 36";
        transform = <&default_transform>;
        keys
            = {keys}
            ;
    }};

    /* 電源スイッチは無い。Q と P の同時の長押しか、NAV 層の左下の長押し（&soft_off_hold）で切り、行 0・列 0 のキー（左は Q、右は P）を
       押したときだけ復帰する。マトリクス全体を復帰元にすると、持ち歩きで押されたキーでも起きるので、
       行 0 のピンだけを見張り、列 0 のピンだけを出力にする（col2row。ZMK の「wakeup-only key switch」、
       macjis の scripts/gen_zmk.py と同じ形） */
    soft_off_gpio_keys {{
        compatible = "gpio-keys";
        soft_off_wake_key: soft_off_wake_key {{
            gpios = <&xiao_d {ROW_PINS[0][1:]} (GPIO_ACTIVE_HIGH | GPIO_PULL_DOWN)>;  /* ROW0 = {ROW_PINS[0]} */
        }};
    }};

    wakeup_key: wakeup_key {{
        compatible = "zmk,gpio-key-wakeup-trigger";
        trigger = <&soft_off_wake_key>;
        wakeup-source;
        extra-gpios = <&xiao_d {COL_PINS[0][1:]} GPIO_ACTIVE_HIGH>;  /* COL0 = {COL_PINS[0]} */
    }};

    soft_off_wakers {{
        compatible = "zmk,soft-off-wakeup-sources";
        wakeup-sources = <&wakeup_key>;
    }};
}};
"""


# 右は左の指示が遅れて届くぶん、押していた時間を短く測ることがあるので、右だけ短くする
SOFT_OFF_HOLD_MS = {"left": 1000, "right": 800}
# 右が受信を休む時間は 7.5 ms × (これ + 1) = 82.5 ms。左は「切る」を送って 200 ms で切れるので、それより短くする
# （ZMK の既定の 30 だと 232.5 ms で、P を後に離すと右に届かず、右だけ切れずに残った。2026-12-30）
SPLIT_LATENCY = 10


def overlay(side: str) -> str:
    cols = "\n            , ".join(f"<&xiao_d {p[1:]} GPIO_ACTIVE_HIGH>  /* COL{i} = {p} */" for i, p in enumerate(COL_PINS))
    offset = f"\n&default_transform {{\n    col-offset = <{N_COLS}>;\n}};\n" if side == "right" else ""
    return HEADER + f"""
#include "{SHIELD}.dtsi"

/ {{
    behaviors {{
        /* ノードの名前は 8 文字まで。左から右へ送るときに名前が 8 文字で切られ、長いと右が切れない（ZMK v0.3） */
        soft_off_hold: so_hold {{
            compatible = "zmk,behavior-soft-off";
            #binding-cells = <0>;
            hold-time-ms = <{SOFT_OFF_HOLD_MS[side]}>;  /* 誤って切らないよう、押し続けたときだけ。右は左より短くする */
        }};
    }};
}};

&kscan0 {{
    col-gpios
        = {cols}
        ;
}};
{offset}"""


def keymap() -> str:
    pos = " ".join(str(LAYERS[BASE][2].index(k)) for k in POWER_COMBO)
    layers = []
    for node, name, b in LAYERS:
        rows = [b[i:i + 10] for i in range(0, 30, 10)] + [b[30:]]
        body = "\n".join("                " + "  ".join(r) for r in rows)
        layers.append(f"""        {node}_layer {{
            display-name = "{name}";
            bindings = <
{body}
            >;
        }};""")
    return HEADER + f"""
#include <behaviors.dtsi>
#include <dt-bindings/zmk/keys.h>
#include <dt-bindings/zmk/bt.h>

#define NUM {NUM}
#define NAV {NAV}

/ {{
    /* Q と P を同時に 1 秒押して離すと、左右とも切れる。slow-release で、両方を離してから切る。
       片方を押したまま切ると、Q と P は復帰のキーなので、押している側がすぐ起きるため */
    combos {{
        compatible = "zmk,combos";
        power_off {{
            bindings = <&soft_off_hold>;
            key-positions = <{pos}>;
            layers = <{BASE}>;
            timeout-ms = <{POWER_COMBO_TIMEOUT_MS}>;
            require-prior-idle-ms = <{POWER_COMBO_IDLE_MS}>;
            slow-release;
        }};
    }};

    keymap {{
        compatible = "zmk,keymap";

{chr(10).join(layers)}
    }};
}};
"""


KCONFIG_SHIELD = """config SHIELD_ULPSPLIT_LEFT
    def_bool $(shields_list_contains,ulpsplit_left)

config SHIELD_ULPSPLIT_RIGHT
    def_bool $(shields_list_contains,ulpsplit_right)
"""

KCONFIG_DEFCONFIG = """if SHIELD_ULPSPLIT_LEFT

config ZMK_KEYBOARD_NAME
    default "ulpsplit"

config ZMK_SPLIT_ROLE_CENTRAL
    default y

endif

if SHIELD_ULPSPLIT_LEFT || SHIELD_ULPSPLIT_RIGHT

config ZMK_SPLIT
    default y

endif
"""

CONF = """# 15 分操作がなければディープスリープ（キー入力で復帰）
CONFIG_ZMK_SLEEP=y
CONFIG_ZMK_IDLE_SLEEP_TIMEOUT=900000

# 電源スイッチの代わりにキーで電源を切る（Q と P を同時に 1 秒、または NAV 層の左下を 1 秒押し続けて離す）。行 0・列 0 のキー（Q / P）で復帰
CONFIG_ZMK_PM_SOFT_OFF=y
"""

ZMK_YML = """file_format: "1"
id: ulpsplit
name: ulpsplit
type: shield
requires: [seeed_xiao]
features:
  - keys
siblings:
  - ulpsplit_left
  - ulpsplit_right
"""


def conf(side: str) -> str:
    # 左（central）がつなぐときの値を決め、右（peripheral）はつながった後に自分の希望の値を送る。両方そろえる
    key = {"left": "CONFIG_ZMK_SPLIT_BLE_PREF_LATENCY", "right": "CONFIG_BT_PERIPHERAL_PREF_LATENCY"}[side]
    return CONF + f"""
# 右が受信を休む時間を短くし、左が切れる前に「切る」指示が右へ届くようにする
{key}={SPLIT_LATENCY}
"""


def main() -> None:
    matrix = json.loads(Path(sys.argv[1]).read_text())
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    files = {"ulpsplit.dtsi": dtsi(matrix), "ulpsplit_left.overlay": overlay("left"),
             "ulpsplit_right.overlay": overlay("right"), "ulpsplit.keymap": keymap(),
             "Kconfig.shield": KCONFIG_SHIELD, "Kconfig.defconfig": KCONFIG_DEFCONFIG,
             
             # 設定は shield と同じ名前のファイルだけが読まれる（ulpsplit.conf では左右とも読まれない）
             "ulpsplit_left.conf": conf("left"), "ulpsplit_right.conf": conf("right"), "ulpsplit.zmk.yml": ZMK_YML}
    for name, text in files.items():
        (out / name).write_text(text)
    print(f"zmk: {len(files)} files → {out}")


if __name__ == "__main__":
    main()
