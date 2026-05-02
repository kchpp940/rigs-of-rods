#!/usr/bin/env python3
"""
GUI Panel Reading Path Consistency Check Module
================================================

This module verifies:
1. GUI_VehicleInfoTPanel reads from SimBuffer, not live Actor
2. Distinguishes between REAL ISSUES, ALLOWED ACCESS, and RULE MISDETECTION

Key distinctions (CRITICAL for test results):
- ✅ PASS: SAFE ACCESS or STATIC CONFIG
- ❌ FAIL: DYNAMIC STATE (should be explicit test failure, not warning)
- ⚠️ REVIEW: UNCLASSIFIED (needs manual review, not a failure)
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


def print_test_failure(text):
    print(f"{Color.BOLD}{Color.RED}TEST FAILURE: {text}{Color.ENDC}")


STATIC_CONFIG_PATTERNS = [
    r'countFlaresByType',
    r'countCustomLights',
    r'getTruckType',
    r'getTransferCaseMode',
    r'tr_ax_2',
    r'tr_2wd',
    r'tr_gear_ratios',
    r'getAxleDiffMode',
    r'getWheelDiffMode',
    r'tc_nodash',
    r'alb_nodash',
    r'ar_hooks',
    r'ar_ties',
    r'countBeaconProps',
    r'ar_engine\s*!=\s*nullptr',
]

SAFE_ACCESS_PATTERNS = [
    r'GetSimDataBuffer\(\)',
    r'GetSimNodeBuffer\(\)',
    r'GetGfxActor\(\)',
]

DYNAMIC_STATE_PATTERNS = [
    (r'ar_engine->isRunning\(\)', 'Engine running state'),
    (r'ar_engine->getAutoMode\(\)', 'Engine auto mode'),
    (r'ar_physics_paused', 'Physics paused state'),
    (r'ar_command_key', 'Command key state'),
]


def extract_gui_panel_code() -> str:
    """Extract GUI_VehicleInfoTPanel.cpp content"""
    gui_path = SOURCE_DIR / "gui" / "panels" / "GUI_VehicleInfoTPanel.cpp"
    
    with open(gui_path, 'r') as f:
        return f.read()


def extract_simbuffer_usages(content: str) -> List[Tuple[str, int]]:
    """Find all SimBuffer field usages in GUI code"""
    usages = []
    
    simbuf_pattern = r'GetSimDataBuffer\(\)\.simbuf_(\w+)'
    matches = re.finditer(simbuf_pattern, content)
    
    for match in matches:
        usages.append((f"simbuf_{match.group(1)}", match.start()))
    
    direct_pattern = r'simbuf_(\w+)'
    matches = re.finditer(direct_pattern, content)
    
    for match in matches:
        usages.append((f"simbuf_{match.group(1)}", match.start()))
    
    return usages


def classify_access(line: str, line_num: int) -> Dict:
    """Classify an access pattern"""
    
    is_static_config = False
    is_safe_access = False
    is_dynamic_state = False
    dynamic_reason = ""
    
    for pattern in SAFE_ACCESS_PATTERNS:
        if re.search(pattern, line):
            is_safe_access = True
            break
    
    if not is_safe_access:
        for pattern in STATIC_CONFIG_PATTERNS:
            if re.search(pattern, line):
                is_static_config = True
                break
    
    if not is_safe_access and not is_static_config:
        for pattern, reason in DYNAMIC_STATE_PATTERNS:
            if re.search(pattern, line):
                is_dynamic_state = True
                dynamic_reason = reason
                break
    
    return {
        'line': line.strip(),
        'line_num': line_num,
        'is_static_config': is_static_config,
        'is_safe_access': is_safe_access,
        'is_dynamic_state': is_dynamic_state,
        'dynamic_reason': dynamic_reason,
    }


def find_live_actor_access(content: str) -> Dict:
    """Find and classify live Actor access"""
    
    lines = content.split('\n')
    
    stats = {
        'safe_access': [],
        'static_config': [],
        'dynamic_state': [],
        'unclassified': [],
    }
    
    for line_num, line in enumerate(lines, 1):
        has_get_actor = 'GetActor()' in line
        
        has_ar_access = bool(re.search(r'->ar_\w+', line))
        
        if has_get_actor or has_ar_access:
            classification = classify_access(line, line_num)
            
            if classification['is_safe_access']:
                stats['safe_access'].append(classification)
            elif classification['is_static_config']:
                stats['static_config'].append(classification)
            elif classification['is_dynamic_state']:
                stats['dynamic_state'].append(classification)
            else:
                stats['unclassified'].append(classification)
    
    return stats


def check_gui_panel_reading() -> bool:
    """Run GUI panel reading path consistency checks"""
    
    all_passed = True
    
    print_info("Extracting GUI_VehicleInfoTPanel.cpp content...")
    content = extract_gui_panel_code()
    
    print_info("\n[Check 1] Identifying SimBuffer field usages in GUI...")
    simbuf_usages = extract_simbuffer_usages(content)
    used_fields = set(field for field, pos in simbuf_usages)
    
    print_success(f"Found {len(used_fields)} unique SimBuffer fields used in GUI")
    for field in sorted(used_fields)[:15]:
        print_info(f"  - {field}")
    if len(used_fields) > 15:
        print_info(f"  ... and {len(used_fields) - 15} more")
    
    print_info("\n[Check 2] Analyzing live Actor access patterns...")
    print_info("\n  Classification Legend:")
    print_info(f"    {Color.GREEN}✓ SAFE{Color.ENDC}: Access through GetSimDataBuffer() (PASS)")
    print_info(f"    {Color.BLUE}  STATIC{Color.ENDC}: Config/counts that don't change per frame (PASS)")
    print_info(f"    {Color.RED}✗ DYNAMIC{Color.ENDC}: State that should be read from SimBuffer ({Color.BOLD}{Color.RED}TEST FAILURE{Color.ENDC})")
    print_info(f"    {Color.YELLOW}! UNCLASSIFIED{Color.ENDC}: Needs manual review (NOT a failure)")
    
    stats = find_live_actor_access(content)
    
    total_accesses = (len(stats['safe_access']) + len(stats['static_config']) + 
                      len(stats['dynamic_state']) + len(stats['unclassified']))
    
    print(f"\n  Total GetActor()/ar_ access patterns found: {total_accesses}")
    
    if stats['safe_access']:
        print_success(f"  ✓ SAFE ACCESS (through GfxActor/SimBuffer): {len(stats['safe_access'])}")
    if stats['static_config']:
        print_success(f"  ✓ STATIC CONFIG (allowed): {len(stats['static_config'])}")
    if stats['dynamic_state']:
        print_error(f"  ✗ DYNAMIC STATE (TEST FAILURES): {len(stats['dynamic_state'])}")
    if stats['unclassified']:
        print_warning(f"  ! UNCLASSIFIED (review): {len(stats['unclassified'])}")
    
    print_info("\n  [DETAILED ANALYSIS]")
    
    if stats['static_config']:
        print_info(f"\n  [STATIC CONFIG - PASS (allowed by design)]:")
        print_info("    These access static vehicle configuration that doesn't change per frame:")
        for access in stats['static_config'][:5]:
            print_info(f"      Line {access['line_num']}: {access['line'][:80]}")
        if len(stats['static_config']) > 5:
            print_info(f"      ... and {len(stats['static_config']) - 5} more")
    
    if stats['dynamic_state']:
        all_passed = False
        print_test_failure(f"\n  [DYNAMIC STATE - REAL ISSUES - EXPLICIT TEST FAILURE]")
        print_error("    These access dynamic state that MUST be read from SimBuffer:")
        print_error("    This is an EXPLICIT test failure - not just a warning!")
        for i, access in enumerate(stats['dynamic_state'], 1):
            print_error(f"\n  FAILURE #{i}:")
            print_error(f"    Line {access['line_num']}: {access['dynamic_reason']}")
            print_error(f"    Code: {access['line']}")
            print_info(f"    Solution: Use GetSimDataBuffer().simbuf_xxx instead")
    
    if stats['unclassified']:
        print_warning(f"\n  [UNCLASSIFIED - Need manual review (NOT a test failure)]:")
        print_warning("    These accesses don't match any known pattern - need human review:")
        for access in stats['unclassified'][:10]:
            print_warning(f"      Line {access['line_num']}: {access['line'][:100]}")
        if len(stats['unclassified']) > 10:
            print_warning(f"      ... and {len(stats['unclassified']) - 10} more")
    
    print_info("\n[Check 3] Checking null actor handling...")
    
    null_checks = [
        r'if\s*\(\s*!actorx\s*\)',
        r'if\s*\(\s*actorx\s*==\s*nullptr\s*\)',
        r'return\s*;',
    ]
    
    has_null_check = False
    for pattern in null_checks:
        if re.search(pattern, content):
            has_null_check = True
            break
    
    if has_null_check:
        print_success("Found null actor handling in GUI code")
    else:
        print_warning("Could not verify null actor handling patterns")
    
    print("\n" + "="*60)
    print("EXPLICIT CLASSIFICATION RULES:")
    print("="*60)
    
    print_info("\n  [ALWAYS PASS - Not test failures]:")
    print_info("    1. SAFE ACCESS: GetSimDataBuffer().simbuf_xxx")
    print_info("       - Reads from snapshot, not live Actor")
    print_info("")
    print_info("    2. STATIC CONFIG: Counts, types, setup")
    print_info("       - countFlaresByType(), getTruckType()")
    print_info("       - getTransferCaseMode(), diff modes")
    print_info("       - ar_hooks.size(), ar_ties.size()")
    print_info("       - These don't change during simulation")
    
    print_error("\n  [ALWAYS FAIL - Explicit test failures]:")
    print_error("    DYNAMIC STATE:")
    for pattern, reason in DYNAMIC_STATE_PATTERNS:
        print_error(f"      - {reason}")
    print_error("")
    print_error("    THESE MUST BE EXPLICIT TEST FAILURES:")
    print_error("      - They access live Actor directly")
    print_error("      - Values change per frame")
    print_error("      - Should use SimBuffer for thread-safety")
    
    print_warning("\n  [REVIEW - Not test failures, but need human check]:")
    print_warning("    UNCLASSIFIED:")
    print_warning("      - Accesses that don't match known patterns")
    print_warning("      - Need manual review to determine if safe")
    print_warning("      - These do NOT cause test failure")
    
    print("\n" + "="*60)
    print("GUI Panel Reading Path Check Summary:")
    print("="*60)
    print(f"  SimBuffer fields used: {len(used_fields)}")
    print(f"  Safe accesses (PASS): {len(stats['safe_access'])}")
    print(f"  Static config (PASS): {len(stats['static_config'])}")
    print(f"  Dynamic state (FAILURES): {len(stats['dynamic_state'])}")
    print(f"  Unclassified (REVIEW): {len(stats['unclassified'])}")
    
    if all_passed:
        print_success("\nAll GUI panel reading path checks passed!")
    else:
        print_test_failure(f"\nFOUND {len(stats['dynamic_state'])} EXPLICIT TEST FAILURES!")
        print_error("  Dynamic state is being read directly from live Actor.")
        print_error("  These should be read from SimBuffer to ensure thread-safety.")
    
    return all_passed


if __name__ == '__main__':
    sys.exit(0 if check_gui_panel_reading() else 1)
