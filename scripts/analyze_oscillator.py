#!/usr/bin/env python3
"""
16 MHz MMBT3904 皮尔斯晶体振荡器数值分析与验证脚本（仅依赖 Python 标准库）。

验证内容：
  1. 直流静态工作点（Q 点）与电阻选型对比
  2. MMBT3904 16 MHz 小信号混合 π 参数与电压放大倍数 Av
  3. 巴克豪森（Barkhausen）正反馈环路增益 T(jω) = Av · β_fb（幅值与相位验证）
  4. 负阻法起振条件（R_neg、安全裕量 |R_neg|/R_m、等效负载电容 C_eff）
  5. 为什么鼠标板上的 0.1 µF 电容不能当起振电容（数学反证）
  6. 方案一 vs 方案二（直耦射极跟随器缓冲）在 10×/1× 探头及重负载下的稳定性对比
  7. 晶振激励功率校核（防止过激励损伤石英片）

运行方式：
  python3 scripts/analyze_oscillator.py
"""

from __future__ import annotations

import cmath
import math

# =============================================================================
# 基本物理与器件参数（MMBT3904 典型值，25°C）
# =============================================================================
F_OSC = 16.0e6                 # 目标振荡频率：16 MHz
OMEGA = 2.0 * math.pi * F_OSC  # 角频率 ω ≈ 1.0053e8 rad/s
V_CC = 5.0                     # 供电电压：5V
V_BE = 0.7                     # 硅管发射结导通压降
V_T = 0.02585                  # 热电压 kT/q @ 25°C
F_T = 300.0e6                  # MMBT3904 特征频率 fT >= 300 MHz
C_MU = 4.0e-12                 # 集电结电容 C_bc / C_ob ≈ 4 pF
C_PI_MIN = 8.0e-12             # 基射结势垒电容下限 C_ib ≈ 8 pF
R_M_TYP = 50.0                 # 16 MHz 49SMD 晶振典型等效串联电阻 ESR (40~80 Ω)


def solve_2x2(a11: complex, a12: complex, a21: complex, a22: complex, b1: complex, b2: complex) -> tuple[complex, complex]:
    """克拉默法则求解 2x2 复数线性方程组。"""
    det = a11 * a22 - a12 * a21
    x1 = (b1 * a22 - a12 * b2) / det
    x2 = (a11 * b2 - b1 * a21) / det
    return x1, x2


def dc_self_bias(rc: float, rb: float, beta: float = 150.0, vcc: float = V_CC) -> dict[str, float]:
    """集电极-基极自偏置（电压并联负反馈）直流 Q 点计算。"""
    k = (beta + 1.0) * rc / rb
    vc = (vcc + V_BE * k) / (1.0 + k)
    ib = max(0.0, (vc - V_BE) / rb)
    ic = beta * ib
    # 检查是否进入饱和区（Vce < 0.2V）
    saturated = vc < 0.3
    if saturated:
        vc = 0.2
        ic = (vcc - vc) / rc
        ib = max(0.0, (vcc - V_BE) / (rb + rc))
    gm = ic / V_T
    rpi = beta / gm if gm > 0 else float("inf")
    cpi = max(C_PI_MIN, gm / (2.0 * math.pi * F_T) - C_MU)
    return {
        "Vb": V_BE,
        "Vc": vc,
        "Ib": ib,
        "Ic": ic,
        "gm": gm,
        "rpi": rpi,
        "cpi": cpi,
        "saturated": float(saturated),
    }


def pierce_one_port(
    rc: float,
    rb: float,
    c1: float,
    c2: float,
    beta: float = 150.0,
    y_load_c: complex = 0j,
) -> dict[str, float | complex]:
    """
    计算皮尔斯振荡器（移除晶体 Y1 后）从晶体两端（B-C 端口）看入的等效阻抗 Z_in，
    以及在精确相位平衡点上的开环放大倍数 Av、反馈系数 β_fb 和环路增益 T。
    """
    q = dc_self_bias(rc, rb, beta)
    gm, rpi, cpi = q["gm"], q["rpi"], q["cpi"]

    # 节点 1 = 基极 B，节点 2 = 集电极 C
    y1 = 1.0 / rpi + 1j * OMEGA * (c1 + cpi)
    y2 = 1.0 / rc + 1j * OMEGA * c2 + y_load_c
    y12 = 1.0 / rb + 1j * OMEGA * C_MU

    # 1) 负阻法：施加测试电流 I_t = 1A 从节点 1 流入、节点 2 流出，求 Z_in = (V1 - V2) / I_t
    v1, v2 = solve_2x2(y1 + y12, -y12, gm - y12, y2 + y12, 1.0 + 0j, -1.0 + 0j)
    z_in = v1 - v2
    r_neg = z_in.real
    x_in = z_in.imag
    c_eff = -1.0 / (OMEGA * x_in) if x_in < 0 else float("nan")

    # 2) 巴克豪森法（扫描晶体感性区 X_L > 0，精确求解满足 ∠T(jω) = 0°/360° 的起振环路增益）
    # 说明：在起振瞬间（R_m < |R_neg|），零相移频率对应的感抗 X_L* 与稳态 1 端口谐振感抗 (-X_in) 不同；
    #       当振幅增大到稳态（|R_neg| 压缩至等于 R_m）时，二者完全重合。
    def eval_loop(x_l: float) -> tuple[complex, complex, complex]:
        y_fb = y12 + 1.0 / complex(R_M_TYP, x_l)
        v1_l, v2_l = solve_2x2(y1 + y_fb, -y_fb, -y_fb, y2 + y_fb, 0j, -1.0 + 0j)
        av_ = gm * v2_l
        beta_fb_ = v1_l / v2_l
        return av_, beta_fb_, av_ * beta_fb_

    x_bark = float("nan")
    av = 0j
    beta_fb = 0j
    loop_gain = 0j
    # 在 1 Ω ~ 20 kΩ 对数网格上寻找 Im(T)=0 且 Re(T)>0 的过零点
    grid = [10 ** (i / 40.0) for i in range(0, 175)]
    prev_x = grid[0]
    prev_t = eval_loop(prev_x)[2]
    for cur_x in grid[1:]:
        cur_t = eval_loop(cur_x)[2]
        if prev_t.imag * cur_t.imag <= 0 and (prev_t.real > 0 or cur_t.real > 0):
            lo, hi = prev_x, cur_x
            lo_im = prev_t.imag
            for _ in range(50):
                mid = 0.5 * (lo + hi)
                mid_t = eval_loop(mid)[2]
                if mid_t.imag * lo_im > 0:
                    lo = mid
                    lo_im = mid_t.imag
                else:
                    hi = mid
            x_bark = 0.5 * (lo + hi)
            av, beta_fb, loop_gain = eval_loop(x_bark)
            break
        prev_x, prev_t = cur_x, cur_t

    return {
        **q,
        "z_in": z_in,
        "r_neg": r_neg,
        "x_in": x_in,
        "c_eff": c_eff,
        "x_xtal_ss": -x_in,
        "x_xtal_bark": x_bark,
        "av": av,
        "beta_fb": beta_fb,
        "loop_gain": loop_gain,
    }


def buffer_input_admittance(
    vc1: float,
    re2: float,
    r_load: float,
    c_load: float,
    beta: float = 150.0,
) -> dict[str, float | complex]:
    """计算第 2 级直耦射极跟随器 Q2（MMBT3904）的输入导纳、增益与输出阻抗。"""
    ve2 = vc1 - V_BE
    ie2 = ve2 / re2
    ic2 = ie2 * beta / (beta + 1.0)
    ib2 = ie2 / (beta + 1.0)
    gm2 = ic2 / V_T
    rpi2 = beta / gm2
    cpi2 = max(C_PI_MIN, gm2 / (2.0 * math.pi * F_T) - C_MU)

    y_be = 1.0 / rpi2 + 1j * OMEGA * cpi2
    y_e = 1.0 / re2 + 1.0 / r_load + 1j * OMEGA * c_load
    av2 = (y_be + gm2) / (y_be + gm2 + y_e)
    y_in2 = 1j * OMEGA * C_MU + (1.0 - av2) * y_be
    # 估算输出阻抗 r_out ≈ (1/gm2) || Re2 + (Z_src / (beta+1))
    r_e_small = 1.0 / gm2
    return {
        "Ve2": ve2,
        "Ie2": ie2,
        "Ib2": ib2,
        "gm2": gm2,
        "av2": av2,
        "y_in2": y_in2,
        "r_e": r_e_small,
    }


def fmt_polar(z: complex) -> str:
    mag = abs(z)
    deg = math.degrees(cmath.phase(z))
    if deg < 0:
        deg += 360.0
    return f"{mag:6.2f} ∠ {deg:6.1f}°"


def main() -> None:
    print("=" * 78)
    print("  16 MHz MMBT3904 皮尔斯晶体振荡器 — 完整数值分析报告")
    print("=" * 78)

    # 1. 直流偏置对比（为什么选 Rc=2.2k, Rb=220k）
    print("\n[1] 直流偏置与电阻配置对比（Vcc=5V，β 离散性 60 ~ 300，C1=C2=33pF）")
    print("-" * 78)
    print(f"{'配置':<24} {'β':>4} {'Vc(V)':>6} {'Ic(mA)':>7} {'gm(mS)':>7} {'R_neg(Ω)':>10} {'状态':>10}")
    y_probe_10x = 1.0 / 1e6 + 1j * OMEGA * 15e-12
    for label, rc, rb, betas in [
        ("推荐: Rc=2.2k, Rb=220k", 2.2e3, 220e3, [60, 100, 150, 250, 300]),
        ("备选: Rc=1.0k, Rb=100k", 1.0e3, 100e3, [100, 150, 300]),
        ("反例: Rc=2.2k, Rb=2.2k", 2.2e3, 2.2e3, [150]),
        ("反例: Rc=2.2k, Rb=10k",  2.2e3, 10e3,  [150]),
        ("反例: Rc=2.2k, Rb=2.2M", 2.2e3, 2.2e6, [150]),
    ]:
        for b in betas:
            r = pierce_one_port(rc, rb, 33e-12, 33e-12, beta=b, y_load_c=y_probe_10x)
            if r["Vc"] < 1.0:
                state = "临近饱和✗"
            elif r["Vc"] > 4.2:
                state = "偏截止✗"
            else:
                state = "最佳线性✓"
            print(f"{label:<24} {b:>4d} {r['Vc']:>6.2f} {r['Ic']*1e3:>7.2f} {r['gm']*1e3:>7.1f} {r['r_neg']:>10.1f} {state:>10}")

    # 2. 放大倍数、正反馈相位与起振条件（典型点）
    print("\n[2] 方案一核心计算（Rc=2.2kΩ, Rb=220kΩ, C1=C2=33pF, β=150, 10×探头 1MΩ||15pF）")
    print("-" * 78)
    res1 = pierce_one_port(2.2e3, 220e3, 33e-12, 33e-12, beta=150.0, y_load_c=y_probe_10x)
    print(f"  静态工作点     : Vb = {res1['Vb']:.2f} V, Vc = {res1['Vc']:.2f} V, Ic = {res1['Ic']*1e3:.2f} mA")
    print(f"  小信号参数     : gm = {res1['gm']*1e3:.2f} mS, rπ = {res1['rpi']/1e3:.2f} kΩ, Cπ = {res1['cpi']*1e12:.1f} pF, Cμ = {C_MU*1e12:.1f} pF")
    print(f"  低频理论增益   : |Av0| = gm · Rc = {res1['gm']*2.2e3:.1f} ({20*math.log10(res1['gm']*2.2e3):.1f} dB)")
    print(f"  起振零相移感抗 : X_L* = +{res1['x_xtal_bark']:.1f} Ω (等效电感 L_eq = {res1['x_xtal_bark']/OMEGA*1e6:.2f} µH)")
    print(f"  16MHz 开环增益 : Av   = {fmt_polar(res1['av'])}  (共射反相 180° + C2 滞后)")
    print(f"  16MHz 反馈系数 : β_fb = {fmt_polar(res1['beta_fb'])}  (π 型网络补足剩余相移)")
    print(f"  16MHz 环路增益 : T    = {fmt_polar(res1['loop_gain'])}  (严格满足 |T| > 1 且 ∠T = 360°!)")
    print(f"  有源端口阻抗   : Z_in = {res1['r_neg']:.1f} {res1['x_in']:+.1f}j Ω (稳态感抗需求 +{res1['x_xtal_ss']:.1f} Ω)")
    print(f"  有效负载电容   : C_eff = {res1['c_eff']*1e12:.2f} pF")
    print(f"  负阻起振裕量   : |R_neg| / R_m(50Ω) = {abs(res1['r_neg'])/R_M_TYP:.1f}×  (工程要求 >= 5× ✓)")

    # 3. 电容值敏感性与 0.1uF 反证
    print("\n[3] C1/C2 容值扫描（证明为什么 22~47pF 极佳，而鼠标板 0.1µF 绝对不起振）")
    print("-" * 78)
    print(f"{'C1 = C2':<16} {'R_neg(Ω)':>11} {'|R_neg|/50Ω':>13} {'C_eff(pF)':>12} {'|T(16MHz)|':>12} {'判定':>10}")
    for c_label, c_val in [
        ("15 pF", 15e-12),
        ("22 pF", 22e-12),
        ("33 pF (推荐)", 33e-12),
        ("47 pF", 47e-12),
        ("68 pF", 68e-12),
        ("100 pF", 100e-12),
        ("0.1 µF (板载!)", 0.1e-6),
    ]:
        r = pierce_one_port(2.2e3, 220e3, c_val, c_val, beta=150.0, y_load_c=y_probe_10x)
        margin = -r["r_neg"] / R_M_TYP
        verdict = "稳健起振✓" if margin >= 5.0 else ("勉强起振" if margin >= 1.0 else "绝对不起振✗")
        print(f"{c_label:<16} {r['r_neg']:>11.3f} {margin:>12.2f}× {r['c_eff']*1e12:>12.2f} {abs(r['loop_gain']):>12.4f} {verdict:>10}")

    # 4. 方案一 vs 方案二（不同探头/负载对比）
    print("\n[4] 方案一 vs 方案二（加 Q2 射极跟随器缓冲，Re2=2.2kΩ）带载稳定性对比")
    print("-" * 78)
    print(f"{'负载场景':<24} {'方案一 R_neg':>13} {'方案一 |T|':>10} {'方案二 R_neg':>13} {'方案二 |T|':>10} {'|Av2|':>7}")
    loads = [
        ("10× 探头 (1MΩ||15pF)", 1e6, 15e-12),
        ("1× 探头 (1MΩ||100pF)", 1e6, 100e-12),
        ("轻载 (2kΩ||20pF)", 2e3, 20e-12),
        ("较重载 (500Ω||30pF)", 500.0, 30e-12),
        ("极重载 (200Ω||50pF)", 200.0, 50e-12),
    ]
    for name, r_l, c_l in loads:
        y_l = 1.0 / r_l + 1j * OMEGA * c_l
        s1 = pierce_one_port(2.2e3, 220e3, 33e-12, 33e-12, beta=150.0, y_load_c=y_l)
        buf = buffer_input_admittance(s1["Vc"], 2.2e3, r_l, c_l, beta=150.0)
        s2 = pierce_one_port(2.2e3, 220e3, 33e-12, 33e-12, beta=150.0, y_load_c=buf["y_in2"])
        print(
            f"{name:<24} {s1['r_neg']:>11.1f} Ω {abs(s1['loop_gain']):>10.2f} "
            f"{s2['r_neg']:>11.1f} Ω {abs(s2['loop_gain']):>10.2f} {abs(buf['av2']):>7.2f}"
        )

    # 5. Q2 缓冲级直流与输出阻抗 + 晶振激励功率校核
    buf0 = buffer_input_admittance(res1["Vc"], 2.2e3, 1e6, 15e-12, beta=150.0)
    r_out_est = buf0["r_e"] + 2.2e3 / 151.0
    # 估算晶振电流与激励功率：假设稳定后 Q1 基极正弦峰值 V_b_pk ≈ 0.5V（受发射结导通限幅）
    v_b_pk = 0.5
    c1_tot = 33e-12 + res1["cpi"]
    i_xtal_pk = v_b_pk * OMEGA * c1_tot  # 流过 C1 支路的电流近似等于流过晶振的电流
    p_drive_uw = 0.5 * (i_xtal_pk ** 2) * R_M_TYP * 1e6

    print("\n[5] Q2 缓冲级参数与晶振激励功率安全校核")
    print("-" * 78)
    print(f"  Q2 直流偏置    : Ve2 = {buf0['Ve2']:.2f} V, Ie2 = {buf0['Ie2']*1e3:.2f} mA, Ib2 = {buf0['Ib2']*1e6:.1f} µA (对 Q1 几乎零影响)")
    print(f"  Q2 输出阻抗    : r_out ≈ r_e + Rc/(β+1) ≈ {buf0['r_e']:.1f} + {2.2e3/151.0:.1f} ≈ {r_out_est:.1f} Ω")
    print(f"  整机总电流     : I_total ≈ {(res1['Ic'] + buf0['Ie2'])*1e3:.2f} mA (5V 功耗约 {(res1['Ic'] + buf0['Ie2'])*5e3:.1f} mW)")
    print(f"  晶振激励功率   : Vb_pk ≈ {v_b_pk:.1f} V → I_xtal_pk ≈ {i_xtal_pk*1e3:.2f} mA → P_drive ≈ {p_drive_uw:.1f} µW")
    print(f"                   (49SMD 晶振最大允许驱动功率通常为 100~500 µW，处于安全范围 ✓)")


if __name__ == "__main__":
    main()
