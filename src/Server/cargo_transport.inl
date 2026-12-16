// Included by server_cargo_loading.cpp. The stand uses the existing in-space
// transfer transaction; this file only supplies the vehicle and its parked form.
bool transportCargo(EquipDesc const& item, CargoLoading::CarrierSettings const& settings)
{
    auto const* hardpoint=item.get_hardpoint().Value;
    if(!hardpoint)return false;
    for(auto const& mount:settings.mounts)
        if(_stricmp(hardpoint,mount.hardpoint.c_str())==0)return true;
    return false;
}

// Only visible attachments belong on the parked hull. Propulsion and
// internal ship equipment stay in the ship cache between transfers.
bool parkedEquipment(EquipDesc const& item, CargoLoading::CarrierSettings const& settings)
{
    if(transportCargo(item,settings))return true;
    if(!item.is_equipped())return false;
    auto* equipment=Archetype::GetEquipment(item.get_arch_id());
    return dynamic_cast<Archetype::Light*>(equipment) || dynamic_cast<Archetype::Gun*>(equipment);
}

bool parkTransport(State& s, CShip* player)
{
    if(boarding(s))return true;
    auto const& settings = CargoLoading::Settings(s.vehicleArch);
    auto* arch = Archetype::GetSolar(settings.boardingSolar);
    auto* world = SysDB_LookupSystem(player->PhysicsSystemId);
    auto* system = Universe::get_system(player->PhysicsSystemId);
    if (!arch || !world || !system || !CFLIDMaker::GetInstance()) return false;
    std::string baseName = "tc_" + std::string(system->GetNickname()) + "_base";
    unsigned base = CreateID(baseName.c_str());
    if (!Universe::get_base(base)) return false;
    CSolarCreateInfo request;
    request.ObjId = CFLIDMaker::GetInstance()->AllocateObjectID();
    request.Field_0xb8.Id = request.ObjId;
    request.Field_0xb4 = 0;request.Field_0xbc = 0;
    request.Field_0xac = 1;request.Field_0xad = 1;
    request.ArchetypeNickname = settings.boardingSolar;
    request.DockingBaseId = base;
    request.Position = s.parkedPose.Translation;
    Server_MatrixToQuat(request.Orientation, s.parkedPose.Rotation);
    request.HitPts = s.vehicle.RelativeHealth * arch->HitPts;
    EquipDescList cargo;
    for(auto const& item:s.vehicle.Equipment.Items)
        if(parkedEquipment(item,settings))cargo.Items.push_back(item);
    request.Equipment = EquipDescVector(cargo);
    request.CollisionGroups = s.vehicle.Groups;
    FmtStr name, empty;
    name.begin_mad_lib(arch->IdsName);name.end_mad_lib();
    int reputation = -1;
    if (pub::Reputation::Alloc(reputation, empty, name) != 0) return false;
    pub::Reputation::SetAttitude(reputation, player->VibeId, 1);
    pub::Reputation::SetAttitude(player->VibeId, reputation, 1);
    request.VibeGroupId = reputation;
    auto* made = world->create_solar(request);
    if (!made) { pub::Reputation::Free(reputation);return false; }
    s.boarding.watch(static_cast<CSimple*>(made->cobj()));
    if(!settings.trailer)s.carrier.watch(s.boarding.get());
    s.parkingPending = false;
    return s.boarding.get() != nullptr;
}

bool prepareTransport(State& s, CShip* player, T const& pose, unsigned trailerOverride=0, bool supplies=true, unsigned trailerLoadout=0)
{
    auto* arch = Archetype::GetShip(s.vehicleArch);
    auto const& settings = CargoLoading::Settings(s.vehicleArch);
    if (!arch || !settings.boardingSolar || !settings.loadout || (settings.mounts.empty() && !settings.trailer) ||
        CargoLoading::Settings(settings.boardingSolar).boardingShip != s.vehicleArch) return false;
    s.vehicle = ShipCacheRecord();
    s.vehicle.ShipArchetype = s.vehicleArch;
    EquipDescVector equipment;
    if (pub::GetLoadout(equipment, settings.loadout) != 0) return false;
    SubObjectID::EquipIdMaker ids;
    for (auto* item=equipment.Begin;item!=equipment.End;++item) {
        EquipDesc copy(*item);copy.set_id(ids.CreateEquipID());
        s.vehicle.Equipment.Items.push_back(copy);
    }
    if (supplies && !seedDelivery(s,ids)) return false;
    arch->get_undamaged_collision_group_list(s.vehicle.Groups);
    s.parkedPose = native(pose);
    // Keep a partial creation in the same watchers when the world is not ready.
    // Retrying must never overwrite a live wagon with another one.
    if(!parkTransport(s,player))return false;
    if(settings.trailer && !carrier(s)) {
        unsigned trailer=trailerOverride?trailerOverride:settings.trailer;
        auto* trailerArch=Archetype::GetShip(trailer);
        if(!trailerArch)return false;
        T tail=pose;tail.p=tail.point({0,0,25.37048});
        auto* world=SysDB_LookupSystem(player->PhysicsSystemId);
        auto* wagons=spawnShip(world,player,s.owner,trailer,tail,CargoLoadingIds::Wagons,trailerLoadout);
        s.carrier.watch(wagons);
        if(!wagons)return false;
    }
    return carrier(s)!=nullptr;
}

void snapshotTransport(CEqObj* object, unsigned archetype, ShipCacheRecord& result)
{
    result.ShipArchetype = archetype;
    result.RelativeHealth = object->get_hit_pts() / object->get_max_hit_pts();
    result.Groups.clear();
    object->get_collision_group_description(result.Groups);
    EquipDescVector equipment;
    object->get_equip_desc_list(equipment);
    result.Equipment.Items.clear();
    for (auto* item=equipment.Begin;item!=equipment.End;++item)
        result.Equipment.Items.push_back(*item);
}

void boardingTransport(State const& s, CEqObj* parked, ShipCacheRecord& result)
{
    result=s.vehicle;
    auto const& settings=CargoLoading::Settings(s.vehicleArch);
    auto& items=result.Equipment.Items;
    for(auto it=items.begin();it!=items.end();)
        if(parkedEquipment(*it,settings))it=items.erase(it);else ++it;
    ShipCacheRecord cargo;
    snapshotTransport(parked,s.vehicleArch,cargo);
    for(auto const& item:cargo.Equipment.Items)
        if(parkedEquipment(item,settings))items.push_back(item);
    result.RelativeHealth=cargo.RelativeHealth;
    result.Groups=cargo.Groups;
}

bool vehicleEquipmentId(State const& s,unsigned id)
{
    for(auto const& item:s.vehicle.Equipment.Items)if(item.get_id()==id)return true;
    return false;
}

bool canLeaveTransport(State const& s, CShip* player)
{
    return player && s.onboard==player->Id && player->BodyPtr && player->get_hit_pts()>0 &&
        !s.leaving && !player->is_launching() && !player->is_jumping() &&
        !player->is_using_tradelane() && !player->is_cruise_active();
}

bool leaveTransport(State& s, CShip* player)
{
    if (!canLeaveTransport(s, player)) return false;
    PlayerShipTransfer::Packet request;
    request.player=s.owner;request.operation=PlayerShipTransfer::Operation::QueueReturn;
    request.purpose=PlayerShipTransfer::Purpose::CargoLeave;
    if (!PlayerShipTransferBridge(&request) || request.result!=1) return false;
    s.leaving=true;
    return true;
}
