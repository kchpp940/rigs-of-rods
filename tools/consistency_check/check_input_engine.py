#!/usr/bin/env python3
"""
InputEngine Consistency Check Module
=====================================

This module verifies:
1. Input event enumeration completeness
2. Event registration consistency
3. AngelScript binding completeness
4. No missing bindings for key events

Key events verified:
- Throttle: EV_TRUCK_ACCELERATE
- Brake: EV_TRUCK_BRAKE
- Steering: EV_TRUCK_STEER_LEFT, EV_TRUCK_STEER_RIGHT
- Clutch: EV_TRUCK_MANUAL_CLUTCH
- Gear shift: EV_TRUCK_SHIFT_UP, EV_TRUCK_SHIFT_DOWN, EV_TRUCK_SHIFT_GEARxx
- Handbrake: EV_TRUCK_PARKING_BRAKE
- Command keys: EV_COMMANDS_01 to EV_COMMANDS_84
- Hydro control: EV_TRUCK_* related to hydraulics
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


# Key events to verify
CRITICAL_EVENTS = {
    'throttle': [
        'EV_TRUCK_ACCELERATE',
        'EV_TRUCK_ACCELERATE_MODIFIER_25',
        'EV_TRUCK_ACCELERATE_MODIFIER_50',
    ],
    'brake': [
        'EV_TRUCK_BRAKE',
        'EV_TRUCK_BRAKE_MODIFIER_25',
        'EV_TRUCK_BRAKE_MODIFIER_50',
    ],
    'steering': [
        'EV_TRUCK_STEER_LEFT',
        'EV_TRUCK_STEER_RIGHT',
    ],
    'clutch': [
        'EV_TRUCK_MANUAL_CLUTCH',
        'EV_TRUCK_MANUAL_CLUTCH_MODIFIER_25',
        'EV_TRUCK_MANUAL_CLUTCH_MODIFIER_50',
    ],
    'gear_shift': [
        'EV_TRUCK_SHIFT_UP',
        'EV_TRUCK_SHIFT_DOWN',
        'EV_TRUCK_SHIFT_NEUTRAL',
        'EV_TRUCK_SHIFT_GEAR01',
        'EV_TRUCK_SHIFT_GEAR02',
        'EV_TRUCK_SHIFT_GEAR03',
        'EV_TRUCK_SHIFT_GEAR04',
        'EV_TRUCK_SHIFT_GEAR05',
        'EV_TRUCK_SHIFT_GEAR06',
        'EV_TRUCK_SHIFT_GEAR07',
        'EV_TRUCK_SHIFT_GEAR08',
        'EV_TRUCK_SHIFT_GEAR09',
        'EV_TRUCK_SHIFT_GEAR10',
        'EV_TRUCK_SHIFT_GEAR11',
        'EV_TRUCK_SHIFT_GEAR12',
        'EV_TRUCK_SHIFT_GEAR13',
        'EV_TRUCK_SHIFT_GEAR14',
        'EV_TRUCK_SHIFT_GEAR15',
        'EV_TRUCK_SHIFT_GEAR16',
        'EV_TRUCK_SHIFT_GEAR17',
        'EV_TRUCK_SHIFT_GEAR18',
        'EV_TRUCK_SHIFT_GEAR_REVERSE',
        'EV_TRUCK_SHIFT_LOWRANGE',
        'EV_TRUCK_SHIFT_MIDRANGE',
        'EV_TRUCK_SHIFT_HIGHRANGE',
        'EV_TRUCK_AUTOSHIFT_UP',
        'EV_TRUCK_AUTOSHIFT_DOWN',
    ],
    'handbrake': [
        'EV_TRUCK_PARKING_BRAKE',
        'EV_TRUCK_TRAILER_PARKING_BRAKE',
    ],
    'starter': [
        'EV_TRUCK_STARTER',
        'EV_TRUCK_TOGGLE_CONTACT',
    ],
}

# Command keys (1-84)
COMMAND_KEYS = [f'EV_COMMANDS_{i:02d}' for i in range(1, 85)]


def extract_enum_from_header() -> Set[str]:
    """Extract all event enum values from InputEngine.h"""
    header_path = SOURCE_DIR / "utils" / "InputEngine.h"
    
    with open(header_path, 'r') as f:
        content = f.read()
    
    enum_pattern = r'enum\s+events\s*\{[^}]*\}'
    enum_match = re.search(enum_pattern, content, re.MULTILINE | re.DOTALL)
    
    if not enum_match:
        print_error("Cannot find events enum in InputEngine.h")
        return set()
    
    enum_content = enum_match.group(0)
    
    event_pattern = r'(EV_\w+)\s*[,=\n]'
    events = re.findall(event_pattern, enum_content)
    
    # Filter out EV_MODE_BEFORELAST and EV_MODE_LAST (sentinels)
    events = [e for e in events if e not in ['EV_MODE_BEFORELAST', 'EV_MODE_LAST', 'EV_INVALID']]
    
    return set(events)


def extract_angelscript_bindings() -> Set[str]:
    """Extract all event bindings from InputEngineAngelscript.cpp"""
    binding_path = SOURCE_DIR / "scripting" / "bindings" / "InputEngineAngelscript.cpp"
    
    with open(binding_path, 'r') as f:
        content = f.read()
    
    binding_pattern = r'RegisterEnumValue\([^)]*,\s*"([^"]+)"\s*,\s*(EV_\w+)'
    bindings = re.findall(binding_pattern, content)
    
    bound_events = set()
    for name, enum_val in bindings:
        if enum_val.startswith('EV_'):
            bound_events.add(enum_val)
    
    return bound_events


def extract_event_usage() -> Dict[str, List[Tuple[str, int]]]:
    """Extract event usage patterns from codebase"""
    usage = {}
    
    # Search for event usage in key files
    key_files = [
        SOURCE_DIR / "physics" / "Actor.cpp",
        SOURCE_DIR / "gameplay" / "Engine.cpp",
        SOURCE_DIR / "gfx" / "GfxActor.cpp",
        SOURCE_DIR / "gui" / "panels" / "GUI_VehicleInfoTPanel.cpp",
    ]
    
    for file_path in key_files:
        if not file_path.exists():
            continue
        
        with open(file_path, 'r') as f:
            lines = f.readlines()
        
        for line_num, line in enumerate(lines, 1):
            # Look for event usage patterns
            event_matches = re.findall(r'(EV_\w+)', line)
            for event in event_matches:
                if event.startswith('EV_'):
                    if event not in usage:
                        usage[event] = []
                    usage[event].append((str(file_path), line_num))
    
    return usage


def check_input_engine_consistency() -> bool:
    """Run InputEngine consistency checks"""
    all_passed = True
    
    print_info("Extracting event enum from InputEngine.h...")
    enum_events = extract_enum_from_header()
    print_success(f"Found {len(enum_events)} events in enum definition")
    
    print_info("\nExtracting AngelScript bindings from InputEngineAngelscript.cpp...")
    bound_events = extract_angelscript_bindings()
    print_success(f"Found {len(bound_events)} events bound to AngelScript")
    
    print_info("\nExtracting event usage from codebase...")
    event_usage = extract_event_usage()
    print_success(f"Found usage references for {len(event_usage)} events")
    
    # Check 1: All critical events exist in enum
    print_info("\n[Check 1] Critical events in enum...")
    missing_critical = []
    for category, events in CRITICAL_EVENTS.items():
        for event in events:
            if event not in enum_events:
                missing_critical.append((category, event))
    
    if missing_critical:
        all_passed = False
        for category, event in missing_critical:
            print_error(f"Missing critical event in enum: {event} (category: {category})")
    else:
        print_success("All critical events present in enum")
    
    # Check 2: Command keys completeness
    print_info("\n[Check 2] Command keys completeness (1-84)...")
    missing_commands = []
    for cmd_key in COMMAND_KEYS:
        if cmd_key not in enum_events:
            missing_commands.append(cmd_key)
    
    if missing_commands:
        all_passed = False
        print_error(f"Missing command keys: {missing_commands[:5]}...")
        print_error(f"Total missing: {len(missing_commands)}")
    else:
        print_success("All 84 command keys present in enum")
    
    # Check 3: AngelScript bindings for critical events
    print_info("\n[Check 3] AngelScript bindings for critical events...")
    unbound_critical = []
    for category, events in CRITICAL_EVENTS.items():
        for event in events:
            if event in enum_events and event not in bound_events:
                unbound_critical.append((category, event))
    
    if unbound_critical:
        all_passed = False
        for category, event in unbound_critical:
            print_warning(f"Critical event not bound to AngelScript: {event} (category: {category})")
        print_warning("Note: Some events may be intentionally not bound")
    else:
        print_success("All critical events bound to AngelScript")
    
    # Check 4: Command keys binding
    print_info("\n[Check 4] Command keys AngelScript bindings...")
    unbound_commands = []
    for cmd_key in COMMAND_KEYS:
        if cmd_key in enum_events and cmd_key not in bound_events:
            unbound_commands.append(cmd_key)
    
    if unbound_commands:
        all_passed = False
        print_warning(f"Some command keys not bound to AngelScript: {unbound_commands[:5]}...")
        print_warning(f"Total unbound command keys: {len(unbound_commands)}")
    else:
        print_success("All command keys bound to AngelScript")
    
    # Check 5: Verify enum and bindings count consistency
    print_info("\n[Check 5] Enum vs bindings consistency...")
    print_info(f"  Enum events: {len(enum_events)}")
    print_info(f"  Bound events: {len(bound_events)}")
    
    # Check for events in bindings but not in enum
    extra_bindings = bound_events - enum_events
    if extra_bindings:
        all_passed = False
        print_error(f"Events in bindings but not in enum: {extra_bindings}")
    
    # Events in enum but not in bindings
    unbound = enum_events - bound_events
    if unbound:
        print_info(f"\nEvents in enum but not bound to AngelScript ({len(unbound)}):")
        for event in sorted(unbound)[:10]:
            print_info(f"  - {event}")
        if len(unbound) > 10:
            print_info(f"  ... and {len(unbound) - 10} more")
    
    # Summary
    print("\n" + "="*60)
    print("InputEngine Check Summary:")
    print("="*60)
    print(f"  Total enum events: {len(enum_events)}")
    print(f"  Total bound events: {len(bound_events)}")
    print(f"  Critical events categories: {len(CRITICAL_EVENTS)}")
    print(f"  Command keys: {len(COMMAND_KEYS)}")
    
    if all_passed:
        print_success("\nAll InputEngine checks passed!")
    else:
        print_warning("\nSome InputEngine checks have warnings or errors")
    
    return all_passed


if __name__ == '__main__':
    sys.exit(0 if check_input_engine_consistency() else 1)
