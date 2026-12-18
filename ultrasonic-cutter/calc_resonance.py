#!/usr/bin/env python3
"""
超声波美工刀（SR04 实验版 & 50W 实用版）参数计算脚本：
  1. 方案一（NE555）：扫频范围、占空比、LC 串联谐振匹配电感、压电片安全电压校核
  2. 方案二（SG3525 + 50W 振子）：变压器变比、次级高压估算、不同 C0 下的匹配电感参考

运行方式：
  python3 ultrasonic-cutter/calc_resonance.py
"""

from __future__ import annotations

import math


def plan1_analysis() -> None:
    print("=" * 68)
    print("方案一：NE555 + 图腾柱推挽 + LC 串联谐振驱动 SR04 (TCT40-16T)")
    print("=" * 68)

    vcc = 12.0
    # NE555 + 图腾柱发射极跟随器，高低电平约 1.0V ~ 10.0V -> 约 9.0Vpp 方波
    v_sq_pp = 9.0
    v_fund_rms = (2.0 * v_sq_pp / math.pi) / math.sqrt(2.0)

    r1 = 1e3
    r2 = 10e3
    c1 = 1e-9
    c0_sr04 = 2.2e-9  # TCT40-16T 典型静态电容 2000~2400 pF
    r_motional = 500.0  # 谐振点等效动态电阻估算（典型 300~800Ω）

    print(f"供电电压: {vcc:.1f} V | 推挽方波峰峰值: ~{v_sq_pp:.1f} Vpp (基波有效值 ~{v_fund_rms:.2f} Vrms)")
    print(f"定时元件: R1 = {r1/1e3:.1f} kΩ, R2 = {r2/1e3:.1f} kΩ, RP1 = 0~20 kΩ, C1 = {c1*1e9:.1f} nF\n")

    print(f"{'RP1 (kΩ)':>10} | {'频率 (kHz)':>10} | {'占空比':>8} | {'Xc @2.2nF (Ω)':>14} | {'理论 L1 (mH)':>13}")
    print("-" * 68)
    for rp_k in [0.0, 4.0, 7.5, 10.0, 15.0, 20.0]:
        rb = r2 + rp_k * 1e3
        f_hz = 1.44 / ((r1 + 2.0 * rb) * c1)
        duty = (r1 + rb) / (r1 + 2.0 * rb) * 100.0
        xc = 1.0 / (2.0 * math.pi * f_hz * c0_sr04)
        l_match = 1.0 / ((2.0 * math.pi * f_hz) ** 2 * c0_sr04)
        print(f"{rp_k:10.1f} | {f_hz/1e3:10.2f} | {duty:7.1f}% | {xc:14.0f} | {l_match*1e3:13.2f}")

    print("\n40 kHz 谐振点安全电压校核（TCT40-16T 额定连续上限 20 Vrms / 60 Vpp）：")
    f0 = 40e3
    xc0 = 1.0 / (2.0 * math.pi * f0 * c0_sr04)
    for r4 in [330.0, 220.0, 100.0]:
        i_rms = v_fund_rms / (r4 + r_motional)
        v_piezo_rms = i_rms * xc0
        v_piezo_pp = v_piezo_rms * 2.0 * math.sqrt(2.0)
        p_r4 = (i_rms ** 2) * r4
        status = "安全" if v_piezo_rms <= 20.0 else "接近/超连续上限，仅宜点动"
        print(
            f"  R4 = {r4:5.0f} Ω → I_rms ≈ {i_rms*1e3:5.2f} mA | "
            f"V_piezo ≈ {v_piezo_rms:5.1f} Vrms ({v_piezo_pp:5.1f} Vpp) | "
            f"P_R4 = {p_r4*1e3:4.1f} mW  [{status}]"
        )


def plan2_analysis() -> None:
    print("\n" + "=" * 68)
    print("方案二：SG3525 + IRFZ44N 推挽升压驱动 40kHz 50W 朗之万换能器")
    print("=" * 68)

    v_in = 12.0
    n_pri = 5
    for n_sec in [90, 100, 110]:
        ratio = n_sec / n_pri
        # 推挽中心抽头，次级方波峰值约 V_in * (N_sec / N_pri)，考虑占空比 ~0.9 与压降
        v_sec_rms = v_in * ratio * 0.90
        print(f"  EE28 变比 {n_pri}+{n_pri}T : {n_sec}T (1:{ratio:.0f}) → 次级空载有效值 ≈ {v_sec_rms:.0f} Vrms")

    print("\n40 kHz 常见 35W~60W 清洗振子静态电容 C0 与理论串联匹配电感：")
    f0 = 40e3
    for c0_nf in [3.0, 3.5, 4.0, 4.5, 5.0]:
        c0 = c0_nf * 1e-9
        l_full = 1.0 / ((2.0 * math.pi * f0) ** 2 * c0)
        print(
            f"  C0 = {c0_nf:.1f} nF → 满谐振 L = {l_full*1e3:.2f} mH "
            f"（工程常用偏感性调谐取 {l_full*1e3*0.55:.2f} ~ {l_full*1e3*0.85:.2f} mH）"
        )


if __name__ == "__main__":
    plan1_analysis()
    plan2_analysis()
