#!/usr/bin/env python3
"""
Rigs of Rods 重构验证脚本
检查 ActorSB、GfxActor、VehicleInfoTPanel、ActorAngelscript 的重构是否正确
"""

import re
import os
import subprocess
import sys

def read_file(filepath):
    """读取文件内容"""
    try:
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            return f.read()
    except Exception as e:
        print(f"[ERROR] 无法读取 {filepath}: {e}")
        return ""

def check_pattern(content, pattern, description, check_absence=False):
    """检查内容中是否存在或不存在特定模式"""
    found = bool(re.search(pattern, content, re.MULTILINE | re.DOTALL))
    if check_absence:
        if found:
            print(f"[FAIL] {description} (发现了不应该存在的模式)")
            return False
        else:
            print(f"[PASS] {description}")
            return True
    else:
        if found:
            print(f"[PASS] {description}")
            return True
        else:
            print(f"[FAIL] {description}")
            return False

def run_command(cmd, cwd=None):
    """运行命令并返回结果"""
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, cwd=cwd)
        return result.returncode, result.stdout, result.stderr
    except Exception as e:
        return -1, "", str(e)

def main():
    print("="*70)
    print("Rigs of Rods 重构验证脚本")
    print("="*70)
    
    base_dir = os.path.dirname(os.path.abspath(__file__))
    source_dir = os.path.join(base_dir, "source", "main")
    
    all_pass = True
    
    # =========================================================================
    # 检查 1: ActorSB 是否包含新增字段
    # =========================================================================
    print("\n[检查 1] ActorSB 新增字段 (SimBuffers.h)")
    print("-"*70)
    
    simbuffers_path = os.path.join(source_dir, "gfx", "SimBuffers.h")
    simbuffers_content = read_file(simbuffers_path)
    
    checks = [
        (r"struct\s+WheelSB", "WheelSB 结构定义"),
        (r"simbuf_wh_speed", "WheelSB::simbuf_wh_speed"),
        (r"simbuf_debug_rpm", "WheelSB::simbuf_debug_rpm"),
        (r"simbuf_debug_slip", "WheelSB::simbuf_debug_slip (轮胎打滑)"),
        (r"simbuf_debug_force", "WheelSB::simbuf_debug_force"),
        (r"simbuf_wh_is_detached", "WheelSB::simbuf_wh_is_detached (分离状态)"),
        (r"struct\s+ShockSB", "ShockSB 结构定义"),
        (r"simbuf_shock_velocity", "ShockSB::simbuf_shock_velocity (悬挂压缩速度)"),
        (r"simbuf_shock_spring_rate", "ShockSB::simbuf_shock_spring_rate"),
        (r"simbuf_shock_damping", "ShockSB::simbuf_shock_damping"),
        (r"simbuf_wheels", "ActorSB::simbuf_wheels 数组"),
        (r"simbuf_shocks", "ActorSB::simbuf_shocks 数组"),
        (r"simbuf_broken_beams", "ActorSB::simbuf_broken_beams (断裂 beam 计数)"),
        (r"simbuf_deformed_beams", "ActorSB::simbuf_deformed_beams (变形 beam 计数)"),
        (r"simbuf_avg_deform", "ActorSB::simbuf_avg_deform (平均变形)"),
        (r"simbuf_beam_stress", "ActorSB::simbuf_beam_stress (应力)"),
        (r"simbuf_total_mass", "ActorSB::simbuf_total_mass (总质量)"),
        (r"simbuf_gforces", "ActorSB::simbuf_gforces (G-力)"),
        (r"simbuf_gforces_max", "ActorSB::simbuf_gforces_max (最大 G-力)"),
        (r"simbuf_num_wheels", "ActorSB::simbuf_num_wheels (车轮计数)"),
        (r"simbuf_num_wheel_nodes", "ActorSB::simbuf_num_wheel_nodes (车轮节点计数)"),
    ]
    
    for pattern, desc in checks:
        if not check_pattern(simbuffers_content, pattern, desc):
            all_pass = False
    
    # =========================================================================
    # 检查 2: GfxActor::UpdateSimDataBuffer 是否正确复制
    # =========================================================================
    print("\n[检查 2] GfxActor::UpdateSimDataBuffer 复制逻辑 (GfxActor.cpp)")
    print("-"*70)
    
    gfxactor_path = os.path.join(source_dir, "gfx", "GfxActor.cpp")
    gfxactor_content = read_file(gfxactor_path)
    
    checks = [
        (r"Elements: wheels.*simbuf_wheels\.resize", "车轮状态复制: simbuf_wheels.resize"),
        (r"dst\.simbuf_wh_speed\s*=\s*src\.wh_speed", "车轮状态复制: wh_speed -> simbuf_wh_speed"),
        (r"dst\.simbuf_debug_rpm\s*=\s*src\.debug_rpm", "车轮状态复制: debug_rpm"),
        (r"dst\.simbuf_debug_torque\s*=\s*src\.debug_torque", "车轮状态复制: debug_torque"),
        (r"dst\.simbuf_debug_vel\s*=\s*src\.debug_vel", "车轮状态复制: debug_vel"),
        (r"dst\.simbuf_debug_slip\s*=\s*src\.debug_slip", "车轮状态复制: debug_slip (轮胎打滑)"),
        (r"dst\.simbuf_debug_force\s*=\s*src\.debug_force", "车轮状态复制: debug_force"),
        (r"dst\.simbuf_wh_is_detached\s*=\s*src\.wh_is_detached", "车轮状态复制: wh_is_detached"),
        (r"Elements: shocks.*simbuf_shocks\.resize", "悬挂状态复制: simbuf_shocks.resize"),
        (r"dst\.simbuf_shock_velocity\s*=\s*beam\.debug_v", "悬挂状态复制: debug_v -> simbuf_shock_velocity"),
        (r"dst\.simbuf_shock_spring_rate\s*=\s*beam\.debug_k", "悬挂状态复制: debug_k -> simbuf_shock_spring_rate"),
        (r"dst\.simbuf_shock_damping\s*=\s*beam\.debug_d", "悬挂状态复制: debug_d -> simbuf_shock_damping"),
        (r"simbuf_broken_beams\s*=\s*broken_beams", "Beam 统计: broken_beams 复制"),
        (r"simbuf_deformed_beams\s*=\s*deformed_beams", "Beam 统计: deformed_beams 复制"),
        (r"simbuf_avg_deform\s*=\s*avg_deform", "Beam 统计: avg_deform 复制"),
        (r"simbuf_beam_stress\s*=\s*beam_stress", "Beam 统计: beam_stress 复制"),
        (r"simbuf_total_mass\s*=\s*m_actor->getTotalMass", "总质量: getTotalMass() 复制"),
        (r"simbuf_gforces\s*=\s*m_actor->getGForces", "G-力: getGForces() 复制"),
        (r"simbuf_gforces_max\s*=\s*m_actor->getMaxGForces", "最大 G-力: getMaxGForces() 复制"),
        (r"if \(beam\.bm_broken\)", "断裂统计: bm_broken 判断"),
        (r"fabs\(current_deformation\).*0\.0001", "变形统计: 变形阈值判断"),
    ]
    
    for pattern, desc in checks:
        if not check_pattern(gfxactor_content, pattern, desc):
            all_pass = False
    
    # =========================================================================
    # 检查 3: VehicleInfoTPanel 从快照读取，不是遍历 ar_beams
    # =========================================================================
    print("\n[检查 3] VehicleInfoTPanel 读取方式 (GUI_VehicleInfoTPanel.cpp)")
    print("-"*70)
    
    panel_path = os.path.join(source_dir, "gui", "panels", "GUI_VehicleInfoTPanel.cpp")
    panel_content = read_file(panel_path)
    
    # 检查是否存在不应该有的旧模式
    print("\n[检查 3a] 确认已移除旧的直接遍历逻辑:")
    checks_absence = [
        (r"for\s*\(\s*int\s+i\s*=\s*0\s*;\s*i\s*<\s*actor->ar_num_beams", "UpdateStats 中不再遍历 actor->ar_num_beams"),
        (r"beam->bm_broken\s*!=\s*0", "UpdateStats 中不再直接访问 beam->bm_broken"),
        (r"actor->ar_beams", "UpdateStats 中不再直接访问 actor->ar_beams（除快照复制阶段外）"),
    ]
    
    # 注意：GfxActor 中仍然会有 ar_beams 访问（在快照复制阶段），
    # 但 VehicleInfoTPanel 中不应该有
    # 更精确地检查 UpdateStats 函数中的内容
    update_stats_match = re.search(r'void\s+VehicleInfoTPanel::UpdateStats\(.*?\n\}', panel_content, re.DOTALL)
    if update_stats_match:
        update_stats_content = update_stats_match.group(0)
        
        # 检查 UpdateStats 中是否存在旧的遍历逻辑
        if re.search(r'for\s*\(\s*int\s+i\s*=\s*0\s*;\s*i\s*<\s*actor->ar_num_beams', update_stats_content):
            print("[FAIL] UpdateStats 中仍然存在遍历 actor->ar_num_beams 的旧逻辑")
            all_pass = False
        else:
            print("[PASS] UpdateStats 中不再遍历 actor->ar_num_beams")
        
        if re.search(r'actor->ar_beams', update_stats_content):
            print("[FAIL] UpdateStats 中仍然直接访问 actor->ar_beams")
            all_pass = False
        else:
            print("[PASS] UpdateStats 中不再直接访问 actor->ar_beams")
    else:
        print("[WARN] 无法找到 UpdateStats 函数")
        all_pass = False
    
    print("\n[检查 3b] 确认已改为从快照读取:")
    checks = [
        (r'GetSimDataBuffer\(\)', "使用 GetSimDataBuffer()"),
        (r'simbuf\.simbuf_broken_beams', "从快照读取 simbuf_broken_beams"),
        (r'simbuf\.simbuf_deformed_beams', "从快照读取 simbuf_deformed_beams"),
        (r'simbuf\.simbuf_beam_stress', "从快照读取 simbuf_beam_stress"),
        (r'simbuf\.simbuf_avg_deform', "从快照读取 simbuf_avg_deform"),
        (r'simbuf\.simbuf_total_mass', "从快照读取 simbuf_total_mass"),
        (r'simbuf\.simbuf_gforces\.', "从快照读取 simbuf_gforces"),
        (r'simbuf\.simbuf_gforces_max\.', "从快照读取 simbuf_gforces_max"),
    ]
    
    for pattern, desc in checks:
        if not check_pattern(panel_content, pattern, desc):
            all_pass = False
    
    # =========================================================================
    # 检查 4: 空指针保护
    # =========================================================================
    print("\n[检查 4] UpdateStats 空指针保护")
    print("-"*70)
    
    if update_stats_match:
        if re.search(r'gfx_actor\s*=\s*actor->GetGfxActor\(\)', update_stats_content):
            if re.search(r'if\s*\(\s*!gfx_actor\s*\)', update_stats_content):
                print("[PASS] UpdateStats 中对 gfx_actor 有非空检查")
            else:
                print("[FAIL] UpdateStats 中对 gfx_actor 没有非空检查")
                all_pass = False
        else:
            print("[WARN] UpdateStats 中没有 GetGfxActor 调用")
    else:
        print("[WARN] 无法找到 UpdateStats 函数")
        all_pass = False
    
    # =========================================================================
    # 检查 5: 统计公式一致性
    # =========================================================================
    print("\n[检查 5] 统计公式一致性")
    print("-"*70)
    
    # 检查健康度公式是否保持不变
    # 旧公式: ((float)beambroken / (float)actor->ar_num_beams) * 10.0f + ((float)beamdeformed / (float)actor->ar_num_beams)
    # 新公式: ((float)simbuf.simbuf_broken_beams / (float)simbuf.simbuf_num_beams) * 10.0f + ((float)simbuf.simbuf_deformed_beams / (float)simbuf.simbuf_num_beams)
    
    # 检查 GfxActor 中的计算逻辑
    # 应该遍历 ar_beams，检查 bm_broken 和 deformation
    gfx_calc_patterns = [
        (r"broken_beams\+\+", "GfxActor: broken_beams 计数逻辑"),
        (r"deformed_beams\+\+", "GfxActor: deformed_beams 计数逻辑"),
        (r"beam_stress\s*\+=\s*std::abs\(beam\.stress\)", "GfxActor: beam_stress 累加逻辑"),
        (r"avg_deform\s*\+=\s*current_deformation", "GfxActor: avg_deform 累加逻辑"),
    ]
    
    for pattern, desc in gfx_calc_patterns:
        if not check_pattern(gfxactor_content, pattern, desc):
            all_pass = False
    
    # 检查健康度公式结构是否一致
    # 关键: broken/num_beams * 10 + deformed/num_beams
    health_formula_old = r'\(\(float\)beambroken\s*/\s*\(float\)[a-z_]*num_beams\)\s*\*\s*10\.0f\s*\+\s*\(\(float\)beamdeformed\s*/\s*\(float\)[a-z_]*num_beams\)'
    health_formula_new = r'\(\(float\)simbuf\.simbuf_broken_beams\s*/\s*\(float\)simbuf\.simbuf_num_beams\)\s*\*\s*10\.0f\s*\+\s*\(\(float\)simbuf\.simbuf_deformed_beams\s*/\s*\(float\)simbuf\.simbuf_num_beams\)'
    
    # 检查新公式是否存在
    if re.search(health_formula_new, panel_content):
        print("[PASS] 健康度公式结构正确: broken/num_beams * 10 + deformed/num_beams")
    else:
        print("[WARN] 健康度公式格式可能已变化，请检查")
        # 尝试更宽松的匹配
        if re.search(r'simbuf_broken_beams.*simbuf_num_beams.*10.*simbuf_deformed_beams.*simbuf_num_beams', panel_content):
            print("[PASS] 健康度公式关键元素存在")
        else:
            print("[FAIL] 健康度公式可能已改变")
            all_pass = False
    
    # =========================================================================
    # 检查 6: ActorAngelscript 绑定
    # =========================================================================
    print("\n[检查 6] AngelScript 脚本绑定 (ActorAngelscript.cpp)")
    print("-"*70)
    
    angelscript_path = os.path.join(source_dir, "scripting", "bindings", "ActorAngelscript.cpp")
    angelscript_content = read_file(angelscript_path)
    
    checks = [
        (r'getSpeed\(\).*asMETHOD\(Actor,getSpeed\)', "getSpeed() 绑定 (车辆速度)"),
        (r'getWheelSpeed\(\).*asMETHOD\(Actor,getWheelSpeed\)', "getWheelSpeed() 绑定 (车轮速度)"),
        (r'getShockVelocity\(int\).*asMETHOD\(Actor,getShockVelocity\)', "getShockVelocity() 绑定 (悬挂压缩速度)"),
        (r'getGForces\(\).*asMETHOD\(Actor,getGForces\)', "getGForces() 绑定"),
        (r'getMaxGForces\(\).*asMETHOD\(Actor,getMaxGForces\)', "getMaxGForces() 绑定 (新增)"),
        (r'getShockCount\(\)', "getShockCount() 绑定"),
        (r'getShockSpringRate\(int\)', "getShockSpringRate() 绑定"),
        (r'getShockDamping\(int\)', "getShockDamping() 绑定"),
        (r'getTotalMass\(bool\)', "getTotalMass() 绑定"),
    ]
    
    for pattern, desc in checks:
        if not check_pattern(angelscript_content, pattern, desc):
            all_pass = False
    
    # =========================================================================
    # 检查 7: CMakeLists.txt 引用
    # =========================================================================
    print("\n[检查 7] CMakeLists.txt 文件引用")
    print("-"*70)
    
    cmake_path = os.path.join(source_dir, "CMakeLists.txt")
    cmake_content = read_file(cmake_path)
    
    checks = [
        (r'GfxActor\.\{h,cpp\}', "CMakeLists.txt 引用 GfxActor"),
        (r'SimBuffers\.\{h,cpp\}', "CMakeLists.txt 引用 SimBuffers"),
        (r'GUI_VehicleInfoTPanel\.\{h,cpp\}', "CMakeLists.txt 引用 GUI_VehicleInfoTPanel"),
        (r'gui/panels', "CMakeLists.txt 包含 gui/panels 目录"),
        (r'scripting/bindings', "CMakeLists.txt 包含 scripting/bindings 目录"),
    ]
    
    for pattern, desc in checks:
        if not check_pattern(cmake_content, pattern, desc):
            all_pass = False
    
    # =========================================================================
    # 检查 8: clang++ 语法检查 (如果可能)
    # =========================================================================
    print("\n[检查 8] 语法检查环境")
    print("-"*70)
    
    ret, out, err = run_command("which clang++")
    if ret == 0:
        print(f"[PASS] 找到 clang++: {out.strip()}")
        ret, out, err = run_command("clang++ --version")
        if ret == 0:
            print(f"  版本: {out.split(chr(10))[0]}")
        
        # 检查 cmake
        ret, out, err = run_command("which cmake")
        if ret == 0:
            print(f"[PASS] 找到 cmake: {out.strip()}")
            # 检查是否有 build 目录
            build_dirs = glob.glob(os.path.join(base_dir, "build*"))
            if build_dirs:
                print(f"[INFO] 找到构建目录: {build_dirs}")
            else:
                print("[INFO] 未找到预配置的构建目录，无法运行完整构建")
        else:
            print("[SKIP] cmake 不在 PATH 中，无法运行 CMake 构建")
    else:
        print("[SKIP] clang++ 不在 PATH 中")
    
    # =========================================================================
    # 检查 9: git diff --stat
    # =========================================================================
    print("\n[检查 9] Git 改动统计")
    print("-"*70)
    
    ret, out, err = run_command("git diff --stat", cwd=base_dir)
    if ret == 0:
        print(out)
        
        # 检查改动的文件是否符合预期
        changed_files = out.strip().split('\n')
        expected_patterns = [
            r'GfxActor\.cpp',
            r'SimBuffers\.h',
            r'GUI_VehicleInfoTPanel\.cpp',
            r'ActorAngelscript\.cpp',
        ]
        
        print("\n改动文件验证:")
        for line in changed_files[:-1]:  # 最后一行是总结
            for pattern in expected_patterns:
                if re.search(pattern, line):
                    print(f"  [PASS] 预期改动: {line.strip()}")
                    break
            else:
                if line.strip():
                    print(f"  [WARN] 未预期的改动: {line.strip()}")
    else:
        print(f"[WARN] 无法获取 git diff: {err}")
    
    # =========================================================================
    # 总结
    # =========================================================================
    print("\n" + "="*70)
    print("验证总结")
    print("="*70)
    
    if all_pass:
        print("\n[SUCCESS] 所有检查通过!")
    else:
        print("\n[FAILURES] 部分检查失败，请查看上面的输出")
    
    print("\n详细 git diff:")
    ret, out, err = run_command("git diff", cwd=base_dir)
    if ret == 0:
        print(out)
    else:
        print(f"无法获取 git diff: {err}")
    
    return 0 if all_pass else 1

if __name__ == "__main__":
    import glob
    sys.exit(main())
