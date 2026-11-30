#pragma once
#include "tractor_magnet.h"
#include <string>
struct CEqObj;
class CETractor;
namespace PlayerMagnet
{
CETractor* Find(CEqObj* ship);
CETractor* ActiveTractor();
bool IsActive(CETractor const& tractor);
TractorMagnet::Result Availability(CETractor const& tractor);
void Toggle(CETractor& tractor);
std::wstring Tooltip(CETractor const& tractor,bool ru);
void Tick(float dt,bool docking);
void Cancel();
}
