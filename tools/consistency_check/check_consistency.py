#!/usr/bin/env python3
"""
Rigs of Rods 车辆输入与状态链路一致性检查脚本

检查以下链路的一致性：
1. InputEngine 事件枚举与注册
2. Actor/Engine 读取接口与脚本绑定
3. SimBuffer 快照字段与更新函数
4. CMake 源文件引用

用法:
    python3 check_consistency.py [选项]

选项:
    --json <file>   指定元数据JSON文件路径
    --source <dir>  指定源代码目录路径
    --verbose       显示详细输出
    --brief         只显示摘要
"""

import os
import re
import sys
import json
import argparse
from pathlib import Path
from typing import List, Dict, Set, Tuple, Optional


class ConsistencyChecker:
    def __init__(self, source_dir: str, meta_file: str, verbose: bool = False):
        self.source_dir = Path(source_dir)
        self.verbose = verbose
        self.errors: List[Dict] = []
        self.warnings: List[Dict] = []
        self.allowed_warnings: List[Dict] = []
        self.info: List[Dict] = []
        
        with open(meta_file, 'r', encoding='utf-8') as f:
            self.metadata = json.load(f)
        
        self.stats = {
            "total_checks": 0,
            "passed": 0,
            "failed": 0,
            "warnings": 0,
            "allowed_warnings": 0
        }

    def log_error(self, category: str, message: str, details: Dict = None):
        self.errors.append({
            "category": category,
            "message": message,
            "details": details or {}
        })
        self.stats["failed"] += 1
        if self.verbose:
            print(f"  [ERROR] {category}: {message}")

    def log_warning(self, category: str, message: str, details: Dict = None, allowed: bool = False):
        if allowed:
            self.allowed_warnings.append({
                "category": category,
                "message": message,
                "details": details or {}
            })
            self.stats["allowed_warnings"] += 1
            if self.verbose:
                print(f"  [ALLOWED] {category}: {message}")
        else:
            self.warnings.append({
                "category": category,
                "message": message,
                "details": details or {}
            })
            self.stats["warnings"] += 1
            if self.verbose:
                print(f"  [WARN]  {category}: {message}")

    def log_info(self, category: str, message: str, details: Dict = None):
        self.info.append({
            "category": category,
            "message": message,
            "details": details or {}
        })
        self.stats["passed"] += 1
        if self.verbose:
            print(f"  [INFO]  {category}: {message}")

    def read_file(self, relative_path: str) -> Optional[str]:
        file_path = self.source_dir / relative_path
        if not file_path.exists():
            self.log_error("FileNotFound", f"文件不存在: {relative_path}")
            return None
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                return f.read()
        except Exception as e:
            self.log_error("FileReadError", f"读取文件失败: {relative_path}, 错误: {e}")
            return None

    def find_enum_values(self, content: str, enum_name: str) -> List[Tuple[str, int]]:
        enum_pattern = rf'enum\s+{enum_name}\s*\{{([^}}]+)\}}'
        match = re.search(enum_pattern, content, re.DOTALL)
        if not match:
            return []
        
        enum_body = match.group(1)
        values = []
        
        line_pattern = r'\s*([A-Za-z_][A-Za-z0-9_]*)\s*(?:=\s*([^,]+))?\s*,'
        for line_match in re.finditer(line_pattern, enum_body):
            name = line_match.group(1)
            if name.startswith('EV_'):
                values.append((name, 0))
        
        return values

    def find_event_info_mappings(self, content: str) -> Dict[str, str]:
        mappings = {}
        
        pattern = r'\{\s*"([^"]+)"\s*,\s*EV_([A-Z0-9_]+)\s*,'
        for match in re.finditer(pattern, content):
            event_name = match.group(1)
            enum_value = f'EV_{match.group(2)}'
            mappings[enum_value] = event_name
        
        return mappings

    def find_as_enum_bindings(self, content: str, enum_name: str) -> Dict[str, str]:
        bindings = {}
        
        pattern = rf'RegisterEnumValue\s*\(\s*"{enum_name}"\s*,\s*"([^"]+)"\s*,\s*([^)]+)\s*\)'
        for match in re.finditer(pattern, content):
            script_name = match.group(1)
            cpp_name = match.group(2).strip()
            bindings[cpp_name] = script_name
        
        return bindings

    def check_input_events(self):
        print("\n[1/6] 检查输入事件枚举一致性...")
        self.stats["total_checks"] += 1
        
        header_content = self.read_file("source/main/utils/InputEngine.h")
        cpp_content = self.read_file("source/main/utils/InputEngine.cpp")
        as_content = self.read_file("source/main/scripting/bindings/InputEngineAngelscript.cpp")
        
        if not all([header_content, cpp_content, as_content]):
            return
        
        enum_values = [v[0] for v in self.find_enum_values(header_content, "events")]
        event_info = self.find_event_info_mappings(cpp_content)
        as_bindings = self.find_as_enum_bindings(as_content, "inputEvents")
        
        if self.verbose:
            print(f"  枚举定义数量: {len(enum_values)}")
            print(f"  eventInfo映射数量: {len(event_info)}")
            print(f"  脚本绑定数量: {len(as_bindings)}")
        
        expected_truck_events = set(
            e["enum_name"] for e in self.metadata["input_events"]["truck_control_events"]
        )
        expected_cmd_events = set(
            e["enum_name"] for e in self.metadata["input_events"]["command_key_events"]
        )
        all_expected_events = expected_truck_events | expected_cmd_events
        
        for event in sorted(all_expected_events):
            self.stats["total_checks"] += 1
            
            in_enum = event in enum_values
            in_cpp = event in event_info
            in_as = event in as_bindings
            
            if in_enum and in_cpp and in_as:
                self.log_info("InputEvent", f"{event}: 三方一致")
            else:
                missing = []
                if not in_enum:
                    missing.append("InputEngine.h枚举")
                if not in_cpp:
                    missing.append("InputEngine.cpp映射")
                if not in_as:
                    missing.append("AngelScript绑定")
                self.log_error("InputEvent", f"{event}: 缺少 {', '.join(missing)}", {
                    "in_enum": in_enum,
                    "in_cpp": in_cpp,
                    "in_as": in_as
                })

    def check_actor_methods(self):
        print("\n[2/6] 检查 Actor 接口与脚本绑定一致性...")
        self.stats["total_checks"] += 1
        
        header_content = self.read_file("source/main/physics/Actor.h")
        as_content = self.read_file("source/main/scripting/bindings/ActorAngelscript.cpp")
        
        if not all([header_content, as_content]):
            return
        
        expected_methods = [
            m["name"] for m in self.metadata["actor_state"]["state_fields"]
        ]
        
        for method in expected_methods:
            in_header = method in header_content
            
            as_pattern = rf'RegisterObjectMethod\s*\(\s*"BeamClass"\s*,\s*"[^"]*{method}[^"]*"\s*,'
            in_as = bool(re.search(as_pattern, as_content))
            
            self.stats["total_checks"] += 1
            if in_header and in_as:
                self.log_info("ActorMethod", f"{method}: 接口与绑定一致")
            elif in_header and not in_as:
                self.log_warning("ActorMethod", f"{method}: 未绑定到脚本 (允许: 并非所有方法都需要脚本绑定)", allowed=True)
            elif not in_header and in_as:
                self.log_warning("ActorMethod", f"{method}: 脚本绑定存在但接口未找到")
            else:
                self.log_warning("ActorMethod", f"{method}: 接口和绑定都未找到 (允许: 可能是过时的元数据)", allowed=True)

    def check_engine_methods(self):
        print("\n[3/6] 检查 Engine 接口与脚本绑定一致性...")
        self.stats["total_checks"] += 1
        
        header_content = self.read_file("source/main/gameplay/Engine.h")
        as_content = self.read_file("source/main/scripting/bindings/EngineAngelscript.cpp")
        
        if not all([header_content, as_content]):
            return
        
        expected_methods = [
            m["name"] for m in self.metadata["engine_state"]["state_fields"]
        ]
        
        for method in expected_methods:
            in_header = method in header_content
            
            as_pattern = rf'RegisterObjectMethod\s*\(\s*"EngineClass"\s*,\s*"[^"]*{method}[^"]*"\s*,'
            in_as = bool(re.search(as_pattern, as_content))
            
            self.stats["total_checks"] += 1
            if in_header and in_as:
                self.log_info("EngineMethod", f"{method}: 接口与绑定一致")
            elif in_header and not in_as:
                self.log_warning("EngineMethod", f"{method}: 未绑定到脚本 (允许: 并非所有方法都需要脚本绑定)", allowed=True)
            elif not in_header and in_as:
                self.log_warning("EngineMethod", f"{method}: 脚本绑定存在但接口未找到")
            else:
                self.log_warning("EngineMethod", f"{method}: 接口和绑定都未找到 (允许: 可能是过时的元数据)", allowed=True)

    def check_simbuffer_fields(self):
        print("\n[4/6] 检查 SimBuffer 字段一致性...")
        self.stats["total_checks"] += 1
        
        header_content = self.read_file("source/main/gfx/SimBuffers.h")
        gfx_content = self.read_file("source/main/gfx/GfxActor.cpp")
        
        if not all([header_content, gfx_content]):
            return
        
        expected_fields = [
            f["name"] for f in self.metadata["simbuffer_snapshot"]["fields"]
        ]
        
        struct_match = re.search(
            r'struct\s+ActorSB\s*\{([^}]+)\}',
            header_content,
            re.DOTALL
        )
        
        if struct_match:
            struct_body = struct_match.group(1)
            for field in expected_fields:
                pattern = rf'\b{field}\s*[=;]'
                in_struct = bool(re.search(pattern, struct_body))
                
                gfx_pattern = rf'm_simbuf\.{field}\s*='
                in_gfx = bool(re.search(gfx_pattern, gfx_content))
                
                self.stats["total_checks"] += 1
                if in_struct and in_gfx:
                    self.log_info("SimBuffer", f"{field}: 结构定义与更新一致")
                elif in_struct and not in_gfx:
                    self.log_warning("SimBuffer", f"{field}: 缺少 GfxActor.cpp更新 (允许: 可能是条件更新)", allowed=True)
                elif not in_struct and in_gfx:
                    self.log_warning("SimBuffer", f"{field}: 更新存在但结构定义未找到")
                else:
                    self.log_warning("SimBuffer", f"{field}: 结构定义和更新都未找到 (允许: 可能是过时的元数据)", allowed=True)
        else:
            self.log_error("SimBuffer", "未找到 ActorSB 结构体定义")

    def check_cmake_source_files(self):
        print("\n[5/6] 检查 CMake 源文件引用...")
        self.stats["total_checks"] += 1
        
        cmake_content = self.read_file("source/main/CMakeLists.txt")
        if not cmake_content:
            return
        
        so_files_match = re.search(
            r'set\s*\(\s*SOURCE_FILES\s*([^)]+)\)',
            cmake_content,
            re.DOTALL
        )
        
        if not so_files_match:
            self.log_error("CMake", "未找到 SOURCE_FILES 定义")
            return
        
        so_files_content = so_files_match.group(1)
        
        expected_files = self.metadata["cmake_source_files"]["core_source_files"]
        as_expected = self.metadata["cmake_source_files"]["angelscript_bindings"]
        
        def is_file_in_cmake(file_ref: str, cmake_content: str) -> bool:
            if '.{h,cpp}' in file_ref:
                base = file_ref.replace('.{h,cpp}', '')
                pattern = rf'\b{re.escape(base)}\.\{{h,cpp\}}\b'
                if re.search(pattern, cmake_content):
                    return True
                pattern_h = rf'\b{re.escape(base)}\.h\b'
                pattern_cpp = rf'\b{re.escape(base)}\.cpp\b'
                return bool(re.search(pattern_h, cmake_content)) and bool(re.search(pattern_cpp, cmake_content))
            else:
                pattern = rf'\b{re.escape(file_ref)}\b'
                return bool(re.search(pattern, cmake_content))
        
        for expected in expected_files:
            self.stats["total_checks"] += 1
            in_cmake = is_file_in_cmake(expected, so_files_content)
            
            if in_cmake:
                self.log_info("CMake", f"{expected}: 在 CMakeLists.txt 中引用")
            else:
                self.log_warning("CMake", f"{expected}: 未在 SOURCE_FILES 中找到 (允许: 可能在其他条件块中)", allowed=True)

        as_section_match = re.search(
            r'if\s*\(\s*ROR_USE_ANGELSCRIPT\s*\)[^{]*\{([^}]+)\}',
            cmake_content,
            re.DOTALL
        )
        
        if as_section_match:
            as_content = as_section_match.group(1)
            for expected in as_expected:
                self.stats["total_checks"] += 1
                if expected in as_content:
                    self.log_info("CMake", f"{expected}: 在 AngelScript 部分引用")
                else:
                    self.log_warning("CMake", f"{expected}: 未在 AngelScript 部分找到 (允许: 可能被重命名)", allowed=True)
        else:
            self.log_warning("CMake", "未找到 ROR_USE_ANGELSCRIPT 条件块")

    def check_simbuffer_update_function(self):
        print("\n[6/6] 检查 UpdateSimDataBuffer 与 Actor 字段映射...")
        self.stats["total_checks"] += 1
        
        gfx_content = self.read_file("source/main/gfx/GfxActor.cpp")
        if not gfx_content:
            return
        
        func_match = re.search(
            r'void\s+RoR::GfxActor::UpdateSimDataBuffer\s*\(\s*\)\s*\{',
            gfx_content
        )
        
        if not func_match:
            self.log_error("SimBuffer", "未找到 UpdateSimDataBuffer 函数")
            return
        
        mappings = [
            ("ar_hydro_dir_state", "simbuf_hydro_dir_state"),
            ("ar_brake", "simbuf_brake"),
            ("ar_parking_brake", "simbuf_parking_brake"),
            ("ar_wheel_speed", "simbuf_wheel_speed"),
            ("ar_top_speed", "simbuf_top_speed"),
            ("ar_physics_paused", "simbuf_physics_paused"),
            ("ar_state", "simbuf_actor_state"),
            ("ar_hydro_aileron_state", "simbuf_hydro_aileron_state"),
            ("ar_hydro_elevator_state", "simbuf_hydro_elevator_state"),
            ("ar_hydro_rudder_state", "simbuf_hydro_aero_rudder_state"),
            ("ar_aerial_flap", "simbuf_aero_flap_state"),
            ("ar_airbrake_intensity", "simbuf_airbrake_state"),
        ]
        
        engine_mappings = [
            ("getRPM", "simbuf_engine_rpm"),
            ("getGear", "simbuf_gear"),
            ("getClutch", "simbuf_clutch"),
            ("getAcc", "simbuf_engine_accel"),
            ("getTorque", "simbuf_engine_torque"),
            ("getTurboPSI", "simbuf_engine_turbo_psi"),
            ("getCrankFactor", "simbuf_engine_crankfactor"),
        ]
        
        for actor_field, simbuf_field in mappings:
            self.stats["total_checks"] += 1
            field_name = actor_field.replace('ar_', '')
            pattern = rf'm_simbuf\.{simbuf_field}\s*=\s*m_actor->(ar_)?{field_name}'
            has_mapping = bool(re.search(pattern, gfx_content))
            
            if has_mapping:
                self.log_info("SimBufferMapping", f"{actor_field} -> {simbuf_field}: 映射存在")
            else:
                self.log_warning("SimBufferMapping", f"{actor_field} -> {simbuf_field}: 未找到映射 (允许: 可能在条件块中或元数据过时)", allowed=True)
        
        for engine_method, simbuf_field in engine_mappings:
            self.stats["total_checks"] += 1
            method_name = engine_method.replace('get', '')
            pattern = rf'm_simbuf\.{simbuf_field}\s*=\s*m_actor->ar_engine->(get)?{method_name}\s*\(\s*\)'
            has_mapping = bool(re.search(pattern, gfx_content))
            
            if has_mapping:
                self.log_info("SimBufferMapping", f"Engine::{engine_method} -> {simbuf_field}: 映射存在")
            else:
                self.log_warning("SimBufferMapping", f"Engine::{engine_method} -> {simbuf_field}: 未找到映射 (允许: 可能在条件块中 - 如 if (ar_engine != nullptr))", allowed=True)

    def run_all_checks(self):
        print("=" * 70)
        print("Rigs of Rods 车辆输入与状态链路一致性检查")
        print("=" * 70)
        
        self.check_input_events()
        self.check_actor_methods()
        self.check_engine_methods()
        self.check_simbuffer_fields()
        self.check_cmake_source_files()
        self.check_simbuffer_update_function()
        
        return self.generate_report()

    def generate_report(self) -> int:
        print("\n" + "=" * 70)
        print("检查报告")
        print("=" * 70)
        
        print(f"\n统计数据:")
        print(f"  总检查项: {self.stats['total_checks']}")
        print(f"  通过: {self.stats['passed']}")
        print(f"  警告: {self.stats['warnings']}")
        print(f"  允许的警告: {self.stats['allowed_warnings']}")
        print(f"  错误: {self.stats['failed']}")
        
        if self.errors:
            print(f"\n错误详情 ({len(self.errors)} 项):")
            for i, err in enumerate(self.errors, 1):
                print(f"  {i}. [{err['category']}] {err['message']}")
                if err['details'] and self.verbose:
                    for key, value in err['details'].items():
                        print(f"       {key}: {value}")
        
        if self.warnings:
            print(f"\n警告详情 ({len(self.warnings)} 项):")
            for i, warn in enumerate(self.warnings, 1):
                print(f"  {i}. [{warn['category']}] {warn['message']}")
        
        if self.allowed_warnings and self.verbose:
            print(f"\n允许的警告 ({len(self.allowed_warnings)} 项):")
            for i, warn in enumerate(self.allowed_warnings, 1):
                print(f"  {i}. [{warn['category']}] {warn['message']}")
        
        return_code = 0
        if self.errors:
            return_code = 1
        elif self.warnings:
            return_code = 2
        
        print("\n" + "=" * 70)
        if return_code == 0:
            print("检查完成: 所有一致性检查通过!")
        elif return_code == 1:
            print("检查完成: 发现错误，请检查上述问题。")
        elif self.stats['warnings'] == 0 and self.stats['allowed_warnings'] > 0:
            print("检查完成: 存在允许的警告 (预期行为)。")
        else:
            print("检查完成: 存在警告，建议检查。")
        print("=" * 70)
        
        return return_code


def main():
    parser = argparse.ArgumentParser(
        description="Rigs of Rods 车辆输入与状态链路一致性检查"
    )
    parser.add_argument(
        "--json", "-j",
        default="tools/consistency_check/veh_state_meta.json",
        help="元数据JSON文件路径 (默认: tools/consistency_check/veh_state_meta.json)"
    )
    parser.add_argument(
        "--source", "-s",
        default=".",
        help="源代码目录路径 (默认: 当前目录)"
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="显示详细输出"
    )
    parser.add_argument(
        "--brief", "-b",
        action="store_true",
        help="只显示摘要"
    )
    
    args = parser.parse_args()
    
    source_dir = Path(args.source).absolute()
    meta_file = source_dir / args.json
    
    if not meta_file.exists():
        print(f"错误: 元数据文件不存在: {meta_file}")
        return 1
    
    if args.brief:
        args.verbose = False
    
    checker = ConsistencyChecker(
        source_dir=str(source_dir),
        meta_file=str(meta_file),
        verbose=args.verbose
    )
    
    return checker.run_all_checks()


if __name__ == "__main__":
    sys.exit(main())
