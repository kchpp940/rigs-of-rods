# Vehicle Input and State Link Consistency Check Tool
# =====================================================
# 
# This tool verifies the consistency of vehicle state data across multiple layers:
# 1. InputEngine events (enumeration, registration, AngelScript bindings)
# 2. Actor/Engine read-only interfaces
# 3. SimBuffer snapshot fields and GfxActor copy logic
# 4. GUI_VehicleInfoTPanel reading paths
# 5. CMake file references
#
# Key fields verified:
# - Input: throttle, brake, steering, clutch, gear shift, handbrake, command key, hydro control
# - State: speed, RPM, wheel slip, shock state, beam breakage

from .check_input_engine import check_input_engine_consistency
from .check_simbuffers import check_simbuffer_consistency
from .check_gfxactor import check_gfxactor_copy_logic
from .check_gui_panel import check_gui_panel_reading
from .check_cmake import check_cmake_file_references

__all__ = [
    'check_input_engine_consistency',
    'check_simbuffer_consistency',
    'check_gfxactor_copy_logic',
    'check_gui_panel_reading',
    'check_cmake_file_references',
]
