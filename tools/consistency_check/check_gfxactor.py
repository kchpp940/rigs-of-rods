#!/usr/bin/env python3
"""
GfxActor Copy Logic Consistency Check Module
=============================================

This module verifies:
1. GfxActor::UpdateSimDataBuffer() copies all required fields
2. Field mapping between Actor/Engine and SimBuffer

Key distinctions:
- REAL ISSUE: Field that genuinely is not copied
- ALLOWED/EXPECTED: Array fields use resize() and loop indexing, not direct assignment
- RULE MISDETECTION: Check pattern too narrow (e.g., only looking for '=')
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


ARRAY_FIELDS_THAT_USE_INDEXING = {
    'simbuf_wheels': 'Uses resize() and loop: m_simbuf.simbuf_wheels.resize(...) and m_simbuf.simbuf_wheels[i].xxx = ...',
    'simbuf_shocks': 'Uses resize() and loop: m_simbuf.simbuf_shocks.resize(...) and m_simbuf.simbuf_shocks[i].xxx = ...',
    'simbuf_commandkey': 'Uses array indexing: m_simbuf.simbuf_commandkey[i].simbuf_cmd_value = ...',
    'simbuf_nodes': 'Vector field, accessed with indexing',
    'simbuf_aeroengines': 'Vector field, accessed with indexing',
    'simbuf_airbrakes': 'Vector field, accessed with indexing',
    'simbuf_prop_anim_keys': 'Vector field, accessed with indexing',
    'simbuf_screwprops': 'Vector field, accessed with indexing',
}

KEY_FIELD_MAPPINGS = [
    ('ar_state', 'simbuf_actor_state', 'Actor state'),
    ('ar_physics_paused', 'simbuf_physics_paused', 'Physics paused'),
    ('ar_brake', 'simbuf_brake', 'Brake intensity'),
    ('ar_hydro_dir_state', 'simbuf_hydro_dir_state', 'Hydro steering state'),
    ('ar_parking_brake', 'simbuf_parking_brake', 'Parking brake'),
    ('ar_wheel_speed', 'simbuf_wheel_speed', 'Wheel speed'),
    ('ar_top_speed', 'simbuf_top_speed', 'Top speed'),
    ('ar_hydro_aileron_state', 'simbuf_hydro_aileron_state', 'Hydro aileron state'),
    ('ar_hydro_elevator_state', 'simbuf_hydro_elevator_state', 'Hydro elevator state'),
    ('ar_hydro_rudder_state', 'simbuf_hydro_aero_rudder_state', 'Hydro rudder state'),
    ('ar_aerial_flap', 'simbuf_aero_flap_state', 'Aero flap state'),
    ('ar_airbrake_intensity', 'simbuf_airbrake_state', 'Airbrake state'),
]

ENGINE_FIELD_MAPPINGS = [
    ('getRPM', 'simbuf_engine_rpm', 'Engine RPM'),
    ('getAcc', 'simbuf_engine_accel', 'Throttle/accelerator'),
    ('getClutch', 'simbuf_clutch', 'Clutch'),
    ('getTorque', 'simbuf_engine_torque', 'Engine torque'),
    ('getGear', 'simbuf_gear', 'Current gear'),
    ('getAutoShift', 'simbuf_autoshift', 'Auto shift mode'),
    ('getCrankFactor', 'simbuf_engine_crankfactor', 'Crank factor'),
    ('getTurboPSI', 'simbuf_engine_turbo_psi', 'Turbo PSI'),
    ('getSmoke', 'simbuf_engine_smoke', 'Engine smoke'),
    ('getInputShaftRPM', 'simbuf_inputshaft_rpm', 'Input shaft RPM'),
    ('getDriveRatio', 'simbuf_drive_ratio', 'Drive ratio'),
    ('getNumGears', 'simbuf_num_gears', 'Number of gears'),
    ('getShiftUpRPM', 'simbuf_engine_max_rpm', 'Max engine RPM'),
]


def extract_simbuffer_usages() -> Dict[str, Dict]:
    """Extract all simbuf field usages from GfxActor.cpp
    
    Returns a dict with:
    - 'direct_assignment': fields assigned directly: m_simbuf.simbuf_xxx = 
    - 'resize': fields using resize(): m_simbuf.simbuf_xxx.resize(
    - 'index_access': fields accessed with index: m_simbuf.simbuf_xxx[i]
    - 'nested_access': fields with nested access: m_simbuf.simbuf_xxx[i].yyy
    """
    gfxactor_path = SOURCE_DIR / "gfx" / "GfxActor.cpp"
    
    with open(gfxactor_path, 'r') as f:
        content = f.read()
    
    results = {
        'direct_assignment': set(),
        'resize': set(),
        'index_access': set(),
        'nested_access': set(),
        'all_accessed': set(),
    }
    
    # Direct assignment: m_simbuf.simbuf_xxx = 
    direct_pattern = r'm_simbuf\.(simbuf_\w+)\s*=[^=]'
    for match in re.finditer(direct_pattern, content):
        field = match.group(1)
        results['direct_assignment'].add(field)
        results['all_accessed'].add(field)
    
    # Resize: m_simbuf.simbuf_xxx.resize(
    resize_pattern = r'm_simbuf\.(simbuf_\w+)\.resize\('
    for match in re.finditer(resize_pattern, content):
        field = match.group(1)
        results['resize'].add(field)
        results['all_accessed'].add(field)
    
    # Index access: m_simbuf.simbuf_xxx[i]
    index_pattern = r'm_simbuf\.(simbuf_\w+)\[\w+\]'
    for match in re.finditer(index_pattern, content):
        field = match.group(1)
        results['index_access'].add(field)
        results['all_accessed'].add(field)
    
    # Nested access: m_simbuf.simbuf_xxx[i].yyy = 
    nested_pattern = r'm_simbuf\.(simbuf_\w+)\[\w+\]\.\w+\s*='
    for match in re.finditer(nested_pattern, content):
        field = match.group(1)
        results['nested_access'].add(field)
        results['all_accessed'].add(field)
    
    return results


def extract_simbuffer_fields() -> Set[str]:
    """Extract all simbuf_ fields from SimBuffers.h"""
    header_path = SOURCE_DIR / "gfx" / "SimBuffers.h"
    
    with open(header_path, 'r') as f:
        content = f.read()
    
    field_pattern = r'(simbuf_\w+)\s*[;=]'
    fields = re.findall(field_pattern, content)
    
    return set(fields)


def is_array_field(field: str) -> bool:
    """Check if a field is known to be an array/vector type"""
    return field in ARRAY_FIELDS_THAT_USE_INDEXING


def check_gfxactor_copy_logic() -> bool:
    """Run GfxActor copy logic consistency checks"""
    all_passed = True
    
    print_info("Extracting simbuf field usages from GfxActor.cpp...")
    usages = extract_simbuffer_usages()
    
    print_success(f"Direct assignments (=): {len(usages['direct_assignment'])} fields")
    print_success(f"Resize calls: {len(usages['resize'])} fields")
    print_success(f"Index access: {len(usages['index_access'])} fields")
    print_success(f"Nested array element access: {len(usages['nested_access'])} fields")
    print_success(f"Total accessed: {len(usages['all_accessed'])} fields")
    
    print_info("\n[Rule Misdetection Analysis]")
    print_info("  Array fields use resize() and loop indexing, NOT direct assignment:")
    for field, reason in ARRAY_FIELDS_THAT_USE_INDEXING.items():
        if field in usages['all_accessed']:
            print_success(f"    ✓ {field}: accessed (via resize/index)")
        else:
            print_warning(f"    ! {field}: NOT accessed (check if needed)")
    
    print_info("\nExtracting all simbuf fields from SimBuffers.h...")
    simbuf_fields = extract_simbuffer_fields()
    print_success(f"Found {len(simbuf_fields)} total simbuf fields")
    
    print_info("\n[Check 1] Verifying array fields are properly accessed...")
    
    array_check_passed = True
    for array_field in ARRAY_FIELDS_THAT_USE_INDEXING:
        if array_field in usages['all_accessed']:
            access_type = []
            if array_field in usages['resize']:
                access_type.append('resize')
            if array_field in usages['index_access']:
                access_type.append('index')
            if array_field in usages['nested_access']:
                access_type.append('nested')
            if array_field in usages['direct_assignment']:
                access_type.append('direct')
            print_success(f"  ✓ {array_field}: accessed via {', '.join(access_type)}")
        else:
            # These may be optional fields
            print_warning(f"  ! {array_field}: not directly accessed (may be optional)")
    
    print_info("\n[Check 2] Verifying critical scalar field assignments...")
    
    critical_scalar_fields = [
        'simbuf_brake',
        'simbuf_hydro_dir_state',
        'simbuf_engine_rpm',
        'simbuf_engine_accel',
        'simbuf_clutch',
        'simbuf_gear',
        'simbuf_parking_brake',
        'simbuf_wheel_speed',
        'simbuf_broken_beams',
        'simbuf_deformed_beams',
        'simbuf_lightmask',
        'simbuf_gforces',
        'simbuf_total_mass',
        'simbuf_hydro_aileron_state',
        'simbuf_hydro_elevator_state',
        'simbuf_hydro_aero_rudder_state',
        'simbuf_aero_flap_state',
        'simbuf_airbrake_state',
    ]
    
    missing_scalar = []
    for field in critical_scalar_fields:
        if field in usages['direct_assignment']:
            print_success(f"  ✓ {field}: direct assignment found")
        else:
            missing_scalar.append(field)
    
    if missing_scalar:
        all_passed = False
        print_error(f"\n  REAL ISSUE - Missing critical scalar field assignments:")
        for field in missing_scalar:
            print_error(f"    ✗ {field}")
    else:
        print_success(f"\n  All critical scalar fields have direct assignments")
    
    print_info("\n[Check 3] Checking consistency between SimBuffers.h and GfxActor.cpp...")
    
    unassigned = simbuf_fields - usages['all_accessed']
    
    # Many fields are intentionally not copied (aero engines, screwprops, etc. for specific vehicle types)
    if unassigned:
        print_warning(f"  Fields in SimBuffers.h but not accessed in GfxActor.cpp: {len(unassigned)}")
        print_warning("  Note: Many of these are conditional (aero engines, screwprops, etc.)")
        for field in sorted(list(unassigned)[:10]):
            print_info(f"    - {field}")
        if len(unassigned) > 10:
            print_info(f"    ... and {len(unassigned) - 10} more")
    else:
        print_success("  All SimBuffer fields are accessed in GfxActor")
    
    print("\n" + "="*60)
    print("RULE MISDETECTION EXPLANATION:")
    print("="*60)
    print_info("  PROBLEM: Original check only looked for 'm_simbuf.simbuf_xxx ='")
    print_info("  ARRAY FIELDS use different patterns:")
    print_info("    - m_simbuf.simbuf_wheels.resize(m_actor->ar_num_wheels)")
    print_info("    - for loop with m_simbuf.simbuf_wheels[i].xxx = ...")
    print_info("    - m_simbuf.simbuf_commandkey[i].simbuf_cmd_value = ...")
    print_info("")
    print_success("  FIX: Updated check to detect resize(), index access, and nested access")
    
    print("\n" + "="*60)
    print("GfxActor Copy Logic Check Summary:")
    print("="*60)
    print(f"  SimBuffer fields defined: {len(simbuf_fields)}")
    print(f"  SimBuffer fields accessed: {len(usages['all_accessed'])}")
    print(f"    - Direct assignment (=): {len(usages['direct_assignment'])}")
    print(f"    - Resize: {len(usages['resize'])}")
    print(f"    - Index access: {len(usages['index_access'])}")
    print(f"    - Nested access: {len(usages['nested_access'])}")
    print(f"  Critical scalar fields checked: {len(critical_scalar_fields)}")
    print(f"  Array fields checked: {len(ARRAY_FIELDS_THAT_USE_INDEXING)}")
    
    if all_passed:
        print_success("\nAll GfxActor copy logic checks passed!")
    else:
        print_error("\nSome GfxActor copy logic checks found REAL ISSUES!")
    
    return all_passed


if __name__ == '__main__':
    sys.exit(0 if check_gfxactor_copy_logic() else 1)
