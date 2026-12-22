#pragma once

#include <vector>

namespace Archetype { struct Root; }

// Only queried on the client thread. Results are borrowed until the next update.
void UpdateMissionPreload();
unsigned MissionPreloadDestination();
void FinishMissionApproach(unsigned System);
std::vector<Archetype::Root*> const& MissionSystemModels(unsigned System);
