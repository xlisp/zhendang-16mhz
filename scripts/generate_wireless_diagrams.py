#!/usr/bin/env python3
"""
生成 16 MHz 简易无线语音收发（无线打电话/对讲）系统的全部高清工程图：
  1. wireless_system_overview.png — 系统总架构、各级波形演变与 单工→对讲→全双工打电话 演进图
  2. schematic_am_transmitter.png — 16 MHz AM 发射端完整原理图（直连已验证方案二 OUT，5V 供电）
  3. schematic_am_receiver.png    — 16 MHz AM 接收端完整原理图（Cascode 高放 + 微偏置检波 + LM386）

运行方式：
  python3 scripts/generate_wireless_diagrams.py
  python3 scripts/generate_wireless_diagrams.py --svg
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

from generate_diagrams import (
    ACCENT_AMBER,
    ACCENT_BLUE,
    ACCENT_GREEN,
    ACCENT_RED,
    MUTED,
    ROOT_DIR,
    SYM,
    WIRE,
    find_chrome,
    render_html_to_png,
    svg_cap_h,
    svg_cap_v,
    svg_dot,
    svg_gnd,
    svg_line,
    svg_npn_bjt,
    svg_resistor_h,
    svg_resistor_v,
    svg_sot23_box,
    svg_vcc,
    wrap_html,
)

ACCENT_PURPLE = "#7c3aed"
ACCENT_CYAN = "#0891b2"


# =============================================================================
# 扩展射频与音频 SVG 元件符号库
# =============================================================================

def svg_inductor_v(x: float, y1: float, y2: float, color: str = ACCENT_GREEN) -> str:
    """竖直电感线圈（4 匝半圆弧）。"""
    ym = (y1 + y2) / 2
    r = 7.0
    top = ym - 4 * r
    bot = ym + 4 * r
    arcs = " ".join(f"A {r} {r} 0 0 1 {x} {top + (i + 1) * 2 * r:.1f}" for i in range(4))
    return "\n".join([
        svg_line(x, y1, x, top, WIRE, 2.4),
        f'<path d="M {x} {top:.1f} {arcs}" fill="none" stroke="{color}" stroke-width="2.6" stroke-linecap="round"/>',
        svg_line(x, bot, x, y2, WIRE, 2.4),
    ])


def svg_trimmer_cap_v(x: float, y1: float, y2: float, color: str = ACCENT_AMBER) -> str:
    """竖直可调微调电容（带斜向调节箭头）。"""
    ym = (y1 + y2) / 2
    return "\n".join([
        svg_cap_v(x, y1, y2, color),
        svg_line(x - 16, ym + 14, x + 16, ym - 14, color, 2.0),
        f'<polygon points="{x + 17},{ym - 15} {x + 9},{ym - 14} {x + 14},{ym - 7}" fill="{color}"/>',
    ])


def svg_ecap_v(x: float, y1: float, y2: float, plus_top: bool = True, color: str = SYM) -> str:
    """竖直电解电容（带 + 号极性标注与弯极板）。"""
    ym = (y1 + y2) / 2
    if plus_top:
        return "\n".join([
            svg_line(x, y1, x, ym - 5, WIRE, 2.4),
            svg_line(x - 14, ym - 5, x + 14, ym - 5, color, 3.0),
            f'<path d="M {x - 14} {ym + 7} Q {x} {ym + 1} {x + 14} {ym + 7}" fill="none" stroke="{color}" stroke-width="2.8" stroke-linecap="round"/>',
            svg_line(x, ym + 5, x, y2, WIRE, 2.4),
            f'<text x="{x - 17}" y="{ym - 9}" text-anchor="middle" fill="{ACCENT_RED}" font-size="13" font-weight="800">+</text>',
        ])
    return "\n".join([
        svg_line(x, y1, x, ym - 5, WIRE, 2.4),
        f'<path d="M {x - 14} {ym - 7} Q {x} {ym - 1} {x + 14} {ym - 7}" fill="none" stroke="{color}" stroke-width="2.8" stroke-linecap="round"/>',
        svg_line(x - 14, ym + 5, x + 14, ym + 5, color, 3.0),
        svg_line(x, ym + 5, x, y2, WIRE, 2.4),
        f'<text x="{x - 17}" y="{ym + 18}" text-anchor="middle" fill="{ACCENT_RED}" font-size="13" font-weight="800">+</text>',
    ])


def svg_ecap_h(x1: float, x2: float, y: float, plus_left: bool = True, color: str = SYM) -> str:
    """水平电解电容（带 + 号极性标注）。"""
    xm = (x1 + x2) / 2
    if plus_left:
        return "\n".join([
            svg_line(x1, y, xm - 5, y, WIRE, 2.4),
            svg_line(xm - 5, y - 14, xm - 5, y + 14, color, 3.0),
            f'<path d="M {xm + 7} {y - 14} Q {xm + 1} {y} {xm + 7} {y + 14}" fill="none" stroke="{color}" stroke-width="2.8" stroke-linecap="round"/>',
            svg_line(xm + 5, y, x2, y, WIRE, 2.4),
            f'<text x="{xm - 14}" y="{y - 11}" text-anchor="middle" fill="{ACCENT_RED}" font-size="13" font-weight="800">+</text>',
        ])
    return "\n".join([
        svg_line(x1, y, xm - 5, y, WIRE, 2.4),
        f'<path d="M {xm - 7} {y - 14} Q {xm - 1} {y} {xm - 7} {y + 14}" fill="none" stroke="{color}" stroke-width="2.8" stroke-linecap="round"/>',
        svg_line(xm + 5, y - 14, xm + 5, y + 14, color, 3.0),
        svg_line(xm + 5, y, x2, y, WIRE, 2.4),
        f'<text x="{xm + 14}" y="{y - 11}" text-anchor="middle" fill="{ACCENT_RED}" font-size="13" font-weight="800">+</text>',
    ])


def svg_diode_h(x1: float, x2: float, y: float, color: str = ACCENT_PURPLE) -> str:
    """水平检波二极管（阳极在左，阴极在右）。"""
    xm = (x1 + x2) / 2
    return "\n".join([
        svg_line(x1, y, xm - 10, y, WIRE, 2.4),
        f'<polygon points="{xm - 10},{y - 11} {xm - 10},{y + 11} {xm + 10},{y}" fill="#f5f3ff" stroke="{color}" stroke-width="2.4" stroke-linejoin="round"/>',
        svg_line(xm + 10, y - 12, xm + 10, y + 12, color, 3.0),
        svg_line(xm + 10, y, x2, y, WIRE, 2.4),
    ])


def svg_mic(cx: float, cy: float) -> str:
    """驻极体话筒符号（右侧引出两脚：上 +、下 -）。"""
    return "\n".join([
        f'<circle cx="{cx}" cy="{cy}" r="21" fill="#fffbeb" stroke="{ACCENT_AMBER}" stroke-width="2.6"/>',
        svg_line(cx - 21, cy - 17, cx - 21, cy + 17, ACCENT_AMBER, 4.0),
        f'<text x="{cx + 2}" y="{cy + 4}" text-anchor="middle" fill="#92400e" font-size="11.5" font-weight="800">MIC</text>',
        f'<text x="{cx + 25}" y="{cy - 10}" fill="{ACCENT_RED}" font-size="12" font-weight="800">+</text>',
        f'<text x="{cx + 25}" y="{cy + 20}" fill="{MUTED}" font-size="13" font-weight="800">−</text>',
    ])


def svg_antenna(x: float, y: float, color: str = ACCENT_BLUE) -> str:
    """经典 V 形拉杆/导线天线符号（底部接点在 x, y）。"""
    return "\n".join([
        svg_line(x, y, x, y - 44, color, 2.6),
        svg_line(x - 15, y - 44, x, y - 26, color, 2.6),
        svg_line(x + 15, y - 44, x, y - 26, color, 2.6),
        svg_line(x - 15, y - 44, x + 15, y - 44, color, 2.2),
    ])


def svg_speaker(x: float, y: float) -> str:
    """8Ω 扬声器符号（左侧两接点位于 (x, y-12) 与 (x, y+12)）。"""
    return "\n".join([
        f'<rect x="{x}" y="{y - 16}" width="14" height="32" rx="2" fill="#f1f5f9" stroke="{SYM}" stroke-width="2.4"/>',
        f'<polygon points="{x + 14},{y - 16} {x + 34},{y - 28} {x + 34},{y + 28} {x + 14},{y + 16}" fill="#e0f2fe" stroke="{SYM}" stroke-width="2.4" stroke-linejoin="round"/>',
        f'<path d="M {x + 41} {y - 11} Q {x + 48} {y} {x + 41} {y + 11}" fill="none" stroke="{ACCENT_BLUE}" stroke-width="2.2" stroke-linecap="round"/>',
        f'<path d="M {x + 47} {y - 18} Q {x + 57} {y} {x + 47} {y + 18}" fill="none" stroke="{ACCENT_BLUE}" stroke-width="2.0" stroke-linecap="round"/>',
    ])


def svg_pot_v(x: float, y1: float, y2: float, wiper_x: float) -> tuple[str, float]:
    """竖直电位器，滑动端向右引出至 wiper_x，返回 (svg, ym)。"""
    ym = (y1 + y2) / 2
    svg = "\n".join([
        svg_resistor_v(x, y1, y2, SYM),
        svg_line(x + 11, ym, wiper_x, ym, WIRE, 2.4),
        f'<polygon points="{x + 9},{ym} {x + 19},{ym - 5} {x + 19},{ym + 5}" fill="{ACCENT_BLUE}"/>',
    ])
    return svg, ym


def svg_tp_badge(x: float, y: float, label: str, color: str = ACCENT_PURPLE) -> str:
    """测试点胶囊标注（供示波器逐级调试）。"""
    # 按中英文字符粗略估算宽度
    w = sum(11.5 if ord(ch) > 127 else 6.8 for ch in label) + 18
    return "\n".join([
        f'<rect x="{x - w/2:.1f}" y="{y - 10:.1f}" width="{w:.1f}" height="20" rx="10" fill="#ffffff" stroke="{color}" stroke-width="1.8"/>',
        f'<text x="{x:.1f}" y="{y + 4:.1f}" text-anchor="middle" fill="{color}" font-size="11" font-weight="800">{label}</text>',
    ])


def svg_wave_sine(x: float, y: float, w: float, h: float, cycles: float, color: str) -> str:
    pts = []
    steps = 80
    for i in range(steps + 1):
        px = x + w * i / steps
        py = y + h / 2 - (h / 2 - 2) * math.sin(2 * math.pi * cycles * i / steps)
        pts.append(f"{px:.1f},{py:.1f}")
    return f'<polyline points="{" ".join(pts)}" fill="none" stroke="{color}" stroke-width="2.0" stroke-linecap="round"/>'


def svg_wave_am(x: float, y: float, w: float, h: float, color: str) -> str:
    """绘制经典 AM 调幅波（载波被语音正弦包络调制）。"""
    pts = []
    env_top = []
    env_bot = []
    steps = 160
    amp = h / 2 - 2
    for i in range(steps + 1):
        t = i / steps
        px = x + w * t
        env = 0.45 + 0.50 * math.sin(2 * math.pi * 1.5 * t - 0.5)
        py = y + h / 2 - amp * env * math.sin(2 * math.pi * 18 * t)
        pts.append(f"{px:.1f},{py:.1f}")
        if i % 4 == 0:
            env_top.append(f"{px:.1f},{y + h/2 - amp * env:.1f}")
            env_bot.append(f"{px:.1f},{y + h/2 + amp * env:.1f}")
    return "\n".join([
        f'<polyline points="{" ".join(pts)}" fill="none" stroke="{color}" stroke-width="1.4"/>',
        f'<polyline points="{" ".join(env_top)}" fill="none" stroke="{ACCENT_RED}" stroke-width="1.6" stroke-dasharray="3,2"/>',
        f'<polyline points="{" ".join(env_bot)}" fill="none" stroke="{ACCENT_RED}" stroke-width="1.6" stroke-dasharray="3,2"/>',
    ])


# =============================================================================
# 图 1：16 MHz 简易无线语音系统总架构 & 演进路线图
# =============================================================================

def build_system_overview_svg() -> str:
    w, h = 1360, 780
    return f"""<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <marker id="arrBlue" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="{ACCENT_BLUE}"/>
    </marker>
    <marker id="arrAmber" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="{ACCENT_AMBER}"/>
    </marker>
    <marker id="arrGreen" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="{ACCENT_GREEN}"/>
    </marker>
  </defs>

  <rect width="{w}" height="{h}" fill="#ffffff"/>
  <rect x="0" y="0" width="{w}" height="60" fill="#0f172a"/>
  <text x="28" y="38" fill="#ffffff" font-size="21" font-weight="700">16 MHz 简易无线语音通话系统总架构（基于已验证方案二 · 5V 供电）</text>
  <text x="1332" y="36" text-anchor="end" fill="#38bdf8" font-size="13.5" font-weight="600">AM 调幅发射 + Cascode 高放接收 · 单工 → 对讲 → 全双工演进</text>

  <!-- 上半区：完整信号链路框图 -->
  <rect x="24" y="78" width="1312" height="390" rx="14" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.6"/>
  <text x="44" y="106" fill="#0f172a" font-size="16" font-weight="800">一、单工无线语音收发完整信号链（含各级示波器实测波形对照）</text>

  <!-- 发射端大框 -->
  <rect x="42" y="122" width="582" height="328" rx="12" fill="#fffbeb" fill-opacity="0.55" stroke="#f59e0b" stroke-width="1.8" stroke-dasharray="6,4"/>
  <text x="58" y="146" fill="#b45309" font-size="14.5" font-weight="800">发射端 TX（5V 供电 · 约 10 mA · 微功率实验级）</text>

  <!-- 方案二 已验证模块 -->
  <rect x="62" y="164" width="218" height="96" rx="10" fill="#dcfce7" stroke="#16a34a" stroke-width="2.2"/>
  <text x="171" y="188" text-anchor="middle" fill="#14532d" font-size="13.5" font-weight="800">已验证：方案二 (Q1+Q2)</text>
  <text x="171" y="207" text-anchor="middle" fill="#15803d" font-size="12" font-weight="700">16.000 MHz 晶振 + 缓冲</text>
  <rect x="92" y="216" width="158" height="32" rx="6" fill="#ffffff" stroke="#86efac"/>
  {svg_wave_sine(100, 220, 142, 24, 9, ACCENT_GREEN)}
  <text x="171" y="274" text-anchor="middle" fill="#15803d" font-size="11.5" font-weight="700">TX-TP1: 1.5 Vpp 等幅载波 ✓</text>

  <!-- 话筒 + Q3 + Q4 -->
  <rect x="62" y="302" width="110" height="84" rx="10" fill="#ffffff" stroke="#d97706" stroke-width="1.8"/>
  <text x="117" y="328" text-anchor="middle" fill="#92400e" font-size="13" font-weight="800">驻极体话筒</text>
  <text x="117" y="348" text-anchor="middle" fill="#78350f" font-size="11.5">人声 300~3.4kHz</text>
  <text x="117" y="368" text-anchor="middle" fill="#b45309" font-size="11.5" font-weight="700">~25 mVpp</text>

  <rect x="200" y="302" width="166" height="84" rx="10" fill="#ffffff" stroke="#d97706" stroke-width="1.8"/>
  <text x="283" y="325" text-anchor="middle" fill="#92400e" font-size="13" font-weight="800">音频前级 + 调幅管</text>
  <text x="283" y="344" text-anchor="middle" fill="#475569" font-size="11.5">Q3 放大 + Q4 射随</text>
  <rect x="218" y="350" width="130" height="28" rx="5" fill="#fffbeb" stroke="#fde68a"/>
  {svg_wave_sine(224, 353, 118, 22, 2.2, ACCENT_AMBER)}
  <text x="283" y="405" text-anchor="middle" fill="#b45309" font-size="11.5" font-weight="700">TX-TP2: V_mod ≈ 2.0V ± 1.0V</text>

  <!-- Q5 集电极调幅功放 -->
  <rect x="404" y="218" width="198" height="140" rx="10" fill="#eff6ff" stroke="#2563eb" stroke-width="2.2"/>
  <text x="503" y="242" text-anchor="middle" fill="#1e3a8a" font-size="13.5" font-weight="800">Q5 集电极调幅功放</text>
  <text x="503" y="261" text-anchor="middle" fill="#1d4ed8" font-size="11.5">16 MHz 谐振回路 L1 // Ct1</text>
  <rect x="420" y="272" width="166" height="48" rx="6" fill="#ffffff" stroke="#93c5fd"/>
  {svg_wave_am(426, 275, 154, 42, ACCENT_BLUE)}
  <text x="503" y="338" text-anchor="middle" fill="#dc2626" font-size="11.5" font-weight="700">TX-TP3: AM 包络 1~6 Vpp</text>
  <text x="503" y="353" text-anchor="middle" fill="#475569" font-size="11">语音控制 16 MHz 振幅！</text>

  <!-- 发射端内部箭头 -->
  <line x1="280" y1="212" x2="342" y2="212" stroke="{ACCENT_GREEN}" stroke-width="2.6"/>
  <line x1="342" y1="212" x2="342" y2="256" stroke="{ACCENT_GREEN}" stroke-width="2.6"/>
  <line x1="342" y1="256" x2="398" y2="256" stroke="{ACCENT_GREEN}" stroke-width="2.6" marker-end="url(#arrGreen)"/>

  <line x1="172" y1="344" x2="194" y2="344" stroke="{ACCENT_AMBER}" stroke-width="2.4" marker-end="url(#arrAmber)"/>
  <line x1="366" y1="344" x2="384" y2="344" stroke="{ACCENT_AMBER}" stroke-width="2.4"/>
  <line x1="384" y1="344" x2="384" y2="318" stroke="{ACCENT_AMBER}" stroke-width="2.4"/>
  <line x1="384" y1="318" x2="398" y2="318" stroke="{ACCENT_AMBER}" stroke-width="2.4" marker-end="url(#arrAmber)"/>

  <!-- 空中无线传播区 -->
  <g transform="translate(632, 172)">
    {svg_antenna(24, 114, ACCENT_BLUE)}
    {svg_antenna(92, 114, ACCENT_BLUE)}
    <path d="M 42 74 Q 58 62 74 74" fill="none" stroke="#dc2626" stroke-width="2.2" stroke-dasharray="4,3"/>
    <path d="M 38 90 Q 58 76 78 90" fill="none" stroke="#dc2626" stroke-width="2.2" stroke-dasharray="4,3"/>
    <path d="M 42 106 Q 58 94 74 106" fill="none" stroke="#dc2626" stroke-width="2.2" stroke-dasharray="4,3"/>
    <text x="58" y="34" text-anchor="middle" fill="#dc2626" font-size="13" font-weight="800">16 MHz</text>
    <text x="58" y="50" text-anchor="middle" fill="#dc2626" font-size="12" font-weight="700">AM 无线电波</text>
    <text x="58" y="138" text-anchor="middle" fill="#475569" font-size="11.5" font-weight="700">室内 3 ~ 15 米</text>
    <text x="58" y="155" text-anchor="middle" fill="#64748b" font-size="11">两端各 1 米导线</text>
  </g>
  <line x1="602" y1="286" x2="656" y2="286" stroke="{ACCENT_BLUE}" stroke-width="2.4"/>

  <!-- 接收端大框 -->
  <rect x="752" y="122" width="564" height="328" rx="12" fill="#f0f9ff" fill-opacity="0.65" stroke="#0284c7" stroke-width="1.8" stroke-dasharray="6,4"/>
  <text x="768" y="146" fill="#0369a1" font-size="14.5" font-weight="800">接收端 RX（5V 供电 · Cascode 高放 + 微偏置检波 + 喇叭）</text>

  <line x1="724" y1="286" x2="770" y2="286" stroke="{ACCENT_BLUE}" stroke-width="2.4" marker-end="url(#arrBlue)"/>

  <!-- RX 模块 1：调谐 + Cascode -->
  <rect x="774" y="176" width="164" height="194" rx="10" fill="#ffffff" stroke="#0284c7" stroke-width="2.0"/>
  <text x="856" y="200" text-anchor="middle" fill="#0c4a6e" font-size="13" font-weight="800">选频 + Cascode高放</text>
  <text x="856" y="219" text-anchor="middle" fill="#0369a1" font-size="11.5">L2//Ct2 → Q6+Q7</text>
  <text x="856" y="236" text-anchor="middle" fill="#0369a1" font-size="11.5">→ L3//Ct3 谐振</text>
  <rect x="788" y="248" width="136" height="44" rx="6" fill="#f8fafc" stroke="#bae6fd"/>
  {svg_wave_am(794, 251, 124, 38, ACCENT_BLUE)}
  <text x="856" y="312" text-anchor="middle" fill="#0369a1" font-size="11.5" font-weight="700">总高频增益 ~35 dB</text>
  <text x="856" y="330" text-anchor="middle" fill="#16a34a" font-size="11" font-weight="700">无米勒效应·不自激</text>
  <text x="856" y="352" text-anchor="middle" fill="#7c3aed" font-size="11" font-weight="700">RX-TP4: 放大 AM 波</text>

  <!-- RX 模块 2：包络检波 -->
  <line x1="938" y1="274" x2="964" y2="274" stroke="{ACCENT_BLUE}" stroke-width="2.4" marker-end="url(#arrBlue)"/>
  <rect x="968" y="176" width="152" height="194" rx="10" fill="#ffffff" stroke="#7c3aed" stroke-width="2.0"/>
  <text x="1044" y="200" text-anchor="middle" fill="#4c1d95" font-size="13" font-weight="800">微偏置包络检波</text>
  <text x="1044" y="219" text-anchor="middle" fill="#6d28d9" font-size="11.5">D1 + 10kΩ // 2.2nF</text>
  <text x="1044" y="236" text-anchor="middle" fill="#6d28d9" font-size="11.5">20µA 预偏置去死区</text>
  <rect x="982" y="248" width="124" height="44" rx="6" fill="#faf5ff" stroke="#ddd6fe"/>
  {svg_wave_sine(988, 253, 112, 34, 2.2, ACCENT_PURPLE)}
  <text x="1044" y="312" text-anchor="middle" fill="#6d28d9" font-size="11.5" font-weight="700">剥离 16 MHz 载波</text>
  <text x="1044" y="330" text-anchor="middle" fill="#475569" font-size="11">还原 300~3400Hz 语音</text>
  <text x="1044" y="352" text-anchor="middle" fill="#7c3aed" font-size="11" font-weight="700">RX-TP5: 纯音频波形</text>

  <!-- RX 模块 3：LM386 喇叭 -->
  <line x1="1120" y1="274" x2="1146" y2="274" stroke="{ACCENT_BLUE}" stroke-width="2.4" marker-end="url(#arrBlue)"/>
  <rect x="1150" y="176" width="148" height="194" rx="10" fill="#ffffff" stroke="#16a34a" stroke-width="2.0"/>
  <text x="1224" y="200" text-anchor="middle" fill="#14532d" font-size="13" font-weight="800">LM386 音频功放</text>
  <text x="1224" y="219" text-anchor="middle" fill="#15803d" font-size="11.5">200× 增益 + 音量旋钮</text>
  <g transform="translate(1196, 272)">
    {svg_speaker(0, 0)}
  </g>
  <text x="1224" y="330" text-anchor="middle" fill="#15803d" font-size="12" font-weight="800">8Ω 0.5W 小喇叭</text>
  <text x="1224" y="352" text-anchor="middle" fill="#7c3aed" font-size="11" font-weight="700">RX-TP6: 清晰听到声音!</text>

  <!-- 下半区：从单工到“无线打电话”的三级演进 -->
  <rect x="24" y="486" width="1312" height="270" rx="14" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.6"/>
  <text x="44" y="514" fill="#0f172a" font-size="16" font-weight="800">二、从「单工传声」升级到「双向对讲」与「全双工无线打电话」的三级路线</text>

  <!-- 卡片 1 -->
  <g transform="translate(44, 532)">
    <rect width="400" height="206" rx="10" fill="#ffffff" stroke="#16a34a" stroke-width="2"/>
    <rect width="400" height="34" rx="10" fill="#dcfce7"/>
    <text x="16" y="22" fill="#14532d" font-size="13.5" font-weight="800">阶段 1（本次主电路）：单工无线传声</text>
    <text x="16" y="58" fill="#0f172a" font-size="12.5" font-weight="700">• 拓扑：A 端（发射机） ━━ 16 MHz ━━► B 端（接收机）</text>
    <text x="16" y="82" fill="#334155" font-size="12">• 元件最少、最容易分步用示波器逐点调通。</text>
    <text x="16" y="104" fill="#334155" font-size="12">• 强烈建议先做完这一套，把 L1/L2/L3 都调谐准到</text>
    <text x="26" y="122" fill="#334155" font-size="12">16.000 MHz，听见清晰声音后再扩展双向！</text>
    <rect x="16" y="142" width="368" height="48" rx="6" fill="#f0fdf4" stroke="#bbf7d0"/>
    <text x="28" y="162" fill="#15803d" font-size="12" font-weight="700">难度：★☆☆ · 成本：约 15~25 元</text>
    <text x="28" y="180" fill="#166534" font-size="11.5">直接复用你已经焊好的方案二 16 MHz 振荡板</text>
  </g>

  <!-- 卡片 2 -->
  <g transform="translate(476, 532)">
    <rect width="412" height="206" rx="10" fill="#ffffff" stroke="#2563eb" stroke-width="2"/>
    <rect width="412" height="34" rx="10" fill="#dbeafe"/>
    <text x="16" y="22" fill="#1e3a8a" font-size="13.5" font-weight="800">阶段 2（最实用）：半双工无线对讲机 (PTT)</text>
    <text x="16" y="58" fill="#0f172a" font-size="12.5" font-weight="700">• 拓扑：A、B 两端各焊 1 套 TX + RX，共用 16 MHz</text>
    <text x="16" y="82" fill="#334155" font-size="12">• 每端只需加 1 个 6 脚双刀双掷开关 (DPDT PTT)：</text>
    <text x="26" y="102" fill="#1d4ed8" font-size="12" font-weight="700">① 按住说话：刀1切天线→TX，刀2把 +5V 给 TX</text>
    <text x="26" y="122" fill="#0369a1" font-size="12" font-weight="700">② 松开收听：刀1切天线→RX，刀2把 +5V 给 RX</text>
    <rect x="16" y="142" width="380" height="48" rx="6" fill="#eff6ff" stroke="#bfdbfe"/>
    <text x="28" y="162" fill="#1d4ed8" font-size="12" font-weight="700">为什么不能同频同时开 TX 和 RX？</text>
    <text x="28" y="180" fill="#1e40af" font-size="11.5">本地发射比远端信号强 10,000 倍，会瞬间堵死自家接收机！</text>
  </g>

  <!-- 卡片 3 -->
  <g transform="translate(920, 532)">
    <rect width="396" height="206" rx="10" fill="#ffffff" stroke="#7c3aed" stroke-width="2"/>
    <rect width="396" height="34" rx="10" fill="#ede9fe"/>
    <text x="16" y="22" fill="#4c1d95" font-size="13.5" font-weight="800">阶段 3（真正打电话）：全双工 FDD 双频通信</text>
    <text x="16" y="58" fill="#0f172a" font-size="12.5" font-weight="700">• 拓扑：同时说、同时听（真实手机的 FDD 原理！）</text>
    <text x="16" y="82" fill="#6d28d9" font-size="12" font-weight="700">• A 端：发 16.000 MHz（方案二） / 收 12.000 MHz</text>
    <text x="16" y="102" fill="#6d28d9" font-size="12" font-weight="700">• B 端：发 12.000 MHz（换晶振） / 收 16.000 MHz</text>
    <text x="16" y="124" fill="#334155" font-size="12">• 12 MHz 回路只需把 Ct 电容加大到 ~115 pF 即可！</text>
    <rect x="16" y="142" width="364" height="48" rx="6" fill="#faf5ff" stroke="#ddd6fe"/>
    <text x="28" y="162" fill="#5b21b6" font-size="12" font-weight="700">收发频差 4 MHz（25% 相对带宽）</text>
    <text x="28" y="180" fill="#6d28d9" font-size="11.5">两级 LC 选频即可隔离本机发信，实现免按键同时通话</text>
  </g>
</svg>"""


# =============================================================================
# 图 2：16 MHz AM 发射端完整原理图（直连方案二 OUT）
# =============================================================================

def build_am_transmitter_svg() -> str:
    w, h = 1480, 820
    q3_svg, q3 = svg_npn_bjt(476, 520)
    q4_svg, q4 = svg_npn_bjt(650, 420)
    q5_svg, q5 = svg_npn_bjt(900, 520)

    return f"""<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">
  <rect width="{w}" height="{h}" fill="#ffffff"/>
  <rect x="0" y="0" width="{w}" height="60" fill="#0f172a"/>
  <text x="28" y="38" fill="#ffffff" font-size="21" font-weight="700">发射端（TX）原理图：方案二 16 MHz 载波 + 音频串联调幅 + 谐振天线（5V）</text>
  <text x="1452" y="36" text-anchor="end" fill="#fbbf24" font-size="13.5" font-weight="600">新增 MMBT3904 ×3（加方案二共 5 颗）· 直接接在已验证 OUT 端</text>

  <!-- 左侧主原理图卡片 -->
  <rect x="20" y="76" width="1124" height="722" rx="12" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.6"/>

  <!-- 分级虚线框 -->
  <rect x="44" y="152" width="248" height="176" rx="10" fill="#f0fdf4" fill-opacity="0.7" stroke="#16a34a" stroke-width="1.8" stroke-dasharray="6,4"/>
  <text x="58" y="176" fill="#15803d" font-size="13.5" font-weight="800">已验证模块：方案二 (16 MHz)</text>

  <rect x="44" y="354" width="520" height="390" rx="10" fill="#fffbeb" fill-opacity="0.55" stroke="#f59e0b" stroke-width="1.6" stroke-dasharray="6,4"/>
  <text x="58" y="378" fill="#b45309" font-size="13.5" font-weight="800">音频前置放大级（话筒 MIC + Q3，净增益 ~60×）</text>

  <rect x="578" y="326" width="176" height="328" rx="10" fill="#faf5ff" fill-opacity="0.65" stroke="#8b5cf6" stroke-width="1.6" stroke-dasharray="6,4"/>
  <text x="666" y="350" text-anchor="middle" fill="#6d28d9" font-size="13" font-weight="800">串联调幅级 Q4</text>

  <rect x="770" y="152" width="356" height="592" rx="10" fill="#eff6ff" fill-opacity="0.55" stroke="#2563eb" stroke-width="1.6" stroke-dasharray="6,4"/>
  <text x="786" y="176" fill="#1d4ed8" font-size="13.5" font-weight="800">16 MHz 集电极调幅功放 Q5 + 谐振天线</text>

  <!-- 主 +5V 电源轨 (y=118) -->
  {svg_vcc(84, 118, "+5V")}
  {svg_line(84, 118, 834, 118, ACCENT_RED, 2.8)}
  {svg_dot(84, 118, ACCENT_RED)}
  {svg_dot(166, 118, ACCENT_RED)}
  {svg_dot(316, 118, ACCENT_RED)}
  {svg_dot(662, 118, ACCENT_RED)}

  <!-- 方案二连接盒 -->
  <rect x="64" y="196" width="208" height="114" rx="8" fill="#ffffff" stroke="#16a34a" stroke-width="2.2"/>
  <text x="168" y="222" text-anchor="middle" fill="#0f172a" font-size="14" font-weight="800">方案二 16 MHz 振荡板</text>
  <text x="168" y="242" text-anchor="middle" fill="#15803d" font-size="12" font-weight="700">Q1 + Q2 (含 Cout=0.1µF)</text>
  <text x="168" y="262" text-anchor="middle" fill="#475569" font-size="11.5">见 schematic_2transistor.png</text>
  <text x="168" y="284" text-anchor="middle" fill="#2563eb" font-size="12" font-weight="800">实测输出：1.5 Vpp ✓</text>

  <!-- 方案二电源与地连接 -->
  {svg_line(166, 118, 166, 196, ACCENT_RED, 2.4)}
  <text x="176" y="144" fill="{ACCENT_RED}" font-size="11.5" font-weight="700">+5V</text>
  {svg_line(80, 310, 80, 720, WIRE, 2.2)}
  <text x="90" y="344" fill="{MUTED}" font-size="11" font-weight="700">GND</text>

  <!-- 方案二 OUT 走到 Q5 基极 (y=254 -> x=804 -> y=520 -> Q5.B) -->
  {svg_line(272, 254, 804, 254, ACCENT_GREEN, 2.6)}
  {svg_dot(414, 254, ACCENT_GREEN)}
  {svg_tp_badge(414, 224, "TX-TP1: 1.5Vpp 16MHz", ACCENT_GREEN)}
  {svg_cap_h(528, 626, 254, ACCENT_GREEN)}
  <text x="577" y="232" text-anchor="middle" fill="#0f172a" font-size="12.5" font-weight="700">Cc5 = 1 nF (102)</text>
  <text x="577" y="278" text-anchor="middle" fill="#64748b" font-size="11">高频载波耦合</text>
  {svg_line(804, 254, 804, 520, ACCENT_GREEN, 2.6)}
  {svg_line(804, 520, q5["B"][0], q5["B"][1], ACCENT_GREEN, 2.6)}
  {svg_dot(834, 520, WIRE)}

  <!-- 音频级隔离供电 R_f1 = 220Ω (x=316 下拉到 +5V_AF 轨 y=404) -->
  {svg_resistor_v(316, 118, 200, ACCENT_RED)}
  <text x="332" y="156" fill="#dc2626" font-size="12" font-weight="700">R_f1 = 220 Ω</text>
  <text x="332" y="172" fill="#64748b" font-size="10.5">音频电源退耦</text>
  {svg_line(316, 200, 316, 246, ACCENT_RED, 2.2)}
  <path d="M 316 246 A 8 8 0 0 1 316 262" fill="none" stroke="{ACCENT_RED}" stroke-width="2.2"/>
  {svg_line(316, 262, 316, 404, ACCENT_RED, 2.2)}

  <!-- +5V_AF 音频电源轨 (y=404, x=116 .. 488) -->
  {svg_line(116, 404, 488, 404, ACCENT_RED, 2.4)}
  {svg_dot(316, 404, ACCENT_RED)}
  {svg_dot(198, 404, ACCENT_RED)}
  {svg_dot(392, 404, ACCENT_RED)}
  <text x="256" y="396" text-anchor="middle" fill="{ACCENT_RED}" font-size="11.5" font-weight="700">+5V_AF (≈4.8V)</text>

  <!-- C_f1 = 100uF 放在最左侧 x=116 (在 MIC 左侧，零交叉!) -->
  {svg_ecap_v(116, 404, 504, plus_top=True)}
  {svg_line(116, 504, 116, 720, WIRE, 2.0)}
  {svg_dot(116, 720)}
  <text x="134" y="454" text-anchor="start" fill="#0f172a" font-size="11.5" font-weight="700">C_f1</text>
  <text x="134" y="470" text-anchor="start" fill="#64748b" font-size="10.5">100 µF</text>

  <!-- 驻极体话筒 MIC + R_mic(4.7k) + C_rf0(1nF) + Cm1(4.7uF) -->
  {svg_resistor_v(198, 404, 504)}
  <text x="214" y="452" fill="#0f172a" font-size="12" font-weight="700">R_mic</text>
  <text x="214" y="468" fill="#64748b" font-size="11">4.7 kΩ</text>
  {svg_line(198, 504, 198, 520)}
  {svg_dot(198, 520)}
  {svg_mic(156, 544)}
  {svg_line(177, 520, 198, 520)}
  {svg_line(177, 566, 198, 566)}
  {svg_line(198, 566, 198, 720)}
  {svg_dot(198, 720)}

  <!-- C_rf0 = 1nF 话筒防射频啸叫旁路电容 (x=250, y=520..720) -->
  {svg_line(198, 520, 250, 520)}
  {svg_dot(250, 520)}
  {svg_cap_v(250, 520, 626)}
  {svg_line(250, 626, 250, 720)}
  {svg_dot(250, 720)}
  <text x="266" y="574" fill="#0f172a" font-size="11.5" font-weight="700">C_rf0</text>
  <text x="266" y="590" fill="#d97706" font-size="11" font-weight="700">1 nF (防啸叫)</text>

  <!-- Cm1 = 4.7uF 耦合到 Q3.B (完全干净，无垂直线穿过!) -->
  {svg_ecap_h(250, 392, 520, plus_left=True)}
  <text x="321" y="498" text-anchor="middle" fill="#0f172a" font-size="12" font-weight="700">Cm1 = 4.7 µF</text>
  <text x="321" y="544" text-anchor="middle" fill="#64748b" font-size="10.5">音频耦合</text>

  <!-- Q3 偏置电阻 Rb3a (100k), Rb3b (27k) -->
  {svg_resistor_v(392, 404, 520)}
  <text x="408" y="456" fill="#0f172a" font-size="12" font-weight="700">Rb3a</text>
  <text x="408" y="472" fill="#64748b" font-size="11">100 kΩ</text>
  {svg_dot(392, 520)}
  {svg_resistor_v(392, 520, 720)}
  <text x="408" y="618" fill="#0f172a" font-size="12" font-weight="700">Rb3b</text>
  <text x="408" y="634" fill="#64748b" font-size="11">27 kΩ</text>
  {svg_dot(392, 720)}
  {svg_line(392, 520, q3["B"][0], q3["B"][1])}

  <!-- Q3 本体 + Rc3 (4.7k) + Re3 (680Ω) // Ce3 (47uF) -->
  {q3_svg}
  <text x="510" y="516" fill="#0f172a" font-size="13" font-weight="800">Q3</text>
  <text x="510" y="533" fill="#2563eb" font-size="11.5" font-weight="700">MMBT3904</text>

  {svg_resistor_v(488, 404, q3["C"][1])}
  <text x="504" y="446" fill="#0f172a" font-size="12" font-weight="700">Rc3</text>
  <text x="504" y="462" fill="#64748b" font-size="11">4.7 kΩ</text>
  {svg_dot(488, 420)}

  <!-- Q3.E 电阻与旁路电容 -->
  {svg_line(488, q3["E"][1], 488, 588)}
  {svg_dot(488, 588)}
  {svg_resistor_v(488, 588, 720)}
  <text x="472" y="652" text-anchor="end" fill="#0f172a" font-size="12" font-weight="700">Re3</text>
  <text x="472" y="668" text-anchor="end" fill="#64748b" font-size="11">680 Ω</text>
  {svg_dot(488, 720)}

  {svg_line(488, 588, 540, 588)}
  {svg_ecap_v(540, 588, 720, plus_top=True)}
  {svg_dot(540, 720)}
  <text x="554" y="652" fill="#0f172a" font-size="12" font-weight="700">Ce3</text>
  <text x="554" y="668" fill="#64748b" font-size="11">47 µF</text>

  <!-- Q3.C 直耦到 Q4.B (y=420) -->
  {svg_line(488, 420, q4["B"][0], q4["B"][1], ACCENT_AMBER, 2.6)}
  <rect x="518" y="392" width="88" height="20" rx="4" fill="#fffbeb" stroke="#fcd34d"/>
  <text x="562" y="406" text-anchor="middle" fill="#b45309" font-size="11" font-weight="700">Vc3 ≈ 2.75V</text>

  <!-- Q4 串联调幅管 -->
  {svg_line(662, 118, 662, 246, ACCENT_RED, 2.4)}
  <path d="M 662 246 A 8 8 0 0 1 662 262" fill="none" stroke="{ACCENT_RED}" stroke-width="2.4"/>
  {svg_line(662, 262, 662, q4["C"][1], ACCENT_RED, 2.4)}
  {q4_svg}
  <text x="682" y="416" fill="#0f172a" font-size="13" font-weight="800">Q4</text>
  <text x="682" y="432" fill="#7c3aed" font-size="11" font-weight="700">MMBT3904</text>

  <!-- Q4.E 输出 V_mod 节点 + C_rfb = 10 nF (103) -->
  {svg_line(662, q4["E"][1], 662, 496, ACCENT_PURPLE, 2.6)}
  {svg_dot(662, 496, ACCENT_PURPLE)}
  {svg_cap_v(662, 496, 620, ACCENT_PURPLE)}
  {svg_line(662, 620, 662, 720)}
  {svg_dot(662, 720)}
  <text x="644" y="556" text-anchor="end" fill="#0f172a" font-size="12" font-weight="700">C_rfb</text>
  <text x="644" y="572" text-anchor="end" fill="#7c3aed" font-size="11" font-weight="700">10 nF (103)</text>
  <text x="644" y="588" text-anchor="end" fill="#64748b" font-size="10.5">高频接地/通音频</text>

  <!-- V_mod 线从 (662, 496) -> (744, 496) -> (744, 304) -> (998, 304) (L1 与 Ct1 上端！) -->
  {svg_line(662, 496, 744, 496, ACCENT_PURPLE, 2.6)}
  {svg_line(744, 496, 744, 304, ACCENT_PURPLE, 2.6)}
  {svg_line(744, 304, 796, 304, ACCENT_PURPLE, 2.6)}
  <path d="M 796 304 A 8 8 0 0 1 812 304" fill="none" stroke="{ACCENT_PURPLE}" stroke-width="2.6"/>
  {svg_line(812, 304, 826, 304, ACCENT_PURPLE, 2.6)}
  <path d="M 826 304 A 8 8 0 0 1 842 304" fill="none" stroke="{ACCENT_PURPLE}" stroke-width="2.6"/>
  {svg_line(842, 304, 998, 304, ACCENT_PURPLE, 2.6)}
  {svg_dot(912, 304, ACCENT_PURPLE)}
  {svg_dot(958, 304, ACCENT_PURPLE)}
  <!-- TX-TP2 放在槽路正上方空白处，虚线指向 (912, 304) -->
  {svg_line(912, 248, 912, 304, ACCENT_PURPLE, 1.4, dash="3,3")}
  {svg_tp_badge(928, 236, "TX-TP2: V_mod ≈ 2.05V ± 语音", ACCENT_PURPLE)}

  <!-- Q5 基极偏置 Rb5a (100k 接 +5V), Rb5b (10k 接地) 在 x=834 -->
  {svg_line(834, 118, 834, 380, ACCENT_RED, 2.2)}
  {svg_resistor_v(834, 380, 520)}
  <text x="850" y="438" fill="#0f172a" font-size="11.5" font-weight="700">Rb5a</text>
  <text x="850" y="454" fill="#64748b" font-size="11">100 kΩ</text>
  {svg_resistor_v(834, 520, 720)}
  <text x="850" y="618" fill="#0f172a" font-size="11.5" font-weight="700">Rb5b</text>
  <text x="850" y="634" fill="#64748b" font-size="11">10 kΩ</text>
  {svg_dot(834, 720)}

  <!-- Q5 本体 + Re5 (22Ω) // Ce5 (10nF) -->
  {q5_svg}
  <text x="934" y="516" fill="#0f172a" font-size="13" font-weight="800">Q5</text>
  <text x="934" y="533" fill="#2563eb" font-size="11.5" font-weight="700">MMBT3904</text>
  <text x="934" y="549" fill="#64748b" font-size="10.5">高频调幅功放</text>

  {svg_line(912, q5["E"][1], 912, 588)}
  {svg_dot(912, 588)}
  {svg_resistor_v(912, 588, 720)}
  <text x="896" y="652" text-anchor="end" fill="#0f172a" font-size="12" font-weight="700">Re5</text>
  <text x="896" y="668" text-anchor="end" fill="#64748b" font-size="11">22 Ω</text>
  {svg_dot(912, 720)}

  {svg_line(912, 588, 976, 588)}
  {svg_cap_v(976, 588, 720)}
  {svg_dot(976, 720)}
  <text x="992" y="652" fill="#0f172a" font-size="12" font-weight="700">Ce5</text>
  <text x="992" y="668" fill="#64748b" font-size="11">10 nF (103)</text>

  <!-- Q5 集电极 16 MHz 并联谐振槽路 L1 (1.5uH) // 33pF // Ct1 (5~30pF) -->
  {svg_line(912, q5["C"][1], 912, 444)}
  {svg_dot(912, 444, ACCENT_BLUE)}
  {svg_inductor_v(912, 304, 444, ACCENT_GREEN)}
  <text x="896" y="368" text-anchor="end" fill="#15803d" font-size="12.5" font-weight="800">L1</text>
  <text x="896" y="384" text-anchor="end" fill="#15803d" font-size="11.5" font-weight="700">1.5 µH</text>

  {svg_cap_v(958, 304, 444, SYM)}
  <text x="958" y="294" text-anchor="middle" fill="#0f172a" font-size="11" font-weight="700">33 pF</text>

  {svg_trimmer_cap_v(998, 304, 444, ACCENT_AMBER)}
  <text x="1018" y="368" fill="#b45309" font-size="12" font-weight="800">Ct1</text>
  <text x="1018" y="384" fill="#b45309" font-size="11" font-weight="700">5~30 pF</text>

  <!-- 槽路下端汇合到 Q5.C 并经 C_ant1 (22pF) 接天线 -->
  {svg_line(912, 444, 998, 444, ACCENT_BLUE, 2.6)}
  {svg_dot(958, 444, ACCENT_BLUE)}
  {svg_dot(998, 444, ACCENT_BLUE)}
  {svg_line(998, 444, 998, 492, ACCENT_BLUE, 1.4, dash="3,3")}
  {svg_tp_badge(1038, 504, "TX-TP3: AM 输出", ACCENT_BLUE)}

  <!-- 天线耦合电容与 1m 导线天线 -->
  {svg_cap_h(998, 1086, 444, ACCENT_BLUE)}
  <text x="1042" y="422" text-anchor="middle" fill="#1d4ed8" font-size="11.5" font-weight="700">C_ant1</text>
  <text x="1042" y="474" text-anchor="middle" fill="#1d4ed8" font-size="11">22 pF</text>
  {svg_line(1086, 444, 1086, 260, ACCENT_BLUE, 2.6)}
  {svg_antenna(1086, 260, ACCENT_BLUE)}
  <text x="1086" y="206" text-anchor="middle" fill="#1d4ed8" font-size="12.5" font-weight="800">ANT1</text>
  <text x="1076" y="294" text-anchor="end" fill="#475569" font-size="11" font-weight="700">~1m 导线</text>

  <!-- 公共地线 GND (y=720) -->
  {svg_line(80, 720, 976, 720, WIRE, 2.6)}
  {svg_gnd(540, 720)}

  <!-- ================= 右侧辅助工程信息卡片 ================= -->
  {svg_sot23_box(1162, 76, 298)}

  <!-- 卡片 2：1.5 uH 手绕电感制作 -->
  <g transform="translate(1162, 240)">
    <rect width="298" height="196" rx="10" fill="#f0fdf4" stroke="#86efac" stroke-width="1.6"/>
    <text x="16" y="28" fill="#14532d" font-size="14" font-weight="800">L1 / L2 / L3 = 1.5 µH 制作指南</text>
    <line x1="16" y1="38" x2="282" y2="38" stroke="#bbf7d0" stroke-width="1"/>
    <text x="16" y="60" fill="#15803d" font-size="12.5" font-weight="700">方案 A（推荐 · 手绕空心线圈）：</text>
    <text x="22" y="80" fill="#166534" font-size="12">• 0.5 mm 漆包线，在 8 mm 笔杆上</text>
    <text x="30" y="98" fill="#166534" font-size="12" font-weight="700">密绕 16 圈（总长 ~9 mm）→ 1.46 µH</text>
    <text x="22" y="118" fill="#166534" font-size="12">• 或在 6 mm 笔芯上密绕 24 圈 → 1.51 µH</text>
    <text x="16" y="144" fill="#0369a1" font-size="12.5" font-weight="700">方案 B（成品直插）：</text>
    <text x="22" y="164" fill="#334155" font-size="12">• 直接买 1.5 µH 色环电感（1/2W 以上）</text>
    <text x="22" y="182" fill="#64748b" font-size="11.5">• 发射 L1 与接收 L2/L3 规格完全通用！</text>
  </g>

  <!-- 卡片 3：发射端示波器逐点验收 -->
  <g transform="translate(1162, 452)">
    <rect width="298" height="218" rx="10" fill="#eff6ff" stroke="#93c5fd" stroke-width="1.6"/>
    <text x="16" y="28" fill="#1e3a8a" font-size="14" font-weight="800">示波器 3 步验收（10× 探头）</text>
    <line x1="16" y1="38" x2="282" y2="38" stroke="#bfdbfe" stroke-width="1"/>
    <text x="16" y="62" fill="#15803d" font-size="12.5" font-weight="800">① TX-TP1 (方案二 OUT)：</text>
    <text x="24" y="80" fill="#334155" font-size="12">16.000 MHz，~1.5 Vpp（已验证 OK）</text>
    <text x="16" y="106" fill="#7c3aed" font-size="12.5" font-weight="800">② TX-TP2 (Q4.E / V_mod)：</text>
    <text x="24" y="124" fill="#334155" font-size="12">静态 ≈ 2.0 V DC；对着话筒吹气/喊</text>
    <text x="24" y="142" fill="#334155" font-size="12">“啊——”应看到 1~2.5 Vpp 音频波动</text>
    <text x="16" y="168" fill="#1d4ed8" font-size="12.5" font-weight="800">③ TX-TP3 (Q5.C 槽路)：</text>
    <text x="24" y="186" fill="#334155" font-size="12">拧动 Ct1 让 16 MHz 幅度最大（~3.4 Vpp），</text>
    <text x="24" y="204" fill="#334155" font-size="12">时基调至 500 µs/div 说话可见 AM 鱼形包络！</text>
  </g>

  <!-- 卡片 4：快速测试小技巧 -->
  <g transform="translate(1162, 686)">
    <rect width="298" height="112" rx="10" fill="#fffbeb" stroke="#fcd34d" stroke-width="1.6"/>
    <text x="16" y="26" fill="#92400e" font-size="13.5" font-weight="800">调试神器：手机放歌代替话筒</text>
    <text x="16" y="48" fill="#78350f" font-size="12">调试接收机时没人一直喊话？</text>
    <text x="16" y="68" fill="#78350f" font-size="12">可暂时断开 MIC，把手机耳机口信号通过</text>
    <text x="16" y="86" fill="#78350f" font-size="12" font-weight="700">10 kΩ 电阻接到 Cm1 左端，持续放 1 kHz</text>
    <text x="16" y="102" fill="#78350f" font-size="12">测试音或音乐，调接收机超轻松！</text>
  </g>
</svg>"""


# =============================================================================
# 图 3：16 MHz AM 接收端完整原理图（Cascode + 微偏置检波 + LM386）
# =============================================================================

def build_am_receiver_svg() -> str:
    w, h = 1540, 820
    q6_svg, q6 = svg_npn_bjt(450, 536)
    q7_svg, q7 = svg_npn_bjt(450, 392)

    return f"""<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">
  <rect width="{w}" height="{h}" fill="#ffffff"/>
  <rect x="0" y="0" width="{w}" height="60" fill="#0f172a"/>
  <text x="28" y="38" fill="#ffffff" font-size="21" font-weight="700">接收端（RX）原理图：16 MHz Cascode 高放 + 微偏置 AM 检波 + LM386 喇叭（5V）</text>
  <text x="1512" y="36" text-anchor="end" fill="#38bdf8" font-size="13.5" font-weight="600">Cascode 防自激 35 dB 高放 · 消除检波死区 · 8Ω 喇叭直推</text>

  <!-- 主原理图框 -->
  <rect x="20" y="76" width="1184" height="722" rx="12" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.6"/>

  <!-- 四个功能分区虚线框 -->
  <rect x="38" y="156" width="224" height="584" rx="10" fill="#f0fdf4" fill-opacity="0.55" stroke="#16a34a" stroke-width="1.6" stroke-dasharray="6,4"/>
  <text x="52" y="180" fill="#15803d" font-size="13" font-weight="800">1. 天线 16 MHz 选频</text>

  <rect x="276" y="156" width="388" height="584" rx="10" fill="#eff6ff" fill-opacity="0.55" stroke="#2563eb" stroke-width="1.6" stroke-dasharray="6,4"/>
  <text x="290" y="180" fill="#1d4ed8" font-size="13" font-weight="800">2. Cascode 高频放大（Q6+Q7，抗自激）</text>

  <rect x="678" y="156" width="194" height="584" rx="10" fill="#faf5ff" fill-opacity="0.6" stroke="#8b5cf6" stroke-width="1.6" stroke-dasharray="6,4"/>
  <text x="692" y="180" fill="#6d28d9" font-size="13" font-weight="800">3. 微偏置 AM 检波</text>

  <rect x="886" y="156" width="302" height="584" rx="10" fill="#fffbeb" fill-opacity="0.55" stroke="#f59e0b" stroke-width="1.6" stroke-dasharray="6,4"/>
  <text x="900" y="180" fill="#b45309" font-size="13" font-weight="800">4. 音量 + LM386 音频功放</text>

  <!-- 顶部主电源 +5V (给 LM386) 与退耦电阻 R_dec=100Ω 到 +5V_RF -->
  {svg_vcc(1024, 118, "+5V")}
  {svg_line(820, 118, 1106, 118, ACCENT_RED, 2.8)}
  {svg_dot(1024, 118, ACCENT_RED)}
  {svg_dot(1106, 118, ACCENT_RED)}

  <!-- R_dec = 100Ω 隔离射频与功放电源 -->
  {svg_resistor_h(712, 820, 118, ACCENT_RED)}
  <text x="766" y="100" text-anchor="middle" fill="#dc2626" font-size="12" font-weight="800">R_dec = 100 Ω</text>
  <text x="766" y="140" text-anchor="middle" fill="#64748b" font-size="10.5">防 LM386 反馈啸叫</text>

  <!-- +5V_RF 洁净射频电源轨 (x=338 .. 712, y=118) -->
  {svg_line(338, 118, 712, 118, ACCENT_RED, 2.6)}
  {svg_dot(338, 118, ACCENT_RED)}
  {svg_dot(462, 118, ACCENT_RED)}
  {svg_dot(610, 118, ACCENT_RED)}
  {svg_dot(712, 118, ACCENT_RED)}
  <text x="400" y="106" text-anchor="middle" fill="#dc2626" font-size="11.5" font-weight="800">+5V_RF (≈4.86V)</text>

  <!-- +5V_RF 退耦电容 100uF//0.1uF (x=610，完全在蓝色框内!) -->
  {svg_ecap_v(610, 118, 224, plus_top=True)}
  {svg_line(610, 224, 610, 720, WIRE, 1.8)}
  {svg_dot(610, 720)}
  <text x="624" y="210" fill="#0f172a" font-size="11" font-weight="700">100µF</text>
  <text x="624" y="224" fill="#64748b" font-size="10">//0.1µF</text>

  <!-- ========== 1. 天线调谐输入回路 ========== -->
  {svg_antenna(78, 266, ACCENT_BLUE)}
  <text x="78" y="210" text-anchor="middle" fill="#1d4ed8" font-size="12" font-weight="800">ANT2 (~1m)</text>
  {svg_line(78, 266, 78, 412, ACCENT_BLUE, 2.4)}
  {svg_cap_h(78, 134, 412, ACCENT_BLUE)}
  <text x="106" y="392" text-anchor="middle" fill="#1d4ed8" font-size="11" font-weight="700">C_ant2</text>
  <text x="106" y="436" text-anchor="middle" fill="#1d4ed8" font-size="11">15 pF</text>

  <!-- L2 (1.5uH) // 33pF // Ct2 (5~30pF) -->
  {svg_line(134, 412, 222, 412, ACCENT_BLUE, 2.4)}
  {svg_dot(134, 412, ACCENT_BLUE)}
  {svg_dot(178, 412, ACCENT_BLUE)}
  {svg_dot(222, 412, ACCENT_BLUE)}

  {svg_inductor_v(134, 412, 562, ACCENT_GREEN)}
  {svg_line(134, 562, 134, 720)}
  {svg_dot(134, 720)}
  <text x="118" y="482" text-anchor="end" fill="#15803d" font-size="12" font-weight="800">L2</text>
  <text x="118" y="498" text-anchor="end" fill="#15803d" font-size="11" font-weight="700">1.5 µH</text>

  {svg_cap_v(178, 412, 562)}
  {svg_line(178, 562, 178, 720)}
  {svg_dot(178, 720)}
  <text x="178" y="398" text-anchor="middle" fill="#0f172a" font-size="11" font-weight="700">33 pF</text>

  {svg_trimmer_cap_v(222, 412, 562, ACCENT_AMBER)}
  {svg_line(222, 562, 222, 720)}
  {svg_dot(222, 720)}
  <text x="222" y="384" text-anchor="middle" fill="#b45309" font-size="11" font-weight="800">Ct2</text>
  <text x="222" y="398" text-anchor="middle" fill="#b45309" font-size="10.5">5~30pF</text>

  <!-- 耦合电容 Cc6 = 22 pF 到 Q6.B -->
  {svg_line(222, 412, 246, 412, ACCENT_BLUE, 2.4)}
  {svg_line(246, 412, 246, 536, ACCENT_BLUE, 2.4)}
  {svg_cap_h(246, 338, 536, ACCENT_BLUE)}
  <text x="292" y="516" text-anchor="middle" fill="#1d4ed8" font-size="11.5" font-weight="700">Cc6 = 22 pF</text>
  <text x="292" y="560" text-anchor="middle" fill="#64748b" font-size="10.5">轻耦合保高 Q</text>

  <!-- ========== 2. Cascode 共射-共基高放 (Q6 + Q7) ========== -->
  {svg_resistor_v(338, 118, 392)}
  <text x="322" y="252" text-anchor="end" fill="#0f172a" font-size="11.5" font-weight="700">R1</text>
  <text x="322" y="268" text-anchor="end" fill="#64748b" font-size="11">22 kΩ</text>
  {svg_dot(338, 392)}
  {svg_line(338, 392, q7["B"][0], q7["B"][1])}

  <!-- Q7.B 高频交流接地电容 0.1 uF -->
  {svg_dot(384, 392)}
  {svg_cap_v(384, 392, 466, ACCENT_BLUE)}
  {svg_gnd(384, 466)}
  <text x="400" y="432" fill="#1d4ed8" font-size="11" font-weight="700">0.1µF</text>
  <text x="400" y="446" fill="#64748b" font-size="10">共基交流地</text>

  {svg_resistor_v(338, 392, 536)}
  <text x="322" y="462" text-anchor="end" fill="#0f172a" font-size="11.5" font-weight="700">R2</text>
  <text x="322" y="478" text-anchor="end" fill="#64748b" font-size="11">15 kΩ</text>
  {svg_dot(338, 536)}
  {svg_line(338, 536, q6["B"][0], q6["B"][1])}

  {svg_resistor_v(338, 536, 720)}
  <text x="322" y="628" text-anchor="end" fill="#0f172a" font-size="11.5" font-weight="700">R3</text>
  <text x="322" y="644" text-anchor="end" fill="#64748b" font-size="11">10 kΩ</text>
  {svg_dot(338, 720)}

  <!-- Q7 (上管共基) 与 Q6 (下管共射) 串联 -->
  {q7_svg}
  <text x="484" y="388" fill="#0f172a" font-size="13" font-weight="800">Q7 (共基)</text>
  <text x="484" y="405" fill="#2563eb" font-size="11.5" font-weight="700">MMBT3904</text>
  <text x="484" y="421" fill="#64748b" font-size="10.5">Vb7≈2.66V</text>

  {svg_line(462, q7["E"][1], 462, q6["C"][1], WIRE, 2.6)}
  <rect x="476" y="454" width="84" height="19" rx="4" fill="#eff6ff" stroke="#bfdbfe"/>
  <text x="518" y="468" text-anchor="middle" fill="#1d4ed8" font-size="10.5" font-weight="700">Vc6≈1.96V</text>

  {q6_svg}
  <text x="484" y="532" fill="#0f172a" font-size="13" font-weight="800">Q6 (共射)</text>
  <text x="484" y="549" fill="#2563eb" font-size="11.5" font-weight="700">MMBT3904</text>
  <text x="484" y="565" fill="#64748b" font-size="10.5">Ve6≈0.29V</text>

  <!-- Re6 = 220Ω // Ce6 = 10nF -->
  {svg_line(462, q6["E"][1], 462, 594)}
  {svg_dot(462, 594)}
  {svg_resistor_v(462, 594, 720)}
  <text x="446" y="656" text-anchor="end" fill="#0f172a" font-size="12" font-weight="700">Re6</text>
  <text x="446" y="672" text-anchor="end" fill="#64748b" font-size="11">220 Ω</text>
  {svg_dot(462, 720)}

  {svg_line(462, 594, 522, 594)}
  {svg_cap_v(522, 594, 720)}
  {svg_dot(522, 720)}
  <text x="538" y="656" fill="#0f172a" font-size="12" font-weight="700">Ce6</text>
  <text x="538" y="672" fill="#64748b" font-size="11">10 nF (103)</text>

  <!-- Q7 集电极 16 MHz 谐振回路 L3 (1.5uH) // 33pF // Ct3 (5~30pF) -->
  {svg_line(462, q7["C"][1], 462, 326)}
  {svg_dot(462, 326, ACCENT_BLUE)}
  {svg_inductor_v(462, 206, 326, ACCENT_GREEN)}
  {svg_line(462, 118, 462, 206, ACCENT_RED, 2.4)}
  {svg_dot(462, 206, ACCENT_RED)}
  <text x="446" y="262" text-anchor="end" fill="#15803d" font-size="12" font-weight="800">L3</text>
  <text x="446" y="278" text-anchor="end" fill="#15803d" font-size="11" font-weight="700">1.5 µH</text>

  {svg_line(462, 206, 550, 206, ACCENT_RED, 2.4)}
  {svg_dot(508, 206, ACCENT_RED)}
  {svg_cap_v(508, 206, 326)}
  <text x="508" y="198" text-anchor="middle" fill="#0f172a" font-size="11" font-weight="700">33 pF</text>

  {svg_trimmer_cap_v(550, 206, 326, ACCENT_AMBER)}
  <text x="570" y="262" fill="#b45309" font-size="11.5" font-weight="800">Ct3</text>
  <text x="570" y="278" fill="#b45309" font-size="10.5" font-weight="700">5~30pF</text>

  {svg_line(462, 326, 602, 326, ACCENT_BLUE, 2.6)}
  <path d="M 602 326 A 8 8 0 0 1 618 326" fill="none" stroke="{ACCENT_BLUE}" stroke-width="2.6"/>
  {svg_line(618, 326, 646, 326, ACCENT_BLUE, 2.6)}
  {svg_dot(508, 326, ACCENT_BLUE)}
  {svg_dot(550, 326, ACCENT_BLUE)}
  {svg_tp_badge(546, 356, "RX-TP4: 16MHz AM", ACCENT_BLUE)}

  <!-- ========== 3. 微偏置 AM 包络检波器 ========== -->
  {svg_cap_h(646, 712, 326, ACCENT_PURPLE)}
  <text x="680" y="306" text-anchor="middle" fill="#0f172a" font-size="11.5" font-weight="700">Cd1</text>
  <text x="680" y="350" text-anchor="middle" fill="#64748b" font-size="10.5">100 pF</text>

  <!-- 预偏置电阻 R_bias = 220 kΩ 从 +5V_RF (x=712) 到 D1 阳极 -->
  {svg_resistor_v(712, 118, 326)}
  <text x="728" y="216" fill="#7c3aed" font-size="11.5" font-weight="800">R_bias</text>
  <text x="728" y="232" fill="#7c3aed" font-size="11" font-weight="700">220 kΩ</text>
  <text x="728" y="247" fill="#64748b" font-size="10">20µA 消死区</text>
  {svg_dot(712, 326, ACCENT_PURPLE)}

  <!-- 检波二极管 D1 -->
  {svg_diode_h(712, 782, 326, ACCENT_PURPLE)}
  <text x="747" y="302" text-anchor="middle" fill="#6d28d9" font-size="12.5" font-weight="800">D1</text>
  <text x="747" y="352" text-anchor="middle" fill="#6d28d9" font-size="10.5" font-weight="700">1N60/BAT54</text>
  {svg_dot(782, 326, ACCENT_PURPLE)}

  <!-- R_det = 10 kΩ // C_det = 2.2 nF (222) -->
  {svg_resistor_v(782, 326, 484)}
  {svg_line(782, 484, 782, 720)}
  {svg_dot(782, 720)}
  <text x="766" y="402" text-anchor="end" fill="#0f172a" font-size="11.5" font-weight="700">R_det</text>
  <text x="766" y="418" text-anchor="end" fill="#64748b" font-size="11">10 kΩ</text>

  {svg_line(782, 326, 834, 326, ACCENT_PURPLE, 2.4)}
  {svg_dot(834, 326, ACCENT_PURPLE)}
  {svg_cap_v(834, 326, 484, ACCENT_PURPLE)}
  {svg_line(834, 484, 834, 720)}
  {svg_dot(834, 720)}
  <text x="824" y="514" text-anchor="end" fill="#7c3aed" font-size="11.5" font-weight="700">C_det</text>
  <text x="824" y="529" text-anchor="end" fill="#7c3aed" font-size="10.5" font-weight="700">2.2nF (222)</text>

  {svg_tp_badge(808, 286, "RX-TP5: 纯语音", ACCENT_PURPLE)}

  <!-- ========== 4. 音量调节 + LM386 音频功放 ========== -->
  {svg_ecap_h(834, 916, 326, plus_left=True)}
  <text x="875" y="304" text-anchor="middle" fill="#0f172a" font-size="11.5" font-weight="700">Ca1 1µF</text>

  <!-- 音量电位器 VR1 = 10 kΩ -->
  {svg_pot_v(916, 326, 468, 976)[0]}
  {svg_line(916, 468, 916, 720)}
  {svg_dot(916, 720)}
  <text x="902" y="394" text-anchor="end" fill="#0f172a" font-size="11.5" font-weight="700">VR1</text>
  <text x="902" y="410" text-anchor="end" fill="#64748b" font-size="10.5">10kΩ</text>
  <text x="902" y="424" text-anchor="end" fill="#b45309" font-size="10">音量</text>

  <!-- LM386 芯片主体（引脚号全标在引脚线外侧，内部干干净净！） -->
  <rect x="976" y="328" width="96" height="176" rx="8" fill="#ffffff" stroke="#0f172a" stroke-width="2.6"/>
  <text x="1024" y="408" text-anchor="middle" fill="#0f172a" font-size="16" font-weight="800">LM386</text>
  <text x="1024" y="429" text-anchor="middle" fill="#15803d" font-size="11.5" font-weight="700">音频功放</text>
  <text x="1024" y="446" text-anchor="middle" fill="#64748b" font-size="10.5">(200× 增益)</text>

  <!-- Pin 3 (+IN) -->
  <text x="968" y="390" text-anchor="end" fill="#2563eb" font-size="11" font-weight="800">3 (+IN)</text>

  <!-- Pin 2 (-IN) & Pin 4 (GND) 接地 -->
  {svg_line(946, 466, 976, 466)}
  {svg_line(946, 466, 946, 720)}
  {svg_dot(946, 720)}
  <text x="968" y="458" text-anchor="end" fill="#64748b" font-size="10.5" font-weight="800">2 (−IN)</text>

  {svg_line(1024, 504, 1024, 720)}
  {svg_dot(1024, 720)}
  <text x="1014" y="526" text-anchor="end" fill="#64748b" font-size="10.5" font-weight="800">4 (GND)</text>

  <!-- Pin 6 (VCC) 接主 +5V -->
  {svg_line(1024, 118, 1024, 328, ACCENT_RED, 2.6)}
  <text x="1034" y="318" fill="#dc2626" font-size="11" font-weight="800">6 (VCC)</text>

  <!-- 主 +5V 大电容 100uF (x=1106) -->
  {svg_ecap_v(1106, 118, 224, plus_top=True)}
  {svg_gnd(1106, 224)}
  <text x="1122" y="176" fill="#0f172a" font-size="11" font-weight="700">100µF</text>
  <text x="1122" y="190" fill="#64748b" font-size="10">功放储能</text>

  <!-- Pin 1 & Pin 8 增益设定电容 Cg = 10 uF -->
  {svg_line(976, 356, 944, 356)}
  {svg_line(944, 356, 944, 272)}
  {svg_ecap_h(944, 1002, 272, plus_left=True)}
  {svg_line(1002, 272, 1002, 328)}
  <text x="973" y="250" text-anchor="middle" fill="#b45309" font-size="11" font-weight="800">Cg 10µF</text>
  <text x="968" y="348" text-anchor="end" fill="#b45309" font-size="10.5" font-weight="800">1</text>
  <text x="994" y="318" text-anchor="end" fill="#b45309" font-size="10.5" font-weight="800">8</text>

  <!-- Pin 5 (VOUT) 输出 -> Zobel 网络 (10Ω + 47nF) + 220uF -> 8Ω 喇叭 -->
  <text x="1080" y="408" fill="#16a34a" font-size="11" font-weight="800">5 (OUT)</text>
  {svg_line(1072, 418, 1146, 418, ACCENT_GREEN, 2.6)}
  {svg_dot(1098, 418, ACCENT_GREEN)}
  {svg_tp_badge(1134, 384, "RX-TP6: 音频输出", ACCENT_GREEN)}

  <!-- Zobel 消振网络 (10Ω + 47nF) 在 x=1098 -->
  {svg_resistor_v(1098, 418, 534)}
  {svg_cap_v(1098, 534, 636)}
  {svg_line(1098, 636, 1098, 720)}
  {svg_dot(1098, 720)}
  <text x="1112" y="482" text-anchor="start" fill="#64748b" font-size="10.5" font-weight="700">10Ω</text>
  <text x="1084" y="586" text-anchor="end" fill="#64748b" font-size="10.5" font-weight="700">47nF</text>
  <text x="1084" y="600" text-anchor="end" fill="#64748b" font-size="9.5">防自激</text>

  <!-- 220uF 输出耦合 + 8Ω 喇叭（放在 x=1146，向右开口，完全零重叠!） -->
  {svg_ecap_v(1146, 418, 514, plus_top=True)}
  <text x="1162" y="468" fill="#0f172a" font-size="10.5" font-weight="700">220µF</text>
  {svg_line(1146, 514, 1146, 558, ACCENT_GREEN, 2.4)}
  <g transform="translate(1132, 570)">
    {svg_speaker(0, 0)}
  </g>
  {svg_line(1146, 558, 1132, 558)}
  {svg_line(1132, 582, 1146, 582)}
  {svg_line(1146, 582, 1146, 720)}
  {svg_dot(1146, 720)}
  <text x="1156" y="628" text-anchor="start" fill="#15803d" font-size="11.5" font-weight="800">8Ω</text>
  <text x="1156" y="644" text-anchor="start" fill="#15803d" font-size="11" font-weight="700">扬声器</text>

  <!-- 公共地线 GND (y=720) -->
  {svg_line(134, 720, 1146, 720, WIRE, 2.6)}
  {svg_gnd(610, 720)}

  <!-- ================= 右侧辅助工程信息卡片 ================= -->
  <!-- 卡片 1：LM386 DIP-8 俯视引脚图 -->
  <g transform="translate(1222, 76)">
    <rect width="298" height="176" rx="10" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.6"/>
    <text x="149" y="26" text-anchor="middle" fill="#0f172a" font-size="14" font-weight="800">LM386 (DIP-8 俯视图，缺口朝上)</text>
    <rect x="114" y="44" width="70" height="114" rx="5" fill="#1e293b" stroke="#0f172a" stroke-width="2"/>
    <path d="M 137 44 A 12 12 0 0 0 161 44" fill="#f8fafc" stroke="#64748b" stroke-width="1.5"/>
    <text x="149" y="106" text-anchor="middle" fill="#e2e8f0" font-size="12" font-weight="700" font-family="monospace">LM386</text>
    <rect x="102" y="56" width="12" height="10" fill="#94a3b8"/>
    <rect x="102" y="82" width="12" height="10" fill="#94a3b8"/>
    <rect x="102" y="108" width="12" height="10" fill="#94a3b8"/>
    <rect x="102" y="134" width="12" height="10" fill="#94a3b8"/>
    <text x="96" y="65" text-anchor="end" fill="#b45309" font-size="11.5" font-weight="700">1: GAIN</text>
    <text x="96" y="91" text-anchor="end" fill="#475569" font-size="11.5" font-weight="700">2: −IN(地)</text>
    <text x="96" y="117" text-anchor="end" fill="#2563eb" font-size="11.5" font-weight="700">3: +IN</text>
    <text x="96" y="143" text-anchor="end" fill="#475569" font-size="11.5" font-weight="700">4: GND</text>
    <rect x="184" y="56" width="12" height="10" fill="#94a3b8"/>
    <rect x="184" y="82" width="12" height="10" fill="#94a3b8"/>
    <rect x="184" y="108" width="12" height="10" fill="#94a3b8"/>
    <rect x="184" y="134" width="12" height="10" fill="#94a3b8"/>
    <text x="202" y="65" fill="#b45309" font-size="11.5" font-weight="700">8: GAIN</text>
    <text x="202" y="91" fill="#64748b" font-size="11.5" font-weight="700">7: 旁路(空)</text>
    <text x="202" y="117" fill="#dc2626" font-size="11.5" font-weight="700">6: +5V</text>
    <text x="202" y="143" fill="#16a34a" font-size="11.5" font-weight="700">5: VOUT</text>
  </g>

  <!-- 卡片 2：关键器件选型与替代 -->
  <g transform="translate(1222, 268)">
    <rect width="298" height="196" rx="10" fill="#faf5ff" stroke="#c4b5fd" stroke-width="1.6"/>
    <text x="16" y="28" fill="#4c1d95" font-size="14" font-weight="800">核心零件选型与应急替代</text>
    <line x1="16" y1="38" x2="282" y2="38" stroke="#ddd6fe" stroke-width="1"/>
    <text x="16" y="60" fill="#6d28d9" font-size="12.5" font-weight="700">• 检波管 D1（首选低压降管）：</text>
    <text x="24" y="80" fill="#334155" font-size="12">1N60（锗管）/ BAT54 / 1N5819（肖特基）</text>
    <text x="24" y="98" fill="#15803d" font-size="11.5" font-weight="700">✓ 因加了 220kΩ 微偏置，普通 1N4148 也能用！</text>
    <text x="16" y="124" fill="#6d28d9" font-size="12.5" font-weight="700">• 暂无 LM386 / 喇叭怎么办？</text>
    <text x="24" y="144" fill="#334155" font-size="12">直接把 Ca1 (1µF) 右端与 GND 接到电脑</text>
    <text x="24" y="162" fill="#334155" font-size="12" font-weight="700">有源音箱 AUX 输入口，立刻就能听见声音！</text>
    <text x="24" y="182" fill="#64748b" font-size="11">（适合先验证射频收发，再焊功放级）</text>
  </g>

  <!-- 卡片 3：接收端示波器 3 步调谐 -->
  <g transform="translate(1222, 480)">
    <rect width="298" height="202" rx="10" fill="#eff6ff" stroke="#93c5fd" stroke-width="1.6"/>
    <text x="16" y="28" fill="#1e3a8a" font-size="14" font-weight="800">接收端 3 步精准对频法</text>
    <line x1="16" y1="38" x2="282" y2="38" stroke="#bfdbfe" stroke-width="1"/>
    <text x="16" y="60" fill="#0f172a" font-size="12" font-weight="700">① 核对直流静态电压（万用表）：</text>
    <text x="24" y="78" fill="#334155" font-size="11.5">Ve6≈0.3V · Vc6≈2.0V · Vb7≈2.7V · Vc7≈4.9V</text>
    <text x="16" y="102" fill="#0f172a" font-size="12" font-weight="700">② 示波器 10× 接 RX-TP4（发射机距 1m）：</text>
    <text x="24" y="120" fill="#334155" font-size="11.5">发射机开着，用无感螺丝刀先后微调 Ct3、</text>
    <text x="24" y="136" fill="#334155" font-size="11.5">Ct2，直到屏幕 16 MHz 波形幅度冲到最大！</text>
    <text x="16" y="160" fill="#0f172a" font-size="12" font-weight="700">③ 探头移到 RX-TP5，开音量 VR1：</text>
    <text x="24" y="178" fill="#15803d" font-size="11.5" font-weight="700">可见清晰语音波形，8Ω 喇叭同步响起声音！</text>
  </g>

  <!-- 卡片 4：为什么用 Cascode？ -->
  <g transform="translate(1222, 698)">
    <rect width="298" height="100" rx="10" fill="#f0fdf4" stroke="#86efac" stroke-width="1.6"/>
    <text x="16" y="24" fill="#14532d" font-size="13" font-weight="800">设计亮点：为什么用 Q6+Q7 Cascode？</text>
    <text x="16" y="45" fill="#166534" font-size="11.5">单管高放若两端都接 16 MHz LC 槽路，会通过</text>
    <text x="16" y="62" fill="#166534" font-size="11.5">结电容 Cµ 剧烈啸叫自激；Q7 共基级像一面</text>
    <text x="16" y="79" fill="#166534" font-size="11.5" font-weight="700">静电屏蔽墙，输出 35 dB 增益却稳如泰山！</text>
  </g>
</svg>"""


def build_am_receiver_usb_speaker_svg() -> str:
    """极简零芯片版接收端：无 LM386、无电位器、无微调电容，纯 MMBT3904×3 直推 USB 有源音箱 AUX 口！"""
    w, h = 1500, 800
    q6_svg, q6 = svg_npn_bjt(450, 526)
    q7_svg, q7 = svg_npn_bjt(450, 382)
    q8_svg, q8 = svg_npn_bjt(996, 444)

    return f"""<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">
  <rect width="{w}" height="{h}" fill="#ffffff"/>
  <rect x="0" y="0" width="{w}" height="60" fill="#0f172a"/>
  <text x="28" y="38" fill="#ffffff" font-size="20.5" font-weight="700">接收端极简版（零芯片 · 现有物料直做）：全 MMBT3904 ×3 直推 USB 音箱 AUX（5V）</text>
  <text x="1472" y="36" text-anchor="end" fill="#4ade80" font-size="13.5" font-weight="600">免买 LM386 / 电位器 / 喇叭 / 微调电容 · 现有套件直接开焊！</text>

  <!-- 主原理图框 -->
  <rect x="20" y="76" width="1144" height="702" rx="12" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.6"/>

  <!-- 四个功能分区虚线框 -->
  <rect x="38" y="152" width="224" height="572" rx="10" fill="#f0fdf4" fill-opacity="0.55" stroke="#16a34a" stroke-width="1.6" stroke-dasharray="6,4"/>
  <text x="52" y="176" fill="#15803d" font-size="13" font-weight="800">1. 天线选频（拉线圈调频）</text>

  <rect x="276" y="152" width="376" height="572" rx="10" fill="#eff6ff" fill-opacity="0.55" stroke="#2563eb" stroke-width="1.6" stroke-dasharray="6,4"/>
  <text x="290" y="176" fill="#1d4ed8" font-size="13" font-weight="800">2. Cascode 高放（Q6+Q7，防自激）</text>

  <rect x="666" y="152" width="194" height="572" rx="10" fill="#faf5ff" fill-opacity="0.6" stroke="#8b5cf6" stroke-width="1.6" stroke-dasharray="6,4"/>
  <text x="680" y="176" fill="#6d28d9" font-size="13" font-weight="800">3. 微偏置 AM 检波</text>

  <rect x="874" y="152" width="274" height="572" rx="10" fill="#fffbeb" fill-opacity="0.6" stroke="#f59e0b" stroke-width="1.6" stroke-dasharray="6,4"/>
  <text x="888" y="176" fill="#b45309" font-size="13" font-weight="800">4. Q8 音频推级 → USB 音箱</text>

  <!-- 顶部 +5V 电源轨 (y=116) -->
  {svg_vcc(1008, 116, "+5V (独立充电宝)")}
  {svg_line(338, 116, 1008, 116, ACCENT_RED, 2.8)}
  {svg_dot(338, 116, ACCENT_RED)}
  {svg_dot(462, 116, ACCENT_RED)}
  {svg_dot(604, 116, ACCENT_RED)}
  {svg_dot(702, 116, ACCENT_RED)}
  {svg_dot(1008, 116, ACCENT_RED)}

  <!-- 电源退耦电容 100uF // 0.1uF (x=604) -->
  {svg_ecap_v(604, 116, 220, plus_top=True)}
  {svg_line(604, 220, 604, 704, WIRE, 1.8)}
  {svg_dot(604, 704)}
  <text x="618" y="206" fill="#0f172a" font-size="11" font-weight="700">100µF</text>
  <text x="618" y="220" fill="#64748b" font-size="10">//0.1µF</text>

  <!-- ========== 1. 天线调谐输入回路（固定 33pF + 22pF = 55pF，靠拉伸 L2 微调！） ========== -->
  {svg_antenna(78, 260, ACCENT_BLUE)}
  <text x="78" y="206" text-anchor="middle" fill="#1d4ed8" font-size="12" font-weight="800">ANT2 (~1m)</text>
  {svg_line(78, 260, 78, 404, ACCENT_BLUE, 2.4)}
  {svg_cap_h(78, 134, 404, ACCENT_BLUE)}
  <text x="106" y="384" text-anchor="middle" fill="#1d4ed8" font-size="11" font-weight="700">C_ant2</text>
  <text x="106" y="428" text-anchor="middle" fill="#1d4ed8" font-size="11">15 pF</text>

  {svg_line(134, 404, 220, 404, ACCENT_BLUE, 2.4)}
  {svg_dot(134, 404, ACCENT_BLUE)}
  {svg_dot(178, 404, ACCENT_BLUE)}
  {svg_dot(220, 404, ACCENT_BLUE)}

  {svg_inductor_v(134, 404, 554, ACCENT_GREEN)}
  {svg_line(134, 554, 134, 704)}
  {svg_dot(134, 704)}
  <text x="118" y="472" text-anchor="end" fill="#15803d" font-size="12" font-weight="800">L2</text>
  <text x="118" y="488" text-anchor="end" fill="#15803d" font-size="11" font-weight="700">1.5µH</text>
  <text x="118" y="502" text-anchor="end" fill="#b45309" font-size="10">拉伸调频</text>

  {svg_cap_v(178, 404, 554)}
  {svg_line(178, 554, 178, 704)}
  {svg_dot(178, 704)}
  <text x="178" y="390" text-anchor="middle" fill="#0f172a" font-size="11" font-weight="700">33pF</text>

  {svg_cap_v(220, 404, 554, ACCENT_AMBER)}
  {svg_line(220, 554, 220, 704)}
  {svg_dot(220, 704)}
  <text x="220" y="390" text-anchor="middle" fill="#b45309" font-size="11" font-weight="700">22pF</text>
  <text x="200" y="592" text-anchor="middle" fill="#64748b" font-size="10">(共55pF固定)</text>

  <!-- 耦合电容 Cc6 = 22 pF 到 Q6.B -->
  {svg_line(220, 404, 244, 404, ACCENT_BLUE, 2.4)}
  {svg_line(244, 404, 244, 526, ACCENT_BLUE, 2.4)}
  {svg_cap_h(244, 338, 526, ACCENT_BLUE)}
  <text x="291" y="506" text-anchor="middle" fill="#1d4ed8" font-size="11.5" font-weight="700">Cc6 = 22 pF</text>

  <!-- ========== 2. Cascode 共射-共基高放 (Q6 + Q7) ========== -->
  {svg_resistor_v(338, 116, 382)}
  <text x="322" y="246" text-anchor="end" fill="#0f172a" font-size="11.5" font-weight="700">R1</text>
  <text x="322" y="262" text-anchor="end" fill="#64748b" font-size="11">22 kΩ</text>
  {svg_dot(338, 382)}
  {svg_line(338, 382, q7["B"][0], q7["B"][1])}

  {svg_dot(384, 382)}
  {svg_cap_v(384, 382, 456, ACCENT_BLUE)}
  {svg_gnd(384, 456)}
  <text x="400" y="422" fill="#1d4ed8" font-size="11" font-weight="700">0.1µF</text>

  {svg_resistor_v(338, 382, 526)}
  <text x="322" y="452" text-anchor="end" fill="#0f172a" font-size="11.5" font-weight="700">R2</text>
  <text x="322" y="468" text-anchor="end" fill="#64748b" font-size="11">15 kΩ</text>
  {svg_dot(338, 526)}
  {svg_line(338, 526, q6["B"][0], q6["B"][1])}

  {svg_resistor_v(338, 526, 704)}
  <text x="322" y="616" text-anchor="end" fill="#0f172a" font-size="11.5" font-weight="700">R3</text>
  <text x="322" y="632" text-anchor="end" fill="#64748b" font-size="11">10 kΩ</text>
  {svg_dot(338, 704)}

  {q7_svg}
  <text x="484" y="378" fill="#0f172a" font-size="13" font-weight="800">Q7 (共基)</text>
  <text x="484" y="395" fill="#2563eb" font-size="11.5" font-weight="700">MMBT3904</text>

  {svg_line(462, q7["E"][1], 462, q6["C"][1], WIRE, 2.6)}
  <rect x="476" y="444" width="84" height="19" rx="4" fill="#eff6ff" stroke="#bfdbfe"/>
  <text x="518" y="458" text-anchor="middle" fill="#1d4ed8" font-size="10.5" font-weight="700">Vc6≈1.96V</text>

  {q6_svg}
  <text x="484" y="522" fill="#0f172a" font-size="13" font-weight="800">Q6 (共射)</text>
  <text x="484" y="539" fill="#2563eb" font-size="11.5" font-weight="700">MMBT3904</text>

  {svg_line(462, q6["E"][1], 462, 584)}
  {svg_dot(462, 584)}
  {svg_resistor_v(462, 584, 704)}
  <text x="446" y="644" text-anchor="end" fill="#0f172a" font-size="12" font-weight="700">Re6</text>
  <text x="446" y="660" text-anchor="end" fill="#64748b" font-size="11">220 Ω</text>
  {svg_dot(462, 704)}

  {svg_line(462, 584, 522, 584)}
  {svg_cap_v(522, 584, 704)}
  {svg_dot(522, 704)}
  <text x="538" y="644" fill="#0f172a" font-size="12" font-weight="700">Ce6</text>
  <text x="538" y="660" fill="#64748b" font-size="11">10 nF (103)</text>

  <!-- Q7 集电极槽路 L3 // 33pF // 22pF -->
  {svg_line(462, q7["C"][1], 462, 318)}
  {svg_dot(462, 318, ACCENT_BLUE)}
  {svg_inductor_v(462, 198, 318, ACCENT_GREEN)}
  {svg_line(462, 116, 462, 198, ACCENT_RED, 2.4)}
  {svg_dot(462, 198, ACCENT_RED)}
  <text x="446" y="252" text-anchor="end" fill="#15803d" font-size="12" font-weight="800">L3</text>
  <text x="446" y="268" text-anchor="end" fill="#15803d" font-size="11" font-weight="700">1.5µH</text>

  {svg_line(462, 198, 548, 198, ACCENT_RED, 2.4)}
  {svg_dot(508, 198, ACCENT_RED)}
  {svg_cap_v(508, 198, 318)}
  <text x="508" y="190" text-anchor="middle" fill="#0f172a" font-size="11" font-weight="700">33pF</text>

  {svg_cap_v(548, 198, 318, ACCENT_AMBER)}
  <text x="548" y="190" text-anchor="middle" fill="#b45309" font-size="11" font-weight="700">22pF</text>

  {svg_line(462, 318, 596, 318, ACCENT_BLUE, 2.6)}
  <path d="M 596 318 A 8 8 0 0 1 612 318" fill="none" stroke="{ACCENT_BLUE}" stroke-width="2.6"/>
  {svg_line(612, 318, 636, 318, ACCENT_BLUE, 2.6)}
  {svg_dot(508, 318, ACCENT_BLUE)}
  {svg_dot(548, 318, ACCENT_BLUE)}
  {svg_tp_badge(540, 348, "RX-TP4: 16MHz AM", ACCENT_BLUE)}

  <!-- ========== 3. 微偏置 AM 包络检波 ========== -->
  {svg_cap_h(636, 702, 318, ACCENT_PURPLE)}
  <text x="670" y="298" text-anchor="middle" fill="#0f172a" font-size="11.5" font-weight="700">Cd1</text>
  <text x="670" y="342" text-anchor="middle" fill="#64748b" font-size="10.5">100 pF</text>

  {svg_resistor_v(702, 116, 318)}
  <text x="718" y="214" fill="#7c3aed" font-size="11.5" font-weight="800">R_bias</text>
  <text x="718" y="230" fill="#7c3aed" font-size="11" font-weight="700">220 kΩ</text>
  <text x="718" y="245" fill="#64748b" font-size="10">20µA 消死区</text>
  {svg_dot(702, 318, ACCENT_PURPLE)}

  {svg_diode_h(702, 772, 318, ACCENT_PURPLE)}
  <text x="735" y="294" text-anchor="middle" fill="#6d28d9" font-size="12.5" font-weight="800">D1</text>
  <text x="735" y="344" text-anchor="middle" fill="#6d28d9" font-size="9.5" font-weight="700">1N5819/1N4148</text>
  {svg_dot(772, 318, ACCENT_PURPLE)}

  {svg_resistor_v(772, 318, 476)}
  {svg_line(772, 476, 772, 704)}
  {svg_dot(772, 704)}
  <text x="756" y="394" text-anchor="end" fill="#0f172a" font-size="11.5" font-weight="700">R_det</text>
  <text x="756" y="410" text-anchor="end" fill="#64748b" font-size="11">10 kΩ</text>

  {svg_line(772, 318, 824, 318, ACCENT_PURPLE, 2.4)}
  {svg_dot(824, 318, ACCENT_PURPLE)}
  {svg_cap_v(824, 318, 476, ACCENT_PURPLE)}
  {svg_line(824, 476, 824, 704)}
  {svg_dot(824, 704)}
  <text x="802" y="502" text-anchor="middle" fill="#7c3aed" font-size="11" font-weight="700">C_det</text>
  <text x="802" y="516" text-anchor="middle" fill="#7c3aed" font-size="10.5" font-weight="700">2.2nF</text>
  <text x="802" y="529" text-anchor="middle" fill="#64748b" font-size="9.5">(222)</text>

  {svg_tp_badge(798, 278, "RX-TP5: 纯语音", ACCENT_PURPLE)}

  <!-- ========== 4. Q8 单管 AUX 线路放大 → 直插 USB 有源音箱（免 LM386 & 电位器！） ========== -->
  {svg_line(824, 318, 854, 318, ACCENT_AMBER, 2.4)}
  {svg_line(854, 318, 854, 444, ACCENT_AMBER, 2.4)}
  {svg_ecap_h(854, 932, 444, plus_left=True)}
  <text x="893" y="422" text-anchor="middle" fill="#0f172a" font-size="11.5" font-weight="700">Ca1 1µF</text>

  <!-- Q8 自偏置电阻 Rb8 = 470 kΩ (C -> B) -->
  {svg_line(932, 444, q8["B"][0], q8["B"][1])}
  {svg_dot(932, 444)}
  {svg_line(932, 444, 932, 356)}
  {svg_resistor_h(932, 1008, 356)}
  <text x="970" y="340" text-anchor="middle" fill="#0f172a" font-size="11.5" font-weight="700">Rb8 = 470 kΩ</text>
  {svg_dot(1008, 356)}

  <!-- Q8 集电极电阻 Rc8 = 4.7 kΩ -->
  {svg_resistor_v(1008, 116, 356)}
  <text x="1024" y="236" fill="#0f172a" font-size="12" font-weight="700">Rc8</text>
  <text x="1024" y="252" fill="#64748b" font-size="11">4.7 kΩ</text>
  {svg_line(1008, 356, q8["C"][1] if False else 1008, q8["C"][1])}

  {q8_svg}
  <text x="1028" y="440" fill="#0f172a" font-size="13" font-weight="800">Q8</text>
  <text x="1028" y="457" fill="#2563eb" font-size="11.5" font-weight="700">MMBT3904</text>
  <text x="1028" y="473" fill="#b45309" font-size="10.5">~11× 线性推级</text>
  <text x="1028" y="489" fill="#64748b" font-size="10">Vc8≈2.45V</text>

  <!-- Q8 射极电阻 Re8 = 100 Ω (不旁路，保高输入阻抗+低失真!) -->
  {svg_resistor_v(1008, q8["E"][1], 704)}
  <text x="992" y="594" text-anchor="end" fill="#0f172a" font-size="12" font-weight="700">Re8</text>
  <text x="992" y="610" text-anchor="end" fill="#64748b" font-size="11">100 Ω</text>
  {svg_dot(1008, 704)}

  <!-- 输出耦合电容 Ca2 = 4.7 uF 到 USB 音箱 3.5mm AUX 线！ -->
  {svg_line(1008, 356, 1044, 356, ACCENT_GREEN, 2.6)}
  {svg_ecap_h(1044, 1116, 356, plus_left=True)}
  <text x="1080" y="334" text-anchor="middle" fill="#0f172a" font-size="11.5" font-weight="700">Ca2 4.7µF</text>
  {svg_line(1116, 356, 1134, 356, ACCENT_GREEN, 2.6)}
  <circle cx="1134" cy="356" r="5" fill="#ffffff" stroke="{ACCENT_GREEN}" stroke-width="2.5"/>

  <!-- 3.5mm AUX 插头去 USB 音箱标注框 -->
  <rect x="1032" y="520" width="108" height="148" rx="8" fill="#f0fdf4" stroke="#16a34a" stroke-width="2"/>
  <text x="1086" y="544" text-anchor="middle" fill="#14532d" font-size="12.5" font-weight="800">USB 有源音箱</text>
  <text x="1086" y="562" text-anchor="middle" fill="#15803d" font-size="11" font-weight="700">3.5mm AUX 线</text>
  <text x="1086" y="586" text-anchor="middle" fill="#166534" font-size="11">• 左/右声道(尖/环)</text>
  <text x="1086" y="602" text-anchor="middle" fill="#166534" font-size="11" font-weight="700">→ 接 Ca2 右端</text>
  <text x="1086" y="624" text-anchor="middle" fill="#475569" font-size="11">• 公共地(最底环)</text>
  <text x="1086" y="640" text-anchor="middle" fill="#475569" font-size="11" font-weight="700">→ 接本板 GND</text>
  <text x="1086" y="660" text-anchor="middle" fill="#dc2626" font-size="10" font-weight="700">音箱旋钮调音量!</text>
  {svg_line(1134, 362, 1134, 520, ACCENT_GREEN, 2.0, dash="4,3")}

  <!-- 公共地线 GND (y=704) -->
  {svg_line(134, 704, 1086, 704, WIRE, 2.6)}
  {svg_line(1086, 668, 1086, 704, WIRE, 2.0)}
  {svg_dot(1086, 704)}
  {svg_gnd(604, 704)}

  <!-- ================= 右侧实战贴士卡片 ================= -->
  <!-- 卡片 1：二极管套包怎么挑 D1？ -->
  <g transform="translate(1182, 76)">
    <rect width="298" height="172" rx="10" fill="#faf5ff" stroke="#c4b5fd" stroke-width="1.6"/>
    <text x="16" y="28" fill="#4c1d95" font-size="14" font-weight="800">你的二极管套包怎么挑 D1？</text>
    <line x1="16" y1="38" x2="282" y2="38" stroke="#ddd6fe" stroke-width="1"/>
    <text x="16" y="62" fill="#15803d" font-size="12.5" font-weight="800">① 首选：1N5819 / 1N5817 / BAT54</text>
    <text x="24" y="80" fill="#334155" font-size="11.5">肖特基管（压降低、高频快，检波最灵敏）</text>
    <text x="16" y="106" fill="#2563eb" font-size="12.5" font-weight="800">② 次选：1N4148（红色小玻璃管）</text>
    <text x="24" y="124" fill="#334155" font-size="11.5">套包里必有！配合 220kΩ 偏置完全够用</text>
    <text x="16" y="150" fill="#dc2626" font-size="12.5" font-weight="800">✗ 禁用：1N4007 / 1N5408 整流管</text>
    <text x="24" y="166" fill="#991b1b" font-size="11">结电容太大、反向恢复慢，16 MHz 检不动！</text>
  </g>

  <!-- 卡片 2：没买微调电容怎么调准 16 MHz？ -->
  <g transform="translate(1182, 264)">
    <rect width="298" height="196" rx="10" fill="#f0fdf4" stroke="#86efac" stroke-width="1.6"/>
    <text x="16" y="28" fill="#14532d" font-size="14" font-weight="800">没微调电容？靠拉伸线圈调频！</text>
    <line x1="16" y1="38" x2="282" y2="38" stroke="#bbf7d0" stroke-width="1"/>
    <text x="16" y="60" fill="#15803d" font-size="12" font-weight="700">• 电容套包配固定电容 = 55 pF：</text>
    <text x="24" y="78" fill="#166534" font-size="11.5">直接用「33 pF + 22 pF 并联」（或单颗 47 pF）</text>
    <text x="16" y="102" fill="#15803d" font-size="12" font-weight="700">• 线圈绕法（网线/跳线单芯铜丝也能绕！）：</text>
    <text x="24" y="120" fill="#166534" font-size="11.5">在 8 mm 笔杆上绕 16~18 圈空心线圈</text>
    <text x="16" y="144" fill="#b45309" font-size="12" font-weight="700">• 看着示波器拿牙签微调：</text>
    <text x="24" y="162" fill="#334155" font-size="11.5">拉长线圈 → 电感变小（频率↑）</text>
    <text x="24" y="180" fill="#334155" font-size="11.5">压紧线圈 → 电感变大（频率↓），找最高峰！</text>
  </g>

  <!-- 卡片 3：USB 音箱防干扰铁律 -->
  <g transform="translate(1182, 476)">
    <rect width="298" height="164" rx="10" fill="#fef2f2" stroke="#fca5a5" stroke-width="1.6"/>
    <text x="16" y="28" fill="#991b1b" font-size="14" font-weight="800">USB 音箱供电避坑（超级重要！）</text>
    <line x1="16" y1="38" x2="282" y2="38" stroke="#fecaca" stroke-width="1"/>
    <text x="16" y="62" fill="#7f1d1d" font-size="12" font-weight="700">• 绝对不要把 USB 音箱与发射机插在</text>
    <text x="24" y="80" fill="#7f1d1d" font-size="12" font-weight="700">同一个电脑/插排电源上！</text>
    <text x="16" y="104" fill="#334155" font-size="11.5">正确接法：发射板单独接 1 个充电宝；</text>
    <text x="16" y="122" fill="#334155" font-size="11.5">接收板 + USB 音箱共用另 1 个充电宝。</text>
    <text x="16" y="146" fill="#15803d" font-size="11.5" font-weight="700">✓ 这样既彻底隔离地线，又无市电 50Hz 嗡声！</text>
  </g>

  <!-- 卡片 4：拆耳机驻极体咪头极性识别 -->
  <g transform="translate(1182, 656)">
    <rect width="298" height="122" rx="10" fill="#fffbeb" stroke="#fcd34d" stroke-width="1.6"/>
    <text x="16" y="26" fill="#92400e" font-size="13.5" font-weight="800">拆旧耳机咪头：1 秒辨认正负极</text>
    <text x="16" y="48" fill="#78350f" font-size="11.5">翻看咪头背面绿色小焊盘：</text>
    <text x="16" y="68" fill="#b45309" font-size="12" font-weight="700">• 有铜箔连到外圈铝壳的那一脚 = 负极 (−) 接地</text>
    <text x="16" y="88" fill="#15803d" font-size="12" font-weight="700">• 孤立在中间的那一脚 = 正极 (+) 接 R_mic</text>
    <text x="16" y="108" fill="#64748b" font-size="11">（拆焊时烙铁接触别超 2 秒，防高温烫坏内部 FET）</text>
  </g>
</svg>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="生成 16 MHz AM 无线通话系统架构图与收发原理图")
    parser.add_argument("--chrome", default=None, help="自定义 Chrome/Chromium 可执行文件路径")
    parser.add_argument("--svg", action="store_true", help="同时导出独立 SVG 矢量图")
    parser.add_argument("--only", default=None, help="仅生成指定名称的一张图")
    args = parser.parse_args()

    chrome_bin = find_chrome(args.chrome)
    jobs = [
        ("wireless_system_overview", build_system_overview_svg(), 1360, 780, "#ffffff"),
        ("schematic_am_transmitter", build_am_transmitter_svg(), 1480, 820, "#ffffff"),
        ("schematic_am_receiver", build_am_receiver_svg(), 1540, 820, "#ffffff"),
        ("schematic_am_receiver_usb_speaker", build_am_receiver_usb_speaker_svg(), 1500, 800, "#ffffff"),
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
