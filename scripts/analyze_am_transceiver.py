#!/usr/bin/env python3
"""
16 MHz AM 简易无线语音收发（无线打电话/对讲）电路数值验算脚本
================================================================
基于已实测成功的「方案二：16 MHz 晶体振荡器 + 射极跟随缓冲（5V供电，1.5 Vpp 输出）」，
对新增的：
  1. 发射端（TX）：驻极体话筒音频前级 Q3 + 串联调幅管 Q4 + 16 MHz 集电极调幅功放 Q5
  2. 接收端（RX）：16 MHz 调谐天线 + Cascode 高放 (Q6+Q7) + 微偏置检波 D1 + LM386 功放
  3. 16 MHz 谐振电感手绕参数（Wheeler 公式）与端到端链路预算
进行完整的直流偏置、高频小信号杂交-π 节点导纳与调制线性度数值验证。

仅依赖 Python 3 标准库。
"""

from __future__ import annotations

import math

VCC = 5.0
VBE = 0.70
VT = 0.02585
BETA = 150.0
FT = 300e6
C_MU = 4.0e-12
C_IB = 8.0e-12
F_RF = 16.0e6
OMEGA_RF = 2 * math.pi * F_RF


def bjt_small_signal(ic: float, beta: float = BETA) -> dict[str, float]:
    gm = ic / VT
    r_pi = beta / gm
    c_pi = max(C_IB, gm / (2 * math.pi * FT) - C_MU)
    return {"gm": gm, "r_pi": r_pi, "c_pi": c_pi, "c_mu": C_MU}


def analyze_tx_audio_modulator() -> None:
    print("=" * 76)
    print("1. 发射端（TX）音频前置放大 Q3 + 串联调幅级 Q4 静态点与增益计算")
    print("=" * 76)
    # Q3: 分压偏置共射音频放大器
    # Rb3a = 100kΩ, Rb3b = 33kΩ, Rc3 = 2.7kΩ (或 2.2kΩ 复用板载!), Re3 = 470Ω (并 Ce3 = 47uF 全旁路)
    # 先测试 Rc3 = 2.2kΩ（用户已有且易得），Rb3a = 100kΩ, Rb3b = 33kΩ, Re3 = 470Ω:
    r_b3a = 100e3
    r_b3b = 27e3
    r_c3 = 4.7e3
    r_e3_dc = 680.0
    r_e3_ac = 0.0  # Ce3 = 47uF 对 300Hz~3.4kHz 语音全旁路 (Xc@300Hz = 11Ω)

    v_th = VCC * r_b3b / (r_b3a + r_b3b)
    r_th = (r_b3a * r_b3b) / (r_b3a + r_b3b)
    ib3 = (v_th - VBE) / (r_th + (BETA + 1) * r_e3_dc)
    ic3 = BETA * ib3
    ie3 = (BETA + 1) * ib3
    ve3 = ie3 * r_e3_dc
    vb3 = ve3 + VBE
    vc3_unloaded = VCC - ic3 * r_c3

    # Q4: 串联调幅射极跟随器（直耦 Q3.C），带载 Q5 高频功放（估算直流等效负载 ~350Ω，即 ~6 mA）
    r_rf_dc_load = 350.0
    denom = 1.0 + r_c3 / ((BETA + 1) * r_rf_dc_load)
    vc3 = (VCC - ic3 * r_c3 + (VBE * r_c3) / ((BETA + 1) * r_rf_dc_load)) / denom
    ve4 = vc3 - VBE
    ie4 = ve4 / r_rf_dc_load
    ib4 = ie4 / (BETA + 1)

    ss3 = bjt_small_signal(ic3)
    r_in4 = (BETA + 1) * r_rf_dc_load
    r_l3_ac = (r_c3 * r_in4) / (r_c3 + r_in4)
    # 计入 Ce3=47uF 在 1kHz 的容抗 ~3.4Ω，交流射极阻抗近似 1/gm
    av3 = -r_l3_ac / (1.0 / ss3["gm"] + r_e3_ac)
    z_in3 = 1.0 / (1.0 / r_th + 1.0 / ss3["r_pi"])

    # 驻极体话筒内阻 ~2.2kΩ 并联偏置电阻 R_mic=4.7kΩ -> 等效源阻抗 ~1.5kΩ
    r_mic_src = 1.5e3
    att_mic = z_in3 / (z_in3 + r_mic_src)
    av_total = abs(av3) * att_mic

    print(f"  元件值: Rb3a=100kΩ, Rb3b=27kΩ, Rc3=4.7kΩ, Re3=680Ω (并 Ce3=47µF)")
    print(f"  Q3 静态点: Vb3 = {vb3:.2f} V, Ve3 = {ve3:.2f} V, Ic3 = {ic3*1e3:.2f} mA")
    print(f"  Q3 集电极 (带Q4直耦): Vc3 = {vc3:.2f} V (空载 {vc3_unloaded:.2f} V)")
    print(f"  Q4 串联调幅输出 (V_mod): Ve4 = {ve4:.2f} V, Ie4 ≈ {ie4*1e3:.2f} mA, Ib4 = {ib4*1e6:.1f} µA")
    print(f"  Q3 输入阻抗 Zin3 = {z_in3/1e3:.2f} kΩ, 话筒耦合效率 = {att_mic*100:.1f}%")
    print(f"  音频电压增益 |Av3| = {abs(av3):.1f}×, 含话筒分压净增益 = {av_total:.1f}×")
    v_audio_pp = 0.035 * av_total  # 正常贴近话筒说话约 30~40 mVpp
    v_audio_pk = v_audio_pp / 2.0
    m_pct = min(100.0, (v_audio_pk / ve4) * 100.0)
    print(f"  近距离清晰说话 (35 mVpp) -> V_mod 音频摆幅 ≈ {v_audio_pp:.2f} Vpp (±{v_audio_pk:.2f} V)")
    print(f"  理论 AM 调制深度 m ≈ {m_pct:.0f}% (理想语音 AM 深度 50%~80%)")

    c_rfb = 10e-9
    x_rf = 1 / (2 * math.pi * F_RF * c_rfb)
    x_af = 1 / (2 * math.pi * 3400 * c_rfb)
    print(f"  射频旁路电容 C_rfb = 10 nF (103): @16MHz Xc = {x_rf:.2f} Ω (高频接地), @3.4kHz Xc = {x_af/1e3:.2f} kΩ (音频无损)")
    print()


def analyze_tx_rf_pa() -> None:
    print("=" * 76)
    print("2. 发射端（TX）16 MHz 集电极调幅功放 Q5 与谐振回路计算")
    print("=" * 76)
    # Q5 基极采用微弱恒定偏置（浅甲乙类/乙类，Rb5a=100kΩ 接 +5V, Rb5b=10kΩ 接地 -> Vb5_dc ≈ 0.45 V）
    # 配合方案二 OUT 提供的 1.5 Vpp (±0.75 V 峰值) 16 MHz 正弦波驱动：
    # 正半周峰值 Vb5_max = 0.45 + 0.75 = 1.20 V > 0.7V，稳定导通；负半周截止，进入高效乙类/甲乙类集电极调幅！
    # 射极 Re5 = 22 Ω 并联高频旁路 Ce5 = 10 nF，限制平均电流在 5~8 mA，防止烧管。
    r_b5a = 100e3
    r_b5b = 10e3
    v_b5_dc = VCC * r_b5b / (r_b5a + r_b5b)
    v_rf_pk = 0.75  # 实测 1.5 Vpp 的单边峰值
    print(f"  Q5 基极静态偏置: Vb5_dc = {v_b5_dc:.2f} V (Rb5a=100kΩ, Rb5b=10kΩ)")
    print(f"  叠加方案二 16 MHz 驱动 (±{v_rf_pk:.2f} V): 基极瞬时峰值 = {v_b5_dc + v_rf_pk:.2f} V (稳妥导通，高效率乙类工作)")
    print("\n  集电极供电 V_mod 调幅线性度扫描（谐振 LC 负载，集电极摆幅 ≈ 2×(V_mod - 0.3V)）：")
    print(f"  {'语音状态':<12} | {'V_mod (V)':>9} | {'Q5.C 输出 RF 峰峰值 (Vpp)':>24} | {'说明'}")
    print("  " + "-" * 72)
    cases = [
        ("语音波谷", 0.70, "包络最窄点（仍保持载波不截断）"),
        ("静态无声", 2.00, "静态载波基准幅度 (~3.4 Vpp)"),
        ("语音波峰", 3.30, "包络最宽点 (~6.0 Vpp，调制度 ~76%)"),
    ]
    for label, v_mod, note in cases:
        v_rf_out_pp = 2.0 * max(0.0, v_mod - 0.30)
        print(f"  {label:<12} | {v_mod:9.2f} | {v_rf_out_pp:24.2f} | {note}")

    # 16 MHz LC 谐振回路参数 (L = 1.5 µH)
    l_uH = 1.5
    l_H = l_uH * 1e-6
    c_total = 1.0 / ((OMEGA_RF ** 2) * l_H)
    x_l = OMEGA_RF * l_H
    q_coil = 50.0
    r_p = q_coil * x_l
    print(f"\n  16.000 MHz 谐振回路 (统一采用 L = {l_uH} µH，发射/接收完全通用！):")
    print(f"    所需总谐振电容 C_total = {c_total*1e12:.1f} pF")
    print(f"    推荐配法: 33 pF 固定瓷片 (与方案二同款!) + 5~30 pF 微调电容 + ~12 pF 分布/结电容 = 50~75 pF (稳稳覆盖 66 pF)")
    print(f"    电感感抗 X_L = {x_l:.1f} Ω, 空载 Q≈50 时谐振并联阻抗 Rp = {r_p/1e3:.2f} kΩ")

    # 手绕空心电感计算 (Wheeler 公式)
    # L(uH) = (r^2 * n^2) / (228*r + 254*l), r = 线圈中心半径(mm), l = 线圈长度(mm)
    print(f"\n  手绕 1.5 µH 空心电感两种常见骨架（0.5 mm 漆包线密绕，可用拉伸微调电感）：")
    for d_mm, desc in [(6.0, "6mm 笔芯/铅笔"), (8.0, "8mm 签字笔杆/5号电池半径骨架")]:
        wire_mm = 0.55
        r_mm = (d_mm + wire_mm) / 2.0
        for n in [14, 16, 18, 22, 24]:
            length_mm = n * wire_mm
            l_calc = (r_mm**2 * n**2) / (228 * r_mm + 254 * length_mm)
            if 1.25 <= l_calc <= 1.75:
                c_need = 1.0 / ((OMEGA_RF ** 2) * l_calc * 1e-6) * 1e12
                print(f"    {desc}: 密绕 N = {n:2d} 圈 (长 {length_mm:4.1f} mm) -> L ≈ {l_calc:.2f} µH (需 C_total ≈ {c_need:.1f} pF)")
    print()


def analyze_rx_cascode_and_detector() -> None:
    print("=" * 76)
    print("3. 接收端（RX）16 MHz 调谐输入 + Cascode 高放 (Q6+Q7) + 检波器计算")
    print("=" * 76)
    # Cascode 直流偏置 (VCC = 5.0V)
    # 偏置电阻链：+5V -- R1(22k) -- [Q7.B] -- R2(15k) -- [Q6.B] -- R3(10k) -- GND
    # Re6 = 220Ω (并 Ce6 = 10nF 高频旁路)
    r1, r2, r3 = 22e3, 15e3, 10e3
    r_e6 = 220.0
    v_b7 = VCC * (r2 + r3) / (r1 + r2 + r3)
    v_b6_open = VCC * r3 / (r1 + r2 + r3)
    r_th6 = ((r1 + r2) * r3) / (r1 + r2 + r3)
    ib6 = (v_b6_open - VBE) / (r_th6 + (BETA + 1) * r_e6)
    ic6 = BETA * ib6
    ve6 = (BETA + 1) * ib6 * r_e6
    vb6 = ve6 + VBE
    ve7 = v_b7 - VBE
    vc7 = VCC

    print(f"  Cascode 静态工作点 (VCC = {VCC:.1f} V，总电流仅 {ic6*1e3:.2f} mA):")
    print(f"    Q6 (共射下管): Vb6 = {vb6:.2f} V, Ve6 = {ve6:.2f} V, Vc6 = {ve7:.2f} V (Vce6 = {ve7-ve6:.2f} V)")
    print(f"    Q7 (共基上管): Vb7 = {v_b7:.2f} V, Ve7 = {ve7:.2f} V, Vc7 = {vc7:.2f} V (Vce7 = {vc7-ve7:.2f} V)")

    ss6 = bjt_small_signal(ic6)
    ss7 = bjt_small_signal(ic6)

    # 考虑 Q7.C 谐振回路 (L3=1.5uH, Q0=50 -> Rp_coil=7.5kΩ) 并联检波器等效负载 (~4.5kΩ) -> R_load_tank ≈ 2.8 kΩ
    r_load_tank = 2.8e3
    jw = 1j * OMEGA_RF
    y22 = jw * ss6["c_mu"] + ss7["gm"] + 1.0 / ss7["r_pi"] + jw * ss7["c_pi"]
    v2_over_v1 = (-ss6["gm"] + jw * ss6["c_mu"]) / y22
    v3_over_v1 = (ss7["gm"] * v2_over_v1) * r_load_tank

    y_in = 1.0 / ss6["r_pi"] + jw * ss6["c_pi"] + jw * ss6["c_mu"] * (1.0 - v2_over_v1) + 1.0 / r_th6
    z_in = 1.0 / y_in
    c_in_eq = y_in.imag / OMEGA_RF
    r_in_eq = 1.0 / y_in.real

    # 天线调谐回路 L2//Ct2 经 C_c6 = 22 pF 耦合到 Q6.B 时的分压与等效加载
    c_c6 = 22e-12
    z_c6 = 1.0 / (jw * c_c6)
    v_b6_over_vtank = z_in / (z_in + z_c6)
    y_load_on_tank = 1.0 / (z_in + z_c6)
    r_load_on_tank = 1.0 / y_load_on_tank.real
    c_load_on_tank = y_load_on_tank.imag / OMEGA_RF

    net_rf_gain = abs(v_b6_over_vtank) * abs(v3_over_v1)

    print(f"\n  16 MHz 高频小信号精确仿真（含 MMBT3904 Cpi={ss6['c_pi']*1e12:.1f}pF, Cmu={ss6['c_mu']*1e12:.1f}pF）：")
    print(f"    中间节点电压比 |V(Q6.C)/V(Q6.B)| = {abs(v2_over_v1):.2f} (米勒电容压制到仅 ~8 pF，绝不自激！)")
    print(f"    Cascode 内部增益 |V(Q7.C)/V(Q6.B)| = {abs(v3_over_v1):.1f}× ({20*math.log10(abs(v3_over_v1)):.1f} dB) @ R_tank=2.8kΩ")
    print(f"    Q6.B 输入阻抗: R_in = {r_in_eq:.0f} Ω // C_in = {c_in_eq*1e12:.1f} pF")
    print(f"    经 C_c6 = 22 pF 耦合到天线回路 L2//Ct2:")
    print(f"      -> 耦合传递比 = {abs(v_b6_over_vtank):.2f}, 反映到天线回路的负载 = {r_load_on_tank/1e3:.2f} kΩ // {c_load_on_tank*1e12:.1f} pF (保住高 Q 选频！)")
    print(f"      -> 天线回路至 Q7.C 总高频增益 = {net_rf_gain:.1f}× ({20*math.log10(net_rf_gain):.1f} dB)")

    # 检波器计算
    r_bias_d = 220e3
    r_det = 10e3
    c_det = 2.2e-9
    i_d_bias = (VCC - 0.25) / (r_bias_d + r_det)
    f_det_3db = 1.0 / (2 * math.pi * r_det * c_det)
    x_c_det_rf = 1.0 / (OMEGA_RF * c_det)
    wm_rc = 2 * math.pi * 3400 * r_det * c_det
    m_max = 1.0 / math.sqrt(1.0 + wm_rc**2)

    print(f"\n  微偏置 AM 包络检波器 (D1=1N60/BAT54/1N5819, R_bias=220kΩ, R_det=10kΩ, C_det=2.2nF):")
    print(f"    静态预偏置电流 Id ≈ {i_d_bias*1e6:.1f} µA (抵消导通死区，微弱 AM 信号也能线性检波)")
    print(f"    包络低通截止频率 f_-3dB = {f_det_3db/1e3:.2f} kHz (清晰通过 300~3400 Hz 电话语音频带)")
    print(f"    16 MHz 载波残余容抗 Xc = {x_c_det_rf:.2f} Ω (载波衰减 > 65 dB)")
    print(f"    3.4 kHz 下无对角失真最大调制度 m_max = {m_max*100:.1f}%")

    # 端到端链路预算
    print(f"\n  端到端无线通话信号链估算（室内 3~15 米，两端各接 ~1 米导线天线）：")
    for dist_desc, v_ant_mv in [("近距离 (~1~2 m)", 10.0), ("跨房间 (~5~10 m)", 1.5), ("较远距离 (~15 m)", 0.5)]:
        v_rf_out_mv = min(4500.0, v_ant_mv * net_rf_gain)
        v_af_det_mv = v_rf_out_mv * 0.25
        v_spk_vpp = min(3.6, (v_af_det_mv * 1e-3) * 200.0)
        p_spk_mw = ((v_spk_vpp / (2 * math.sqrt(2))) ** 2) / 8.0 * 1e3
        print(f"    {dist_desc:<16}: 天线 {v_ant_mv:4.1f} mVpp -> 高放 {v_rf_out_mv:6.0f} mVpp -> 检波 {v_af_det_mv:5.1f} mVpp -> 喇叭 {v_spk_vpp:.2f} Vpp ({p_spk_mw:5.1f} mW)")
    print("=" * 76)


if __name__ == "__main__":
    analyze_tx_audio_modulator()
    analyze_tx_rf_pa()
    analyze_rx_cascode_and_detector()
