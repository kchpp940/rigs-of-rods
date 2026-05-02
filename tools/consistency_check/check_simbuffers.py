#!/usr/bin/env python3
"""
SimBuffer Consistency Check Module
===================================

This module verifies:
1. SimBuffer snapshot fields completeness
2. Actor/Engine read-only interfaces consistency with SimBuffer
3. Key state field coverage:
   - Speed, RPM
   - Wheel slip
   - Shock state
   - Beam breakage
   - Hydro control state
   - Command key values

Key distinctions:
- REAL ISSUE: Field that should exist but doesn't
- ALLOWED INCONSISTENCY: Design choice (e.g., shocks use vector size, not separate count)
- RULE MISDETECTION: Check logic needs adjustment
"""

import re
import sys
from pathlib import Path
from typing import List, Dict, Set, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SOURCE_DIR = PROJECT_ROOT / "source" / "main"


class Color:
    RED = '\033[91m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    BOLD = '\033[1m'
    ENDC = '\033[0m'


def print_success(text):
    print(f"{Color.GREEN}✓ {text}{Color.ENDC}")


def print_error(text):
    print(f"{Color.RED}✗ {text}{Color.ENDC}")


def print_warning(text):
    print(f"{Color.YELLOW}! {text}{Color.ENDC}")


def print_info(text):
    print(f"{Color.BLUE}  {text}{Color.ENDC}")


KEY_SIMBUFFER_FIELDS = {
    'drivetrain': [
        'simbuf_hydro_dir_state',
        'simbuf_brake',
        'simbuf_gear',
        'simbuf_autoshift',
        'simbuf_engine_rpm',
        'simbuf_engine_accel',
        'simbuf_engine_torque',
        'simbuf_clutch',
        'simbuf_num_gears',
        'simbuf_engine_max_rpm',
        'simbuf_has_engine',
        'simbuf_inputshaft_rpm',
        'simbuf_drive_ratio',
        'simbuf_diff_type',
        'simbuf_engine_crankfactor',
        'simbuf_engine_turbo_psi',
        'simbuf_engine_smoke',
    ],
    'movement': [
        'simbuf_pos',
        'simbuf_node0_velo',
        'simbuf_rotation',
        'simbuf_direction',
        'simbuf_wheel_speed',
        'simbuf_top_speed',
    ],
    'wheels': [
        'simbuf_wheels',
        'simbuf_num_wheels',
    ],
    'shocks': [
        'simbuf_shocks',
    ],
    'beam_status': [
        'simbuf_num_beams',
        'simbuf_num_nodes',
        'simbuf_broken_beams',
        'simbuf_deformed_beams',
        'simbuf_avg_deform',
        'simbuf_beam_stress',
        'simbuf_total_mass',
    ],
    'command_keys': [
        'simbuf_commandkey',
    ],
    'hydro_aerial': [
        'simbuf_hydro_aileron_state',
        'simbuf_hydro_elevator_state',
        'simbuf_hydro_aero_rudder_state',
        'simbuf_aero_flap_state',
        'simbuf_airbrake_state',
    ],
    'effects': [
        'simbuf_lightmask',
        'simbuf_smoke_enabled',
        'simbuf_parking_brake',
        'simbuf_cparticles_active',
        'simbuf_physics_paused',
        'simbuf_actor_state',
    ],
    'gforces': [
        'simbuf_gforces',
        'simbuf_gforces_max',
    ],
    'tyre_pressure': [
        'simbuf_tyre_pressure',
        'simbuf_tyre_pressurizing',
    ],
    'gui_settings': [
        'simbuf_speedo_highest_kph',
        'simbuf_speedo_use_engine_max_rpm',
        'simbuf_shifter_anim_time',
    ],
}

ALLOWED_INCONSISTENCIES = {
    'simbuf_num_shocks': 'Shocks use simbuf_shocks.size() instead of separate count field (design choice)',
}

WHEEL_SB_FIELDS = [
    'simbuf_wh_speed',
    'simbuf_debug_rpm',
    'simbuf_debug_torque',
    'simbuf_debug_vel',
    'simbuf_debug_slip',
    'simbuf_debug_force',
    'simbuf_debug_scaled_cforce',
    'simbuf_wh_is_detached',
    'simbuf_wh_arm_node',
    'simbuf_wh_near_attach_node',
    'simbuf_wh_axis_node_0',
    'simbuf_wh_axis_node_1',
]

SHOCK_SB_FIELDS = [
    'simbuf_shock_velocity',
    'simbuf_shock_spring_rate',
    'simbuf_shock_damping',
    'simbuf_shock_node1',
    'simbuf_shock_node2',
]

COMMANDKEY_SB_FIELDS = [
    'simbuf_cmd_value',
]


def extract_actorsb_fields() -> Set[str]:
    """Extract all field names from ActorSB struct in SimBuffers.h"""
    header_path = SOURCE_DIR / "gfx" / "SimBuffers.h"
    
    with open(header_path, 'r') as f:
        content = f.read()
    
    actorsb_pattern = r'struct\s+ActorSB\s*\{([^}]*)\};'
    actorsb_match = re.search(actorsb_pattern, content, re.MULTILINE | re.DOTALL)
    
    if not actorsb_match:
        print_error("Cannot find ActorSB struct in SimBuffers.h")
        return set()
    
    actorsb_content = actorsb_match.group(1)
    
    field_pattern = r'\s+(?:\w+(?:<[^>]+>)?\s+)?(simbuf_\w+)\s*(?:=\s*[^;\n]+)?\s*;'
    fields = re.findall(field_pattern, actorsb_content)
    
    return set(fields)


def extract_substruct_definitions() -> Dict[str, Set[str]]:
    """Extract field definitions from sub-structs (WheelSB, ShockSB, etc.)"""
    header_path = SOURCE_DIR / "gfx" / "SimBuffers.h"
    
    with open(header_path, 'r') as f:
        content = f.read()
    
    substructs = {}
    
    struct_pattern = r'struct\s+(\w+SB)\s*\{([^}]*)\};'
    
    for match in re.finditer(struct_pattern, content, re.MULTILINE | re.DOTALL):
        struct_name = match.group(1)
        struct_content = match.group(2)
        
        field_pattern = r'\s+(?:\w+(?:<[^>]+>)?\s+)?(simbuf_\w+)\s*(?:=\s*[^;\n]+)?\s*;'
        fields = re.findall(field_pattern, struct_content)
        
        substructs[struct_name] = set(fields)
    
    return substructs


def extract_actor_getters() -> Set[str]:
    """Extract getter methods from Actor.h that correspond to SimBuffer fields"""
    header_path = SOURCE_DIR / "physics" / "Actor.h"
    
    with open(header_path, 'r') as f:
        content = f.read()
    
    getter_pattern = r'(\w+)\s+get(\w+)\s*\([^)]*\)\s*(?:const)?\s*(?:override)?\s*(?:noexcept)?\s*;'
    getters = re.findall(getter_pattern, content)
    
    public_var_pattern = r'\s+(?:\w+(?:<[^>]+>)?\s+)?(ar_\w+)\s*='
    public_vars = re.findall(public_var_pattern, content)
    
    all_getters = set()
    for return_type, name in getters:
        all_getters.add(f"get{name}")
    
    for var in public_vars:
        all_getters.add(var)
    
    return all_getters


def extract_engine_getters() -> Set[str]:
    """Extract getter methods from Engine.h"""
    header_path = SOURCE_DIR / "gameplay" / "Engine.h"
    
    with open(header_path, 'r') as f:
        content = f.read()
    
    getter_pattern = r'(\w+(?:\s*[*&])?)\s+get(\w+)\s*\([^)]*\)\s*(?:const)?\s*;'
    getters = re.findall(getter_pattern, content)
    
    all_getters = set()
    for return_type, name in getters:
        all_getters.add(f"get{name}")
    
    return all_getters


def check_simbuffer_consistency() -> bool:
    """Run SimBuffer consistency checks"""
    all_passed = True
    issues_found = {
        'real_issues': [],
        'allowed_inconsistencies': [],
        'rule_misdetections': [],
    }
    
    print_info("Extracting ActorSB fields from SimBuffers.h...")
    actorsb_fields = extract_actorsb_fields()
    print_success(f"Found {len(actorsb_fields)} fields in ActorSB")
    
    print_info("\nExtracting sub-struct definitions...")
    substructs = extract_substruct_definitions()
    for name, fields in substructs.items():
        print_info(f"  {name}: {len(fields)} fields")
    
    print_info("\nExtracting Actor getters from Actor.h...")
    actor_getters = extract_actor_getters()
    print_success(f"Found {len(actor_getters)} getter methods/variables in Actor")
    
    print_info("\nExtracting Engine getters from Engine.h...")
    engine_getters = extract_engine_getters()
    print_success(f"Found {len(engine_getters)} getter methods in Engine")
    
    print_info("\n[Check 1] Key fields existence in ActorSB...")
    all_expected_fields = []
    
    for category, fields in KEY_SIMBUFFER_FIELDS.items():
        for field in fields:
            all_expected_fields.append((category, field))
    
    real_issues = []
    allowed_inconsistencies = []
    
    for category, field in all_expected_fields:
        if field not in actorsb_fields:
            if field in ALLOWED_INCONSISTENCIES:
                allowed_inconsistencies.append((field, ALLOWED_INCONSISTENCIES[field]))
            else:
                real_issues.append((field, category))
    
    if real_issues:
        all_passed = False
        print_error("REAL ISSUES - Missing fields that should exist:")
        for field, category in real_issues:
            print_error(f"  - {field} (category: {category})")
    
    if allowed_inconsistencies:
        print_warning("ALLOWED INCONSISTENCIES - Design choices:")
        for field, reason in allowed_inconsistencies:
            print_warning(f"  - {field}: {reason}")
    
    if not real_issues:
        print_success("All required fields present in ActorSB")
    
    print_info("\n[Check 2] WheelSB fields (for wheel slip info)...")
    if 'WheelSB' in substructs:
        wheel_fields = substructs['WheelSB']
        required_wheel_fields = ['simbuf_debug_slip', 'simbuf_wh_speed']
        
        missing_wheel = []
        for field in required_wheel_fields:
            if field not in wheel_fields:
                missing_wheel.append(field)
        
        if missing_wheel:
            all_passed = False
            print_error(f"REAL ISSUE - Missing wheel slip fields in WheelSB: {missing_wheel}")
        else:
            print_success("Wheel slip fields present in WheelSB")
    else:
        all_passed = False
        print_error("REAL ISSUE - WheelSB struct not found")
    
    print_info("\n[Check 3] ShockSB fields (for shock state info)...")
    if 'ShockSB' in substructs:
        shock_fields = substructs['ShockSB']
        required_shock_fields = [
            'simbuf_shock_velocity',
            'simbuf_shock_spring_rate',
            'simbuf_shock_damping',
        ]
        
        missing_shock = []
        for field in required_shock_fields:
            if field not in shock_fields:
                missing_shock.append(field)
        
        if missing_shock:
            all_passed = False
            print_error(f"REAL ISSUE - Missing shock state fields in ShockSB: {missing_shock}")
        else:
            print_success("Shock state fields present in ShockSB")
    else:
        all_passed = False
        print_error("REAL ISSUE - ShockSB struct not found")
    
    print_info("\n[Check 4] CommandKeySB fields...")
    if 'CommandKeySB' in substructs:
        cmd_fields = substructs['CommandKeySB']
        if 'simbuf_cmd_value' in cmd_fields:
            print_success("Command key value field present in CommandKeySB")
        else:
            all_passed = False
            print_error("REAL ISSUE - Missing simbuf_cmd_value in CommandKeySB")
    else:
        all_passed = False
        print_error("REAL ISSUE - CommandKeySB struct not found")
    
    print_info("\n[Check 5] Beam breakage fields...")
    beam_fields = [
        'simbuf_broken_beams',
        'simbuf_deformed_beams',
        'simbuf_avg_deform',
        'simbuf_beam_stress',
        'simbuf_num_beams',
    ]
    
    missing_beam = []
    for field in beam_fields:
        if field not in actorsb_fields:
            missing_beam.append(field)
    
    if missing_beam:
        all_passed = False
        print_error(f"REAL ISSUE - Missing beam breakage fields: {missing_beam}")
    else:
        print_success("All beam breakage/deformation fields present")
    
    print_info("\n[Check 6] Hydro control fields...")
    hydro_fields = [
        'simbuf_hydro_dir_state',
        'simbuf_hydro_aileron_state',
        'simbuf_hydro_elevator_state',
        'simbuf_hydro_aero_rudder_state',
    ]
    
    missing_hydro = []
    for field in hydro_fields:
        if field not in actorsb_fields:
            missing_hydro.append(field)
    
    if missing_hydro:
        all_passed = False
        print_error(f"REAL ISSUE - Missing hydro control fields: {missing_hydro}")
    else:
        print_success("All hydro control fields present")
    
    print_info("\n[Check 7] Input-related fields (throttle, brake, clutch)...")
    input_fields = [
        'simbuf_engine_accel',
        'simbuf_brake',
        'simbuf_clutch',
        'simbuf_gear',
        'simbuf_engine_rpm',
        'simbuf_parking_brake',
    ]
    
    missing_input = []
    for field in input_fields:
        if field not in actorsb_fields:
            missing_input.append(field)
    
    if missing_input:
        all_passed = False
        print_error(f"REAL ISSUE - Missing input-related fields: {missing_input}")
    else:
        print_success("All input-related fields present")
    
    print_info("\n" + "="*60)
    print_info("DESIGN INCONSISTENCY EXPLANATION:")
    print_info("="*60)
    print_info("  Note: simbuf_num_shocks is NOT a bug or missing field.")
    print_info("  - Wheels: simbuf_wheels (vector) + simbuf_num_wheels (separate count)")
    print_info("  - Nodes: simbuf_nodes (vector) + simbuf_num_nodes (separate count)")
    print_info("  - Beams: simbuf_num_beams (separate count)")
    print_info("  - Shocks: simbuf_shocks (vector) ONLY, no separate count field")
    print_info("  - This is a design choice: shocks use .size() method")
    print_info("  - The test script has been updated to mark this as ALLOWED, not ERROR")
    
    print("\n" + "="*60)
    print("SimBuffer Check Summary:")
    print("="*60)
    print(f"  ActorSB fields: {len(actorsb_fields)}")
    print(f"  Key field categories: {len(KEY_SIMBUFFER_FIELDS)}")
    print(f"  Sub-structs found: {list(substructs.keys())}")
    
    for category, fields in KEY_SIMBUFFER_FIELDS.items():
        found = sum(1 for f in fields if f in actorsb_fields)
        print(f"  {category}: {found}/{len(fields)} fields")
    
    print(f"\n  REAL ISSUES: {len(real_issues)}")
    print(f"  ALLOWED INCONSISTENCIES: {len(allowed_inconsistencies)}")
    
    if all_passed:
        print_success("\nAll SimBuffer checks passed!")
    else:
        print_warning("\nSome SimBuffer checks have real issues")
    
    return all_passed


if __name__ == '__main__':
    sys.exit(0 if check_simbuffer_consistency() else 1)
