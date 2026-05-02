/*
    This source file is part of Rigs of Rods
    Copyright 2005-2012 Pierre-Michel Ricordel
    Copyright 2007-2012 Thomas Fischer
    Copyright 2013-2024 Petr Ohlidal

    For more information, see http://www.rigsofrods.org/

    Rigs of Rods is free software: you can redistribute it and/or modify
    it under the terms of the GNU General Public License version 3, as
    published by the Free Software Foundation.

    Rigs of Rods is distributed in the hope that it will be useful,
    but WITHOUT ANY WARRANTY; without even the implied warranty of
    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
    GNU General Public License for more details.

    You should have received a copy of the GNU General Public License
    along with Rigs of Rods. If not, see <http://www.gnu.org/licenses/>.
*/

#include "Actor.h"
#include "AngelScriptBindings.h"
#include "ScriptEngine.h"
#include "ScriptUtils.h"
#include "SimData.h"
#include "Application.h"
#include "GUIManager.h"
#include "GameContext.h"
#include <angelscript.h>

using namespace AngelScript;

static RoR::VehicleDiagnosticData GetPlayerVehicleDiag()
{
    RoR::VehicleDiagnosticData diag;
    RoR::ActorPtr actor = RoR::App::GetGameContext()->GetPlayerActor();
    if (actor)
    {
        diag.vdd_speed = actor->getSpeed();
        diag.vdd_wheel_speed = actor->ar_wheel_speed;
        diag.vdd_total_mass = actor->getTotalMass();
        diag.vdd_gforces = actor->getGForces();
        diag.vdd_max_gforces = actor->getMaxGForces();
        diag.vdd_vehicle_type = static_cast<RoR::ActorType>(actor->getTruckType());
        diag.vdd_has_engine = (actor->ar_engine != nullptr);
        
        int broken_beams = 0;
        int deformed_beams = 0;
        RoR::beam_t* beams = actor->ar_beams;
        
        for (int i = 0; i < actor->ar_num_beams; i++)
        {
            if (beams[i].bm_broken)
            {
                broken_beams++;
            }
            float deform = fabs(beams[i].L - beams[i].refL);
            if (fabs(deform) > 0.0001f && beams[i].bm_type != RoR::BEAM_HYDRO)
            {
                deformed_beams++;
            }
        }
        
        diag.vdd_broken_beam_count = broken_beams;
        diag.vdd_deformed_beam_count = deformed_beams;
        
        if (actor->ar_num_beams > 0)
        {
            diag.vdd_health = 1.0f - (
                ((float)broken_beams / (float)actor->ar_num_beams) * 10.0f + 
                ((float)deformed_beams / (float)actor->ar_num_beams)
            );
            diag.vdd_health = std::max(0.0f, diag.vdd_health);
        }
        
        diag.vdd_wheel_count = actor->ar_num_wheels;
        diag.vdd_shock_count = actor->ar_num_shocks;
        
        float total_slip = 0.0f;
        float max_slip = 0.0f;
        int active_wheels = 0;
        
        for (int i = 0; i < actor->ar_num_wheels && i < RoR::MAX_WHEELS; i++)
        {
            RoR::wheel_t& wheel = actor->ar_wheels[i];
            diag.vdd_wheels[i].whd_speed = wheel.wh_speed;
            diag.vdd_wheels[i].whd_slip_velocity = wheel.debug_slip.length();
            diag.vdd_wheels[i].whd_slip = (wheel.debug_vel.length() > 0.1f) ? 
                (wheel.debug_slip.length() / wheel.debug_vel.length()) : 0.0f;
            diag.vdd_wheels[i].whd_is_detached = wheel.wh_is_detached;
            diag.vdd_wheels[i].whd_is_propulsed = (wheel.wh_propulsed != RoR::WheelPropulsion::NONE);
            diag.vdd_wheels[i].whd_braking = wheel.wh_braking;
            
            total_slip += diag.vdd_wheels[i].whd_slip;
            max_slip = std::max(max_slip, diag.vdd_wheels[i].whd_slip);
            active_wheels++;
        }
        
        diag.vdd_avg_wheel_slip = (active_wheels > 0) ? (total_slip / (float)active_wheels) : 0.0f;
        diag.vdd_max_wheel_slip = max_slip;
        
        for (int i = 0; i < actor->ar_num_shocks && i < RoR::MAX_SHOCKS; i++)
        {
            RoR::shock_t& shock = actor->ar_shocks[i];
            int beamid = shock.beamid;
            RoR::beam_t& beam = actor->ar_beams[beamid];
            
            diag.vdd_shocks[i].shd_spring_rate = beam.debug_k;
            diag.vdd_shocks[i].shd_damping = beam.debug_d;
            diag.vdd_shocks[i].shd_velocity = beam.debug_v;
            diag.vdd_shocks[i].shd_current_length = beam.L;
            diag.vdd_shocks[i].shd_reference_length = beam.refL;
            
            if (beam.refL > 0.0f)
            {
                diag.vdd_shocks[i].shd_compression = (beam.refL - beam.L) / beam.refL;
            }
            else
            {
                diag.vdd_shocks[i].shd_compression = 0.0f;
            }
            diag.vdd_shocks[i].shd_stress = fabs(beam.stress);
        }
        
        if (actor->ar_engine)
        {
            diag.vdd_engine_rpm = actor->ar_engine->getRPM();
            diag.vdd_engine_torque = actor->ar_engine->getTorque();
            diag.vdd_engine_turbo_psi = actor->ar_engine->getTurboPSI();
            diag.vdd_gear = actor->ar_engine->getGear();
            diag.vdd_engine_running = actor->ar_engine->isRunning();
        }
    }
    return diag;
}

static bool IsVehicleDiagPanelVisible()
{
    return RoR::App::ui_veh_diag_enabled->getBool();
}

static void SetVehicleDiagPanelVisible(bool visible)
{
    RoR::App::ui_veh_diag_enabled->setVal(visible ? "true" : "false");
    if (RoR::App::GetGuiManager())
    {
        RoR::App::GetGuiManager()->VehicleDiagPanel.SetVisible(visible);
    }
}

void RoR::RegisterVehicleDiag(asIScriptEngine *engine)
{
    int result;

    result = engine->RegisterObjectType("WheelDiagnosticData", sizeof(RoR::WheelDiagnosticData), asOBJ_VALUE | asOBJ_POD | asGetTypeTraits<RoR::WheelDiagnosticData>()); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("WheelDiagnosticData", "float speed", asOFFSET(RoR::WheelDiagnosticData, whd_speed)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("WheelDiagnosticData", "float slip", asOFFSET(RoR::WheelDiagnosticData, whd_slip)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("WheelDiagnosticData", "float slipVelocity", asOFFSET(RoR::WheelDiagnosticData, whd_slip_velocity)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("WheelDiagnosticData", "float load", asOFFSET(RoR::WheelDiagnosticData, whd_load)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("WheelDiagnosticData", "bool isDetached", asOFFSET(RoR::WheelDiagnosticData, whd_is_detached)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("WheelDiagnosticData", "bool isPropulsed", asOFFSET(RoR::WheelDiagnosticData, whd_is_propulsed)); ROR_ASSERT(result>=0);

    result = engine->RegisterObjectType("ShockDiagnosticData", sizeof(RoR::ShockDiagnosticData), asOBJ_VALUE | asOBJ_POD | asGetTypeTraits<RoR::ShockDiagnosticData>()); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("ShockDiagnosticData", "float springRate", asOFFSET(RoR::ShockDiagnosticData, shd_spring_rate)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("ShockDiagnosticData", "float damping", asOFFSET(RoR::ShockDiagnosticData, shd_damping)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("ShockDiagnosticData", "float velocity", asOFFSET(RoR::ShockDiagnosticData, shd_velocity)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("ShockDiagnosticData", "float currentLength", asOFFSET(RoR::ShockDiagnosticData, shd_current_length)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("ShockDiagnosticData", "float referenceLength", asOFFSET(RoR::ShockDiagnosticData, shd_reference_length)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("ShockDiagnosticData", "float compression", asOFFSET(RoR::ShockDiagnosticData, shd_compression)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("ShockDiagnosticData", "float stress", asOFFSET(RoR::ShockDiagnosticData, shd_stress)); ROR_ASSERT(result>=0);

    result = engine->RegisterObjectType("VehicleDiagnosticData", sizeof(RoR::VehicleDiagnosticData), asOBJ_VALUE | asOBJ_POD | asGetTypeTraits<RoR::VehicleDiagnosticData>()); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("VehicleDiagnosticData", "float speed", asOFFSET(RoR::VehicleDiagnosticData, vdd_speed)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("VehicleDiagnosticData", "float wheelSpeed", asOFFSET(RoR::VehicleDiagnosticData, vdd_wheel_speed)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("VehicleDiagnosticData", "float engineRPM", asOFFSET(RoR::VehicleDiagnosticData, vdd_engine_rpm)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("VehicleDiagnosticData", "float engineTorque", asOFFSET(RoR::VehicleDiagnosticData, vdd_engine_torque)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("VehicleDiagnosticData", "float engineTurboPSI", asOFFSET(RoR::VehicleDiagnosticData, vdd_engine_turbo_psi)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("VehicleDiagnosticData", "int gear", asOFFSET(RoR::VehicleDiagnosticData, vdd_gear)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("VehicleDiagnosticData", "float totalMass", asOFFSET(RoR::VehicleDiagnosticData, vdd_total_mass)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("VehicleDiagnosticData", "int brokenBeamCount", asOFFSET(RoR::VehicleDiagnosticData, vdd_broken_beam_count)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("VehicleDiagnosticData", "int deformedBeamCount", asOFFSET(RoR::VehicleDiagnosticData, vdd_deformed_beam_count)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("VehicleDiagnosticData", "float health", asOFFSET(RoR::VehicleDiagnosticData, vdd_health)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("VehicleDiagnosticData", "int wheelCount", asOFFSET(RoR::VehicleDiagnosticData, vdd_wheel_count)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("VehicleDiagnosticData", "int shockCount", asOFFSET(RoR::VehicleDiagnosticData, vdd_shock_count)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("VehicleDiagnosticData", "bool hasEngine", asOFFSET(RoR::VehicleDiagnosticData, vdd_has_engine)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("VehicleDiagnosticData", "bool engineRunning", asOFFSET(RoR::VehicleDiagnosticData, vdd_engine_running)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("VehicleDiagnosticData", "float avgWheelSlip", asOFFSET(RoR::VehicleDiagnosticData, vdd_avg_wheel_slip)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("VehicleDiagnosticData", "float maxWheelSlip", asOFFSET(RoR::VehicleDiagnosticData, vdd_max_wheel_slip)); ROR_ASSERT(result>=0);
    result = engine->RegisterObjectProperty("VehicleDiagnosticData", "int vehicleType", asOFFSET(RoR::VehicleDiagnosticData, vdd_vehicle_type)); ROR_ASSERT(result>=0);

    result = engine->RegisterGlobalFunction("VehicleDiagnosticData getPlayerVehicleDiag()", asFUNCTION(GetPlayerVehicleDiag), asCALL_CDECL); ROR_ASSERT(result>=0);
    result = engine->RegisterGlobalFunction("bool isVehicleDiagPanelVisible()", asFUNCTION(IsVehicleDiagPanelVisible), asCALL_CDECL); ROR_ASSERT(result>=0);
    result = engine->RegisterGlobalFunction("void setVehicleDiagPanelVisible(bool)", asFUNCTION(SetVehicleDiagPanelVisible), asCALL_CDECL); ROR_ASSERT(result>=0);
}
