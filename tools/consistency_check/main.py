#!/usr/bin/env python3
"""
Rigs of Rods Vehicle Input and State Link Consistency Check Tool
===================================================================

RELATIONSHIP WITH EXISTING ENTRY POINT:
------------------------------------------
- check_consistency.py: ORIGINAL ENGINEERING ENTRY POINT
  - Used by CMake target (check_consistency, check_consistency_brief)
  - Uses veh_state_meta.json for metadata
  - Single-file, monolithic implementation

- main.py: NEW MODULAR TEST ENTRY POINT (this file)
  - Enhanced alternative with fine-grained control
  - Modular architecture (separate check_*.py modules)
  - Can be used alongside or as replacement for check_consistency.py

USAGE:
------
    python main.py                    # Run all new modular checks
    python main.py --input-engine     # Run only InputEngine checks
    python main.py --simbuffers       # Run only SimBuffer checks
    python main.py --gfxactor         # Run only GfxActor checks
    python main.py --gui-panel        # Run only GUI panel checks
    python main.py --cmake            # Run only CMake reference checks
    python main.py --use-old-check    # Delegate to check_consistency.py (compatibility mode)
    python main.py --json <file>      # Use specific metadata file (compatible with old entry)
    python main.py --verbose          # Verbose output (compatible with old entry)
    python main.py --brief            # Brief output (compatible with old entry)
"""

import argparse
import os
import sys
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(Path(__file__).parent))

from check_input_engine import check_input_engine_consistency
from check_simbuffers import check_simbuffer_consistency
from check_gfxactor import check_gfxactor_copy_logic
from check_gui_panel import check_gui_panel_reading
from check_cmake import check_cmake_file_references


class Color:
    RED = '\033[91m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    BOLD = '\033[1m'
    ENDC = '\033[0m'


def print_header(text):
    print(f"\n{Color.BOLD}{Color.BLUE}{'='*60}{Color.ENDC}")
    print(f"{Color.BOLD}{Color.BLUE}  {text}{Color.ENDC}")
    print(f"{Color.BOLD}{Color.BLUE}{'='*60}{Color.ENDC}\n")


def print_success(text):
    print(f"{Color.GREEN}✓ {text}{Color.ENDC}")


def print_error(text):
    print(f"{Color.RED}✗ {text}{Color.ENDC}")


def print_warning(text):
    print(f"{Color.YELLOW}! {text}{Color.ENDC}")


def print_info(text):
    print(f"{Color.BLUE}  {text}{Color.ENDC}")


def run_with_old_checker(args):
    """Delegate to check_consistency.py (compatibility mode)"""
    check_script = Path(__file__).parent / "check_consistency.py"
    
    cmd = [sys.executable, str(check_script)]
    
    if args.json:
        cmd.extend(["--json", args.json])
    if args.verbose:
        cmd.append("--verbose")
    if args.brief:
        cmd.append("--brief")
    
    print_header("Compatibility Mode - Delegating to check_consistency.py")
    print_info(f"Running: {' '.join(cmd)}")
    print_info("")
    
    result = subprocess.run(cmd, cwd=str(PROJECT_ROOT))
    return result.returncode


def run_all_modular_checks():
    """Run all modular consistency checks"""
    all_passed = True
    
    print_header("Entry Point Relationship Summary")
    print_info("  check_consistency.py: ORIGINAL ENGINEERING ENTRY POINT")
    print_info("    - Used by CMake target: check_consistency, check_consistency_brief")
    print_info("    - Uses veh_state_meta.json for metadata")
    print_info("")
    print_info("  main.py (this file): NEW MODULAR TEST ENTRY POINT")
    print_info("    - Enhanced alternative with fine-grained control")
    print_info("    - Modular architecture (check_*.py modules)")
    print_info("    - Use --use-old-check to delegate to check_consistency.py")
    
    print_header("InputEngine Consistency Check")
    result = check_input_engine_consistency()
    all_passed = all_passed and result
    
    print_header("SimBuffer Field Consistency Check")
    result = check_simbuffer_consistency()
    all_passed = all_passed and result
    
    print_header("GfxActor Copy Logic Check")
    result = check_gfxactor_copy_logic()
    all_passed = all_passed and result
    
    print_header("GUI Panel Reading Path Check")
    result = check_gui_panel_reading()
    all_passed = all_passed and result
    
    print_header("CMake File Reference Check")
    result = check_cmake_file_references()
    all_passed = all_passed and result
    
    return all_passed


def main():
    parser = argparse.ArgumentParser(
        description='Rigs of Rods Vehicle Input and State Link Consistency Check Tool',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Entry Point Relationship:
  check_consistency.py  - Original engineering entry point (CMake target)
  main.py (this file)   - New modular test entry point (enhanced alternative)

Use --use-old-check to delegate to check_consistency.py for full compatibility.
        """
    )
    
    parser.add_argument('--input-engine', action='store_true', help='Run only InputEngine checks')
    parser.add_argument('--simbuffers', action='store_true', help='Run only SimBuffer checks')
    parser.add_argument('--gfxactor', action='store_true', help='Run only GfxActor checks')
    parser.add_argument('--gui-panel', action='store_true', help='Run only GUI panel checks')
    parser.add_argument('--cmake', action='store_true', help='Run only CMake reference checks')
    parser.add_argument('--all', action='store_true', help='Run all modular checks (default)')
    
    parser.add_argument('--use-old-check', action='store_true', 
                        help='Delegate to check_consistency.py (compatibility mode)')
    parser.add_argument('--json', '-j', 
                        default='tools/consistency_check/veh_state_meta.json',
                        help='Metadata JSON file path (for compatibility mode, default: veh_state_meta.json)')
    parser.add_argument('--verbose', '-v', action='store_true', 
                        help='Verbose output (for compatibility mode)')
    parser.add_argument('--brief', '-b', action='store_true', 
                        help='Brief output (for compatibility mode)')
    
    args = parser.parse_args()
    
    if args.use_old_check:
        return run_with_old_checker(args)
    
    run_specific = any([
        args.input_engine, args.simbuffers, args.gfxactor, 
        args.gui_panel, args.cmake
    ])
    
    all_passed = True
    
    if run_specific:
        if args.input_engine:
            print_header("InputEngine Consistency Check")
            all_passed = check_input_engine_consistency() and all_passed
        
        if args.simbuffers:
            print_header("SimBuffer Field Consistency Check")
            all_passed = check_simbuffer_consistency() and all_passed
        
        if args.gfxactor:
            print_header("GfxActor Copy Logic Check")
            all_passed = check_gfxactor_copy_logic() and all_passed
        
        if args.gui_panel:
            print_header("GUI Panel Reading Path Check")
            all_passed = check_gui_panel_reading() and all_passed
        
        if args.cmake:
            print_header("CMake File Reference Check")
            all_passed = check_cmake_file_references() and all_passed
    else:
        all_passed = run_all_modular_checks()
    
    print_header("Summary")
    if all_passed:
        print_success("All consistency checks passed!")
        return 0
    else:
        print_error("Some consistency checks failed or have warnings!")
        return 1


if __name__ == '__main__':
    sys.exit(main())
