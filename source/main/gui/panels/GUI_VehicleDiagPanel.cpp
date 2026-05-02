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

#include "GUI_VehicleDiagPanel.h"

#include "Application.h"
#include "Actor.h"
#include "Engine.h"
#include "GUIManager.h"
#include "GfxActor.h"
#include "GameContext.h"
#include "Language.h"
#include "Utils.h"
#include "SimData.h"

#include <imgui.h>
#include <fmt/format.h>
#include <OgreTimer.h>

using namespace RoR;
using namespace GUI;

static Ogre::Timer g_diag_timer;

void VehicleDiagPanel::SetVisible(bool visible)
{
    if (visible)
    {
        m_panel_mode = DiagPanelMode::VISIBLE;
        if (App::gfx_speedo_imperial)
        {
            m_use_imperial = true;
        }
    }
    else
    {
        m_panel_mode = DiagPanelMode::HIDDEN;
    }
}

void VehicleDiagPanel::ToggleVisibility()
{
    this->SetVisible(!this->IsVisible());
}

void VehicleDiagPanel::Update(float dt, ActorPtr actor)
{
    m_update_timer += dt;
    
    if (m_damage_flash_active)
    {
        m_damage_flash_timer -= dt;
        if (m_damage_flash_timer <= 0.0f)
        {
            m_damage_flash_active = false;
        }
    }
    
    if (m_update_timer >= UPDATE_INTERVAL)
    {
        m_update_timer = 0.0f;
        this->CollectDiagnosticData(actor);
    }
}

void VehicleDiagPanel::CollectDiagnosticData(ActorPtr actor)
{
    if (!actor)
    {
        m_diag_data = VehicleDiagnosticData();
        return;
    }
    
    m_diag_data.vdd_speed = actor->getSpeed();
    m_diag_data.vdd_wheel_speed = actor->ar_wheel_speed;
    m_diag_data.vdd_total_mass = actor->getTotalMass();
    m_diag_data.vdd_gforces = actor->getGForces();
    m_diag_data.vdd_max_gforces = actor->getMaxGForces();
    m_diag_data.vdd_vehicle_type = static_cast<ActorType>(actor->getTruckType());
    m_diag_data.vdd_has_engine = (actor->ar_engine != nullptr);
    
    if (actor->ar_engine)
    {
        m_diag_data.vdd_engine_rpm = actor->ar_engine->getRPM();
        m_diag_data.vdd_engine_torque = actor->ar_engine->getTorque();
        m_diag_data.vdd_engine_turbo_psi = actor->ar_engine->getTurboPSI();
        m_diag_data.vdd_gear = actor->ar_engine->getGear();
        m_diag_data.vdd_engine_running = actor->ar_engine->isRunning();
    }
    
    int broken_beams = 0;
    int deformed_beams = 0;
    beam_t* beams = actor->ar_beams;
    
    for (int i = 0; i < actor->ar_num_beams; i++)
    {
        if (beams[i].bm_broken)
        {
            broken_beams++;
        }
        float deform = fabs(beams[i].L - beams[i].refL);
        if (fabs(deform) > 0.0001f && beams[i].bm_type != BEAM_HYDRO)
        {
            deformed_beams++;
        }
    }
    
    if (m_beam_broken_tracker.size() != (size_t)actor->ar_num_beams)
    {
        m_beam_broken_tracker.clear();
        for (int i = 0; i < actor->ar_num_beams; i++)
        {
            m_beam_broken_tracker.emplace_back(i, beams[i].bm_broken);
        }
    }
    else
    {
        for (int i = 0; i < actor->ar_num_beams; i++)
        {
            if (beams[i].bm_broken && !m_beam_broken_tracker[i].second)
            {
                ComponentBreakEvent event;
                event.cbe_time = g_diag_timer.getMilliseconds() / 1000.0;
                event.cbe_beam_index = i;
                event.cbe_stress_at_break = fabs(beams[i].stress);
                if (beams[i].p1)
                {
                    event.cbe_position = beams[i].p1->AbsPosition;
                }
                
                std::string desc = fmt::format(_LC("DiagPanel", "Beam {} broke"), i);
                event.cbe_description = desc;
                
                m_diag_data.vdd_break_events.push_back(event);
                if (m_diag_data.vdd_break_events.size() > 20)
                {
                    m_diag_data.vdd_break_events.pop_front();
                }
                
                m_event_log.push_back(desc);
                if (m_event_log.size() > MAX_EVENT_LOG)
                {
                    m_event_log.pop_front();
                }
                
                m_damage_flash_timer = 0.5f;
                m_damage_flash_active = true;
                
                m_beam_broken_tracker[i].second = true;
            }
            else if (!beams[i].bm_broken && m_beam_broken_tracker[i].second)
            {
                m_beam_broken_tracker[i].second = false;
            }
        }
    }
    
    m_diag_data.vdd_broken_beam_count = broken_beams;
    m_diag_data.vdd_deformed_beam_count = deformed_beams;
    
    if (actor->ar_num_beams > 0)
    {
        m_diag_data.vdd_health = 1.0f - (
            ((float)broken_beams / (float)actor->ar_num_beams) * 10.0f + 
            ((float)deformed_beams / (float)actor->ar_num_beams)
        );
        m_diag_data.vdd_health = std::max(0.0f, m_diag_data.vdd_health);
    }
    
    m_diag_data.vdd_wheel_count = actor->ar_num_wheels;
    m_diag_data.vdd_shock_count = actor->ar_num_shocks;
    
    float total_slip = 0.0f;
    float max_slip = 0.0f;
    int active_wheels = 0;
    
    for (int i = 0; i < actor->ar_num_wheels && i < MAX_WHEELS; i++)
    {
        wheel_t& wheel = actor->ar_wheels[i];
        m_diag_data.vdd_wheels[i].whd_speed = wheel.wh_speed;
        m_diag_data.vdd_wheels[i].whd_slip_velocity = wheel.debug_slip.length();
        m_diag_data.vdd_wheels[i].whd_slip = (wheel.debug_vel.length() > 0.1f) ? 
            (wheel.debug_slip.length() / wheel.debug_vel.length()) : 0.0f;
        m_diag_data.vdd_wheels[i].whd_is_detached = wheel.wh_is_detached;
        m_diag_data.vdd_wheels[i].whd_is_propulsed = (wheel.wh_propulsed != WheelPropulsion::NONE);
        m_diag_data.vdd_wheels[i].whd_braking = wheel.wh_braking;
        
        total_slip += m_diag_data.vdd_wheels[i].whd_slip;
        max_slip = std::max(max_slip, m_diag_data.vdd_wheels[i].whd_slip);
        active_wheels++;
    }
    
    m_diag_data.vdd_avg_wheel_slip = (active_wheels > 0) ? (total_slip / (float)active_wheels) : 0.0f;
    m_diag_data.vdd_max_wheel_slip = max_slip;
    
    for (int i = 0; i < actor->ar_num_shocks && i < MAX_SHOCKS; i++)
    {
        shock_t& shock = actor->ar_shocks[i];
        int beamid = shock.beamid;
        beam_t& beam = actor->ar_beams[beamid];
        
        m_diag_data.vdd_shocks[i].shd_spring_rate = beam.debug_k;
        m_diag_data.vdd_shocks[i].shd_damping = beam.debug_d;
        m_diag_data.vdd_shocks[i].shd_velocity = beam.debug_v;
        m_diag_data.vdd_shocks[i].shd_current_length = beam.L;
        m_diag_data.vdd_shocks[i].shd_reference_length = beam.refL;
        
        if (beam.refL > 0.0f)
        {
            m_diag_data.vdd_shocks[i].shd_compression = (beam.refL - beam.L) / beam.refL;
        }
        else
        {
            m_diag_data.vdd_shocks[i].shd_compression = 0.0f;
        }
        m_diag_data.vdd_shocks[i].shd_stress = fabs(beam.stress);
    }
}

std::string VehicleDiagPanel::GetSpeedDisplay(float speed)
{
    if (m_use_imperial)
    {
        float mph = speed * 2.23693629f;
        return fmt::format("{:.1f} mph", mph);
    }
    else
    {
        float kph = speed * 3.6f;
        return fmt::format("{:.1f} km/h", kph);
    }
}

std::string VehicleDiagPanel::GetSlipLevelDisplay(float slip)
{
    if (slip < 0.1f)
    {
        return _LC("DiagPanel", "Grip");
    }
    else if (slip < 0.3f)
    {
        return _LC("DiagPanel", "Light Slip");
    }
    else if (slip < 0.6f)
    {
        return _LC("DiagPanel", "Moderate Slip");
    }
    else
    {
        return _LC("DiagPanel", "Heavy Slip");
    }
}

ImVec4 VehicleDiagPanel::GetSlipColor(float slip)
{
    if (slip < 0.1f)
    {
        return ImVec4(0.0f, 1.0f, 0.0f, 1.0f);
    }
    else if (slip < 0.3f)
    {
        return ImVec4(0.5f, 1.0f, 0.0f, 1.0f);
    }
    else if (slip < 0.6f)
    {
        return ImVec4(1.0f, 1.0f, 0.0f, 1.0f);
    }
    else
    {
        return ImVec4(1.0f, 0.2f, 0.0f, 1.0f);
    }
}

void VehicleDiagPanel::Draw()
{
    if (m_panel_mode == DiagPanelMode::HIDDEN)
    {
        return;
    }
    
    GUIManager::GuiTheme& theme = App::GetGuiManager()->GetTheme();
    
    ImGuiWindowFlags flags = ImGuiWindowFlags_NoCollapse |
        ImGuiWindowFlags_NoMove | ImGuiWindowFlags_AlwaysAutoResize | 
        ImGuiWindowFlags_NoTitleBar | ImGuiWindowFlags_NoBringToFrontOnFocus;
    
    ImVec2 window_pos = ImVec2(
        ImGui::GetIO().DisplaySize.x - 350.0f - theme.screen_edge_padding.x,
        theme.screen_edge_padding.y + 110.0f
    );
    ImGui::SetNextWindowPos(window_pos);
    ImGui::SetNextWindowContentWidth(350.0f);
    
    if (m_panel_mode == DiagPanelMode::TRANSLUCENT)
    {
        ImGui::PushStyleColor(ImGuiCol_WindowBg, ImVec4(0.1f, 0.1f, 0.1f, 0.7f));
    }
    else
    {
        ImGui::PushStyleColor(ImGuiCol_WindowBg, theme.semitransparent_window_bg);
    }
    
    if (m_damage_flash_active)
    {
        ImGui::PushStyleColor(ImGuiCol_Border, ImVec4(1.0f, 0.0f, 0.0f, 1.0f));
        flags |= ImGuiWindowFlags_HorizontalScrollbar;
    }
    
    ImGui::Begin("VehicleDiagnosticPanel", nullptr, flags);
    
    ImGui::TextColored(theme.value_blue_text_color, "%s", _LC("DiagPanel", "Vehicle Diagnostics"));
    ImGui::SameLine();
    ImGui::SetCursorPosX(ImGui::GetWindowContentRegionMax().x - 20.0f);
    if (ImGui::Button("X"))
    {
        this->SetVisible(false);
    }
    
    ImGui::Separator();
    
    ActorPtr player_actor = App::GetGameContext()->GetPlayerActor();
    if (!player_actor)
    {
        ImGui::TextColored(theme.no_entries_text_color, "%s", _LC("DiagPanel", "No vehicle selected"));
        ImGui::End();
        if (m_panel_mode == DiagPanelMode::TRANSLUCENT)
        {
            ImGui::PopStyleColor();
        }
        else
        {
            ImGui::PopStyleColor();
        }
        if (m_damage_flash_active)
        {
            ImGui::PopStyleColor();
        }
        return;
    }
    
    if (ImGui::BeginTabBar("DiagTabs"))
    {
        if (ImGui::BeginTabItem(_LC("DiagPanel", "Overview")))
        {
            m_current_tab = DiagTabType::OVERVIEW;
            this->DrawOverviewTab();
            ImGui::EndTabItem();
        }
        
        if (ImGui::BeginTabItem(_LC("DiagPanel", "Wheels")))
        {
            m_current_tab = DiagTabType::WHEELS;
            this->DrawWheelsTab();
            ImGui::EndTabItem();
        }
        
        if (ImGui::BeginTabItem(_LC("DiagPanel", "Suspension")))
        {
            m_current_tab = DiagTabType::SUSPENSION;
            this->DrawSuspensionTab();
            ImGui::EndTabItem();
        }
        
        if (ImGui::BeginTabItem(_LC("DiagPanel", "Damage")))
        {
            m_current_tab = DiagTabType::DAMAGE;
            this->DrawDamageTab();
            ImGui::EndTabItem();
        }
        
        if (m_diag_data.vdd_has_engine && ImGui::BeginTabItem(_LC("DiagPanel", "Engine")))
        {
            m_current_tab = DiagTabType::ENGINE;
            this->DrawEngineTab();
            ImGui::EndTabItem();
        }
        
        ImGui::EndTabBar();
    }
    
    ImGui::End();
    
    if (m_panel_mode == DiagPanelMode::TRANSLUCENT)
    {
        ImGui::PopStyleColor();
    }
    else
    {
        ImGui::PopStyleColor();
    }
    if (m_damage_flash_active)
    {
        ImGui::PopStyleColor();
    }
}

void VehicleDiagPanel::DrawOverviewTab()
{
    GUIManager::GuiTheme& theme = App::GetGuiManager()->GetTheme();
    
    ImGui::TextColored(theme.value_blue_text_color, "%s", _LC("DiagPanel", "Status"));
    ImGui::Separator();
    
    ImGui::Columns(2, "OverviewCols", false);
    
    ImGui::Text("%s:", _LC("DiagPanel", "Speed"));
    ImGui::NextColumn();
    ImGui::TextColored(ImGui::GetStyle().Colors[ImGuiCol_Text], "%s", this->GetSpeedDisplay(m_diag_data.vdd_speed).c_str());
    ImGui::NextColumn();
    
    ImGui::Text("%s:", _LC("DiagPanel", "Wheel Speed"));
    ImGui::NextColumn();
    ImGui::Text("%s", this->GetSpeedDisplay(m_diag_data.vdd_wheel_speed).c_str());
    ImGui::NextColumn();
    
    if (m_diag_data.vdd_has_engine)
    {
        ImGui::Text("%s:", _LC("DiagPanel", "Engine RPM"));
        ImGui::NextColumn();
        ImVec4 rpm_color = (m_diag_data.vdd_engine_rpm > 5000.0f) ? 
            theme.value_red_text_color : ImGui::GetStyle().Colors[ImGuiCol_Text];
        ImGui::TextColored(rpm_color, "%.0f RPM", m_diag_data.vdd_engine_rpm);
        ImGui::NextColumn();
        
        ImGui::Text("%s:", _LC("DiagPanel", "Gear"));
        ImGui::NextColumn();
        const char* gear_str = "N";
        if (m_diag_data.vdd_gear < 0) gear_str = "R";
        else if (m_diag_data.vdd_gear > 0) gear_str = fmt::format("{}", m_diag_data.vdd_gear).c_str();
        ImGui::Text("%s", gear_str);
        ImGui::NextColumn();
    }
    
    ImGui::Columns(1);
    
    ImGui::NewLine();
    ImGui::TextColored(theme.value_blue_text_color, "%s", _LC("DiagPanel", "G-Forces"));
    ImGui::Separator();
    
    ImGui::Columns(2, "GForceCols", false);
    ImGui::Text("%s:", _LC("DiagPanel", "Current"));
    ImGui::NextColumn();
    ImGui::Text("X: %.2fg  Y: %.2fg  Z: %.2fg", 
        m_diag_data.vdd_gforces.x, 
        m_diag_data.vdd_gforces.y, 
        m_diag_data.vdd_gforces.z);
    ImGui::NextColumn();
    
    ImGui::Text("%s:", _LC("DiagPanel", "Max"));
    ImGui::NextColumn();
    ImGui::Text("X: %.2fg  Y: %.2fg  Z: %.2fg", 
        m_diag_data.vdd_max_gforces.x, 
        m_diag_data.vdd_max_gforces.y, 
        m_diag_data.vdd_max_gforces.z);
    ImGui::NextColumn();
    
    ImGui::Columns(1);
    
    ImGui::NewLine();
    ImGui::TextColored(theme.value_blue_text_color, "%s", _LC("DiagPanel", "Traction"));
    ImGui::Separator();
    
    ImGui::Text("%s:", _LC("DiagPanel", "Avg Wheel Slip"));
    ImGui::SameLine();
    ImVec4 avg_slip_color = this->GetSlipColor(m_diag_data.vdd_avg_wheel_slip);
    ImGui::TextColored(avg_slip_color, "%.1f%%", m_diag_data.vdd_avg_wheel_slip * 100.0f);
    ImGui::SameLine();
    ImGui::Text("(%s)", this->GetSlipLevelDisplay(m_diag_data.vdd_avg_wheel_slip).c_str());
    
    ImGui::Text("%s:", _LC("DiagPanel", "Max Wheel Slip"));
    ImGui::SameLine();
    ImVec4 max_slip_color = this->GetSlipColor(m_diag_data.vdd_max_wheel_slip);
    ImGui::TextColored(max_slip_color, "%.1f%%", m_diag_data.vdd_max_wheel_slip * 100.0f);
    
    ImGui::NewLine();
    ImGui::TextColored(theme.value_blue_text_color, "%s", _LC("DiagPanel", "Vehicle Health"));
    ImGui::Separator();
    
    float health_pct = m_diag_data.vdd_health * 100.0f;
    ImVec4 health_color;
    if (health_pct > 70.0f) health_color = ImVec4(0.0f, 1.0f, 0.0f, 1.0f);
    else if (health_pct > 40.0f) health_color = ImVec4(1.0f, 1.0f, 0.0f, 1.0f);
    else health_color = ImVec4(1.0f, 0.2f, 0.0f, 1.0f);
    
    ImGui::Text("%s: ", _LC("DiagPanel", "Health"));
    ImGui::SameLine();
    ImGui::TextColored(health_color, "%.1f%%", health_pct);
    
    ImGui::ProgressBar(m_diag_data.vdd_health, ImVec2(-1.0f, 0.0f));
    
    ImGui::Text("%s: %d", _LC("DiagPanel", "Broken Beams"), m_diag_data.vdd_broken_beam_count);
    ImGui::Text("%s: %d", _LC("DiagPanel", "Deformed Beams"), m_diag_data.vdd_deformed_beam_count);
    ImGui::Text("%s: %.1f kg", _LC("DiagPanel", "Total Mass"), m_diag_data.vdd_total_mass);
    
    ImGui::NewLine();
    ImGui::TextColored(theme.value_blue_text_color, "%s", _LC("DiagPanel", "Event Log"));
    ImGui::Separator();
    
    if (m_event_log.empty())
    {
        ImGui::TextDisabled("%s", _LC("DiagPanel", "No events"));
    }
    else
    {
        ImGui::BeginChild("EventLog", ImVec2(0, 100), true);
        for (auto it = m_event_log.rbegin(); it != m_event_log.rend(); ++it)
        {
            ImGui::TextWrapped("%s", it->c_str());
        }
        ImGui::EndChild();
    }
}

void VehicleDiagPanel::DrawWheelsTab()
{
    GUIManager::GuiTheme& theme = App::GetGuiManager()->GetTheme();
    
    if (m_diag_data.vdd_wheel_count == 0)
    {
        ImGui::TextColored(theme.no_entries_text_color, "%s", _LC("DiagPanel", "No wheels on this vehicle"));
        return;
    }
    
    for (int i = 0; i < m_diag_data.vdd_wheel_count && i < MAX_WHEELS; i++)
    {
        WheelDiagnosticData& wheel = m_diag_data.vdd_wheels[i];
        
        ImGui::PushID(i);
        
        if (wheel.whd_is_detached)
        {
            ImGui::TextColored(theme.value_red_text_color, "%s %d: %s", 
                _LC("DiagPanel", "Wheel"), i + 1, _LC("DiagPanel", "DETACHED"));
        }
        else
        {
            std::string title = fmt::format("{} {}", _LC("DiagPanel", "Wheel"), i + 1);
            if (ImGui::CollapsingHeader(title.c_str()))
            {
                ImGui::Indent();
                
                ImGui::Columns(2, "WheelCols", false);
                
                ImGui::Text("%s:", _LC("DiagPanel", "Speed"));
                ImGui::NextColumn();
                ImGui::Text("%s", this->GetSpeedDisplay(wheel.whd_speed).c_str());
                ImGui::NextColumn();
                
                ImGui::Text("%s:", _LC("DiagPanel", "Slip"));
                ImGui::NextColumn();
                ImVec4 slip_color = this->GetSlipColor(wheel.whd_slip);
                ImGui::TextColored(slip_color, "%.1f%% (%s)", 
                    wheel.whd_slip * 100.0f,
                    this->GetSlipLevelDisplay(wheel.whd_slip).c_str());
                ImGui::NextColumn();
                
                ImGui::Text("%s:", _LC("DiagPanel", "Slip Velocity"));
                ImGui::NextColumn();
                ImGui::Text("%.2f m/s", wheel.whd_slip_velocity);
                ImGui::NextColumn();
                
                ImGui::Text("%s:", _LC("DiagPanel", "Propulsion"));
                ImGui::NextColumn();
                const char* prop_str = wheel.whd_is_propulsed ? 
                    _LC("DiagPanel", "Driven") : _LC("DiagPanel", "Free");
                ImGui::Text("%s", prop_str);
                ImGui::NextColumn();
                
                ImGui::Text("%s:", _LC("DiagPanel", "Braking"));
                ImGui::NextColumn();
                const char* brake_str = _LC("DiagPanel", "None");
                switch (wheel.whd_braking)
                {
                    case WheelBraking::FOOT_HAND: brake_str = _LC("DiagPanel", "Foot+Hand"); break;
                    case WheelBraking::FOOT_ONLY: brake_str = _LC("DiagPanel", "Foot only"); break;
                    default: break;
                }
                ImGui::Text("%s", brake_str);
                ImGui::NextColumn();
                
                ImGui::Columns(1);
                ImGui::Unindent();
            }
        }
        
        ImGui::PopID();
    }
}

void VehicleDiagPanel::DrawSuspensionTab()
{
    GUIManager::GuiTheme& theme = App::GetGuiManager()->GetTheme();
    
    if (m_diag_data.vdd_shock_count == 0)
    {
        ImGui::TextColored(theme.no_entries_text_color, "%s", _LC("DiagPanel", "No suspension on this vehicle"));
        return;
    }
    
    ImGui::TextColored(theme.value_blue_text_color, "%s", _LC("DiagPanel", "Suspension Status"));
    ImGui::Separator();
    
    for (int i = 0; i < m_diag_data.vdd_shock_count && i < MAX_SHOCKS; i++)
    {
        ShockDiagnosticData& shock = m_diag_data.vdd_shocks[i];
        
        ImGui::PushID(i);
        
        std::string title = fmt::format("{} {}", _LC("DiagPanel", "Shock"), i + 1);
        if (ImGui::CollapsingHeader(title.c_str()))
        {
            ImGui::Indent();
            
            ImGui::Columns(2, "ShockCols", false);
            
            ImGui::Text("%s:", _LC("DiagPanel", "Spring Rate"));
            ImGui::NextColumn();
            ImGui::Text("%.1f N/m", shock.shd_spring_rate);
            ImGui::NextColumn();
            
            ImGui::Text("%s:", _LC("DiagPanel", "Damping"));
            ImGui::NextColumn();
            ImGui::Text("%.1f Ns/m", shock.shd_damping);
            ImGui::NextColumn();
            
            ImGui::Text("%s:", _LC("DiagPanel", "Velocity"));
            ImGui::NextColumn();
            ImGui::Text("%.3f m/s", shock.shd_velocity);
            ImGui::NextColumn();
            
            ImGui::Text("%s:", _LC("DiagPanel", "Current Length"));
            ImGui::NextColumn();
            ImGui::Text("%.4f m", shock.shd_current_length);
            ImGui::NextColumn();
            
            ImGui::Text("%s:", _LC("DiagPanel", "Reference Length"));
            ImGui::NextColumn();
            ImGui::Text("%.4f m", shock.shd_reference_length);
            ImGui::NextColumn();
            
            ImGui::Text("%s:", _LC("DiagPanel", "Compression"));
            ImGui::NextColumn();
            float compress_pct = shock.shd_compression * 100.0f;
            ImVec4 compress_color;
            if (fabs(compress_pct) < 10.0f) compress_color = ImVec4(0.0f, 1.0f, 0.0f, 1.0f);
            else if (fabs(compress_pct) < 30.0f) compress_color = ImVec4(1.0f, 1.0f, 0.0f, 1.0f);
            else compress_color = ImVec4(1.0f, 0.2f, 0.0f, 1.0f);
            
            if (compress_pct >= 0)
            {
                ImGui::TextColored(compress_color, "%.1f%% (%s)", 
                    compress_pct, _LC("DiagPanel", "Compressed"));
            }
            else
            {
                ImGui::TextColored(compress_color, "%.1f%% (%s)", 
                    -compress_pct, _LC("DiagPanel", "Extended"));
            }
            ImGui::NextColumn();
            
            ImGui::Text("%s:", _LC("DiagPanel", "Stress"));
            ImGui::NextColumn();
            ImGui::Text("%.1f", shock.shd_stress);
            ImGui::NextColumn();
            
            ImGui::Columns(1);
            
            if (shock.shd_reference_length > 0)
            {
                float travel_ratio = (shock.shd_reference_length > 0) ? 
                    (shock.shd_current_length / shock.shd_reference_length) : 1.0f;
                travel_ratio = std::max(0.0f, std::min(1.0f, travel_ratio));
                
                ImGui::Text("%s:", _LC("DiagPanel", "Travel"));
                ImGui::ProgressBar(travel_ratio, ImVec2(-1.0f, 0.0f));
            }
            
            ImGui::Unindent();
        }
        
        ImGui::PopID();
    }
}

void VehicleDiagPanel::DrawDamageTab()
{
    GUIManager::GuiTheme& theme = App::GetGuiManager()->GetTheme();
    
    ImGui::TextColored(theme.value_blue_text_color, "%s", _LC("DiagPanel", "Damage Summary"));
    ImGui::Separator();
    
    float health_pct = m_diag_data.vdd_health * 100.0f;
    
    ImGui::Columns(2, "DamageCols", false);
    
    ImGui::Text("%s:", _LC("DiagPanel", "Health"));
    ImGui::NextColumn();
    ImVec4 health_color;
    if (health_pct > 70.0f) health_color = ImVec4(0.0f, 1.0f, 0.0f, 1.0f);
    else if (health_pct > 40.0f) health_color = ImVec4(1.0f, 1.0f, 0.0f, 1.0f);
    else health_color = ImVec4(1.0f, 0.2f, 0.0f, 1.0f);
    ImGui::TextColored(health_color, "%.1f%%", health_pct);
    ImGui::NextColumn();
    
    ImGui::Text("%s:", _LC("DiagPanel", "Broken Beams"));
    ImGui::NextColumn();
    if (m_diag_data.vdd_broken_beam_count > 0)
    {
        ImGui::TextColored(theme.value_red_text_color, "%d", m_diag_data.vdd_broken_beam_count);
    }
    else
    {
        ImGui::Text("%d", m_diag_data.vdd_broken_beam_count);
    }
    ImGui::NextColumn();
    
    ImGui::Text("%s:", _LC("DiagPanel", "Deformed Beams"));
    ImGui::NextColumn();
    if (m_diag_data.vdd_deformed_beam_count > 0)
    {
        ImGui::TextColored(theme.in_progress_text_color, "%d", m_diag_data.vdd_deformed_beam_count);
    }
    else
    {
        ImGui::Text("%d", m_diag_data.vdd_deformed_beam_count);
    }
    ImGui::NextColumn();
    
    ImGui::Columns(1);
    
    ImGui::NewLine();
    ImGui::TextColored(theme.value_blue_text_color, "%s", _LC("DiagPanel", "Component Break Events"));
    ImGui::Separator();
    
    if (m_diag_data.vdd_break_events.empty())
    {
        ImGui::TextDisabled("%s", _LC("DiagPanel", "No component break events recorded"));
    }
    else
    {
        ImGui::BeginChild("BreakEvents", ImVec2(0, 200), true);
        
        int event_num = 1;
        for (auto it = m_diag_data.vdd_break_events.rbegin(); 
             it != m_diag_data.vdd_break_events.rend(); ++it, ++event_num)
        {
            ImGui::PushID(event_num);
            
            std::string event_title = fmt::format("{} #{}", _LC("DiagPanel", "Event"), event_num);
            if (ImGui::CollapsingHeader(event_title.c_str()))
            {
                ImGui::Indent();
                ImGui::Text("%s: %.1fs", _LC("DiagPanel", "Time"), it->cbe_time);
                ImGui::Text("%s: %d", _LC("DiagPanel", "Beam Index"), it->cbe_beam_index);
                ImGui::Text("%s: %.2f", _LC("DiagPanel", "Stress at break"), it->cbe_stress_at_break);
                ImGui::Text("%s: (%.1f, %.1f, %.1f)", _LC("DiagPanel", "Position"),
                    it->cbe_position.x, it->cbe_position.y, it->cbe_position.z);
                if (!it->cbe_description.empty())
                {
                    ImGui::Text("%s: %s", _LC("DiagPanel", "Description"), it->cbe_description.c_str());
                }
                ImGui::Unindent();
            }
            
            ImGui::PopID();
        }
        
        ImGui::EndChild();
    }
    
    ImGui::NewLine();
    if (ImGui::Button(_LC("DiagPanel", "Clear Event Log")))
    {
        m_diag_data.vdd_break_events.clear();
        m_event_log.clear();
    }
}

void VehicleDiagPanel::DrawEngineTab()
{
    GUIManager::GuiTheme& theme = App::GetGuiManager()->GetTheme();
    
    if (!m_diag_data.vdd_has_engine)
    {
        ImGui::TextColored(theme.no_entries_text_color, "%s", _LC("DiagPanel", "No engine on this vehicle"));
        return;
    }
    
    ImGui::TextColored(theme.value_blue_text_color, "%s", _LC("DiagPanel", "Engine Status"));
    ImGui::Separator();
    
    ImGui::Columns(2, "EngineCols", false);
    
    ImGui::Text("%s:", _LC("DiagPanel", "Running"));
    ImGui::NextColumn();
    const char* running_str = m_diag_data.vdd_engine_running ? 
        _LC("DiagPanel", "Yes") : _LC("DiagPanel", "No");
    ImVec4 running_color = m_diag_data.vdd_engine_running ? 
        ImVec4(0.0f, 1.0f, 0.0f, 1.0f) : ImVec4(1.0f, 0.2f, 0.0f, 1.0f);
    ImGui::TextColored(running_color, "%s", running_str);
    ImGui::NextColumn();
    
    ImGui::Text("%s:", _LC("DiagPanel", "RPM"));
    ImGui::NextColumn();
    ImVec4 rpm_color = (m_diag_data.vdd_engine_rpm > 5000.0f) ? 
        theme.value_red_text_color : ImGui::GetStyle().Colors[ImGuiCol_Text];
    ImGui::TextColored(rpm_color, "%.0f", m_diag_data.vdd_engine_rpm);
    ImGui::NextColumn();
    
    ImGui::Text("%s:", _LC("DiagPanel", "Torque"));
    ImGui::NextColumn();
    ImGui::Text("%.0f Nm", m_diag_data.vdd_engine_torque);
    ImGui::NextColumn();
    
    ImGui::Text("%s:", _LC("DiagPanel", "Turbo PSI"));
    ImGui::NextColumn();
    if (m_diag_data.vdd_engine_turbo_psi > 0.1f)
    {
        ImGui::TextColored(theme.in_progress_text_color, "%.2f PSI", m_diag_data.vdd_engine_turbo_psi);
    }
    else
    {
        ImGui::Text("%.2f PSI", m_diag_data.vdd_engine_turbo_psi);
    }
    ImGui::NextColumn();
    
    ImGui::Text("%s:", _LC("DiagPanel", "Current Gear"));
    ImGui::NextColumn();
    const char* gear_str = "N";
    if (m_diag_data.vdd_gear < 0) gear_str = "R";
    else if (m_diag_data.vdd_gear > 0) gear_str = fmt::format("{}", m_diag_data.vdd_gear).c_str();
    ImGui::Text("%s", gear_str);
    ImGui::NextColumn();
    
    ImGui::Columns(1);
    
    ImGui::NewLine();
    ImGui::TextColored(theme.value_blue_text_color, "%s", _LC("DiagPanel", "RPM Gauge"));
    ImGui::Separator();
    
    float rpm_ratio = m_diag_data.vdd_engine_rpm / 7000.0f;
    rpm_ratio = std::max(0.0f, std::min(1.0f, rpm_ratio));
    
    ImGui::ProgressBar(rpm_ratio, ImVec2(-1.0f, 20.0f));
    ImGui::SameLine();
    ImGui::Text("%.0f / 7000 RPM", m_diag_data.vdd_engine_rpm);
}
