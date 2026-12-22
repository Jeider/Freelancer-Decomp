#include "launch_equipment.h"
#include "common_archetype.h"
#include "common_goods.h"

#include <map>
#include <mutex>
#include <set>

namespace LaunchEquipment
{
    namespace
    {
        struct State
        {
            std::mutex Mutex;
            std::map<unsigned, std::set<unsigned>> CloakMissions;
        };

        State& GetState()
        {
            // Mission destructors can run after Common's static destructors.
            static State* const state = new State;
            return *state;
        }
    }

    void SetCloakRequired(unsigned player, unsigned controller, bool required)
    {
        if (!player) return;
        auto& state = GetState();
        std::lock_guard<std::mutex> lock(state.Mutex);
        if (required)
        {
            state.CloakMissions[player].insert(controller);
            return;
        }
        auto it = state.CloakMissions.find(player);
        if (it == state.CloakMissions.end()) return;
        it->second.erase(controller);
        if (it->second.empty()) state.CloakMissions.erase(it);
    }

    bool IsCloakRequired(unsigned player, unsigned controller)
    {
        auto& state = GetState();
        std::lock_guard<std::mutex> lock(state.Mutex);
        auto it = state.CloakMissions.find(player);
        return it != state.CloakMissions.end() && it->second.count(controller) != 0;
    }

    Device Missing(unsigned player, EquipDescList const& equipment)
    {
        bool needTractor = true;
        bool needCloak;
        {
            auto& state = GetState();
            std::lock_guard<std::mutex> lock(state.Mutex);
            needCloak = state.CloakMissions.count(player) != 0;
        }
        // A docked player has no live CShip. Read the mounts afresh on every attempt.
        for (auto const& item : equipment.Items)
        {
            if (!item.is_equipped() || item.Count <= 0 || !(item.Health > 0)) continue;
            auto const* arch = Archetype::GetEquipment(item.get_arch_id());
            if (!arch) continue;
            auto const type = arch->get_class_type();
            if (type == Archetype::AClassCloakingDevice) needCloak = false;
            if (type == Archetype::AClassTractor) needTractor = false;
            if (!needCloak && !needTractor) return Device::None;
        }
        if (needTractor) return Device::Tractor;
        if (needCloak) return Device::Cloak;
        return Device::None;
    }
}
