#include "mission_radar.h"
#include <algorithm>
#include <map>
#include <mutex>

namespace MissionRadar
{
    namespace
    {
        struct Entry
        {
            unsigned ship, system;
            View view;
        };

        struct State
        {
            std::mutex mutex;
            std::map<std::pair<unsigned, unsigned>, Entry> missions;
        };

        State& GetState()
        {
            // Content may release a mission after Common's static destructors.
            static State* const state = new State;
            return *state;
        }
    }

    void Publish(unsigned player, unsigned controller, unsigned ship, unsigned system, View const& view)
    {
        if (!player || !ship || !system) return;
        auto& state = GetState();
        std::lock_guard<std::mutex> lock(state.mutex);
        auto& entry = state.missions[{player, controller}];
        entry.ship = ship;
        entry.system = system;
        entry.view = view;
    }

    void Clear(unsigned player, unsigned controller)
    {
        auto& state = GetState();
        std::lock_guard<std::mutex> lock(state.mutex);
        state.missions.erase({player, controller});
    }

    void Read(unsigned player, unsigned ship, unsigned system, View& view)
    {
        view.range = 0;
        view.detection = 0;
        view.contacts.clear();
        auto& state = GetState();
        std::lock_guard<std::mutex> lock(state.mutex);
        for (auto const& item : state.missions)
        {
            auto const& entry = item.second;
            if (item.first.first != player || entry.ship != ship || entry.system != system) continue;
            view.range = (std::max)(view.range, entry.view.range);
            view.detection = (std::max)(view.detection, entry.view.detection);
            auto const& contacts = entry.view.contacts;
            view.contacts.insert(view.contacts.end(), contacts.begin(), contacts.end());
        }
    }
}
