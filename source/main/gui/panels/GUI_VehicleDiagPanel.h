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

#pragma once

#include "ForwardDeclarations.h"
#include "SimData.h"

#include <Ogre.h>
#include <vector>
#include <deque>

namespace RoR {
namespace GUI {

class VehicleDiagPanel
{
public:
    enum class DiagPanelMode
    {
        HIDDEN,
        VISIBLE,
        TRANSLUCENT
    };

    enum class DiagTabType
    {
        NONE,
        OVERVIEW,
        WHEELS,
        SUSPENSION,
        DAMAGE,
        ENGINE
    };

    void SetVisible(bool visible);
    bool IsVisible() const { return m_panel_mode != DiagPanelMode::HIDDEN; }
    void ToggleVisibility();
    
    void Update(float dt, ActorPtr actor);
    void Draw();

    const VehicleDiagnosticData& GetLastDiagnosticData() const { return m_diag_data; }

private:
    void DrawOverviewTab();
    void DrawWheelsTab();
    void DrawSuspensionTab();
    void DrawDamageTab();
    void DrawEngineTab();
    
    void DrawStatusBar();
    
    std::string GetSpeedDisplay(float speed);
    std::string GetSlipLevelDisplay(float slip);
    ImVec4 GetSlipColor(float slip);
    
    void CollectDiagnosticData(ActorPtr actor);
    void UpdateBreakEvents(ActorPtr actor);
    
    DiagPanelMode m_panel_mode = DiagPanelMode::HIDDEN;
    DiagTabType m_current_tab = DiagTabType::OVERVIEW;
    
    VehicleDiagnosticData m_diag_data;
    
    float m_update_timer = 0.0f;
    const float UPDATE_INTERVAL = 0.05f;
    
    bool m_use_imperial = false;
    
    int m_selected_wheel = -1;
    int m_selected_shock = -1;
    
    std::vector<std::pair<int, bool>> m_beam_broken_tracker;
    std::deque<std::string> m_event_log;
    const size_t MAX_EVENT_LOG = 50;
    
    float m_damage_flash_timer = 0.0f;
    bool m_damage_flash_active = false;
};

} // namespace GUI
} // namespace RoR
