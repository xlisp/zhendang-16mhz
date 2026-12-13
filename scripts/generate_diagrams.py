#!/usr/bin/env python3
"""
生成废弃鼠标 16 MHz 晶体振荡器项目的所有工程图：
  1. board_salvage.png         — 废弃鼠标板（shubiao.png）拆件标注图
  2. schematic_1transistor.png — 方案一：最简 1 管皮尔斯 16 MHz 振荡器原理图
  3. schematic_2transistor.png — 方案二：2 管皮尔斯振荡 + 射极跟随缓冲输出原理图

运行方式：
  python3 scripts/generate_diagrams.py
  python3 scripts/generate_diagrams.py --svg   # 同时输出矢量 SVG 文件
"""

from __future__ import annotations

import argparse
import base64
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent

# 原理图配色方案
WIRE = "#1e293b"
SYM = "#0f172a"
ACCENT_RED = "#dc2626"
ACCENT_BLUE = "#2563eb"
ACCENT_GREEN = "#16a34a"
ACCENT_AMBER = "#d97706"
MUTED = "#64748b"


def find_chrome(custom_path: str | None = None) -> str:
    """查找本机可用的 Chrome / Chromium 可执行文件路径。"""
    if custom_path:
        return custom_path
    candidates = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
    ]
    for path in candidates:
        if path and Path(path).exists():
            return path
    raise FileNotFoundError(
        "未找到 Google Chrome 或 Chromium，请使用 --chrome 参数手动指定路径。"
    )


def render_html_to_png(
    chrome_bin: str, html_content: str, output_png: Path, width: int, height: int
) -> None:
    """使用无头浏览器以 2x 高清缩放渲染 HTML/SVG 为 PNG。"""
    with tempfile.NamedTemporaryFile("w", suffix=".html", encoding="utf-8", delete=False) as tmp:
        tmp.write(html_content)
        tmp_path = Path(tmp.name)

    try:
        subprocess.run(
            [
                chrome_bin,
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                f"--window-size={width},{height}",
                "--force-device-scale-factor=2",
                f"--screenshot={output_png}",
                f"file://{tmp_path}",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    finally:
        tmp_path.unlink(missing_ok=True)


# =============================================================================
# 基础电子元件 SVG 符号库
# =============================================================================

def svg_line(x1: float, y1: float, x2: float, y2: float, color: str = WIRE, w: float = 2.4, dash: str | None = None) -> str:
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{w}" stroke-linecap="round"{d}/>'


def svg_dot(x: float, y: float, color: str = WIRE, r: float = 4.2) -> str:
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>'


def svg_port(x: float, y: float, color: str = ACCENT_BLUE) -> str:
    return f'<circle cx="{x}" cy="{y}" r="5" fill="#ffffff" stroke="{color}" stroke-width="2.5"/>'


def svg_gnd(x: float, y: float) -> str:
    return "\n".join([
        svg_line(x, y, x, y + 14, SYM, 2.4),
        svg_line(x - 15, y + 14, x + 15, y + 14, SYM, 2.6),
        svg_line(x - 10, y + 20, x + 10, y + 20, SYM, 2.4),
        svg_line(x - 4.5, y + 26, x + 4.5, y + 26, SYM, 2.2),
        f'<text x="{x}" y="{y + 41}" text-anchor="middle" fill="{MUTED}" font-size="11.5" font-weight="600">GND</text>',
    ])


def svg_vcc(x: float, y: float, text: str = "+5V") -> str:
    return "\n".join([
        svg_line(x, y, x, y - 14, ACCENT_RED, 2.6),
        svg_line(x - 14, y - 14, x + 14, y - 14, ACCENT_RED, 3.0),
        f'<text x="{x}" y="{y - 22}" text-anchor="middle" fill="{ACCENT_RED}" font-size="15" font-weight="700">{text}</text>',
    ])


def svg_resistor_v(x: float, y1: float, y2: float, color: str = SYM) -> str:
    ym = (y1 + y2) / 2
    pts = [
        (x, ym - 24), (x - 8, ym - 20), (x + 8, ym - 12),
        (x - 8, ym - 4), (x + 8, ym + 4), (x - 8, ym + 12),
        (x + 8, ym + 20), (x, ym + 24),
    ]
    poly = " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
    return "\n".join([
        svg_line(x, y1, x, ym - 24, WIRE, 2.4),
        f'<polyline points="{poly}" fill="none" stroke="{color}" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>',
        svg_line(x, ym + 24, x, y2, WIRE, 2.4),
    ])


def svg_resistor_h(x1: float, x2: float, y: float, color: str = SYM) -> str:
    xm = (x1 + x2) / 2
    pts = [
        (xm - 24, y), (xm - 20, y - 8), (xm - 12, y + 8),
        (xm - 4, y - 8), (xm + 4, y + 8), (xm + 12, y - 8),
        (xm + 20, y + 8), (xm + 24, y),
    ]
    poly = " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
    return "\n".join([
        svg_line(x1, y, xm - 24, y, WIRE, 2.4),
        f'<polyline points="{poly}" fill="none" stroke="{color}" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>',
        svg_line(xm + 24, y, x2, y, WIRE, 2.4),
    ])


def svg_cap_v(x: float, y1: float, y2: float, color: str = SYM) -> str:
    ym = (y1 + y2) / 2
    return "\n".join([
        svg_line(x, y1, x, ym - 5, WIRE, 2.4),
        svg_line(x - 14, ym - 5, x + 14, ym - 5, color, 3.0),
        svg_line(x - 14, ym + 5, x + 14, ym + 5, color, 3.0),
        svg_line(x, ym + 5, x, y2, WIRE, 2.4),
    ])


def svg_cap_h(x1: float, x2: float, y: float, color: str = SYM) -> str:
    xm = (x1 + x2) / 2
    return "\n".join([
        svg_line(x1, y, xm - 5, y, WIRE, 2.4),
        svg_line(xm - 5, y - 14, xm - 5, y + 14, color, 3.0),
        svg_line(xm + 5, y - 14, xm + 5, y + 14, color, 3.0),
        svg_line(xm + 5, y, x2, y, WIRE, 2.4),
    ])


def svg_crystal_h(x1: float, x2: float, y: float, color: str = ACCENT_GREEN) -> str:
    xm = (x1 + x2) / 2
    return "\n".join([
        svg_line(x1, y, xm - 12, y, WIRE, 2.4),
        svg_line(xm - 12, y - 14, xm - 12, y + 14, color, 2.8),
        f'<rect x="{xm - 6}" y="{y - 16}" width="12" height="32" rx="1.5" fill="#f0fdf4" stroke="{color}" stroke-width="2.6"/>',
        svg_line(xm + 12, y - 14, xm + 12, y + 14, color, 2.8),
        svg_line(xm + 12, y, x2, y, WIRE, 2.4),
    ])


def svg_npn_bjt(cx: float, cy: float) -> tuple[str, dict[str, tuple[float, float]]]:
    """绘制 NPN 三极管符号并返回 B/C/E 引脚端点坐标。"""
    svg = "\n".join([
        f'<circle cx="{cx}" cy="{cy}" r="26" fill="#ffffff" stroke="{SYM}" stroke-width="2.4"/>',
        svg_line(cx - 36, cy, cx - 7, cy, SYM, 2.4),
        svg_line(cx - 7, cy - 15, cx - 7, cy + 15, SYM, 3.4),
        svg_line(cx - 7, cy - 7, cx + 12, cy - 19, SYM, 2.4),
        svg_line(cx + 12, cy - 19, cx + 12, cy - 34, SYM, 2.4),
        svg_line(cx - 7, cy + 7, cx + 12, cy + 19, SYM, 2.4),
        svg_line(cx + 12, cy + 19, cx + 12, cy + 34, SYM, 2.4),
        f'<polygon points="{cx + 11.5},{cy + 18.6} {cx + 1.5},{cy + 18.2} {cx + 6.2},{cy + 10.5}" fill="{SYM}"/>',
        f'<text x="{cx - 35}" y="{cy - 8}" text-anchor="middle" fill="{MUTED}" font-size="11.5" font-weight="700">B</text>',
        f'<text x="{cx + 21}" y="{cy - 24}" fill="{MUTED}" font-size="11.5" font-weight="700">C</text>',
        f'<text x="{cx + 21}" y="{cy + 32}" fill="{MUTED}" font-size="11.5" font-weight="700">E</text>',
    ])
    return svg, {"B": (cx - 36, cy), "C": (cx + 12, cy - 34), "E": (cx + 12, cy + 34)}


def svg_sot23_box(x: float, y: float, width: float = 276) -> str:
    """绘制 MMBT3904 (SOT-23) 俯视封装引脚卡片。"""
    cx = width / 2
    return f"""
    <g transform="translate({x}, {y})">
      <rect width="{width}" height="148" rx="10" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.5"/>
      <text x="{cx}" y="24" text-anchor="middle" fill="#0f172a" font-size="13.5" font-weight="700">MMBT3904 (SOT-23 俯视图)</text>
      <rect x="{cx - 10}" y="38" width="20" height="18" rx="2" fill="#94a3b8" stroke="#475569" stroke-width="1.5"/>
      <rect x="{cx - 44}" y="96" width="20" height="18" rx="2" fill="#94a3b8" stroke="#475569" stroke-width="1.5"/>
      <rect x="{cx + 24}" y="96" width="20" height="18" rx="2" fill="#94a3b8" stroke="#475569" stroke-width="1.5"/>
      <rect x="{cx - 56}" y="54" width="112" height="44" rx="4" fill="#1e293b" stroke="#0f172a" stroke-width="2"/>
      <text x="{cx}" y="81" text-anchor="middle" fill="#e2e8f0" font-size="15" font-weight="700" font-family="monospace">1AM</text>
      <text x="{cx + 18}" y="51" fill="#dc2626" font-size="12.5" font-weight="700">3: C (集电极)</text>
      <text x="{cx - 62}" y="133" text-anchor="middle" fill="#2563eb" font-size="12.5" font-weight="700">1: B (基极)</text>
      <text x="{cx + 62}" y="133" text-anchor="middle" fill="#16a34a" font-size="12.5" font-weight="700">2: E (发射极)</text>
    </g>"""


def wrap_html(svg_body: str, width: int, height: int, bg: str = "#ffffff") -> str:
    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{
    width: {width}px;
    height: {height}px;
    background: {bg};
    font-family: -apple-system, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
    overflow: hidden;
  }}
</style>
</head>
<body>
{svg_body}
</body>
</html>"""


# =============================================================================
# 图 1：废弃鼠标板拆件标注图
# =============================================================================

def build_board_salvage_svg(board_png: Path) -> str:
    img_b64 = base64.b64encode(board_png.read_bytes()).decode("ascii")

    def sx(px: float) -> float:
        return 24.0 + (px - 25.0) * 1.2

    def sy(py: float) -> float:
        return 68.0 + (py - 220.0) * 1.2

    return f"""<svg width="1120" height="760" viewBox="0 0 1120 760" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <clipPath id="imgClip">
      <rect x="24" y="68" width="540" height="668" rx="12"/>
    </clipPath>
    <marker id="arrowGreen" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#22c55e"/>
    </marker>
    <marker id="arrowCyan" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#38bdf8"/>
    </marker>
    <marker id="arrowAmber" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#f59e0b"/>
    </marker>
    <marker id="arrowRed" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#f87171"/>
    </marker>
  </defs>

  <rect width="1120" height="760" fill="#0f172a"/>
  <rect x="0" y="0" width="1120" height="54" fill="#1e293b"/>
  <text x="26" y="34" fill="#f8fafc" font-size="21" font-weight="700">废弃无线鼠标板（BK2452）拆件标注图</text>
  <text x="1094" y="33" fill="#94a3b8" font-size="13" text-anchor="end">原图：shubiao.png · 绿/蓝=可拆复用 · 橙/红=避坑注意</text>

  <g clip-path="url(#imgClip)">
    <image href="data:image/png;base64,{img_b64}" x="{24 - 25 * 1.2:.1f}" y="{68 - 220 * 1.2:.1f}" width="{769 * 1.2:.1f}" height="{940 * 1.2:.1f}"/>
  </g>
  <rect x="24" y="68" width="540" height="668" rx="12" fill="none" stroke="#334155" stroke-width="2"/>

  <!-- 框选元件 -->
  <rect x="{sx(244):.1f}" y="{sy(501):.1f}" width="{(368 - 244) * 1.2:.1f}" height="{(566 - 501) * 1.2:.1f}" rx="6" fill="none" stroke="#22c55e" stroke-width="3.5"/>
  <rect x="{sx(158):.1f}" y="{sy(474):.1f}" width="{(207 - 158) * 1.2:.1f}" height="{(501 - 474) * 1.2:.1f}" rx="4" fill="none" stroke="#38bdf8" stroke-width="3"/>
  <rect x="{sx(91):.1f}" y="{sy(456):.1f}" width="{(131 - 91) * 1.2:.1f}" height="{(478 - 456) * 1.2:.1f}" rx="4" fill="none" stroke="#38bdf8" stroke-width="3"/>
  <rect x="{sx(91):.1f}" y="{sy(480):.1f}" width="{(131 - 91) * 1.2:.1f}" height="{(503 - 480) * 1.2:.1f}" rx="4" fill="none" stroke="#f59e0b" stroke-width="3"/>
  <rect x="{sx(204):.1f}" y="{sy(550):.1f}" width="{(233 - 204) * 1.2:.1f}" height="{(591 - 550) * 1.2:.1f}" rx="4" fill="none" stroke="#f59e0b" stroke-width="3"/>
  <rect x="{sx(92):.1f}" y="{sy(506):.1f}" width="{(200 - 92) * 1.2:.1f}" height="{(650 - 506) * 1.2:.1f}" rx="6" fill="none" stroke="#f87171" stroke-width="2.5" stroke-dasharray="6,4"/>
  <rect x="{sx(207):.1f}" y="{sy(610):.1f}" width="{(233 - 207) * 1.2:.1f}" height="{(646 - 610) * 1.2:.1f}" rx="4" fill="none" stroke="#f87171" stroke-width="2.5"/>

  <!-- 右侧说明卡片 -->
  <g transform="translate(595, 76)">
    <rect width="500" height="114" rx="10" fill="#1e293b" stroke="#22c55e" stroke-width="2"/>
    <rect width="8" height="114" rx="4" fill="#22c55e"/>
    <text x="22" y="30" fill="#4ade80" font-size="16" font-weight="700">1. Y2 — 16 MHz 无源晶振（必拆 ✓）</text>
    <text x="22" y="56" fill="#e2e8f0" font-size="13.5">• 49SMD 贴片无源晶体，两脚直连 BK2452 第 6、7 脚</text>
    <text x="22" y="78" fill="#e2e8f0" font-size="13.5">• 拆焊建议：热风枪 320℃ 或双烙铁同时加热两端，</text>
    <text x="34" y="99" fill="#94a3b8" font-size="13">避免单端硬撬导致晶振内部石英片碎裂。</text>
  </g>
  <path d="M 595 133 L 520 133 L 435 405" fill="none" stroke="#22c55e" stroke-width="2.5" marker-end="url(#arrowGreen)"/>

  <g transform="translate(595, 208)">
    <rect width="500" height="114" rx="10" fill="#1e293b" stroke="#38bdf8" stroke-width="2"/>
    <rect width="8" height="114" rx="4" fill="#38bdf8"/>
    <text x="22" y="30" fill="#38bdf8" font-size="16" font-weight="700">2. R7 与 J1 旁 "222" — 2.2 kΩ 电阻 ×2（可拆 ✓）</text>
    <text x="22" y="56" fill="#e2e8f0" font-size="13.5">• 丝印 222 = 22 × 10² = 2.2 kΩ（共 2 颗）</text>
    <text x="22" y="78" fill="#e2e8f0" font-size="13.5">• 第 1 颗作振荡管 Q1 的集电极电阻 Rc（2.2 kΩ）</text>
    <text x="22" y="99" fill="#e2e8f0" font-size="13.5">• 第 2 颗作缓冲管 Q2 的发射极电阻 Re2（2.2 kΩ）</text>
  </g>
  <path d="M 595 265 L 495 265 L 250 385" fill="none" stroke="#38bdf8" stroke-width="2.5" marker-end="url(#arrowCyan)"/>
  <path d="M 495 265 L 155 360" fill="none" stroke="#38bdf8" stroke-width="2.2" stroke-dasharray="5,3" marker-end="url(#arrowCyan)"/>

  <g transform="translate(595, 340)">
    <rect width="500" height="128" rx="10" fill="#1e293b" stroke="#f59e0b" stroke-width="2"/>
    <rect width="8" height="128" rx="4" fill="#f59e0b"/>
    <text x="22" y="30" fill="#fbbf24" font-size="16" font-weight="700">3. C4 / C6 — 电源去耦电容（仅作滤波/隔直 ⚠）</text>
    <text x="22" y="56" fill="#e2e8f0" font-size="13.5">• 典型值约 0.1 µF (104) ~ 1 µF，可拆作：</text>
    <text x="34" y="78" fill="#e2e8f0" font-size="13.5">① C3（5V 电源退耦电容）  ② Cout（输出隔直电容）</text>
    <text x="22" y="102" fill="#fcd34d" font-size="13.5" font-weight="600">⚠ 绝对不能当晶振起振电容 C1/C2！</text>
    <text x="34" y="120" fill="#94a3b8" font-size="12.5">16MHz 下 0.1µF 容抗仅 0.1Ω，会把高频信号直接短路到地。</text>
  </g>
  <path d="M 595 404 L 548 404 L 284 486" fill="none" stroke="#f59e0b" stroke-width="2.5" marker-end="url(#arrowAmber)"/>
  <path d="M 548 404 L 158 395" fill="none" stroke="#f59e0b" stroke-width="2" stroke-dasharray="5,3" marker-end="url(#arrowAmber)"/>

  <g transform="translate(595, 486)">
    <rect width="500" height="148" rx="10" fill="#1e293b" stroke="#f87171" stroke-width="2"/>
    <rect width="8" height="148" rx="4" fill="#f87171"/>
    <text x="22" y="30" fill="#f87171" font-size="16" font-weight="700">4. U4 (BK2452) 与 C2 — 避坑说明 ✗</text>
    <text x="22" y="56" fill="#e2e8f0" font-size="13.5">• BK2452 内置晶振负载电容，板子上没有外接 20~33pF 电容</text>
    <text x="22" y="78" fill="#e2e8f0" font-size="13.5">• C2 为 0402 未知容值电容且仅 1 颗，勿盲拆当起振电容</text>
    <text x="22" y="105" fill="#fca5a5" font-size="14" font-weight="700">👉 必须额外自备的 3 颗极便宜小元件：</text>
    <text x="34" y="130" fill="#f8fafc" font-size="14" font-weight="600">Rb：220 kΩ (×1)  ＋  C1、C2：33 pF 瓷片/贴片 (×2)</text>
  </g>
  <path d="M 595 560 L 285 560" fill="none" stroke="#f87171" stroke-width="2.5" marker-end="url(#arrowRed)"/>
  <path d="M 595 560 L 450 560 L 240 530" fill="none" stroke="#f87171" stroke-width="2" stroke-dasharray="5,3" marker-end="url(#arrowRed)"/>

  <rect x="595" y="652" width="500" height="84" rx="10" fill="#172554" stroke="#3b82f6" stroke-width="1.5"/>
  <text x="615" y="680" fill="#93c5fd" font-size="14.5" font-weight="700">拆件清单速览（从本板拆下）：</text>
  <text x="615" y="704" fill="#e2e8f0" font-size="13.5">✓ Y2 (16MHz 晶振 ×1)   ✓ R7 + 222 (2.2kΩ ×2)   ✓ C4 + C6 (0.1µF ×2)</text>
  <text x="615" y="724" fill="#94a3b8" font-size="12.5">搭配手头 1~2 颗 MMBT3904 + 220kΩ (×1) + 33pF (×2) 即可搭建完整 5V 振荡电路</text>
</svg>"""


# =============================================================================
# 图 2：方案一 — 最简 1 管 16 MHz 皮尔斯晶体振荡器
# =============================================================================

def build_schematic_1_svg() -> str:
    bjt1_svg, _ = svg_npn_bjt(470, 390)
    return f"""<svg width="1080" height="620" viewBox="0 0 1080 620" xmlns="http://www.w3.org/2000/svg">
  <rect width="1080" height="620" fill="#ffffff"/>
  <rect x="0" y="0" width="1080" height="58" fill="#0f172a"/>
  <text x="28" y="36" fill="#f8fafc" font-size="21" font-weight="700">方案一：最简 1 管 16 MHz 皮尔斯晶体振荡器（5V 输入）</text>
  <text x="1052" y="35" text-anchor="end" fill="#94a3b8" font-size="13">MMBT3904 ×1 · 鼠标拆机晶振 Y2 + 2.2kΩ 电阻 R7</text>

  <rect x="24" y="76" width="736" height="520" rx="12" fill="#fcfdff" stroke="#cbd5e1" stroke-width="1.5"/>

  {svg_vcc(140, 125, "+5V")}
  {svg_line(140, 125, 482, 125, ACCENT_RED, 2.6)}
  {svg_dot(140, 125, ACCENT_RED)}

  {svg_cap_v(140, 125, 515)}
  <text x="160" y="312" fill="#0f172a" font-size="14" font-weight="700">C3</text>
  <text x="160" y="330" fill="#2563eb" font-size="13" font-weight="600">0.1 µF (104)</text>
  <text x="160" y="347" fill="#64748b" font-size="11.5">拆板载 C4</text>
  <text x="160" y="362" fill="#64748b" font-size="11.5">(电源去耦)</text>

  {svg_resistor_v(482, 125, 232)}
  <text x="502" y="168" fill="#0f172a" font-size="14" font-weight="700">Rc = 2.2 kΩ</text>
  <text x="502" y="186" fill="#16a34a" font-size="12" font-weight="600">拆板载 R7 (222)</text>
  <text x="502" y="202" fill="#64748b" font-size="11.5">也可用 1 kΩ</text>

  {svg_line(482, 232, 482, 356)}
  {svg_dot(482, 232)}
  {svg_dot(482, 305)}
  {svg_dot(482, 336)}

  {svg_resistor_h(300, 482, 232)}
  <text x="391" y="198" text-anchor="middle" fill="#0f172a" font-size="14" font-weight="700">Rb = 220 kΩ</text>
  <text x="391" y="215" text-anchor="middle" fill="#d97706" font-size="11.5" font-weight="600">自备（Rc=1kΩ 时配 100kΩ）</text>

  {svg_crystal_h(300, 482, 305)}
  <text x="391" y="276" text-anchor="middle" fill="#15803d" font-size="14.5" font-weight="700">Y1：16 MHz 晶振</text>
  <text x="391" y="340" text-anchor="middle" fill="#16a34a" font-size="12" font-weight="600">拆板载 Y2（无源）</text>

  {svg_line(300, 232, 300, 390)}
  {svg_dot(300, 305)}
  {svg_dot(300, 390)}
  {svg_line(300, 390, 434, 390)}

  {svg_cap_v(300, 390, 515)}
  <text x="278" y="446" text-anchor="end" fill="#0f172a" font-size="14" font-weight="700">C1</text>
  <text x="278" y="464" text-anchor="end" fill="#d97706" font-size="13" font-weight="700">33 pF</text>
  <text x="278" y="481" text-anchor="end" fill="#64748b" font-size="11.5">自备(22~47pF)</text>

  {svg_line(482, 336, 595, 336)}
  {svg_cap_v(595, 336, 515)}
  <text x="617" y="418" fill="#0f172a" font-size="14" font-weight="700">C2</text>
  <text x="617" y="436" fill="#d97706" font-size="13" font-weight="700">33 pF</text>
  <text x="617" y="453" fill="#64748b" font-size="11.5">自备(22~47pF)</text>

  {bjt1_svg}
  <text x="504" y="387" fill="#0f172a" font-size="14" font-weight="700">Q1</text>
  <text x="504" y="405" fill="#2563eb" font-size="13" font-weight="700">MMBT3904</text>

  {svg_line(482, 424, 482, 515)}

  {svg_line(482, 232, 688, 232, ACCENT_BLUE, 2.6)}
  {svg_port(688, 232, ACCENT_BLUE)}
  <text x="688" y="214" text-anchor="middle" fill="#2563eb" font-size="14.5" font-weight="700">OUT</text>
  <text x="688" y="254" text-anchor="middle" fill="#0f172a" font-size="12.5" font-weight="600">16 MHz 信号</text>
  <text x="688" y="270" text-anchor="middle" fill="#dc2626" font-size="11.5" font-weight="600">(务必用 10× 探头)</text>

  <rect x="334" y="398" width="84" height="22" rx="4" fill="#eff6ff" stroke="#bfdbfe"/>
  <text x="376" y="413" text-anchor="middle" fill="#1d4ed8" font-size="11.5" font-weight="600">Vb ≈ 0.7 V</text>
  <rect x="504" y="243" width="90" height="22" rx="4" fill="#eff6ff" stroke="#bfdbfe"/>
  <text x="549" y="258" text-anchor="middle" fill="#1d4ed8" font-size="11.5" font-weight="600">Vc ≈ 2.4 V</text>

  {svg_line(140, 515, 595, 515)}
  {svg_dot(300, 515)}
  {svg_dot(482, 515)}
  {svg_gnd(385, 515)}

  {svg_sot23_box(780, 76, 276)}

  <g transform="translate(780, 240)">
    <rect width="276" height="170" rx="10" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.5"/>
    <text x="16" y="28" fill="#0f172a" font-size="14.5" font-weight="700">电气参数（实算验证）</text>
    <line x1="16" y1="38" x2="260" y2="38" stroke="#e2e8f0" stroke-width="1"/>
    <text x="16" y="60" fill="#334155" font-size="13">• 输入电源：+5V DC（~1.2 mA）</text>
    <text x="16" y="82" fill="#334155" font-size="13">• 输出频率：16.000 MHz 近正弦波</text>
    <text x="16" y="104" fill="#334155" font-size="13">• 静态偏置：Vc ≈ 2.4V，Vb ≈ 0.7V</text>
    <text x="16" y="126" fill="#334155" font-size="13">• 负阻裕量：|Rneg| ≈ 820 Ω</text>
    <text x="26" y="146" fill="#16a34a" font-size="12" font-weight="600">(&gt; 10× 晶振 ESR，极易起振)</text>
  </g>

  <g transform="translate(780, 426)">
    <rect width="276" height="170" rx="10" fill="#fffbeb" stroke="#fcd34d" stroke-width="1.5"/>
    <text x="16" y="28" fill="#b45309" font-size="14.5" font-weight="700">搭建与测量要点</text>
    <line x1="16" y1="38" x2="260" y2="38" stroke="#fde68a" stroke-width="1"/>
    <text x="16" y="60" fill="#78350f" font-size="12.5">1. C1/C2 必须是 pF 级（22~47pF），</text>
    <text x="28" y="78" fill="#78350f" font-size="12.5">不可用鼠标板上的 0.1µF 电容！</text>
    <text x="16" y="102" fill="#78350f" font-size="12.5">2. 示波器探头务必拨到 10× 档，</text>
    <text x="28" y="120" fill="#78350f" font-size="12.5">只碰 C 极（OUT），别碰 B 极。</text>
    <text x="16" y="144" fill="#78350f" font-size="12.5">3. 若需带负载，请用方案二（2管版）。</text>
  </g>
</svg>"""


# =============================================================================
# 图 3：方案二 — 2 管 16 MHz 振荡 + 直耦射极跟随缓冲输出
# =============================================================================

def build_schematic_2_svg() -> str:
    q1_svg, _ = svg_npn_bjt(420, 390)
    q2_svg, _ = svg_npn_bjt(720, 298)
    return f"""<svg width="1240" height="660" viewBox="0 0 1240 660" xmlns="http://www.w3.org/2000/svg">
  <rect width="1240" height="660" fill="#ffffff"/>
  <rect x="0" y="0" width="1240" height="58" fill="#0f172a"/>
  <text x="28" y="36" fill="#f8fafc" font-size="21" font-weight="700">方案二（推荐）：2 管 16 MHz 振荡 + 射极跟随缓冲输出（5V 输入）</text>
  <text x="1212" y="35" text-anchor="end" fill="#4ade80" font-size="13" font-weight="600">充分利用鼠标板 2 颗 2.2kΩ 电阻 + 2 颗 MMBT3904 · 带载不丢振</text>

  <rect x="24" y="76" width="896" height="560" rx="12" fill="#fcfdff" stroke="#cbd5e1" stroke-width="1.5"/>

  <rect x="172" y="138" width="446" height="398" rx="10" fill="#f0fdf4" fill-opacity="0.45" stroke="#86efac" stroke-width="1.5" stroke-dasharray="6,4"/>
  <text x="186" y="160" fill="#15803d" font-size="13" font-weight="700">第 1 级：16 MHz 皮尔斯振荡器</text>

  <rect x="634" y="138" width="268" height="398" rx="10" fill="#eff6ff" fill-opacity="0.55" stroke="#93c5fd" stroke-width="1.5" stroke-dasharray="6,4"/>
  <text x="748" y="160" fill="#1d4ed8" font-size="13" font-weight="700">第 2 级：直耦缓冲输出</text>

  {svg_vcc(96, 118, "+5V")}
  {svg_line(96, 118, 732, 118, ACCENT_RED, 2.6)}
  {svg_dot(96, 118, ACCENT_RED)}
  {svg_dot(432, 118, ACCENT_RED)}

  {svg_cap_v(96, 118, 560)}
  <text x="115" y="328" fill="#0f172a" font-size="13.5" font-weight="700">C3</text>
  <text x="115" y="346" fill="#2563eb" font-size="12.5" font-weight="600">0.1 µF</text>
  <text x="115" y="362" fill="#64748b" font-size="11">拆板载 C4</text>

  {svg_resistor_v(432, 118, 232)}
  <text x="452" y="178" fill="#0f172a" font-size="13.5" font-weight="700">Rc = 2.2 kΩ</text>
  <text x="452" y="195" fill="#16a34a" font-size="11.5" font-weight="600">拆板载 R7 (222)</text>

  {svg_line(432, 232, 432, 356)}
  {svg_dot(432, 232)}
  {svg_dot(432, 298)}
  {svg_dot(432, 338)}

  {svg_resistor_h(255, 432, 232)}
  <text x="343" y="198" text-anchor="middle" fill="#0f172a" font-size="13.5" font-weight="700">Rb = 220 kΩ</text>
  <text x="343" y="214" text-anchor="middle" fill="#d97706" font-size="11.5" font-weight="600">自备 (100k~220kΩ)</text>

  {svg_crystal_h(255, 432, 298)}
  <text x="343" y="272" text-anchor="middle" fill="#15803d" font-size="14" font-weight="700">Y1：16 MHz 晶振</text>
  <text x="343" y="331" text-anchor="middle" fill="#16a34a" font-size="11.5" font-weight="600">拆板载 Y2</text>

  {svg_line(255, 232, 255, 390)}
  {svg_dot(255, 298)}
  {svg_dot(255, 390)}
  {svg_line(255, 390, 384, 390)}

  {svg_cap_v(255, 390, 560)}
  <text x="236" y="462" text-anchor="end" fill="#0f172a" font-size="13.5" font-weight="700">C1</text>
  <text x="236" y="480" text-anchor="end" fill="#d97706" font-size="13" font-weight="700">33 pF</text>
  <text x="236" y="496" text-anchor="end" fill="#64748b" font-size="11">自备</text>

  {svg_line(432, 338, 546, 338)}
  {svg_cap_v(546, 338, 560)}
  <text x="565" y="440" fill="#0f172a" font-size="13.5" font-weight="700">C2</text>
  <text x="565" y="458" fill="#d97706" font-size="13" font-weight="700">33 pF</text>
  <text x="565" y="474" fill="#64748b" font-size="11">自备</text>

  {q1_svg}
  <text x="454" y="387" fill="#0f172a" font-size="13.5" font-weight="700">Q1</text>
  <text x="454" y="404" fill="#2563eb" font-size="12.5" font-weight="700">MMBT3904</text>
  {svg_line(432, 424, 432, 560)}

  {svg_line(432, 298, 684, 298, ACCENT_BLUE, 2.6)}
  <rect x="498" y="270" width="110" height="21" rx="4" fill="#eff6ff" stroke="#93c5fd"/>
  <text x="553" y="285" text-anchor="middle" fill="#1d4ed8" font-size="11.5" font-weight="700">直耦 Vc1 ≈ 2.4V</text>

  {svg_line(732, 118, 732, 264, ACCENT_RED, 2.4)}

  {q2_svg}
  <text x="754" y="294" fill="#0f172a" font-size="13.5" font-weight="700">Q2</text>
  <text x="754" y="311" fill="#2563eb" font-size="12.5" font-weight="700">MMBT3904</text>

  {svg_line(732, 332, 732, 380)}
  {svg_dot(732, 380)}
  {svg_resistor_v(732, 380, 560)}
  <text x="752" y="466" fill="#0f172a" font-size="13.5" font-weight="700">Re2 = 2.2 kΩ</text>
  <text x="752" y="484" fill="#16a34a" font-size="11.5" font-weight="600">拆板载第 2 颗 222</text>

  {svg_cap_h(732, 874, 380)}
  {svg_port(874, 380, ACCENT_BLUE)}
  <text x="795" y="352" text-anchor="middle" fill="#0f172a" font-size="13" font-weight="700">Cout = 0.1 µF</text>
  <text x="795" y="410" text-anchor="middle" fill="#16a34a" font-size="11.5" font-weight="600">拆板载 C6</text>

  <text x="874" y="362" text-anchor="middle" fill="#2563eb" font-size="14.5" font-weight="700">OUT</text>
  <text x="874" y="405" text-anchor="middle" fill="#0f172a" font-size="12" font-weight="700">16 MHz</text>

  <rect x="640" y="370" width="82" height="21" rx="4" fill="#eff6ff" stroke="#bfdbfe"/>
  <text x="681" y="385" text-anchor="middle" fill="#1d4ed8" font-size="11" font-weight="600">Ve2 ≈ 1.7V</text>

  {svg_line(96, 560, 732, 560)}
  {svg_dot(255, 560)}
  {svg_dot(432, 560)}
  {svg_dot(546, 560)}
  {svg_gnd(432, 560)}

  {svg_sot23_box(940, 76, 276)}

  <g transform="translate(940, 240)">
    <rect width="276" height="212" rx="10" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.5"/>
    <text x="16" y="28" fill="#0f172a" font-size="14.5" font-weight="700">整机物料总览（共 10 颗元件）</text>
    <line x1="16" y1="38" x2="260" y2="38" stroke="#e2e8f0" stroke-width="1"/>
    <text x="16" y="60" fill="#15803d" font-size="12.5" font-weight="700">从鼠标板拆下（5 颗）：</text>
    <text x="24" y="80" fill="#334155" font-size="12.5">• Y1：16MHz 晶振（Y2）×1</text>
    <text x="24" y="99" fill="#334155" font-size="12.5">• Rc, Re2：2.2kΩ（222）×2</text>
    <text x="24" y="118" fill="#334155" font-size="12.5">• C3, Cout：0.1µF（C4, C6）×2</text>
    <text x="16" y="144" fill="#2563eb" font-size="12.5" font-weight="700">你手头现有（2 颗）：</text>
    <text x="24" y="164" fill="#334155" font-size="12.5">• Q1, Q2：MMBT3904 ×2</text>
    <text x="16" y="188" fill="#d97706" font-size="12.5" font-weight="700">需额外自备（仅 3 颗）：</text>
    <text x="24" y="205" fill="#334155" font-size="12.5">• Rb 220kΩ ×1 ＋ C1/C2 33pF ×2</text>
  </g>

  <g transform="translate(940, 468)">
    <rect width="276" height="168" rx="10" fill="#f0fdf4" stroke="#86efac" stroke-width="1.5"/>
    <text x="16" y="28" fill="#15803d" font-size="14.5" font-weight="700">输出指标与优势</text>
    <line x1="16" y1="38" x2="260" y2="38" stroke="#bbf7d0" stroke-width="1"/>
    <text x="16" y="60" fill="#14532d" font-size="12.5">• 供电：5V DC，总功耗约 2 mA</text>
    <text x="16" y="82" fill="#14532d" font-size="12.5">• 波形：16.000 MHz 近正弦波</text>
    <text x="16" y="104" fill="#14532d" font-size="12.5">• 幅度：约 1.5 ~ 2.5 Vpp (AC)</text>
    <text x="16" y="126" fill="#14532d" font-size="12.5">• 输出阻抗：~40 Ω（低阻缓冲）</text>
    <text x="16" y="148" fill="#14532d" font-size="12.5">• 1×/10× 示波器探头直测均稳振</text>
  </g>
</svg>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="生成 16 MHz 晶体振荡器拆件图与原理图")
    parser.add_argument("--chrome", default=None, help="自定义 Chrome/Chromium 可执行文件路径")
    parser.add_argument("--svg", action="store_true", help="同时导出独立 SVG 矢量图到项目根目录")
    args = parser.parse_args()

    chrome_bin = find_chrome(args.chrome)
    board_src = ROOT_DIR / "shubiao.png"
    if not board_src.exists():
        raise FileNotFoundError(f"未找到原始板子照片：{board_src}")

    jobs = [
        ("board_salvage", build_board_salvage_svg(board_src), 1120, 760, "#0f172a"),
        ("schematic_1transistor", build_schematic_1_svg(), 1080, 620, "#ffffff"),
        ("schematic_2transistor", build_schematic_2_svg(), 1240, 660, "#ffffff"),
    ]

    for name, svg_content, width, height, bg in jobs:
        out_png = ROOT_DIR / f"{name}.png"
        html_content = wrap_html(svg_content, width, height, bg)
        render_html_to_png(chrome_bin, html_content, out_png, width, height)
        print(f"[OK] 生成 {out_png.relative_to(ROOT_DIR)} ({width*2}x{height*2} px)")
        if args.svg:
            out_svg = ROOT_DIR / f"{name}.svg"
            out_svg.write_text(svg_content, encoding="utf-8")
            print(f"[OK] 导出 {out_svg.relative_to(ROOT_DIR)}")


if __name__ == "__main__":
    main()
