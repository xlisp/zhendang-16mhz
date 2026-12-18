#!/usr/bin/env python3
"""
生成「废旧 HC-SR04 超声波美工刀 DIY」项目的全部高清工程图：
  1. sr04_salvage_and_overview.png   — HC-SR04 12V 烧毁后拆件存活分析、物理局限与机械耦合示意图
  2. schematic_plan1_sr04_driver.png — 方案一：NE555 + 推挽 + LC 串联谐振 12V 驱动 SR04 40kHz 探头原理图
  3. schematic_plan2_50w_cutter.png  — 方案二：SG3525 + IRFZ44N 推挽升压驱动 40kHz 50W 朗之万换能器原理图

运行方式：
  python3 ultrasonic-cutter/generate_diagrams.py
  python3 ultrasonic-cutter/generate_diagrams.py --svg
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent

# 与主仓库一致的原理图配色方案
WIRE = "#1e293b"
SYM = "#0f172a"
ACCENT_RED = "#dc2626"
ACCENT_BLUE = "#2563eb"
ACCENT_GREEN = "#16a34a"
ACCENT_AMBER = "#d97706"
ACCENT_PURPLE = "#7c3aed"
ACCENT_CYAN = "#0891b2"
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
# 基础电子元件 SVG 符号库
# =============================================================================

def svg_line(
    x1: float, y1: float, x2: float, y2: float,
    color: str = WIRE, w: float = 2.4, dash: str | None = None
) -> str:
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (
        f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
        f'stroke="{color}" stroke-width="{w}" stroke-linecap="round"{d}/>'
    )


def svg_dot(x: float, y: float, color: str = WIRE, r: float = 4.2) -> str:
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>'


def svg_gnd(x: float, y: float) -> str:
    return "\n".join([
        svg_line(x, y, x, y + 14, SYM, 2.4),
        svg_line(x - 15, y + 14, x + 15, y + 14, SYM, 2.6),
        svg_line(x - 10, y + 20, x + 10, y + 20, SYM, 2.4),
        svg_line(x - 4.5, y + 26, x + 4.5, y + 26, SYM, 2.2),
        f'<text x="{x}" y="{y + 41}" text-anchor="middle" fill="{MUTED}" font-size="11.5" font-weight="600">GND</text>',
    ])


def svg_vcc(x: float, y: float, text: str = "+12V") -> str:
    return "\n".join([
        svg_line(x, y, x, y - 14, ACCENT_RED, 2.6),
        svg_line(x - 16, y - 14, x + 16, y - 14, ACCENT_RED, 3.0),
        f'<text x="{x}" y="{y - 22}" text-anchor="middle" fill="{ACCENT_RED}" font-size="15" font-weight="700">{text}</text>',
    ])


def svg_resistor_v(x: float, y1: float, y2: float, color: str = SYM) -> str:
    ym = (y1 + y2) / 2
    pts = [
        (x, ym - 22), (x - 8, ym - 18), (x + 8, ym - 11),
        (x - 8, ym - 4), (x + 8, ym + 4), (x - 8, ym + 11),
        (x + 8, ym + 18), (x, ym + 22),
    ]
    poly = " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
    return "\n".join([
        svg_line(x, y1, x, ym - 22, WIRE, 2.4),
        f'<polyline points="{poly}" fill="none" stroke="{color}" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>',
        svg_line(x, ym + 22, x, y2, WIRE, 2.4),
    ])


def svg_resistor_h(x1: float, x2: float, y: float, color: str = SYM) -> str:
    xm = (x1 + x2) / 2
    pts = [
        (xm - 22, y), (xm - 18, y - 8), (xm - 11, y + 8),
        (xm - 4, y - 8), (xm + 4, y + 8), (xm + 11, y - 8),
        (xm + 18, y + 8), (xm + 22, y),
    ]
    poly = " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
    return "\n".join([
        svg_line(x1, y, xm - 22, y, WIRE, 2.4),
        f'<polyline points="{poly}" fill="none" stroke="{color}" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>',
        svg_line(xm + 22, y, x2, y, WIRE, 2.4),
    ])


def svg_pot_v(x: float, y1: float, y2: float, wiper_left: bool = True, color: str = ACCENT_AMBER) -> tuple[str, float]:
    """竖直可调电阻（电位器接成变阻器模式）。"""
    ym = (y1 + y2) / 2
    wx = x - 24 if wiper_left else x + 24
    tip = x - 11 if wiper_left else x + 11
    arrow = (
        f'<polygon points="{tip},{ym} {tip - 8},{ym - 5} {tip - 8},{ym + 5}" fill="{color}"/>'
        if wiper_left
        else f'<polygon points="{tip},{ym} {tip + 8},{ym - 5} {tip + 8},{ym + 5}" fill="{color}"/>'
    )
    svg = "\n".join([
        svg_resistor_v(x, y1, y2, color),
        svg_line(wx, ym, tip, ym, color, 2.2),
        arrow,
        svg_line(wx, ym, wx, y2, color, 2.0),
        svg_line(wx, y2, x, y2, color, 2.0),
        svg_dot(x, y2, WIRE, 3.8),
    ])
    return svg, ym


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


def svg_ecap_v(x: float, y1: float, y2: float, color: str = SYM) -> str:
    ym = (y1 + y2) / 2
    return "\n".join([
        svg_line(x, y1, x, ym - 5, WIRE, 2.4),
        svg_line(x - 14, ym - 5, x + 14, ym - 5, color, 3.0),
        f'<path d="M {x - 14} {ym + 7} Q {x} {ym + 1} {x + 14} {ym + 7}" fill="none" stroke="{color}" stroke-width="2.8" stroke-linecap="round"/>',
        svg_line(x, ym + 5, x, y2, WIRE, 2.4),
        f'<text x="{x - 18}" y="{ym - 8}" text-anchor="middle" fill="{ACCENT_RED}" font-size="13" font-weight="800">+</text>',
    ])


def svg_inductor_h(x1: float, x2: float, y: float, color: str = ACCENT_GREEN, turns: int = 4) -> str:
    """水平电感线圈（半圆弧）。"""
    xm = (x1 + x2) / 2
    r = 7.5
    left = xm - turns * r
    right = xm + turns * r
    arcs = " ".join(f"A {r} {r} 0 0 1 {left + (i + 1) * 2 * r:.1f} {y}" for i in range(turns))
    return "\n".join([
        svg_line(x1, y, left, y, WIRE, 2.4),
        f'<path d="M {left:.1f} {y} {arcs}" fill="none" stroke="{color}" stroke-width="2.8" stroke-linecap="round"/>',
        svg_line(left + 2, y - 12, right - 2, y - 12, color, 1.8),
        svg_line(right, y, x2, y, WIRE, 2.4),
    ])


def svg_diode_v_up(x: float, y_top: float, y_bot: float, color: str = ACCENT_PURPLE) -> str:
    """竖直钳位二极管（阳极在下，阴极在上）。"""
    ym = (y_top + y_bot) / 2
    return "\n".join([
        svg_line(x, y_top, x, ym - 9, WIRE, 2.2),
        svg_line(x - 10, ym - 9, x + 10, ym - 9, color, 2.8),
        f'<polygon points="{x - 9},{ym + 9} {x + 9},{ym + 9} {x},{ym - 9}" fill="#f5f3ff" stroke="{color}" stroke-width="2.2" stroke-linejoin="round"/>',
        svg_line(x, ym + 9, x, y_bot, WIRE, 2.2),
    ])


def svg_npn_bjt(cx: float, cy: float) -> tuple[str, dict[str, tuple[float, float]]]:
    svg = "\n".join([
        f'<circle cx="{cx}" cy="{cy}" r="25" fill="#ffffff" stroke="{SYM}" stroke-width="2.4"/>',
        svg_line(cx - 34, cy, cx - 7, cy, SYM, 2.4),
        svg_line(cx - 7, cy - 14, cx - 7, cy + 14, SYM, 3.2),
        svg_line(cx - 7, cy - 7, cx + 11, cy - 18, SYM, 2.4),
        svg_line(cx + 11, cy - 18, cx + 11, cy - 32, SYM, 2.4),
        svg_line(cx - 7, cy + 7, cx + 11, cy + 18, SYM, 2.4),
        svg_line(cx + 11, cy + 18, cx + 11, cy + 32, SYM, 2.4),
        f'<polygon points="{cx + 10.5},{cy + 17.6} {cx + 1.0},{cy + 17.2} {cx + 5.6},{cy + 10.0}" fill="{SYM}"/>',
        f'<text x="{cx - 30}" y="{cy - 9}" text-anchor="middle" fill="{MUTED}" font-size="11" font-weight="700">B</text>',
        f'<text x="{cx + 21}" y="{cy - 22}" fill="{MUTED}" font-size="11" font-weight="700">C</text>',
        f'<text x="{cx + 21}" y="{cy + 30}" fill="{MUTED}" font-size="11" font-weight="700">E</text>',
    ])
    return svg, {"B": (cx - 34, cy), "C": (cx + 11, cy - 32), "E": (cx + 11, cy + 32)}


def svg_pnp_bjt(cx: float, cy: float) -> tuple[str, dict[str, tuple[float, float]]]:
    """PNP 三极管（图腾柱下管：E 在上，C 在下，箭头指向基极）。"""
    svg = "\n".join([
        f'<circle cx="{cx}" cy="{cy}" r="25" fill="#ffffff" stroke="{SYM}" stroke-width="2.4"/>',
        svg_line(cx - 34, cy, cx - 7, cy, SYM, 2.4),
        svg_line(cx - 7, cy - 14, cx - 7, cy + 14, SYM, 3.2),
        svg_line(cx - 7, cy - 7, cx + 11, cy - 18, SYM, 2.4),
        svg_line(cx + 11, cy - 18, cx + 11, cy - 32, SYM, 2.4),
        svg_line(cx - 7, cy + 7, cx + 11, cy + 18, SYM, 2.4),
        svg_line(cx + 11, cy + 18, cx + 11, cy + 32, SYM, 2.4),
        # 箭头从 E(右上) 指向 B(左下)
        f'<polygon points="{cx - 5.5},{cy - 7.8} {cx + 4.2},{cy - 8.8} {cx - 0.5},{cy - 15.6}" fill="{SYM}"/>',
        f'<text x="{cx - 30}" y="{cy - 9}" text-anchor="middle" fill="{MUTED}" font-size="11" font-weight="700">B</text>',
        f'<text x="{cx + 21}" y="{cy - 22}" fill="{MUTED}" font-size="11" font-weight="700">E</text>',
        f'<text x="{cx + 21}" y="{cy + 30}" fill="{MUTED}" font-size="11" font-weight="700">C</text>',
    ])
    return svg, {"B": (cx - 34, cy), "E": (cx + 11, cy - 32), "C": (cx + 11, cy + 32)}


def svg_nmos(cx: float, cy: float) -> tuple[str, dict[str, tuple[float, float]]]:
    """N 沟道增强型 MOSFET（G 在左，D 在上，S 在下）。"""
    svg = "\n".join([
        f'<circle cx="{cx}" cy="{cy}" r="27" fill="#ffffff" stroke="{SYM}" stroke-width="2.4"/>',
        # Gate
        svg_line(cx - 38, cy + 8, cx - 12, cy + 8, SYM, 2.4),
        svg_line(cx - 12, cy - 15, cx - 12, cy + 15, SYM, 2.8),
        # Channel bars (3 segments)
        svg_line(cx - 5, cy - 16, cx - 5, cy - 7, SYM, 2.8),
        svg_line(cx - 5, cy - 4, cx - 5, cy + 4, SYM, 2.8),
        svg_line(cx - 5, cy + 7, cx - 5, cy + 16, SYM, 2.8),
        # Drain
        svg_line(cx - 5, cy - 12, cx + 12, cy - 12, SYM, 2.4),
        svg_line(cx + 12, cy - 12, cx + 12, cy - 34, SYM, 2.4),
        # Source & body tie
        svg_line(cx - 5, cy, cx + 12, cy, SYM, 2.2),
        svg_line(cx - 5, cy + 12, cx + 12, cy + 12, SYM, 2.4),
        svg_line(cx + 12, cy, cx + 12, cy + 34, SYM, 2.4),
        # Arrow pointing into channel
        f'<polygon points="{cx - 4},{cy} {cx + 5},{cy - 4.5} {cx + 5},{cy + 4.5}" fill="{SYM}"/>',
        f'<text x="{cx - 34}" y="{cy - 2}" text-anchor="middle" fill="{MUTED}" font-size="11" font-weight="700">G</text>',
        f'<text x="{cx + 22}" y="{cy - 22}" fill="{MUTED}" font-size="11" font-weight="700">D</text>',
        f'<text x="{cx + 22}" y="{cy + 30}" fill="{MUTED}" font-size="11" font-weight="700">S</text>',
    ])
    return svg, {"G": (cx - 38, cy + 8), "D": (cx + 12, cy - 34), "S": (cx + 12, cy + 34)}


def svg_piezo_v(x: float, y1: float, y2: float, color: str = ACCENT_CYAN) -> str:
    """竖直压电陶瓷换能器符号（带上下电极板与压电晶体块）。"""
    ym = (y1 + y2) / 2
    return "\n".join([
        svg_line(x, y1, x, ym - 15, WIRE, 2.4),
        svg_line(x - 18, ym - 15, x + 18, ym - 15, color, 3.0),
        f'<rect x="{x - 15}" y="{ym - 9}" width="30" height="18" rx="2" fill="#ecfeff" stroke="{color}" stroke-width="2.6"/>',
        svg_line(x - 18, ym + 15, x + 18, ym + 15, color, 3.0),
        svg_line(x, ym + 15, x, y2, WIRE, 2.4),
        # 机械振动箭头指示
        f'<path d="M {x + 25} {ym - 10} L {x + 25} {ym + 10}" stroke="{ACCENT_AMBER}" stroke-width="2.2" stroke-linecap="round"/>',
        f'<polygon points="{x + 25},{ym - 15} {x + 21},{ym - 8} {x + 29},{ym - 8}" fill="{ACCENT_AMBER}"/>',
        f'<polygon points="{x + 25},{ym + 15} {x + 21},{ym + 8} {x + 29},{ym + 8}" fill="{ACCENT_AMBER}"/>',
    ])


# =============================================================================
# 图 1：HC-SR04 拆件存活分析 + 换能器功率对比与机械耦合图
# =============================================================================

def build_salvage_overview_svg() -> str:
    W, H = 1240, 820
    return f"""<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg">
  <rect width="{W}" height="{H}" fill="#ffffff"/>

  <!-- 顶部标题栏 -->
  <rect x="24" y="20" width="{W - 48}" height="68" rx="12" fill="#0f172a"/>
  <text x="48" y="50" fill="#ffffff" font-size="22" font-weight="800">废旧 HC-SR04（误接 12V 烧毁）拆件盘点 &amp; 超声波美工刀物理限制分析</text>
  <text x="48" y="74" fill="#94a3b8" font-size="13.5">先分清「4MHz 晶振」与「40kHz 压电换能器」，再决定用 SR04 做微震实验（方案一）还是换 50W 振子做实用切割（方案二）</text>

  <!-- 左侧卡片：HC-SR04 正反面元件存活地图 -->
  <rect x="24" y="106" width="580" height="440" rx="12" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.6"/>
  <text x="46" y="136" fill="#0f172a" font-size="17" font-weight="800">1. HC-SR04 接 12V 后板载元件存活状态</text>

  <!-- 绘制 HC-SR04 PCB 示意图 -->
  <rect x="64" y="156" width="496" height="220" rx="10" fill="#1d4ed8" stroke="#1e3a8a" stroke-width="2.5"/>
  <!-- 四个安装孔 -->
  <circle cx="80" cy="172" r="7" fill="#ffffff" stroke="#fbbf24" stroke-width="2.5"/>
  <circle cx="544" cy="172" r="7" fill="#ffffff" stroke="#fbbf24" stroke-width="2.5"/>
  <circle cx="80" cy="360" r="7" fill="#ffffff" stroke="#fbbf24" stroke-width="2.5"/>
  <circle cx="544" cy="360" r="7" fill="#ffffff" stroke="#fbbf24" stroke-width="2.5"/>

  <!-- 左侧 T 发射头 -->
  <circle cx="170" cy="264" r="66" fill="#e2e8f0" stroke="#475569" stroke-width="3"/>
  <circle cx="170" cy="264" r="54" fill="#cbd5e1" stroke="#64748b" stroke-width="1.5" stroke-dasharray="4 3"/>
  <circle cx="170" cy="264" r="22" fill="#94a3b8" stroke="#475569" stroke-width="1.5"/>
  <text x="170" y="259" text-anchor="middle" fill="#0f172a" font-size="16" font-weight="800">T 发射头</text>
  <text x="170" y="278" text-anchor="middle" fill="#0f172a" font-size="12" font-weight="700">40kHz 压电片</text>
  <rect x="122" y="336" width="96" height="24" rx="12" fill="#16a34a"/>
  <text x="170" y="352" text-anchor="middle" fill="#ffffff" font-size="12" font-weight="800">✓ 存活 · 优先用</text>

  <!-- 右侧 R 接收头 -->
  <circle cx="454" cy="264" r="66" fill="#e2e8f0" stroke="#475569" stroke-width="3"/>
  <circle cx="454" cy="264" r="54" fill="#cbd5e1" stroke="#64748b" stroke-width="1.5" stroke-dasharray="4 3"/>
  <circle cx="454" cy="264" r="22" fill="#94a3b8" stroke="#475569" stroke-width="1.5"/>
  <text x="454" y="259" text-anchor="middle" fill="#0f172a" font-size="16" font-weight="800">R 接收头</text>
  <text x="454" y="278" text-anchor="middle" fill="#0f172a" font-size="12" font-weight="700">40kHz 压电片</text>
  <rect x="406" y="336" width="96" height="24" rx="12" fill="#16a34a"/>
  <text x="454" y="352" text-anchor="middle" fill="#ffffff" font-size="12" font-weight="800">✓ 存活 · 备用</text>

  <!-- 中间 4MHz 晶振 -->
  <rect x="278" y="170" width="68" height="26" rx="13" fill="#f1f5f9" stroke="#475569" stroke-width="2"/>
  <text x="312" y="187" text-anchor="middle" fill="#0f172a" font-size="11.5" font-weight="800">4.000M</text>
  <rect x="260" y="200" width="104" height="22" rx="11" fill="#d97706"/>
  <text x="312" y="215" text-anchor="middle" fill="#ffffff" font-size="11" font-weight="800">! 是4MHz非40k</text>

  <!-- 背面芯片投影：主控 MCU + MAX232 + LM324 -->
  <rect x="258" y="232" width="108" height="32" rx="4" fill="#1e293b" stroke="#ef4444" stroke-width="2"/>
  <text x="312" y="252" text-anchor="middle" fill="#fecaca" font-size="11.5" font-weight="700">MCU / MAX232 ✕ 烧毁</text>

  <rect x="258" y="274" width="108" height="32" rx="4" fill="#1e293b" stroke="#f59e0b" stroke-width="2"/>
  <text x="312" y="294" text-anchor="middle" fill="#fde68a" font-size="11.5" font-weight="700">LM324 (存活但太慢)</text>

  <!-- 底部 4 Pin 排针 -->
  <rect x="262" y="346" width="100" height="24" rx="4" fill="#0f172a"/>
  <text x="312" y="362" text-anchor="middle" fill="#e2e8f0" font-size="11" font-weight="700">VCC Trig Echo GND</text>

  <!-- 拆件总结要点 -->
  <g font-size="13" fill="#334155">
    <text x="46" y="406" font-weight="700" fill="#0f172a">拆机复用结论：</text>
    <text x="46" y="429">• <tspan font-weight="700" fill="#16a34a">直接复用</tspan>：T 发射头（C₀ ≈ 2.2 nF）、贴片电阻（1k/10k）、0.1µF 瓷片电容、S8050(J3Y)</text>
    <text x="46" y="452">• <tspan font-weight="700" fill="#d97706">为何不用 4MHz 晶振</tspan>：4MHz 需 ÷100 才得 40kHz，且粘刀片后谐振频率会偏移，必须用</text>
    <text x="58" y="472"><tspan font-weight="700" fill="#2563eb">可调频率振荡器（23~68kHz）</tspan>手动扫频追谐振点，不能用晶振锁死！</text>
    <text x="46" y="496">• <tspan font-weight="700" fill="#dc2626">为何不用板载 LM324</tspan>：耐压虽达 32V 没烧，但压摆率仅 0.5V/µs，40kHz 下严重失真。</text>
    <text x="46" y="520">• <tspan font-weight="700" fill="#0f172a">清理建议</tspan>：用热风枪或烙铁完整拆下 T 探头，保留背面两根硬质引脚方便焊到万能板。</text>
  </g>

  <!-- 右侧卡片：SR04 探头 vs 50W 朗之万换能器结构与能力对比 -->
  <rect x="624" y="106" width="592" height="440" rx="12" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.6"/>
  <text x="646" y="136" fill="#0f172a" font-size="17" font-weight="800">2. 两种换能器物理能力与机械装配对比</text>

  <!-- 上半：SR04 弯曲振子剖面 -->
  <rect x="646" y="154" width="548" height="175" rx="10" fill="#ffffff" stroke="#e2e8f0" stroke-width="1.5"/>
  <rect x="658" y="164" width="196" height="24" rx="6" fill="#dbeafe"/>
  <text x="756" y="180" text-anchor="middle" fill="#1d4ed8" font-size="12.5" font-weight="800">方案一：SR04 发射头（实验微震）</text>

  <!-- 剖面图 -->
  <rect x="676" y="210" width="26" height="80" rx="3" fill="#94a3b8" stroke="#334155" stroke-width="2"/>
  <rect x="702" y="218" width="12" height="64" fill="#fde047" stroke="#ca8a04" stroke-width="1.8"/>
  <!-- 铝锥体 -->
  <polygon points="714,240 756,216 756,284 714,260" fill="#cbd5e1" stroke="#475569" stroke-width="2"/>
  <!-- 硬质 AB 胶 -->
  <circle cx="758" cy="250" r="8" fill="#f97316" stroke="#c2410c" stroke-width="1.5"/>
  <!-- 微型笔刀尖 -->
  <polygon points="764,244 824,250 764,256" fill="#e2e8f0" stroke="#0f172a" stroke-width="2"/>
  <!-- 标注 -->
  <text x="689" y="308" text-anchor="middle" fill="#475569" font-size="11">压电片</text>
  <text x="758" y="308" text-anchor="middle" fill="#c2410c" font-size="11" font-weight="700">硬质AB胶</text>
  <text x="802" y="236" text-anchor="middle" fill="#0f172a" font-size="11" font-weight="700">极轻刀尖</text>

  <!-- 右侧文字说明 -->
  <g font-size="12.5" fill="#334155">
    <text x="850" y="206" font-weight="800" fill="#0f172a">功率：0.2W ~ 0.5W（空气耦合）</text>
    <text x="850" y="229">• 驱动电压：35 ~ 45 Vpp（12V LC 谐振）</text>
    <text x="850" y="251">• 机械推力极小，必须拆掉防尘网并</text>
    <text x="860" y="270">用<tspan font-weight="700" fill="#dc2626">极轻截断刀尖 + 硬质环氧胶</tspan>粘接</text>
    <text x="850" y="294">• 效果：水滴雾化、轻切蜡块/薄泡沫</text>
    <text x="850" y="314" fill="#d97706" font-weight="700">⚠ 绝对不可用热熔胶/软胶（吸能不震）</text>
  </g>

  <!-- 下半：50W 朗之万换能器剖面 -->
  <rect x="646" y="344" width="548" height="186" rx="10" fill="#ffffff" stroke="#e2e8f0" stroke-width="1.5"/>
  <rect x="658" y="354" width="236" height="24" rx="6" fill="#dcfce7"/>
  <text x="776" y="370" text-anchor="middle" fill="#15803d" font-size="12.5" font-weight="800">方案二：40kHz 50W 清洗振子（实用切割）</text>

  <!-- 朗之万换能器剖面 -->
  <rect x="664" y="406" width="28" height="72" rx="3" fill="#64748b" stroke="#1e293b" stroke-width="2"/>
  <rect x="692" y="406" width="12" height="72" fill="#facc15" stroke="#a16207" stroke-width="1.8"/>
  <rect x="704" y="406" width="12" height="72" fill="#fde047" stroke="#a16207" stroke-width="1.8"/>
  <!-- 铝质前盖板+阶梯变幅杆 -->
  <polygon points="716,406 754,418 754,466 716,478" fill="#cbd5e1" stroke="#334155" stroke-width="2"/>
  <rect x="754" y="428" width="32" height="28" fill="#94a3b8" stroke="#334155" stroke-width="2"/>
  <!-- 紧固螺丝刀夹 + 笔刀片 -->
  <polygon points="786,435 838,442 786,449" fill="#f1f5f9" stroke="#0f172a" stroke-width="2.2"/>
  <text x="678" y="497" text-anchor="middle" fill="#475569" font-size="11">钢背块</text>
  <text x="704" y="497" text-anchor="middle" fill="#a16207" font-size="11" font-weight="700">双压电环</text>
  <text x="760" y="497" text-anchor="middle" fill="#334155" font-size="11">铝变幅杆</text>
  <text x="816" y="424" text-anchor="middle" fill="#0f172a" font-size="11" font-weight="700">30°美工刀</text>

  <g font-size="12.5" fill="#334155">
    <text x="850" y="402" font-weight="800" fill="#0f172a">功率：35W ~ 50W（螺栓预紧压电陶瓷）</text>
    <text x="850" y="425">• 驱动电压：200 ~ 350 Vrms（推挽升压）</text>
    <text x="850" y="447">• 价格：网购 40kHz 50W 清洗振子 ¥15~25</text>
    <text x="850" y="469">• 刀片通过 M10 螺柱 + 铝刀夹刚性锁紧</text>
    <text x="850" y="491" fill="#15803d" font-weight="700">✓ 效果：如切黄油般切 3D打印件/ABS/亚克力</text>
    <text x="850" y="513" fill="#dc2626" font-weight="700">⚡ 注意：次级为高频高压，务必做好绝缘手柄</text>
  </g>

  <!-- 底部横跨卡片：LC 串联谐振升压原理与扫频曲线 -->
  <rect x="24" y="564" width="{W - 48}" height="234" rx="12" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.6"/>
  <text x="46" y="594" fill="#0f172a" font-size="17" font-weight="800">3. 为什么驱动压电片必须串联「匹配电感 L」并「手动扫频」？</text>

  <!-- 左侧：方波变正弦升压示意图 -->
  <rect x="46" y="610" width="350" height="168" rx="8" fill="#ffffff" stroke="#e2e8f0" stroke-width="1.4"/>
  <text x="62" y="632" fill="#2563eb" font-size="13" font-weight="800">输入：推挽输出 10Vpp 方波</text>
  <polyline points="64,686 64,650 104,650 104,686 144,686 144,650 184,650 184,686 224,686 224,650 264,650 264,686 304,686"
            fill="none" stroke="#2563eb" stroke-width="2.5" stroke-linejoin="round"/>
  <text x="314" y="672" fill="#2563eb" font-size="11.5" font-weight="700">~10Vpp</text>

  <text x="62" y="712" fill="#16a34a" font-size="13" font-weight="800">经过 L1(6.8mH) 谐振后：探头两端正弦波</text>
  <path d="M 64 745 Q 84 712 104 745 T 144 745 T 184 745 T 224 745 T 264 745 T 304 745"
        fill="none" stroke="#16a34a" stroke-width="2.8"/>
  <text x="314" y="749" fill="#16a34a" font-size="11.5" font-weight="800">~40Vpp!</text>
  <text x="62" y="770" fill="#64748b" font-size="11">L 抵消压电片容抗 Xc，实现无变压器 4 倍升压与滤波</text>

  <!-- 中间：谐振峰偏移曲线 -->
  <rect x="414" y="610" width="384" height="168" rx="8" fill="#ffffff" stroke="#e2e8f0" stroke-width="1.4"/>
  <text x="430" y="632" fill="#0f172a" font-size="13" font-weight="800">加装刀片后的机械谐振点偏移（振幅 vs 频率）</text>
  <!-- 坐标轴 -->
  <line x1="444" y1="746" x2="774" y2="746" stroke="#475569" stroke-width="1.8"/>
  <line x1="444" y1="746" x2="444" y2="646" stroke="#475569" stroke-width="1.8"/>
  <text x="756" y="764" fill="#64748b" font-size="11">频率 f</text>
  <text x="452" y="656" fill="#64748b" font-size="11">振幅</text>
  <!-- 空载 40kHz 峰（虚线） -->
  <path d="M 590 745 Q 675 744 695 656 Q 715 744 762 745" fill="none" stroke="#94a3b8" stroke-width="2.2" stroke-dasharray="5 3"/>
  <text x="695" y="652" text-anchor="middle" fill="#64748b" font-size="11" font-weight="700">空载 40kHz</text>
  <!-- 粘刀片后 32kHz 峰（实线） -->
  <path d="M 468 745 Q 548 744 570 666 Q 592 744 654 745" fill="#fef3c7" fill-opacity="0.55" stroke="#d97706" stroke-width="2.6"/>
  <text x="570" y="662" text-anchor="middle" fill="#b45309" font-size="11.5" font-weight="800">粘刀后下移 (~28-38kHz)</text>
  <!-- 左移箭头 -->
  <line x1="668" y1="684" x2="604" y2="684" stroke="#dc2626" stroke-width="2.2"/>
  <polygon points="596,684 606,679 606,689" fill="#dc2626"/>
  <text x="636" y="677" text-anchor="middle" fill="#dc2626" font-size="10.5" font-weight="700">质量负载</text>
  <text x="462" y="764" fill="#64748b" font-size="11">23kHz</text>
  <text x="570" y="764" text-anchor="middle" fill="#b45309" font-size="11" font-weight="700">扫频寻找此峰</text>
  <text x="695" y="764" text-anchor="middle" fill="#64748b" font-size="11">40kHz</text>

  <!-- 右侧：无示波器找谐振点方法 -->
  <rect x="816" y="610" width="378" height="168" rx="8" fill="#fffbeb" stroke="#fcd34d" stroke-width="1.6"/>
  <text x="834" y="634" fill="#92400e" font-size="14" font-weight="800">无示波器调谐秘籍（水滴法 + 电流法）</text>
  <g font-size="12.5" fill="#78350f">
    <text x="834" y="660">1. 在探头中心或刀尖滴一粒极小的<tspan font-weight="800">水珠</tspan>。</text>
    <text x="834" y="684">2. 通电 12V，极缓慢旋转多圈电位器 <tspan font-weight="800">RP1</tspan>。</text>
    <text x="834" y="708">3. 撞上谐振点瞬间：水珠突然<tspan font-weight="800" fill="#dc2626">剧烈起皱/冒白雾</tspan>，</text>
    <text x="850" y="728">同时伴有细微「滋滋」声，即锁定最佳频率！</text>
    <text x="834" y="754">4. 若串万用表 mA 档，谐振点处电流出现明显峰值。</text>
  </g>
</svg>"""


# =============================================================================
# 图 2：方案一完整原理图（NE555 + S8050/S8550 推挽 + LC 串联谐振驱动 SR04）
# =============================================================================

def build_plan1_schematic_svg() -> str:
    W, H = 1280, 820

    # 关键坐标
    Y_VCC = 135
    Y_GND = 545

    # NE555 矩形框
    IC_X, IC_Y, IC_W, IC_H = 310, 215, 195, 225

    # Q1 (S8050) 和 Q2 (S8550)
    q1_svg, q1 = svg_npn_bjt(695, 250)
    q2_svg, q2 = svg_pnp_bjt(695, 410)

    # 电位器 RP1
    pot_svg, _ = svg_pot_v(190, 295, 395, wiper_left=True, color=ACCENT_AMBER)

    parts = [
        f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg">',
        f'<rect width="{W}" height="{H}" fill="#ffffff"/>',

        # 标题栏
        f'<rect x="24" y="18" width="{W - 48}" height="68" rx="12" fill="#0f172a"/>',
        '<text x="48" y="48" fill="#ffffff" font-size="21.5" font-weight="800">方案一：12V 驱动 SR04 40kHz 压电探头原理图（NE555 + 推挽 + LC 谐振升压）</text>',
        '<text x="48" y="72" fill="#94a3b8" font-size="13.5">频率可调范围 23.6 ~ 68.5 kHz（~51% 占空比） · 无变压器实现 ~40 Vpp 正弦波驱动 · 适合万能板快速搭建与原理验证</text>',

        # 区域分区背景虚线框
        '<rect x="40" y="102" width="505" height="495" rx="10" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.4" stroke-dasharray="6 4"/>',
        '<text x="56" y="122" fill="#2563eb" font-size="13" font-weight="800">① 可调频方波发生级（23.6 ~ 68.5 kHz）</text>',

        '<rect x="565" y="102" width="275" height="495" rx="10" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.4" stroke-dasharray="6 4"/>',
        '<text x="581" y="122" fill="#7c3aed" font-size="13" font-weight="800">② 图腾柱推挽缓冲 + 钳位保护</text>',

        '<rect x="860" y="102" width="396" height="495" rx="10" fill="#f0fdf4" stroke="#86efac" stroke-width="1.5" stroke-dasharray="6 4"/>',
        '<text x="876" y="122" fill="#15803d" font-size="13" font-weight="800">③ LC 串联谐振升压 &amp; SR04 换能器</text>',

        # 电源轨 (+12V) 与地轨 (GND)
        svg_vcc(90, Y_VCC, "+12V DC"),
        svg_line(90, Y_VCC, 785, Y_VCC, ACCENT_RED, 2.8),
        svg_line(90, Y_GND, 1140, Y_GND, WIRE, 2.8),
        svg_gnd(1140, Y_GND),
        svg_gnd(408, Y_GND),

        # 电源去耦 C3 (100uF) & C4 (0.1uF)
        svg_dot(90, Y_VCC, ACCENT_RED),
        svg_ecap_v(90, Y_VCC, Y_GND),
        svg_dot(90, Y_GND),
        '<text x="54" y="328" text-anchor="middle" fill="#0f172a" font-size="12.5" font-weight="800">C3</text>',
        '<text x="54" y="345" text-anchor="middle" fill="#475569" font-size="11.5">100µF</text>',
        '<text x="54" y="361" text-anchor="middle" fill="#64748b" font-size="10.5">≥16V</text>',

        svg_dot(132, Y_VCC, ACCENT_RED),
        svg_cap_v(132, Y_VCC, Y_GND),
        svg_dot(132, Y_GND),
        '<text x="132" y="294" text-anchor="middle" fill="#0f172a" font-size="12" font-weight="800">C4</text>',
        '<text x="132" y="310" text-anchor="middle" fill="#475569" font-size="11">0.1µF</text>',

        # R1 (1k) + R2 (10k) + RP1 (20k) + C1 (1nF) 定时支路 (x=190)
        svg_dot(190, Y_VCC, ACCENT_RED),
        svg_resistor_v(190, Y_VCC, 215),
        '<text x="212" y="173" fill="#0f172a" font-size="12.5" font-weight="800">R1</text>',
        '<text x="212" y="189" fill="#475569" font-size="11.5">1kΩ</text>',

        # Pin 7 节点 (y=215 -> 255)
        svg_line(190, 215, 190, 232),
        svg_dot(190, 225),
        svg_line(190, 225, IC_X, 260 if False else 225),  # 走直线到 Pin 7
    ]

    # 修正 NE555 引脚连接坐标，让走线完全横平竖直
    # Pin 7 (DISCH): left side y=250
    # Pin 6 (THRES): left side y=335
    # Pin 2 (TRIG):  left side y=405
    # Pin 8 (VCC):   top x=365
    # Pin 4 (RESET): top x=445
    # Pin 1 (GND):   bottom x=365
    # Pin 5 (CTRL):  bottom x=445
    # Pin 3 (OUT):   right side y=330
    parts.pop()  # remove draft line
    parts.pop()  # remove draft dot
    parts.pop()  # remove draft line

    parts.extend([
        # R1 下端 y=215 -> y=232 接 Pin 7 (y=250)
        svg_line(190, 215, 190, 235),
        svg_dot(190, 235),
        svg_line(190, 235, 255, 235),
        svg_line(255, 235, 255, 255),
        svg_line(255, 255, IC_X, 255),

        # R2 (10k) y=235..295
        svg_resistor_v(190, 235, 295),
        '<text x="212" y="264" fill="#0f172a" font-size="12.5" font-weight="800">R2</text>',
        '<text x="212" y="280" fill="#475569" font-size="11.5">10kΩ</text>',

        # RP1 (20k 多圈电位器) y=295..395
        pot_svg,
        '<text x="214" y="338" fill="#b45309" font-size="12.5" font-weight="800">RP1</text>',
        '<text x="214" y="354" fill="#b45309" font-size="11.5">20kΩ 多圈</text>',
        '<text x="214" y="370" fill="#64748b" font-size="10.5">(调频率)</text>',

        # Pin 6 & Pin 2 节点 (y=405)
        svg_line(190, 395, 190, 412),
        svg_dot(190, 412),
        svg_line(190, 412, 265, 412),
        svg_dot(265, 412),
        svg_line(265, 330, 265, 412),
        svg_line(265, 330, IC_X, 330),  # Pin 6
        svg_line(265, 412, IC_X, 412),  # Pin 2

        # C1 (1nF) y=412..Y_GND
        svg_cap_v(190, 412, Y_GND, ACCENT_BLUE),
        svg_dot(190, Y_GND),
        '<text x="215" y="476" fill="#2563eb" font-size="12.5" font-weight="800">C1</text>',
        '<text x="215" y="492" fill="#2563eb" font-size="11.5">1nF (102)</text>',
        '<text x="215" y="508" fill="#64748b" font-size="10.5">C0G/涤纶</text>',

        # NE555 芯片本体
        f'<rect x="{IC_X}" y="{IC_Y}" width="{IC_W}" height="{IC_H}" rx="8" fill="#ffffff" stroke="{SYM}" stroke-width="2.8"/>',
        f'<rect x="{IC_X}" y="{IC_Y}" width="{IC_W}" height="32" rx="6" fill="#eff6ff" stroke="{SYM}" stroke-width="1.5"/>',
        f'<text x="{IC_X + IC_W/2}" y="{IC_Y + 22}" text-anchor="middle" fill="#1d4ed8" font-size="15.5" font-weight="800">IC1: NE555</text>',

        # NE555 顶部引脚：Pin 8 (VCC) & Pin 4 (RESET)
        svg_line(365, Y_VCC, 365, IC_Y, ACCENT_RED, 2.4),
        svg_dot(365, Y_VCC, ACCENT_RED),
        '<text x="365" y="207" text-anchor="middle" fill="#dc2626" font-size="11" font-weight="800">8</text>',
        '<text x="365" y="264" text-anchor="middle" fill="#475569" font-size="11" font-weight="700">VCC</text>',

        svg_line(450, Y_VCC, 450, IC_Y, ACCENT_RED, 2.4),
        svg_dot(450, Y_VCC, ACCENT_RED),
        '<text x="450" y="207" text-anchor="middle" fill="#dc2626" font-size="11" font-weight="800">4</text>',
        '<text x="450" y="264" text-anchor="middle" fill="#475569" font-size="11" font-weight="700">RST</text>',

        # NE555 左侧引脚标注
        '<text x="302" y="249" text-anchor="end" fill="#0f172a" font-size="11" font-weight="800">7</text>',
        '<text x="318" y="259" fill="#475569" font-size="11" font-weight="700">DIS</text>',

        '<text x="302" y="324" text-anchor="end" fill="#0f172a" font-size="11" font-weight="800">6</text>',
        '<text x="318" y="334" fill="#475569" font-size="11" font-weight="700">THR</text>',

        '<text x="302" y="406" text-anchor="end" fill="#0f172a" font-size="11" font-weight="800">2</text>',
        '<text x="318" y="416" fill="#475569" font-size="11" font-weight="700">TRG</text>',

        # NE555 右侧输出 Pin 3 (y=330)
        '<text x="513" y="324" fill="#2563eb" font-size="11" font-weight="800">3</text>',
        '<text x="497" y="334" text-anchor="end" fill="#2563eb" font-size="11.5" font-weight="800">OUT</text>',

        # NE555 底部引脚：Pin 1 (GND) & Pin 5 (CTRL -> C2 10nF -> GND)
        svg_line(365, IC_Y + IC_H, 365, Y_GND),
        svg_dot(365, Y_GND),
        '<text x="365" y="456" text-anchor="middle" fill="#0f172a" font-size="11" font-weight="800">1</text>',
        '<text x="365" y="432" text-anchor="middle" fill="#475569" font-size="11" font-weight="700">GND</text>',

        svg_cap_v(450, IC_Y + IC_H, Y_GND),
        svg_dot(450, Y_GND),
        '<text x="450" y="456" text-anchor="middle" fill="#0f172a" font-size="11" font-weight="800">5</text>',
        '<text x="450" y="432" text-anchor="middle" fill="#475569" font-size="11" font-weight="700">CV</text>',
        '<text x="472" y="492" fill="#0f172a" font-size="12" font-weight="800">C2</text>',
        '<text x="472" y="508" fill="#475569" font-size="11">10nF (103)</text>',

        # Pin 3 -> R3 (100Ω) -> Q1/Q2 基极
        svg_resistor_h(IC_X + IC_W, 615, 330),
        '<text x="560" y="312" text-anchor="middle" fill="#0f172a" font-size="12.5" font-weight="800">R3 100Ω</text>',
        svg_dot(615, 330),
        svg_line(615, q1["B"][1], 615, q2["B"][1]),
        svg_line(615, q1["B"][1], q1["B"][0], q1["B"][1]),
        svg_line(615, q2["B"][1], q2["B"][0], q2["B"][1]),

        # Q1 (S8050) & Q2 (S8550)
        q1_svg,
        '<text x="646" y="218" fill="#0f172a" font-size="13" font-weight="800">Q1</text>',
        '<text x="630" y="233" fill="#475569" font-size="11.5">S8050</text>',

        q2_svg,
        '<text x="646" y="448" fill="#0f172a" font-size="13" font-weight="800">Q2</text>',
        '<text x="630" y="463" fill="#475569" font-size="11.5">S8550</text>',

        # Q1 C -> +12V, Q2 C -> GND, Q1 E <-> Q2 E 输出节点
        svg_line(q1["C"][0], Y_VCC, q1["C"][0], q1["C"][1], ACCENT_RED, 2.4),
        svg_dot(q1["C"][0], Y_VCC, ACCENT_RED),

        svg_line(q2["C"][0], q2["C"][1], q2["C"][0], Y_GND),
        svg_dot(q2["C"][0], Y_GND),

        svg_line(q1["E"][0], q1["E"][1], q2["E"][0], q2["E"][1]),
        svg_dot(q1["E"][0], 330, ACCENT_PURPLE, 4.8),

        # 钳位二极管 D1, D2 (x=785)
        svg_line(q1["E"][0], 330, 880, 330),
        svg_dot(785, 330, ACCENT_PURPLE),
        svg_diode_v_up(785, Y_VCC, 330, ACCENT_PURPLE),
        svg_dot(785, Y_VCC, ACCENT_RED),
        '<text x="802" y="230" fill="#7c3aed" font-size="12" font-weight="800">D1</text>',
        '<text x="802" y="246" fill="#64748b" font-size="10.5">1N5819</text>',

        svg_diode_v_up(785, 330, Y_GND, ACCENT_PURPLE),
        svg_dot(785, Y_GND),
        '<text x="802" y="438" fill="#7c3aed" font-size="12" font-weight="800">D2</text>',
        '<text x="802" y="454" fill="#64748b" font-size="10.5">1N5819</text>',

        # 测试点 TP1
        '<circle cx="842" cy="330" r="5" fill="#ffffff" stroke="#7c3aed" stroke-width="2.5"/>',
        '<text x="842" y="314" text-anchor="middle" fill="#7c3aed" font-size="11.5" font-weight="800">TP1</text>',
        '<text x="842" y="352" text-anchor="middle" fill="#64748b" font-size="10.5">~10Vpp方波</text>',

        # C5 (0.1uF 隔直) -> R4 (220Ω 阻尼) -> L1 (6.8mH 谐振电感)
        svg_cap_h(880, 945, 330, ACCENT_BLUE),
        '<text x="912" y="302" text-anchor="middle" fill="#0f172a" font-size="12.5" font-weight="800">C5</text>',
        '<text x="912" y="358" text-anchor="middle" fill="#475569" font-size="11">0.1µF/100V</text>',

        svg_resistor_h(945, 1025, 330, SYM),
        '<text x="985" y="308" text-anchor="middle" fill="#0f172a" font-size="12.5" font-weight="800">R4</text>',
        '<text x="985" y="358" text-anchor="middle" fill="#475569" font-size="11">220Ω (1/2W)</text>',

        svg_inductor_h(1025, 1140, 330, ACCENT_GREEN, turns=4),
        '<text x="1082" y="302" text-anchor="middle" fill="#15803d" font-size="13" font-weight="800">L1 6.8mH</text>',
        '<text x="1082" y="358" text-anchor="middle" fill="#15803d" font-size="11">(6.8~8.2mH)</text>',

        # 测试点 TP2（压电片高压谐振点）
        svg_dot(1140, 330, ACCENT_RED, 5.0),
        '<text x="1178" y="314" fill="#dc2626" font-size="12" font-weight="800">TP2 (谐振升压)</text>',
        '<text x="1178" y="332" fill="#dc2626" font-size="11.5" font-weight="700">~35~45 Vpp 正弦</text>',

        # SR04 40kHz T 发射头
        svg_piezo_v(1140, 330, Y_GND, ACCENT_CYAN),
        '<text x="1185" y="425" fill="#0891b2" font-size="14" font-weight="800">SR04 T 头</text>',
        '<text x="1185" y="445" fill="#334155" font-size="12">TCT40-16T</text>',
        '<text x="1185" y="464" fill="#64748b" font-size="11.5">C₀ ≈ 2.2 nF</text>',
        '<text x="1185" y="482" fill="#b45309" font-size="11.5" font-weight="700">粘极轻刀尖</text>',

        # 底部信息卡片区（引脚封装 + 核心参数计算）
        # 卡 1：NE555 DIP-8 俯视引脚图
        '<rect x="40" y="616" width="320" height="182" rx="10" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.5"/>',
        '<text x="200" y="640" text-anchor="middle" fill="#0f172a" font-size="14" font-weight="800">NE555（DIP-8 俯视引脚）</text>',
        '<rect x="145" y="654" width="110" height="118" rx="6" fill="#1e293b" stroke="#0f172a" stroke-width="2"/>',
        '<path d="M 188 654 A 12 12 0 0 0 212 654" fill="#f8fafc" stroke="#94a3b8" stroke-width="1.5"/>',
        '<text x="200" y="718" text-anchor="middle" fill="#e2e8f0" font-size="14" font-weight="700" font-family="monospace">NE555</text>',
        # 左 1-4 脚
        '<text x="136" y="676" text-anchor="end" fill="#0f172a" font-size="12" font-weight="700">1: GND</text>',
        '<text x="136" y="702" text-anchor="end" fill="#2563eb" font-size="12" font-weight="700">2: TRIG</text>',
        '<text x="136" y="728" text-anchor="end" fill="#7c3aed" font-size="12" font-weight="700">3: OUT</text>',
        '<text x="136" y="754" text-anchor="end" fill="#dc2626" font-size="12" font-weight="700">4: RESET</text>',
        # 右 8-5 脚
        '<text x="264" y="676" fill="#dc2626" font-size="12" font-weight="700">8: +12V</text>',
        '<text x="264" y="702" fill="#0f172a" font-size="12" font-weight="700">7: DISCH</text>',
        '<text x="264" y="728" fill="#2563eb" font-size="12" font-weight="700">6: THRES</text>',
        '<text x="264" y="754" fill="#64748b" font-size="12" font-weight="700">5: CTRL</text>',

        # 卡 2：S8050 / S8550 TO-92 引脚图
        '<rect x="380" y="616" width="300" height="182" rx="10" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.5"/>',
        '<text x="530" y="640" text-anchor="middle" fill="#0f172a" font-size="14" font-weight="800">S8050 / S8550（TO-92 面对字面）</text>',
        '<path d="M 476 694 L 584 694 A 54 34 0 0 0 476 694 Z" fill="#1e293b" stroke="#0f172a" stroke-width="2"/>',
        '<rect x="476" y="694" width="108" height="30" rx="2" fill="#1e293b"/>',
        '<text x="530" y="713" text-anchor="middle" fill="#e2e8f0" font-size="13" font-weight="700" font-family="monospace">S8050 / S8550</text>',
        svg_line(496, 724, 496, 760, "#475569", 3.5),
        svg_line(530, 724, 530, 760, "#475569", 3.5),
        svg_line(564, 724, 564, 760, "#475569", 3.5),
        '<text x="496" y="778" text-anchor="middle" fill="#16a34a" font-size="12.5" font-weight="800">1: E</text>',
        '<text x="530" y="778" text-anchor="middle" fill="#2563eb" font-size="12.5" font-weight="800">2: B</text>',
        '<text x="564" y="778" text-anchor="middle" fill="#dc2626" font-size="12.5" font-weight="800">3: C</text>',
        '<text x="530" y="793" text-anchor="middle" fill="#64748b" font-size="10.5">（注意：美标 2N3904 为 E-B-C，S8050 同为 E-B-C）</text>',

        # 卡 3：核心参数与调试要点
        '<rect x="700" y="616" width="556" height="182" rx="10" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.5"/>',
        '<text x="720" y="642" fill="#0f172a" font-size="14.5" font-weight="800">核心公式与安全校核</text>',
        '<g font-size="12.5" fill="#334155">',
        '<text x="720" y="668">• 振荡频率：f ≈ 1.44 / [(R1 + 2·(R2 + RP1)) · C1]  →  RP1 = 7.5kΩ 时精确输出 <tspan font-weight="800" fill="#2563eb">40.0 kHz</tspan></text>',
        '<text x="720" y="692">• 匹配电感：L1 = 1 / [(2πf)² · C₀]  →  40kHz / 2.2nF 对应 <tspan font-weight="800" fill="#15803d">7.2 mH</tspan>（实选 6.8mH 或 8.2mH）</text>',
        '<text x="720" y="716">• 电压校核：R4 = 220Ω 时，谐振电流约 6~10 mA，探头电压约 <tspan font-weight="800" fill="#dc2626">35~45 Vpp</tspan>（&lt;60Vpp 安全）</text>',
        '<text x="720" y="740">• 无电感替代：手头暂时没 6.8mH 电感时，可先短接 L1 直接测试，但振幅仅为有电感时的 1/4。</text>',
        '<text x="720" y="764" fill="#b45309" font-weight="700">• 实操建议：先不粘刀片用「水滴法」调出 40kHz 雾化，再粘极轻刀尖并顺时针加大 RP1 向下扫频！</text>',
        '</g>',

        '</svg>',
    ]
    return "\n".join(parts)


# =============================================================================
# 图 3：方案二完整原理图（SG3525 + IRFZ44N 推挽升压驱动 40kHz 50W 清洗振子）
# =============================================================================

def build_plan2_schematic_svg() -> str:
    W, H = 1280, 800

    Y_VCC = 140
    Y_GND = 535

    q1_svg, q1 = svg_nmos(625, 250)
    q2_svg, q2 = svg_nmos(625, 420)

    # 高频升压变压器 T1（初级中心抽头 x=780，铁芯 x=805/813，次级 x=838）
    TX_P = 780
    TX_S = 838

    def v_coil(x: float, y_top: float, n: int, r: float, right_bulge: bool, color: str) -> str:
        sweep = 1 if right_bulge else 0
        arcs = " ".join(
            f"A {r} {r} 0 0 {sweep} {x} {y_top + (i + 1) * 2 * r:.1f}"
            for i in range(n)
        )
        return f'<path d="M {x} {y_top:.1f} {arcs}" fill="none" stroke="{color}" stroke-width="2.8" stroke-linecap="round"/>'

    parts = [
        f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg">',
        f'<rect width="{W}" height="{H}" fill="#ffffff"/>',

        # 标题栏
        f'<rect x="24" y="18" width="{W - 48}" height="68" rx="12" fill="#0f172a"/>',
        '<text x="48" y="48" fill="#ffffff" font-size="21.5" font-weight="800">方案二：实用级 40kHz 50W 超声波美工刀驱动原理图（SG3525 + 双 MOS 推挽升压）</text>',
        '<text x="48" y="72" fill="#94a3b8" font-size="13.5">12V/5A 输入 → EE28 高频变压器升压至 ~250 Vrms → 驱动 40kHz 50W 朗之万清洗振子（真正可切 PLA/ABS/亚克力）</text>',

        # 区域分区框
        '<rect x="40" y="102" width="430" height="475" rx="10" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.4" stroke-dasharray="6 4"/>',
        '<text x="56" y="122" fill="#2563eb" font-size="13" font-weight="800">① SG3525 互补 PWM 发生级（28~45kHz 带死区）</text>',

        '<rect x="490" y="102" width="320" height="475" rx="10" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.4" stroke-dasharray="6 4"/>',
        '<text x="506" y="122" fill="#7c3aed" font-size="13" font-weight="800">② 12V 大电流推挽功率级</text>',

        '<rect x="822" y="102" width="434" height="475" rx="10" fill="#fef2f2" stroke="#fca5a5" stroke-width="1.6" stroke-dasharray="6 4"/>',
        '<text x="838" y="122" fill="#dc2626" font-size="13" font-weight="800">③ 高压高频次级（⚡200~350 Vrms 注意隔离防触电）</text>',

        # 电源轨 & 地轨
        svg_vcc(86, Y_VCC, "+12V (≥5A)"),
        svg_line(86, Y_VCC, 780, Y_VCC, ACCENT_RED, 3.0),
        svg_line(86, Y_GND, 665, Y_GND, WIRE, 3.0),
        svg_gnd(86, Y_GND),
        svg_gnd(637, Y_GND),

        # 输入大滤波电解电容
        svg_dot(86, Y_VCC, ACCENT_RED),
        svg_ecap_v(86, Y_VCC, Y_GND),
        svg_dot(86, Y_GND),
        '<text x="54" y="330" text-anchor="middle" fill="#0f172a" font-size="12" font-weight="800">C_in</text>',
        '<text x="54" y="346" text-anchor="middle" fill="#475569" font-size="11">1000µF</text>',
        '<text x="54" y="362" text-anchor="middle" fill="#64748b" font-size="10.5">25V</text>',

        # SG3525 模块框
        '<rect x="195" y="195" width="235" height="285" rx="8" fill="#ffffff" stroke="#0f172a" stroke-width="2.8"/>',
        '<rect x="195" y="195" width="235" height="34" rx="6" fill="#eff6ff" stroke="#0f172a" stroke-width="1.5"/>',
        '<text x="312" y="217" text-anchor="middle" fill="#1d4ed8" font-size="15.5" font-weight="800">IC1: SG3525A</text>',

        # VCC (Pin 15, 13) -> +12V
        svg_line(270, Y_VCC, 270, 195, ACCENT_RED, 2.4),
        svg_dot(270, Y_VCC, ACCENT_RED),
        '<text x="270" y="187" text-anchor="middle" fill="#dc2626" font-size="11" font-weight="800">13, 15</text>',
        '<text x="270" y="246" text-anchor="middle" fill="#475569" font-size="11" font-weight="700">Vc / Vin</text>',

        # GND (Pin 12, 10) -> GND
        svg_line(270, 480, 270, Y_GND),
        svg_dot(270, Y_GND),
        '<text x="270" y="497" text-anchor="middle" fill="#0f172a" font-size="11" font-weight="800">12, 10</text>',
        '<text x="270" y="470" text-anchor="middle" fill="#475569" font-size="11" font-weight="700">GND / SD</text>',

        # 软启动电容 Pin 8 (SS)
        svg_cap_v(355, 480, Y_GND),
        svg_dot(355, Y_GND),
        '<text x="355" y="497" text-anchor="middle" fill="#0f172a" font-size="11" font-weight="800">8</text>',
        '<text x="355" y="470" text-anchor="middle" fill="#475569" font-size="11" font-weight="700">SS</text>',
        '<text x="392" y="512" fill="#475569" font-size="11">C_ss 4.7µF</text>',

        # 定时元件：Pin 6 (RT) -> R_t 10k + RP1 10k -> GND; Pin 5 (CT) -> 2.2nF -> GND; Pin 7 (RD) -> 100Ω -> Pin 5
        # Pin 6 y=280
        svg_line(145, 280, 195, 280),
        '<text x="188" y="274" text-anchor="end" fill="#0f172a" font-size="11" font-weight="800">6</text>',
        '<text x="203" y="284" fill="#475569" font-size="11" font-weight="700">RT</text>',
        svg_resistor_v(145, 280, 385, ACCENT_AMBER),
        svg_line(145, 385, 145, Y_GND),
        svg_dot(145, Y_GND),
        '<text x="130" y="325" text-anchor="end" fill="#b45309" font-size="11.5" font-weight="800">RT</text>',
        '<text x="130" y="340" text-anchor="end" fill="#b45309" font-size="10.5">8.2k+10k</text>',
        '<text x="130" y="354" text-anchor="end" fill="#64748b" font-size="10">(调频)</text>',

        # Pin 5 y=360 (CT) & Pin 7 y=410 (RD)
        svg_line(170, 360, 195, 360),
        '<text x="188" y="354" text-anchor="end" fill="#0f172a" font-size="11" font-weight="800">5</text>',
        '<text x="203" y="364" fill="#475569" font-size="11" font-weight="700">CT</text>',
        svg_cap_v(170, 415, Y_GND, ACCENT_BLUE),
        svg_line(170, 360, 170, 415),
        svg_dot(170, Y_GND),
        '<text x="160" y="476" text-anchor="end" fill="#2563eb" font-size="11" font-weight="800">CT 2.2nF</text>',

        # Pin 7 -> RD 100Ω -> Pin 5 节点
        svg_line(170, 395, 195, 395),
        svg_dot(170, 395),
        '<text x="188" y="409" text-anchor="end" fill="#0f172a" font-size="11" font-weight="800">7</text>',
        '<text x="203" y="400" fill="#475569" font-size="10.5" font-weight="700">RD(100Ω)</text>',

        # SG3525 内部功能说明
        '<text x="312" y="320" text-anchor="middle" fill="#64748b" font-size="11.5">f ≈ 1 / [C_T · (0.7·R_T + 3·R_D)]</text>',
        '<text x="312" y="340" text-anchor="middle" fill="#2563eb" font-size="11.5" font-weight="700">OUT A / OUT B 180° 互补</text>',
        '<text x="312" y="360" text-anchor="middle" fill="#15803d" font-size="11">内置死区防 MOS 直通炸管</text>',
        '<text x="312" y="428" text-anchor="middle" fill="#64748b" font-size="10.5">Pin 9(COMP) 与 Pin 1,2 接成最大占空比</text>',

        # OUT A (Pin 11) -> Rg1 10Ω -> Q1 Gate
        '<text x="422" y="262" text-anchor="end" fill="#7c3aed" font-size="11.5" font-weight="800">OUT A</text>',
        '<text x="438" y="252" fill="#7c3aed" font-size="11" font-weight="800">11</text>',
        svg_resistor_h(430, q1["G"][0], q1["G"][1], SYM),
        '<text x="512" y="242" text-anchor="middle" fill="#0f172a" font-size="12" font-weight="800">Rg1 10Ω</text>',
        # 下拉电阻 10k
        svg_dot(565, q1["G"][1]),
        svg_resistor_v(565, q1["G"][1], 320),
        svg_line(565, 320, 565, Y_GND, WIRE, 1.8, "3 3"),
        '<text x="553" y="302" text-anchor="end" fill="#64748b" font-size="10.5">10k</text>',

        # OUT B (Pin 14) -> Rg2 10Ω -> Q2 Gate
        '<text x="422" y="432" text-anchor="end" fill="#7c3aed" font-size="11.5" font-weight="800">OUT B</text>',
        '<text x="438" y="422" fill="#7c3aed" font-size="11" font-weight="800">14</text>',
        svg_resistor_h(430, q2["G"][0], q2["G"][1], SYM),
        '<text x="512" y="412" text-anchor="middle" fill="#0f172a" font-size="12" font-weight="800">Rg2 10Ω</text>',
        svg_dot(565, q2["G"][1]),
        svg_resistor_v(565, q2["G"][1], 492),
        svg_line(565, 492, 565, Y_GND),
        svg_dot(565, Y_GND),
        '<text x="553" y="472" text-anchor="end" fill="#64748b" font-size="10.5">10k</text>',

        # MOSFET Q1 & Q2
        q1_svg,
        '<text x="660" y="242" fill="#0f172a" font-size="13" font-weight="800">Q1</text>',
        '<text x="660" y="258" fill="#475569" font-size="11.5">IRFZ44N</text>',

        q2_svg,
        '<text x="660" y="412" fill="#0f172a" font-size="13" font-weight="800">Q2</text>',
        '<text x="660" y="428" fill="#475569" font-size="11.5">IRFZ44N</text>',

        # Q1/Q2 源极接地
        svg_line(q1["S"][0], q1["S"][1], q1["S"][0], 335),
        svg_line(q1["S"][0], 335, 668, 335),
        svg_line(668, 335, 668, Y_GND),
        svg_dot(668, Y_GND),
        svg_line(q2["S"][0], q2["S"][1], q2["S"][0], Y_GND),
        svg_dot(q2["S"][0], Y_GND),

        # 变压器 T1 初级绕组（中心抽头接 +12V）
        # 上绕组 5T: y=216..288，下绕组 5T: y=312..384
        svg_line(q1["D"][0], q1["D"][1], TX_P, q1["D"][1]),
        v_coil(TX_P, 216, 4, 9.0, True, ACCENT_BLUE),
        svg_line(TX_P, 288, TX_P, 312),
        svg_dot(TX_P, 300, ACCENT_RED, 4.8),
        # 中心抽头走线到 +12V
        svg_line(TX_P, 300, 735, 300, ACCENT_RED, 2.8),
        svg_line(735, 300, 735, Y_VCC, ACCENT_RED, 2.8),
        svg_dot(735, Y_VCC, ACCENT_RED),
        '<text x="728" y="294" text-anchor="end" fill="#dc2626" font-size="11.5" font-weight="800">中心抽头+12V</text>',

        v_coil(TX_P, 312, 4, 9.0, True, ACCENT_BLUE),
        svg_line(q2["D"][0], q2["D"][1], TX_P, q2["D"][1]),

        # 铁氧体磁芯双竖线
        svg_line(806, 206, 806, 405, SYM, 3.0),
        svg_line(814, 206, 814, 405, SYM, 3.0),
        '<text x="810" y="192" text-anchor="middle" fill="#0f172a" font-size="13" font-weight="800">T1 (EE28)</text>',
        '<text x="765" y="424" text-anchor="middle" fill="#2563eb" font-size="11.5" font-weight="700">初级 5T+5T</text>',

        # 变压器次级绕组（90T~110T）
        v_coil(TX_S, 216, 9, 9.5, False, ACCENT_RED),
        '<text x="866" y="424" fill="#dc2626" font-size="11.5" font-weight="700">次级 90~110T</text>',

        # 次级顶部 -> 匹配电感 Lm (1.5~2.2mH) -> 50W 朗之万换能器 -> 次级底部
        svg_line(TX_S, 216, 910, 216, ACCENT_RED, 2.6),
        svg_inductor_h(910, 1055, 216, ACCENT_GREEN, turns=5),
        '<text x="982" y="186" text-anchor="middle" fill="#15803d" font-size="13.5" font-weight="800">Lm 1.5~2.2 mH</text>',
        '<text x="982" y="246" text-anchor="middle" fill="#475569" font-size="11">开气隙磁芯 / 铁粉芯</text>',
        '<text x="982" y="262" text-anchor="middle" fill="#475569" font-size="11">(线径 ≥ 0.4mm)</text>',

        svg_line(1055, 216, 1115, 216, ACCENT_RED, 2.6),
        svg_piezo_v(1115, 216, 387, ACCENT_CYAN),
        svg_line(TX_S, 387, 1115, 387, ACCENT_RED, 2.6),

        # 50W 换能器标注
        '<text x="1160" y="274" fill="#0891b2" font-size="14.5" font-weight="800">40kHz 50W</text>',
        '<text x="1160" y="294" fill="#0891b2" font-size="13.5" font-weight="800">朗之万振子</text>',
        '<text x="1160" y="314" fill="#334155" font-size="11.5">C₀ ≈ 3.5~5 nF</text>',
        '<text x="1160" y="332" fill="#dc2626" font-size="11.5" font-weight="700">200~350 Vrms</text>',
        '<text x="1160" y="350" fill="#15803d" font-size="11.5" font-weight="700">配铝变幅杆+刀夹</text>',

        # 高压警示盒（次级区内下方）
        '<rect x="842" y="446" width="394" height="114" rx="8" fill="#ffffff" stroke="#ef4444" stroke-width="1.8"/>',
        '<text x="860" y="470" fill="#dc2626" font-size="13.5" font-weight="800">⚡ 高频高压安全规范（务必遵守）</text>',
        '<g font-size="12" fill="#7f1d1d">',
        '<text x="860" y="492">1. 次级完全浮地隔离，严禁与 12V 初级 GND 共地。</text>',
        '<text x="860" y="512">2. 压电振子金属外壳通常连到一极，手柄必须绝缘封装！</text>',
        '<text x="860" y="532">3. 振子严禁无刀夹/长时间满功率空烧，以防过热炸瓷片。</text>',
        '<text x="860" y="550">4. 初级 MOSFET 漏极建议加 100V TVS 或 RC 吸收回路。</text>',
        '</g>',

        # 底部三张工程说明卡
        '<rect x="40" y="596" width="386" height="184" rx="10" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.5"/>',
        '<text x="60" y="622" fill="#0f172a" font-size="14.5" font-weight="800">T1 高频变压器绕制参数</text>',
        '<g font-size="12.5" fill="#334155">',
        '<text x="60" y="648">• 磁芯：EE28 / EC28（PC40 铁氧体，无气隙）</text>',
        '<text x="60" y="672">• 初级：5T + 5T（0.5mm 漆包线 × 3 股并绕）</text>',
        '<text x="60" y="696">• 次级：90T ~ 110T（0.3mm 漆包线单股）</text>',
        '<text x="60" y="720">• 变比：约 1 : 20（12V 推挽 → ~240 Vrms）</text>',
        '<text x="60" y="744">• 绝缘：初/次级间包 3 层马拉胶带（防击穿）</text>',
        '<text x="60" y="766" fill="#2563eb" font-weight="700">• 偷懒方案：直接网购成品 40kHz 50W 驱动板(¥25)</text>',
        '</g>',

        '<rect x="446" y="596" width="396" height="184" rx="10" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.5"/>',
        '<text x="466" y="622" fill="#0f172a" font-size="14.5" font-weight="800">匹配电感 Lm 调谐参考</text>',
        '<g font-size="12.5" fill="#334155">',
        '<text x="466" y="648">• 作用：抵消 50W 振子静电容 C₀，并过滤谐波。</text>',
        '<text x="466" y="672">• 若实测振子 C₀ = 4.0 nF（40kHz）：</text>',
        '<text x="480" y="694" font-weight="800" fill="#15803d">L_m = 1 / [(2π×40k)² × 4nF] ≈ 3.96 mH</text>',
        '<text x="466" y="718">• 实际工程常取偏感性（1.5 ~ 3.5 mH），让电路</text>',
        '<text x="480" y="738">处于弱感性区，降低 MOS 管开关损耗与发热。</text>',
        '<text x="466" y="762" fill="#b45309" font-weight="700">• 磁芯必须开 0.5~1mm 气隙，避免大电流饱和！</text>',
        '</g>',

        '<rect x="862" y="596" width="394" height="184" rx="10" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.5"/>',
        '<text x="882" y="622" fill="#0f172a" font-size="14.5" font-weight="800">成本与进阶建议（DIY 路线图）</text>',
        '<g font-size="12.5" fill="#334155">',
        '<text x="882" y="648">• 第一步（零成本）：用方案一跑通 SR04 探头，</text>',
        '<text x="896" y="668">掌握 40kHz LC 谐振升压与水滴扫频技巧。</text>',
        '<text x="882" y="692">• 第二步（约 ¥40）：购入 40kHz 50W 清洗振子</text>',
        '<text x="896" y="712">+ M10 转接刀夹 + SG3525 推挽驱动，即可实用。</text>',
        '<text x="882" y="736">• 第三步（专业级）：引入电流互感器采样相位，</text>',
        '<text x="896" y="756">用 CD4046 锁相环（PLL）实现切割负载自动追频。</text>',
        '</g>',

        '</svg>',
    ]
    return "\n".join(parts)


def main() -> None:
    parser = argparse.ArgumentParser(description="生成超声波美工刀项目工程图")
    parser.add_argument("--svg", action="store_true", help="同时保留矢量 SVG 文件")
    parser.add_argument("--chrome", type=str, default=None, help="手动指定 Chrome 路径")
    args = parser.parse_args()

    chrome_bin = find_chrome(args.chrome)
    tasks = [
        ("sr04_salvage_and_overview", build_salvage_overview_svg(), 1240, 820),
        ("schematic_plan1_sr04_driver", build_plan1_schematic_svg(), 1280, 820),
        ("schematic_plan2_50w_cutter", build_plan2_schematic_svg(), 1280, 800),
    ]

    for name, svg, w, h in tasks:
        if args.svg:
            svg_path = OUT_DIR / f"{name}.svg"
            svg_path.write_text(svg, encoding="utf-8")
            print(f"[SVG] {svg_path}")

        png_path = OUT_DIR / f"{name}.png"
        html = wrap_html(svg, w, h)
        render_html_to_png(chrome_bin, html, png_path, w, h)
        print(f"[PNG] {png_path} ({w * 2}x{h * 2})")


if __name__ == "__main__":
    main()
