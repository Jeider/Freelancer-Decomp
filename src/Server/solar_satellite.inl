// Single-player only. The game supplies every Solar and every initial CargoPod.
namespace SolarSatellite {

struct Session {
    unsigned revision = 0;
    FSimpleWatcher starter;
    Switch handle;
    Transfer transfer;
    Dwell contact;
    FSimpleWatcher lastBlock, lastStation;
    unsigned lastSlot = 0;
    FSimpleWatcher justMounted;

    bool grab(CSolar* solar, unsigned index, Socket const& rail, CETractor* tractor) {
        auto* pod = CECargoPod::cast(rail.equipment(solar));
        auto* world = SysDB_LookupSystem(solar->PhysicsSystemId);
        if (!pod || !pod->IsConnected() || pod->IsDestroyed() || !(pod->GetHitPoints()>0) ||
            !isGenerator(pod->Arch) || pod->GetContents() || !world || !CFLIDMaker::GetInstance()) return false;
        FLootRecord request = {};
        request.Id = CFLIDMaker::GetInstance()->AllocateObjectID();
        request.Arch = request.ContentsArch = pod->Arch;
        request.HitPts = request.ContentsHitPts = pod->GetHitPoints();
        request.Count = 1;
        request.bMission = pod->IsTemporary();
        auto pose = native(rail.seat);
        request.Position = pose.Translation;
        request.Orientation = pose.Rotation;
        auto* cargo = spawnCargo(pod->Arch->Mass,world,request);
        if (!cargo) return false;
        if (!rail.take(solar,pod,cargo,*tractor)) {
            pub::SpaceObj::Destroy(request.Id,DESTROY_NORMAL);
            CargoLoading::Forget(request.Id);
            return false;
        }
        lastBlock.watch(cargo);
        lastStation.watch(solar);
        lastSlot = index;
        return true;
    }

    void tick(unsigned playerId, CShip* player, CETractor* tractor, float dt, Guide& guide) {
        if (tractor && TractorMagnet::CanUse(*tractor)!=TractorMagnet::Result::Ready) tractor = nullptr;
        if (auto* moving=loot(transfer.block)) {
            auto* destination = transfer.source.get();
            SolarAnimation::StarterConfig config;
            if (destination) {
                guide.station = destination->Id;
                if (SolarAnimation::GetStarterConfig(destination->get_archetype(),config))
                    guide.scale = config.Scale;
            }
            if (unsigned id = transfer.advance(dt)) {
                justMounted.watch(destination);
                if (config.MountSound)
                    pub::Audio::PlaySoundEffect(playerId,config.MountSound);
                pub::SpaceObj::Destroy(id,DESTROY_NORMAL);
                CargoLoading::Forget(id);
            } else if (transfer.block.get()) {
                Transform pose;
                if (CargoLoading::Pose(moving,pose)) describeCargo(guide.load,moving,pose);
                guide.load.status = CargoLoadingTest::Status::Seating;
            }
            contact.reset();
            return;
        }

        T magnet;
        V source{};
        CLoot* held = nullptr;
        Transform pose;
        if (tractor) {
            Transform ship;
            if (!CargoLoading::Pose(player,ship)) return;
            magnet = frame(ship) * frame(TractorMagnet::GetPoint(*tractor,false));
            source = frame(ship).point(v(TractorMagnet::GetBeamSource(*tractor,false,guide.cockpit)));
            if (unsigned id = TractorMagnet::GetTarget(*tractor)) {
                auto* wrapper = Server_LookupLiveObject(id);
                if (wrapper && wrapper->Object && wrapper->Object->ObjectClass==CObject::ClassLoot) {
                    auto* cargo = static_cast<CLoot*>(wrapper->Object);
                    if (isGenerator(cargo->container_arch()) && CargoLoading::Managed(cargo) &&
                        !CargoLoading::Installing(cargo) && CargoLoading::Pose(cargo,pose)) {
                        held = cargo;
                        describeCargo(guide.load,held,pose);
                    }
                }
                if (!held) tractor = nullptr;
            }
        }

        // A newly removed generator must clear its mouth before returning there.
        if (auto* block=loot(lastBlock)) {
            auto* station=static_cast<CSolar*>(lastStation.get());
            auto rail=SolarSatellite::socket(lastSlot);
            SolarAnimation::StarterConfig config;
            Transform current;
            if (!station || !rail.locate(station) || !CargoLoading::Pose(block,current) ||
                !SolarAnimation::GetStarterConfig(station->get_archetype(),config) ||
                clearedMouth(rail.entry,v(current.Translation),config))
                lastBlock.watch(nullptr);
        }

        // A gripped handle owns the beam until it has returned to rest.
        auto* nearest = static_cast<CSolar*>(starter.get());
        if (!nearest) {
            handle = {};
            if (player && tractor) {
                auto* world = SysDB_LookupSystem(player->PhysicsSystemId);
                V target = held ? v(pose.Translation) : magnet.p;
                double best = 0;
                double beamLength = (magnet.p-source).length();
                double firstHit = beamLength+1;
                CSolar* visible = nullptr;
                for (auto* node=world ? world->Solars.Head : nullptr; node; node=node->Next) {
                    if (!node->Data || node->Data->is_destroyed()) continue;
                    auto* obj = static_cast<CEqObj*>(node->Data->cobj());
                    if (!obj || !obj->BodyPtr) continue;
                    double d = (v(obj->WorldPosition)-target).length();
                    if (obj->ObjectClass!=CObject::ClassSolar) continue;
                    SolarAnimation::StarterConfig candidate;
                    if (!SolarAnimation::GetStarterConfig(obj->get_archetype(),candidate) ||
                        !(obj->get_hit_pts()>0)) continue;
                    // Include the outer edge of the farthest socket. This search
                    // only finds candidate stations, never a pickup by itself.
                    double reach = 24*candidate.Scale+candidate.CaptureRadius+2;
                    if ((!nearest || d<best) && d<(held ? 115. : (std::max)(52.,reach))) {
                        best = d;
                        nearest = static_cast<CSolar*>(obj);
                    }
                    if (held || d>beamLength+20) continue;
                    T hit;
                    if (!projectBeam(corePose(obj),source,magnet,hit,candidate.Scale)) continue;
                    double distance = (hit.p-source).length();
                    if (distance<firstHit) {
                        firstHit = distance;
                        visible = static_cast<CSolar*>(obj);
                    }
                }
                if (visible) nearest = visible;
            }
            if (!nearest && player && guide.selected) {
                auto* target = Server_LookupLiveObject(guide.selected);
                if (target && target->Object && target->Object->ObjectClass==CObject::ClassSolar) {
                    auto* solar = static_cast<CSolar*>(target->Object);
                    if (isCore(solar) && solar->PhysicsSystemId==player->PhysicsSystemId &&
                        (v(solar->WorldPosition)-v(player->WorldPosition)).length()<1500) nearest=solar;
                }
            }
        }
        if (!nearest || !nearest->BodyPtr || !(nearest->get_hit_pts()>0)) {
            if (nearest) SolarAnimation::ReleaseStarter(nearest);
            starter.watch(nullptr);
            contact.reset();
            justMounted.watch(nullptr);
            return;
        }
        guide.station = nearest->Id;
        T hub = corePose(nearest);
        SolarAnimation::StarterConfig config;
        if (!SolarAnimation::GetStarterConfig(nearest->get_archetype(),config)) return;
        guide.scale = config.Scale;
        bool freeMagnet = tractor && !held && player && player->PhysicsSystemId==nearest->PhysicsSystemId;
        T cursor;
        bool visible = freeMagnet && projectBeam(hub,source,magnet,cursor,config.Scale) &&
            clearBeam(player->PhysicsSystemId,player,source,cursor.p);
        if (visible && handle.phase==Switch::Phase::Ready) {
            int face = hub.r.inv(source-hub.p).z>0 ? 1 : -1;
            for (int end : {-1,1}) for (int direction : {-1,1}) {
                Arrow pad{face,end,direction,config.Scale};
                guide.arrows[guide.arrowCount++] = native(pad.pose(hub,0));
            }
        }
        bool fired = handle.step(nearest,hub,visible ? &cursor : nullptr,config.ArrowRadius,dt,guide);
        if (guide.aiming && guide.attached && config.GrabSound)
            pub::Audio::PlaySoundEffect(playerId,config.GrabSound);
        if (fired) {
            contact.reset();
            // A successful fuse supplies its own effect and sound.
            if (config.Fuse[0] && generatorsReady(nearest) &&
                pub::SpaceObj::LightFuse(nearest->Id,config.Fuse,0)==0) return;
            guide.effect = config.Effect;
            guide.flash = native(handle.arrow.face>0 ? hub : hub*halfTurn());
            guide.flash.Translation = native(hub.point({0,0,9.3*config.Scale*handle.arrow.face}));
            if (config.Sound) pub::Audio::PlaySoundEffect(playerId,config.Sound);
            return;
        }
        if (guide.aiming || handle.phase!=Switch::Phase::Ready) {
            if (!starter.get()) starter.watch(nearest);
            contact.reset();
            return;
        }
        starter.watch(nullptr);
        if (justMounted.get()) {
            auto rail = SolarSatellite::socket(transfer.slot);
            if (!freeMagnet || nearest!=justMounted.get() || !rail.locate(nearest) ||
                (rail.seat.p-magnet.p).length()>config.CaptureRadius+2) justMounted.watch(nullptr);
        }
        if (held) {
            auto& p = guide.load;
            bool returning = held==lastBlock.get() && nearest==lastStation.get();
            entrances(nearest,v(pose.Translation),returning ? lastSlot : 3,p,config.ReceiveRadius);
            if (!p.zoneCount) {
                contact.reset();
                return;
            }
            auto& entry=p.zones[0];
            if (contact.update(nearest->Id,entry.slot+1,entry.ready!=0,dt,.25)) {
                TractorMagnet::Stop(*tractor);
                transfer.begin(nearest,entry.slot,held,frame(pose),frame(entry.entry));
                contact.reset();
            }
            return;
        }
        double best = config.CaptureRadius;
        int chosen = -1;
        unsigned podId = 0;
        for (unsigned i=0;i<3;++i) {
            auto rail = SolarSatellite::socket(i);
            if (!rail.locate(nearest)) continue;
            auto* pod = CECargoPod::cast(rail.equipment(nearest));
            if (!pod || !pod->IsConnected() || !isGenerator(pod->Arch) || pod->GetContents()) continue;
            guide.pods[guide.mounted] = native(rail.seat);
            int index = int(guide.mounted++);
            if (chosen<0 && guide.selected==nearest->Id && guide.subTarget==pod->GetID()) guide.focus=index;
            if (!freeMagnet || (nearest==justMounted.get() && i==transfer.slot)) continue;
            double distance = (rail.seat.p-magnet.p).length();
            if (distance>best) continue;
            best = distance;
            chosen = i;
            podId = pod->GetID();
            guide.focus = index;
        }
        if (chosen<0) {
            contact.reset();
            return;
        }
        if (contact.update(nearest->Id,podId+4u,true,dt,.3)) {
            auto rail = SolarSatellite::socket(chosen);
            if (rail.locate(nearest) && grab(nearest,chosen,rail,tractor)) {
                guide.mounted = 0;
                if (auto* cargo=loot(lastBlock)) describeCargo(guide.load,cargo,native(rail.seat));
                if (config.RemoveSound) pub::Audio::PlaySoundEffect(playerId,config.RemoveSound);
            }
            contact.reset();
        }
    }
};
}

extern "C" __declspec(dllexport) void __cdecl SolarSatelliteUpdate(unsigned playerId, unsigned revision,
    unsigned short magnet, float dt, SolarSatellite::Guide* guide) {
    if (!guide || guide->size!=sizeof(*guide) || !SinglePlayer() || !std::isfinite(dt) || dt<=0) return;
    static auto* session = new SolarSatellite::Session;
    if (session->revision != revision) {
        session->transfer.release();
        if (auto* solar=static_cast<CSolar*>(session->starter.get())) SolarAnimation::ReleaseStarter(solar);
        session->starter.watch(nullptr);
        session->justMounted.watch(nullptr);
        session->contact.reset();
        session->lastBlock.watch(nullptr);
        session->lastStation.watch(nullptr);
        session->revision = revision;
    }
    if (!magnet && !guide->selected && !session->starter.get() &&
        !session->transfer.block.get() && !session->lastBlock.get()) return;
    auto* player = playerShip(playerId);
    auto* tractor = player && magnet ? CETractor::cast(player->EquipManager.FindByID(magnet)) : nullptr;
    session->tick(playerId,player,tractor,(std::min)(dt,.2f),*guide);
}

// Retain the old four-argument export for existing clients.
extern "C" __declspec(dllexport) void __cdecl SolarSatelliteTick(unsigned playerId, unsigned revision,
                                                               unsigned short magnet, float dt) {
    SolarSatellite::Guide guide;
    SolarSatelliteUpdate(playerId,revision,magnet,dt,&guide);
}
