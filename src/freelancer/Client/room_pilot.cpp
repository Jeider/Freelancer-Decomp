#include "room_pilot.h"
#include "DALib.h"
#include "common_goods.h"
#include "engine/engbase.h"
#include "render/rendcomp.h"
#include "render/shading.h"

bool FRoomPilot::Bind(HardpointSummary const& Ship, void* Model)
{
    int const Index = Ship.find_name("HpPilot");
    if (Index == -1 || Instance)
        return false;
    long Handle;
    HardpointInfo Connect;
    if (!FindHardpoint_PS(reinterpret_cast<long>(Model), "HpConnect", Handle, Connect))
        return false;

    HardpointInfo const Seat = Ship.get_info(Index);
    Offset = Csys_init(Seat.Position, Seat.Orient) * Csys_init(Connect.Position, Connect.Orient).get_inverse();
    Parent = reinterpret_cast<void*>(Ship.get_instance(Index));
    Instance = Model;
    return true;
}

void FRoomPilot::Draw(ICamera* Camera)
{
    if (!Instance)
        return;

    // Sample the cockpit part after the ship and its moving parts have been
    // placed for this frame. The pilot is not a second child of the hull.
    Transform Part;
    memcpy(&Part, DALib::Engine->GetInstanceTransform(Parent), sizeof(Part));
    Csys Frame;
    Frame.set_transform(Part);
    Transform World = (Frame * Offset).get_transform();
    DALib::Engine->SetInstanceMatrix(Instance, &World);
    DALib::Engine->UpdateInstance(Instance, 0, nullptr);
    DALib::Renderer->RenderInstance(Camera, Instance, 1.0f, 8u, nullptr, nullptr);
    // Keep sorted room transparency queued, as for piloted story ships.
    if (DALib::MaterialBatcher)
        DALib::MaterialBatcher->FlushBin(0, 1);
}

void FRoomPilot::Release()
{
    if (Instance)
        DALib::Engine->DestroyInstance(Instance);
    Instance = nullptr;
    Parent = nullptr;
}
