#pragma once
#include "common_csys.h"
class Quaternion;
bool TrainCourierLaunchPose(unsigned player, Vector& position, Quaternion& orientation,
                           unsigned& solar, int& dockIndex);
void TrainCourierTick();
void TrainCourierReset(unsigned player=0);
bool PlayerShipTransferDock(unsigned player, unsigned anchor, unsigned base);
void PlayerShipTransferReset(unsigned player);
struct CShip;
struct CObject;
bool TrainCourierProtectHull(CObject* object,float& hitpoints);
bool TrainConsistBeginSystemSwitch(unsigned player, unsigned system);
void TrainConsistEndSystemSwitch(unsigned player, unsigned shipId, unsigned system);
