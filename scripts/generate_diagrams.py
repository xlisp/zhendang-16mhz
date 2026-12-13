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


# =============================================================================
# 图 4：50x70mm 万能板（2.54mm 间距）实物摆放 + 背面镜像焊锡连线图
# =============================================================================

def build_perfboard_layout_svg() -> str:
    cols = 15  # C1 .. C15
    rows = 8   # R1 .. R8

    def render_board_grid(ox: float, oy: float, pitch: float, mirror: bool = False) -> tuple[str, object]:
        """绘制逼真的绿色双面喷锡万能板底板与坐标标注。"""
        bw = (cols + 1) * pitch
        bh = (rows + 1) * pitch
        parts = [
            f'<rect x="{ox}" y="{oy}" width="{bw}" height="{bh}" rx="10" fill="#166534" stroke="#14532d" stroke-width="2.5"/>',
            f'<rect x="{ox + 5}" y="{oy + 5}" width="{bw - 10}" height="{bh - 10}" rx="7" fill="none" stroke="#22c55e" stroke-opacity="0.28" stroke-width="1"/>',
        ]

        def pt(c: int, r: int) -> tuple[float, float]:
            eff_c = (cols + 1 - c) if mirror else c
            return ox + eff_c * pitch, oy + r * pitch

        # 列号 C1..C15
        for c in range(1, cols + 1):
            px, _ = pt(c, 1)
            parts.append(
                f'<text x="{px:.1f}" y="{oy + 14:.1f}" text-anchor="middle" fill="#bbf7d0" '
                f'font-size="10.5" font-weight="700" font-family="monospace">C{c}</text>'
            )
        # 行号 R1..R8
        for r in range(1, rows + 1):
            _, py = pt(1, r)
            parts.append(
                f'<text x="{ox + 15:.1f}" y="{py + 4:.1f}" text-anchor="middle" fill="#bbf7d0" '
                f'font-size="10.5" font-weight="700" font-family="monospace">R{r}</text>'
            )
        # 独立喷锡圆焊盘
        pad_r = pitch * 0.34
        hole_r = pitch * 0.15
        for r in range(1, rows + 1):
            for c in range(1, cols + 1):
                px, py = pt(c, r)
                parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{pad_r:.1f}" fill="#cbd5e1" stroke="#94a3b8" stroke-width="1"/>')
                parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{hole_r:.1f}" fill="#0f172a"/>')
        return "\n".join(parts), pt

    # 所有焊锡连线定义（与 analyze_oscillator / 网表严格一致）
    nets = [
        ("+5V", "#ef4444", [((c, 2), (c + 1, 2)) for c in range(2, 11)] + [((11, 2), (11, 3))]),
        ("GND", "#e2e8f0", [((c, 7), (c + 1, 7)) for c in range(2, 14)]
         + [((3, r), (3, r + 1)) for r in range(3, 7)]
         + [((9, 6), (9, 7)), ((12, 6), (12, 7))]),
        ("Node B", "#fb923c", [((4, r), (4, r + 1)) for r in range(3, 6)]
         + [((c, 6), (c + 1, 6)) for c in range(4, 8)]),
        ("Node C", "#38bdf8", [((8, 3), (8, 4)), ((8, 4), (8, 5)),
         ((8, 4), (9, 4)), ((9, 4), (10, 4)), ((10, 4), (11, 4)), ((10, 4), (10, 5))]),
        ("Node E2", "#4ade80", [((12, 4), (12, 5))]),
        ("OUT", "#c084fc", [((13, 5), (14, 5))]),
    ]

    # ---------- 上半区：正面元件摆放图（Top View） ----------
    pitch_top = 48.0
    top_ox, top_oy = 28.0, 92.0
    top_grid_svg, tpt = render_board_grid(top_ox, top_oy, pitch_top, mirror=False)

    # 半透明底层走线预览（帮助理解连接关系）
    top_preview = []
    for _, color, segs in nets:
        for p1, p2 in segs:
            x1, y1 = tpt(*p1)
            x2, y2 = tpt(*p2)
            top_preview.append(
                f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                f'stroke="{color}" stroke-width="6" stroke-opacity="0.32" stroke-linecap="round"/>'
            )

    def draw_0603(p1: tuple[int, int], p2: tuple[int, int], body_fill: str, label: str, sub: str, label_dx: float = 0, label_dy: float = 0) -> str:
        x1, y1 = tpt(*p1)
        x2, y2 = tpt(*p2)
        xm, ym = (x1 + x2) / 2, (y1 + y2) / 2
        horiz = abs(x2 - x1) > abs(y2 - y1)
        if horiz:
            bw, bh = 30, 16
            cap1 = f'<rect x="{xm - bw/2}" y="{ym - bh/2}" width="6" height="{bh}" rx="1.5" fill="#e2e8f0"/>'
            cap2 = f'<rect x="{xm + bw/2 - 6}" y="{ym - bh/2}" width="6" height="{bh}" rx="1.5" fill="#e2e8f0"/>'
        else:
            bw, bh = 16, 30
            cap1 = f'<rect x="{xm - bw/2}" y="{ym - bh/2}" width="{bw}" height="6" rx="1.5" fill="#e2e8f0"/>'
            cap2 = f'<rect x="{xm - bw/2}" y="{ym + bh/2 - 6}" width="{bw}" height="6" rx="1.5" fill="#e2e8f0"/>'
        return "\n".join([
            f'<rect x="{xm - bw/2}" y="{ym - bh/2}" width="{bw}" height="{bh}" rx="2.5" fill="{body_fill}" stroke="#0f172a" stroke-width="1.5"/>',
            cap1, cap2,
            f'<text x="{xm + label_dx:.1f}" y="{ym + label_dy:.1f}" text-anchor="middle" fill="#ffffff" font-size="11.5" font-weight="700" stroke="#0f172a" stroke-width="2.6" paint-order="stroke">{label}</text>',
            f'<text x="{xm + label_dx:.1f}" y="{ym + label_dy + 13:.1f}" text-anchor="middle" fill="#fde047" font-size="10" font-weight="700" stroke="#0f172a" stroke-width="2.4" paint-order="stroke">{sub}</text>',
        ])

    def draw_sot23_on_board(c_pad: tuple[int, int], b_pad: tuple[int, int], e_pad: tuple[int, int], keepout: tuple[int, int], name: str) -> str:
        cx_p, cy_p = tpt(*c_pad)
        bx_p, by_p = tpt(*b_pad)
        ex_p, ey_p = tpt(*e_pad)
        kx_p, ky_p = tpt(*keepout)
        # SOT-23 中心放在三孔偏右微调位置，脚正好压住三焊盘
        ox_s = bx_p + pitch_top * 0.34
        oy_s = cy_p + pitch_top * 0.52
        return "\n".join([
            # 空焊盘禁止连线标记
            f'<circle cx="{kx_p:.1f}" cy="{ky_p:.1f}" r="11" fill="none" stroke="#f87171" stroke-width="1.6" stroke-dasharray="3,2"/>',
            f'<text x="{kx_p:.1f}" y="{ky_p + 4:.1f}" text-anchor="middle" fill="#fca5a5" font-size="10" font-weight="700">空</text>',
            # 3 个金属引脚
            f'<rect x="{ox_s - 4:.1f}" y="{oy_s - 25:.1f}" width="8" height="10" rx="1" fill="#e2e8f0" stroke="#475569" stroke-width="1"/>',
            f'<rect x="{ox_s - 20:.1f}" y="{oy_s + 14:.1f}" width="8" height="10" rx="1" fill="#e2e8f0" stroke="#475569" stroke-width="1"/>',
            f'<rect x="{ox_s + 12:.1f}" y="{oy_s + 14:.1f}" width="8" height="10" rx="1" fill="#e2e8f0" stroke="#475569" stroke-width="1"/>',
            # 黑色 SOT-23 本体
            f'<rect x="{ox_s - 24:.1f}" y="{oy_s - 15:.1f}" width="48" height="30" rx="3" fill="#0f172a" stroke="#94a3b8" stroke-width="1.5"/>',
            f'<text x="{ox_s:.1f}" y="{oy_s + 4:.1f}" text-anchor="middle" fill="#f8fafc" font-size="11" font-weight="700">{name}</text>',
            # C/B/E 标注
            f'<text x="{cx_p - 18:.1f}" y="{cy_p + 4:.1f}" text-anchor="end" fill="#fca5a5" font-size="10.5" font-weight="700" stroke="#0f172a" stroke-width="2.5" paint-order="stroke">C</text>',
            f'<text x="{bx_p - 18:.1f}" y="{by_p + 4:.1f}" text-anchor="end" fill="#93c5fd" font-size="10.5" font-weight="700" stroke="#0f172a" stroke-width="2.5" paint-order="stroke">B</text>',
            f'<text x="{ex_p + 18:.1f}" y="{ey_p + 4:.1f}" text-anchor="start" fill="#86efac" font-size="10.5" font-weight="700" stroke="#0f172a" stroke-width="2.5" paint-order="stroke">E</text>',
        ])

    top_comps = []
    # 1. Rb (220k 1/4W 色环直插电阻) across (4,3) - (8,3)
    x1, y1 = tpt(4, 3)
    x2, y2 = tpt(8, 3)
    xm, ym = (x1 + x2) / 2, y1
    top_comps.append(f"""
      <line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#e2e8f0" stroke-width="3.5"/>
      <rect x="{xm - 50:.1f}" y="{ym - 11:.1f}" width="100" height="22" rx="7" fill="#d6b485" stroke="#78350f" stroke-width="1.5"/>
      <rect x="{xm - 34:.1f}" y="{ym - 11:.1f}" width="7" height="22" fill="#dc2626"/>
      <rect x="{xm - 18:.1f}" y="{ym - 11:.1f}" width="7" height="22" fill="#dc2626"/>
      <rect x="{xm - 2:.1f}" y="{ym - 11:.1f}" width="7" height="22" fill="#eab308"/>
      <rect x="{xm + 24:.1f}" y="{ym - 11:.1f}" width="7" height="22" fill="#ca8a04"/>
      <text x="{xm:.1f}" y="{ym - 16:.1f}" text-anchor="middle" fill="#ffffff" font-size="11.5" font-weight="700" stroke="#0f172a" stroke-width="2.6" paint-order="stroke">Rb: 220kΩ 直插 (红红黄金)</text>
    """)

    # 2. Y1 (16MHz 49SMD 贴片晶振) across (4,4) - (8,4)
    x1, y1 = tpt(4, 4)
    x2, y2 = tpt(8, 4)
    xm, ym = (x1 + x2) / 2, y1
    top_comps.append(f"""
      <rect x="{x1 - 7:.1f}" y="{ym - 5:.1f}" width="{x2 - x1 + 14:.1f}" height="10" rx="2" fill="#e2e8f0" stroke="#475569" stroke-width="1"/>
      <rect x="{xm - 76:.1f}" y="{ym - 17:.1f}" width="152" height="34" rx="14" fill="#1e293b" stroke="#64748b" stroke-width="1.5"/>
      <rect x="{xm - 68:.1f}" y="{ym - 13:.1f}" width="136" height="26" rx="11" fill="#cbd5e1" stroke="#64748b" stroke-width="1.5"/>
      <text x="{xm:.1f}" y="{ym + 4:.1f}" text-anchor="middle" fill="#0f172a" font-size="12" font-weight="700">Y1: 16.000 MHz</text>
    """)

    # 3. C1 & C2 (33pF 老式黄色直插瓷片电容) across (4,5)-(4,7) and (10,5)-(10,7)
    for cname, p_top, p_bot, ldx, ldy in [("C1", (4, 5), (4, 7), -42, 4), ("C2", (10, 5), (10, 7), 0, -25)]:
        xt, yt = tpt(*p_top)
        xb, yb = tpt(*p_bot)
        ym_c = (yt + yb) / 2
        top_comps.append(f"""
          <line x1="{xt:.1f}" y1="{yt:.1f}" x2="{xb:.1f}" y2="{yb:.1f}" stroke="#e2e8f0" stroke-width="3"/>
          <ellipse cx="{xt:.1f}" cy="{ym_c:.1f}" rx="14" ry="20" fill="#f59e0b" stroke="#92400e" stroke-width="1.8"/>
          <text x="{xt:.1f}" y="{ym_c + 4:.1f}" text-anchor="middle" fill="#451a03" font-size="11.5" font-weight="700">33</text>
          <text x="{xt + ldx:.1f}" y="{ym_c + ldy:.1f}" text-anchor="middle" fill="#fde047" font-size="11" font-weight="700" stroke="#0f172a" stroke-width="2.6" paint-order="stroke">{cname} 33pF</text>
        """)

    # 4. 0603 SMD parts: C3, Rc, Re2, Cout
    top_comps.append(draw_0603((3, 2), (3, 3), "#92400e", "C3", "0.1µF", label_dx=34, label_dy=-4))
    top_comps.append(draw_0603((8, 2), (8, 3), "#1e293b", "Rc", "2.2k", label_dx=34, label_dy=-2))
    top_comps.append(draw_0603((12, 5), (12, 6), "#1e293b", "Re2", "2.2k", label_dx=36, label_dy=4))
    top_comps.append(draw_0603((12, 5), (13, 5), "#92400e", "Cout", "0.1µF", label_dx=4, label_dy=-22))

    # 5. SOT-23 Q1 & Q2
    top_comps.append(draw_sot23_on_board((8, 5), (8, 6), (9, 6), (9, 5), "Q1"))
    top_comps.append(draw_sot23_on_board((11, 3), (11, 4), (12, 4), (12, 3), "Q2"))

    # 6. I/O 端口焊盘高亮
    io_pins = [
        ((2, 2), "+5V", "#ef4444", -2, -18),
        ((2, 7), "GND", "#f8fafc", -2, 25),
        ((14, 5), "OUT", "#c084fc", 0, -18),
        ((14, 7), "OUT地", "#f8fafc", 0, 25),
    ]
    for p, txt, col, dx, dy in io_pins:
        px, py = tpt(*p)
        top_comps.append(
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="12" fill="none" stroke="{col}" stroke-width="2.8"/>'
            f'<text x="{px + dx:.1f}" y="{py + dy:.1f}" text-anchor="middle" fill="{col}" font-size="12" font-weight="700" stroke="#0f172a" stroke-width="2.8" paint-order="stroke">{txt}</text>'
        )

    # 方案一 / 方案二分界虚线
    div_x = (tpt(10, 1)[0] + tpt(11, 1)[0]) / 2
    stage_divider = f"""
      <line x1="{div_x:.1f}" y1="{top_oy + 22:.1f}" x2="{div_x:.1f}" y2="{top_oy + 9*pitch_top - 10:.1f}" stroke="#fde047" stroke-width="1.8" stroke-dasharray="6,4"/>
      <text x="{div_x - 8:.1f}" y="{top_oy + 9*pitch_top - 16:.1f}" text-anchor="end" fill="#fde047" font-size="11" font-weight="700">◄ 只焊左侧 = 方案一 (1管版)</text>
      <text x="{div_x + 8:.1f}" y="{top_oy + 9*pitch_top - 16:.1f}" text-anchor="start" fill="#93c5fd" font-size="11" font-weight="700">加焊右侧 = 方案二 (推荐) ►</text>
    """

    # ---------- 下半区左：背面镜像焊锡连线图（Bottom View） ----------
    pitch_bot = 40.0
    bot_ox, bot_oy = 28.0, 560.0
    bot_grid_svg, bpt = render_board_grid(bot_ox, bot_oy, pitch_bot, mirror=True)

    bot_traces = []
    for _, color, segs in nets:
        for p1, p2 in segs:
            x1, y1 = bpt(*p1)
            x2, y2 = bpt(*p2)
            bot_traces.append(
                f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                f'stroke="{color}" stroke-width="7" stroke-linecap="round" stroke-opacity="0.92"/>'
            )
    # 背面标出直插元件穿出的引脚点与 I/O 点
    bot_markers = [
        ((2, 2), "+5V", "#fecaca", 0, -14),
        ((2, 7), "GND", "#ffffff", 0, 22),
        ((14, 5), "OUT", "#e9d5ff", -4, -14),
        ((14, 7), "OUT地", "#ffffff", -4, 22),
        ((4, 3), "Rb", "#fde047", 0, -14),
        ((8, 3), "Rb", "#fde047", 0, -14),
        ((4, 5), "C1", "#fde047", 18, 4),
        ((10, 5), "C2", "#fde047", -18, 4),
    ]
    for p, txt, col, dx, dy in bot_markers:
        px, py = bpt(*p)
        bot_traces.append(
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="5.5" fill="#0f172a" stroke="{col}" stroke-width="2"/>'
            f'<text x="{px + dx:.1f}" y="{py + dy:.1f}" text-anchor="middle" fill="{col}" font-size="10.5" font-weight="700" stroke="#0f172a" stroke-width="2.6" paint-order="stroke">{txt}</text>'
        )

    # ---------- 右侧辅助区：SOT-23 放大切图 + 5 步焊接流程 ----------
    return f"""<svg width="1340" height="950" viewBox="0 0 1340 950" xmlns="http://www.w3.org/2000/svg">
  <rect width="1340" height="950" fill="#0f172a"/>
  <rect x="0" y="0" width="1340" height="58" fill="#1e293b"/>
  <text x="28" y="37" fill="#f8fafc" font-size="21" font-weight="700">50×70 mm 万能板（2.54 mm 间距）实物焊接对照图</text>
  <text x="1312" y="36" text-anchor="end" fill="#4ade80" font-size="13" font-weight="600">双面通孔绿板 · 零交叉零飞线 · 仅占 14×7 格（35×18 mm）</text>

  <!-- 上半区标题 -->
  <text x="28" y="82" fill="#f8fafc" font-size="15.5" font-weight="700">① 正面视图（Top View）：贴片焊正面，直插元件从正面插入（半透明彩线为背面连线透视）</text>
  {top_grid_svg}
  {"".join(top_preview)}
  {"".join(top_comps)}
  {stage_divider}

  <!-- 右上：SOT-23 跨 3 焊盘放大示意 -->
  <g transform="translate(822, 92)">
    <rect width="490" height="226" rx="12" fill="#1e293b" stroke="#38bdf8" stroke-width="1.8"/>
    <text x="20" y="30" fill="#38bdf8" font-size="15" font-weight="700">关键技巧：SOT-23 (MMBT3904) 怎么焊在 2.54mm 万能板上？</text>
    <!-- 放大 2x2 焊盘示意 -->
    <g transform="translate(36, 56)">
      <rect x="0" y="0" width="144" height="144" rx="8" fill="#166534" stroke="#22c55e" stroke-width="1.5"/>
      <!-- 4 pads: (38,38)=C, (106,38)=空, (38,106)=B, (106,106)=E -->
      <circle cx="38" cy="38" r="24" fill="#cbd5e1" stroke="#94a3b8" stroke-width="2"/><circle cx="38" cy="38" r="10" fill="#0f172a"/>
      <circle cx="106" cy="38" r="24" fill="#cbd5e1" stroke="#94a3b8" stroke-width="2" fill-opacity="0.45"/><circle cx="106" cy="38" r="10" fill="#0f172a"/>
      <circle cx="38" cy="106" r="24" fill="#cbd5e1" stroke="#94a3b8" stroke-width="2"/><circle cx="38" cy="106" r="10" fill="#0f172a"/>
      <circle cx="106" cy="106" r="24" fill="#cbd5e1" stroke="#94a3b8" stroke-width="2"/><circle cx="106" cy="106" r="10" fill="#0f172a"/>
      <text x="106" y="42" text-anchor="middle" fill="#fca5a5" font-size="13" font-weight="700">留空</text>
      <!-- SOT-23 body (center at 61, 73) -->
      <rect x="54" y="34" width="14" height="16" rx="2" fill="#f8fafc" stroke="#475569" stroke-width="1.5"/>
      <rect x="30" y="96" width="14" height="16" rx="2" fill="#f8fafc" stroke="#475569" stroke-width="1.5"/>
      <rect x="78" y="96" width="14" height="16" rx="2" fill="#f8fafc" stroke="#475569" stroke-width="1.5"/>
      <rect x="24" y="48" width="74" height="50" rx="5" fill="#0f172a" stroke="#94a3b8" stroke-width="2"/>
      <text x="61" y="78" text-anchor="middle" fill="#f8fafc" font-size="14" font-weight="700" font-family="monospace">1AM</text>
      <!-- Pin labels -->
      <text x="38" y="13" text-anchor="middle" fill="#fca5a5" font-size="12" font-weight="700" stroke="#0f172a" stroke-width="2.5" paint-order="stroke">3:C</text>
      <text x="38" y="140" text-anchor="middle" fill="#93c5fd" font-size="12" font-weight="700" stroke="#0f172a" stroke-width="2.5" paint-order="stroke">1:B</text>
      <text x="106" y="140" text-anchor="middle" fill="#86efac" font-size="12" font-weight="700" stroke="#0f172a" stroke-width="2.5" paint-order="stroke">2:E</text>
    </g>
    <!-- 右边说明文字 -->
    <text x="200" y="74" fill="#e2e8f0" font-size="13">• SOT-23 下方两脚距 1.9 mm，</text>
    <text x="210" y="94" fill="#e2e8f0" font-size="13">刚好压住相邻两焊盘内侧边缘！</text>
    <text x="200" y="120" fill="#e2e8f0" font-size="13">• 上方 C 脚刚好搭在左上角焊盘。</text>
    <text x="200" y="146" fill="#fca5a5" font-size="13" font-weight="700">• 右上角焊盘必须留空不连线！</text>
    <text x="200" y="172" fill="#94a3b8" font-size="12.5">焊接手法：先给 B 焊盘点一点锡，</text>
    <text x="200" y="191" fill="#94a3b8" font-size="12.5">镊子夹住对齐固定 1 脚，再焊另外 2 脚。</text>
  </g>

  <!-- 右中：色线图例 + 0603/直插说明 -->
  <g transform="translate(822, 336)">
    <rect width="490" height="188" rx="12" fill="#1e293b" stroke="#475569" stroke-width="1.5"/>
    <text x="20" y="28" fill="#f8fafc" font-size="15" font-weight="700">焊锡连线颜色说明（6 条独立网络，零交叉）</text>
    <line x1="20" y1="40" x2="470" y2="40" stroke="#334155" stroke-width="1"/>
    <line x1="24" y1="62" x2="64" y2="62" stroke="#ef4444" stroke-width="6" stroke-linecap="round"/>
    <text x="76" y="67" fill="#fecaca" font-size="13" font-weight="700">+5V 电源线</text>
    <text x="172" y="67" fill="#cbd5e1" font-size="12.5">R2 行 C2~C11，C11 向下 1 格接 Q2.C</text>

    <line x1="24" y1="88" x2="64" y2="88" stroke="#e2e8f0" stroke-width="6" stroke-linecap="round"/>
    <text x="76" y="93" fill="#f8fafc" font-size="13" font-weight="700">GND 地线</text>
    <text x="172" y="93" fill="#cbd5e1" font-size="12.5">R7 整行 C2~C14 + 3 条竖支线接元件地</text>

    <line x1="24" y1="114" x2="64" y2="114" stroke="#fb923c" stroke-width="6" stroke-linecap="round"/>
    <text x="76" y="119" fill="#fed7aa" font-size="13" font-weight="700">Node B (基极)</text>
    <text x="172" y="119" fill="#cbd5e1" font-size="12.5">L 型连线：接 Rb左、Y1左、C1上、Q1.B</text>

    <line x1="24" y1="140" x2="64" y2="140" stroke="#38bdf8" stroke-width="6" stroke-linecap="round"/>
    <text x="76" y="145" fill="#bae6fd" font-size="13" font-weight="700">Node C (集电极)</text>
    <text x="172" y="145" fill="#cbd5e1" font-size="12.5">接 Rc下、Rb右、Y1右、Q1.C、C2上、Q2.B</text>

    <line x1="24" y1="166" x2="64" y2="166" stroke="#4ade80" stroke-width="6" stroke-linecap="round"/>
    <text x="76" y="171" fill="#bbf7d0" font-size="13" font-weight="700">E2 / OUT</text>
    <text x="172" y="171" fill="#cbd5e1" font-size="12.5">绿线连 Q2.E~Re2/Cout；紫线引出 OUT</text>
  </g>

  <!-- 下半区左：背面镜像焊锡连线图 -->
  <text x="28" y="548" fill="#fde047" font-size="15.5" font-weight="700">② 背面视图（Bottom View，已左右镜像！把板子像翻书一样翻过来，直接照着拖焊锡）</text>
  {bot_grid_svg}
  {"".join(bot_traces)}

  <!-- 下半区右：手把手 5 步焊接步骤 -->
  <g transform="translate(700, 560)">
    <rect width="612" height="360" rx="12" fill="#1e293b" stroke="#22c55e" stroke-width="1.8"/>
    <text x="22" y="34" fill="#4ade80" font-size="16" font-weight="700">手把手焊接顺序（照着 5 步走，一次成功）</text>
    <line x1="22" y1="48" x2="590" y2="48" stroke="#334155" stroke-width="1"/>

    <text x="22" y="76" fill="#f8fafc" font-size="13.5" font-weight="700">第 1 步：先焊正面所有贴片（小件先焊，手不挡）</text>
    <text x="34" y="98" fill="#cbd5e1" font-size="12.5">• 焊 0603 器件：C3 (C3,R2-R3)、Rc (C8,R2-R3)、Re2 (C12,R5-R6)、Cout (C12-C13,R5)</text>
    <text x="34" y="117" fill="#cbd5e1" font-size="12.5">• 焊 2 颗 MMBT3904：Q1 和 Q2 按右上放大图对齐 3 脚，切记右上空焊盘别连锡</text>
    <text x="34" y="136" fill="#cbd5e1" font-size="12.5">• 焊 16 MHz 晶振 Y1：两端金属脚焊在 (C4,R4) 和 (C8,R4)，加热别超过 3 秒</text>

    <text x="22" y="166" fill="#f8fafc" font-size="13.5" font-weight="700">第 2 步：正面插入 3 颗传统直插元件（引脚留着别急剪！）</text>
    <text x="34" y="188" fill="#cbd5e1" font-size="12.5">• 插 Rb (220kΩ) 到 (C4,R3) 和 (C8,R3)；插 C1 (33pF) 到 (C4,R5) 和 (C4,R7)</text>
    <text x="34" y="207" fill="#cbd5e1" font-size="12.5">• 插 C2 (33pF) 到 (C10,R5) 和 (C10,R7)（若电容脚距仅 1 格 2.54mm，可把</text>
    <text x="44" y="224" fill="#94a3b8" font-size="12">C1 插 (C4,R6)-(C4,R7)，C2 向下多连 1 格到 (C10,R6) 再插 (C10,R6)-(C10,R7)）</text>

    <text x="22" y="252" fill="#f8fafc" font-size="13.5" font-weight="700">第 3 步：翻到背面，照「图②」用废引脚躺平拖焊锡连线</text>
    <text x="34" y="274" fill="#cbd5e1" font-size="12.5">• 剪下的电阻/电容废引脚别扔！顺着红/灰/橙/蓝/绿/紫线摆平在背面上锡，</text>
    <text x="44" y="292" fill="#cbd5e1" font-size="12.5">比纯堆焊锡更牢固、更美观、绝不虚焊！双面过孔会自动导通到正面贴片。</text>

    <text x="22" y="320" fill="#fde047" font-size="13.5" font-weight="700">第 4~5 步：通电前必测短路 → 接 5V 电源测波形</text>
    <text x="34" y="342" fill="#cbd5e1" font-size="12.5">• 万用表蜂鸣档测 +5V 与 GND 不短路 → 接 5V 测 Q1.C≈2.4V、Q2.E≈1.7V → OUT 出 16MHz！</text>
  </g>
</svg>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="生成 16 MHz 晶体振荡器拆件图、原理图与万能板焊接图")
    parser.add_argument("--chrome", default=None, help="自定义 Chrome/Chromium 可执行文件路径")
    parser.add_argument("--svg", action="store_true", help="同时导出独立 SVG 矢量图到项目根目录")
    parser.add_argument("--only", default=None, help="仅生成指定名称的一张图（如 perfboard_layout）")
    args = parser.parse_args()

    chrome_bin = find_chrome(args.chrome)
    board_src = ROOT_DIR / "shubiao.png"
    if not board_src.exists():
        raise FileNotFoundError(f"未找到原始板子照片：{board_src}")

    jobs = [
        ("board_salvage", build_board_salvage_svg(board_src), 1120, 760, "#0f172a"),
        ("schematic_1transistor", build_schematic_1_svg(), 1080, 620, "#ffffff"),
        ("schematic_2transistor", build_schematic_2_svg(), 1240, 660, "#ffffff"),
        ("perfboard_layout", build_perfboard_layout_svg(), 1340, 950, "#0f172a"),
    ]

    for name, svg_content, width, height, bg in jobs:
        if args.only and name != args.only:
            continue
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
