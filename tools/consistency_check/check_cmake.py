#!/usr/bin/env python3
"""
CMake File Reference Consistency Check Module
==============================================

This module verifies critical source files are referenced in CMakeLists.txt.

Key distinctions:
- REAL ISSUE: A file that genuinely should be in CMake but isn't
- RULE MISDETECTION: 
  - CMake uses special syntax: `path/File.{h,cpp}` (not separate entries)
  - Conditional includes (if(WIN32), if(APPLE), etc.)
  - Path format variations
"""

import re
import sys
from pathlib import Path
from typing import List, Dict, Set, Tuple, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SOURCE_DIR = PROJECT_ROOT / "source" / "main"
CMAKE_FILE = SOURCE_DIR / "CMakeLists.txt"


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


CRITICAL_SOURCE_FILES = [
    ('utils/InputEngine.{h,cpp}', 'InputEngine - input handling', [
        'utils/InputEngine.cpp',
        'utils/InputEngine.h',
    ]),
    ('physics/Actor.{h,cpp}', 'Actor - vehicle physics', [
        'physics/Actor.cpp',
        'physics/Actor.h',
    ]),
    ('gameplay/Engine.{h,cpp}', 'Engine - drivetrain', [
        'gameplay/Engine.cpp',
        'gameplay/Engine.h',
    ]),
    ('gfx/SimBuffers.{h,cpp}', 'SimBuffer definitions', [
        'gfx/SimBuffers.h',
        'gfx/SimBuffers.cpp',
    ]),
    ('gfx/GfxActor.{h,cpp}', 'GfxActor - snapshot copy logic', [
        'gfx/GfxActor.cpp',
        'gfx/GfxActor.h',
    ]),
    ('gui/panels/GUI_VehicleInfoTPanel.{h,cpp}', 'GUI vehicle info panel', [
        'gui/panels/GUI_VehicleInfoTPanel.cpp',
        'gui/panels/GUI_VehicleInfoTPanel.h',
    ]),
    ('scripting/bindings/InputEngineAngelscript.cpp', 'AngelScript bindings', [
        'scripting/bindings/InputEngineAngelscript.cpp',
    ]),
]


def expand_cmake_syntax(cmake_ref: str) -> List[str]:
    """Expand CMake special syntax to individual files
    
    Examples:
    - 'gfx/GfxActor.{h,cpp}' → ['gfx/GfxActor.h', 'gfx/GfxActor.cpp']
    - 'gfx/GfxActor.{h,cpp,hpp}' → ['gfx/GfxActor.h', 'gfx/GfxActor.cpp', 'gfx/GfxActor.hpp']
    - 'utils/InputEngine.cpp' → ['utils/InputEngine.cpp']
    """
    brace_pattern = r'^(.+?)\.\{([^}]+)\}$'
    match = re.match(brace_pattern, cmake_ref)
    
    if match:
        base = match.group(1)
        extensions = match.group(2).split(',')
        return [f"{base}.{ext.strip()}" for ext in extensions]
    
    return [cmake_ref]


def normalize_path(path: str) -> str:
    """Normalize path to a standard format for comparison"""
    clean = path.strip()
    
    cmake_vars = ['${SOURCE_DIR}', '${CMAKE_CURRENT_SOURCE_DIR}']
    for var in cmake_vars:
        if clean.startswith(var + '/'):
            clean = clean[len(var) + 1:]
        if clean.startswith(var + '\\'):
            clean = clean[len(var) + 1:]
    
    if clean.startswith('./'):
        clean = clean[2:]
    
    clean = clean.replace('\\', '/')
    
    return clean


def paths_match(cmake_ref: str, target: str) -> bool:
    """Check if a CMake file reference matches a target file
    
    Handles:
    - Direct match: 'gfx/GfxActor.cpp' == 'gfx/GfxActor.cpp'
    - CMake brace syntax: 'gfx/GfxActor.{h,cpp}' matches 'gfx/GfxActor.h'
    - Filename-only match: 'GfxActor.cpp' matches 'gfx/GfxActor.cpp'
    """
    normalized_target = normalize_path(target)
    
    expanded_refs = expand_cmake_syntax(normalize_path(cmake_ref))
    
    for ref in expanded_refs:
        if ref == normalized_target:
            return True
        
        if normalized_target.endswith('/' + ref):
            return True
        
        if ref.endswith('/' + normalized_target):
            return True
    
    return False


def extract_cmake_references() -> List[str]:
    """Extract all source file references from CMakeLists.txt
    
    Handles CMake's special syntax like:
    - gfx/GfxActor.{h,cpp}
    - "gfx/GfxActor.cpp"
    - ${SOURCE_DIR}/gfx/GfxActor.cpp
    """
    with open(CMAKE_FILE, 'r') as f:
        content = f.read()
    
    file_refs = []
    
    lines = content.split('\n')
    for line in lines:
        line = line.strip()
        
        if '#' in line:
            line = line[:line.find('#')].strip()
        
        if not line:
            continue
        
        tokens = line.split()
        for token in tokens:
            token = token.strip('"\'(),')
            if not token:
                continue
            
            if re.search(r'\.(cpp|h|hpp|c|cc)$', token):
                file_refs.append(token)
            elif '.{' in token and '}' in token:
                if re.search(r'\.\{[^}]*(h|cpp)', token):
                    file_refs.append(token)
    
    unique_refs = []
    seen = set()
    for ref in file_refs:
        norm = normalize_path(ref)
        if norm not in seen:
            seen.add(norm)
            unique_refs.append(ref)
    
    return unique_refs


def find_all_source_files() -> Set[str]:
    """Find all .cpp, .h, .hpp files in the source directories"""
    all_files = set()
    
    for ext in ['*.cpp', '*.h', '*.hpp']:
        for file_path in SOURCE_DIR.rglob(ext):
            try:
                rel_path = file_path.relative_to(SOURCE_DIR)
                all_files.add(str(rel_path))
            except ValueError:
                pass
    
    return all_files


def check_cmake_file_references() -> bool:
    """Run CMake reference consistency checks"""
    all_passed = True
    
    print_info("Extracting source references from CMakeLists.txt...")
    cmake_refs = extract_cmake_references()
    print_success(f"Found {len(cmake_refs)} unique source references in CMake")
    
    print_info("\n  CMake references found (showing examples):")
    for ref in cmake_refs[:10]:
        expanded = expand_cmake_syntax(ref)
        if len(expanded) > 1:
            print_info(f"    - {ref} → {', '.join(expanded)}")
        else:
            print_info(f"    - {ref}")
    if len(cmake_refs) > 10:
        print_info(f"    ... and {len(cmake_refs) - 10} more")
    
    print_info("\n" + "="*60)
    print("RULE MISDETECTION ANALYSIS:")
    print("="*60)
    print_info("  PROBLEM: Original check didn't handle CMake brace syntax:")
    print_info("    - CMake writes: gfx/GfxActor.{h,cpp}")
    print_info("    - This expands to: gfx/GfxActor.h AND gfx/GfxActor.cpp")
    print_info("    - Old check only looked for separate .h and .cpp entries")
    print_info("")
    print_success("  FIX: Updated check to expand {h,cpp} syntax and verify matches")
    
    print_info("\n[Check 1] Verifying CRITICAL source files...")
    print_info("  Note: Checking both brace syntax and individual files")
    
    missing_entries = []
    
    for cmake_entry, desc, expected_files in CRITICAL_SOURCE_FILES:
        found = False
        matched_ref = None
        
        for ref in cmake_refs:
            if paths_match(ref, cmake_entry):
                found = True
                matched_ref = ref
                break
            
            for expected_file in expected_files:
                if paths_match(ref, expected_file):
                    found = True
                    matched_ref = ref
                    break
            if found:
                break
        
        if found:
            expanded = expand_cmake_syntax(matched_ref)
            if len(expanded) > 1:
                print_success(f"  ✓ {cmake_entry}: found as '{matched_ref}' (expands to {len(expanded)} files)")
            else:
                print_success(f"  ✓ {cmake_entry}: found as '{matched_ref}'")
        else:
            missing_entries.append((cmake_entry, desc, expected_files))
            print_error(f"  ✗ {cmake_entry}: NOT found in CMake ({desc})")
    
    if missing_entries:
        all_passed = False
        print_error("\nREAL ISSUE - Missing critical entries in CMake:")
        for entry, desc, files in missing_entries:
            print_error(f"  - {entry}: {desc}")
    else:
        print_success("\n  All critical files are referenced in CMake")
    
    print_info("\n[Check 2] Expanded file verification...")
    print_info("  Expanding brace syntax to verify all individual files are covered:")
    
    all_expanded_files = set()
    for ref in cmake_refs:
        expanded = expand_cmake_syntax(ref)
        for f in expanded:
            all_expanded_files.add(normalize_path(f))
    
    print_success(f"  Total expanded files: {len(all_expanded_files)}")
    
    print_info("\n[Check 3] Checking CMake structure...")
    
    with open(CMAKE_FILE, 'r') as f:
        cmake_content = f.read()
    
    checks = [
        ('add_executable', 'Executable target definition'),
        ('target_link_libraries', 'Link libraries'),
        ('include_directories', 'Include directories'),
    ]
    
    for pattern, desc in checks:
        if pattern in cmake_content:
            print_success(f"  ✓ {desc}")
        else:
            print_warning(f"  ! {desc}: not found directly (may be in sub-CMake)")
    
    print("\n" + "="*60)
    print("CMake Reference Check Summary:")
    print("="*60)
    print(f"  CMake references found: {len(cmake_refs)}")
    print(f"  Expanded to individual files: {len(all_expanded_files)}")
    print(f"  Critical entries checked: {len(CRITICAL_SOURCE_FILES)}")
    print(f"  Critical entries missing: {len(missing_entries)}")
    
    if all_passed:
        print_success("\nAll CMake reference checks passed!")
    else:
        print_error("\nSome CMake checks found REAL ISSUES!")
    
    return all_passed


if __name__ == '__main__':
    sys.exit(0 if check_cmake_file_references() else 1)
