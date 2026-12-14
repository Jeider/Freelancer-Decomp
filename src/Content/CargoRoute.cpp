#include "ContentInternal.h"
#include "CargoRoute.h"
#include "cargo_route_bridge.h"
#include "cargo_route_ids.h"
#include "MissionObject.h"
#include "SpaceSupport.h"
#include "SystemConnections.h"
#include "SystemInfo.h"
#include <algorithm>
#include <iterator>

// The board uses the navigator's planner without sending a best-path reply to the HUD.
extern "C" bool __cdecl CargoRoutePreview(unsigned systemId, CargoRoute::Itinerary const* trip,
                                         CargoRoute::MapLine line, void* context)
{
    auto* system = FindSystemInfo(&systemId);
    if (!system || !line || !trip || trip->count > 32)
        return false;

    system->Load(false);
    for (auto const& lane : *system->GetTradeLanes())
        for (size_t i = 1; i < lane.Rings.size(); ++i)
            line(context, lane.Rings[i - 1].Position, lane.Rings[i].Position, false);

    for (unsigned i = 1; i < trip->count; ++i)
    {
        auto const& from = trip->stops[i - 1];
        auto const& to = trip->stops[i];
        Vector start = from.position, end = to.position;
        if (from.system != to.system)
        {
            auto path = GetSystemPath(from.system, to.system, 1);
            auto here = std::find(path.begin(), path.end(), systemId);
            if (here == path.end() || path.size() < 2)
                continue;
            if (here != path.begin())
            {
                unsigned entry = GetNextHopConnectionObject(systemId, *std::prev(here), 1);
                if (!entry || GetConnectionPosition(systemId, entry, &start) != 0)
                    continue;
            }
            if (std::next(here) != path.end())
            {
                unsigned exit = GetNextHopConnectionObject(systemId, *std::next(here), 1);
                if (!exit || GetConnectionPosition(systemId, exit, &end) != 0)
                    continue;
            }
        }
        else if (from.system != systemId)
            continue;
        if (start.x == end.x && start.y == end.y && start.z == end.z)
            continue;

        std::list<FNnPathLeg> legs;
        float const range = 500.f;
        BuildBestPathLegs(0, system, &start, &end, &legs, 0x19, &range, 1);
        // The first ring and transfers between two lanes can be a free-flight gap.
        Vector last = start;
        for (auto const& leg : legs)
        {
            if (last.x != leg.PointA.x || last.y != leg.PointA.y || last.z != leg.PointA.z)
                line(context, last, leg.PointA, true);
            line(context, leg.PointA, leg.PointB, true);
            last = leg.PointB;
        }
    }
    system->Unload();
    return true;
}

#ifdef FREELANCER_RPG_WORLD
#include "MissionScript.h"
#include "MissionAct.h"
#include "ContentPlayerState.h"
#include "BaseDB.h"
#include "FactionProps.h"
#include "common_ini.h"
#include "common_id.h"
#include <windows.h>
#include <vector>

namespace {
unsigned routePlayer=0;
bool restoring=false;
std::string rejectedSave;
class RouteMission;
RouteMission* mission=nullptr;
bool request(CargoRoute::Packet& p) {
    auto module=GetModuleHandleA("Server.dll");
    auto bridge=module?reinterpret_cast<CargoRoute::Bridge>(GetProcAddress(module,CargoRoute::Export)):nullptr;
    return bridge && bridge(&p)!=0;
}
void notice(unsigned player,unsigned ids) {
    FmtStr text;text.begin_mad_lib(ids);text.end_mad_lib();
    pub::Player::DisplayMissionMessage(player,text,static_cast<MissionMessageType>(2),false);
}
class RouteMission final:public FMissionScript {
    unsigned lastStage=unsigned(-1), title=0;
    bool ready=false;
public:
    RouteMission(unsigned const* id,FStoryMissionCreateParms const* parms):FMissionScript(id,parms) {
        CargoRoute::Packet p;p.player=PlayerId;p.command=restoring?CargoRoute::Command::Query:CargoRoute::Command::Issue;
        ready=request(p) && p.active;
        if(ready) {routePlayer=PlayerId;mission=this;}
        title=p.title?p.title:CargoRouteIds::Title;
        Field_0x50.begin_mad_lib(title);Field_0x50.end_mad_lib();Reward=0;
    }
    ~RouteMission() override {
        PlayerState=FindContentPlayerState(PlayerId);
        if(mission==this)mission=nullptr;
    }
    void detach() {
        ready=false;bDestroyed=1;ReleaseRtcScripts();
        while(!Players.empty())RemovePlayer(Players.begin()->second);
        pub::Controller::Destroy(ControllerId);
    }
    void OnMissionFail() override {
        if(bPendingDestroy)return;
        NnPath.Reset();notice(PlayerId,CargoRouteIds::Failed);
        if(auto* player=FindContentPlayerState(PlayerId)) {
            player->SetFlags(0);player->CountRandomMissionFailed(7);
        }
        FMissionObject::OnMissionFail();
    }
    void EndMission() override {
        // The train and persistent receipts survive the offer/controller lifecycle.
        NnPath.Reset();FMissionObject::EndMission();
    }
    void HandleMissionMessage(pub::Controller::EMessage message,void const* data) override {
        using M=pub::Controller::EMessage;
        auto* values=static_cast<unsigned const*>(data);
        if(message==M::PlayerLoad || message==M::PlayerSave)return;
        if(message==M::MissionStart && !ready){OnMissionFail();return;}
        if(!ready || bPendingDestroy)return;
        if(message==M::AbortMission && values && values[0]==PlayerId) {
            CargoRoute::Packet p;p.player=PlayerId;p.command=CargoRoute::Command::Abort;request(p);return;
        }
        unsigned ship=0;pub::Player::GetShip(PlayerId,ship);
        FMissionScript::HandleMissionMessage(message,data);
        if(message!=M::Heartbeat || bPendingDestroy)return;
        CargoRoute::Packet p;p.player=PlayerId;
        if(!request(p))return;
        if(p.title && p.title!=title) {
            title=p.title;
            Field_0x50.begin_mad_lib(title);
            Field_0x50.end_mad_lib();
            lastStage=unsigned(-1);
        }
        if(p.outcome==1) {
            if(!p.paid && pub::Player::AdjustCash(PlayerId,p.reward)!=0)return;
            p.command=CargoRoute::Command::AcknowledgePayment;request(p);
            notice(PlayerId,CargoRouteIds::Complete);
            if(PlayerState)PlayerState->CountRandomMissionCompleted(7);
            FMissionObject::OnMissionSucceed();return;
        }
        if(p.outcome==2 || p.outcome==3) {
            for(unsigned event=0;event<2;++event) {
                unsigned bit=1u<<event;
                if((p.penalties&bit) || (event?!p.locomotiveLost:!p.accepted))continue;
                int reputation=-1;
                // Server resolves the configured nickname to the native faction handle.
                if(p.employer!=~0u && pub::Player::GetRep(PlayerId,reputation)==0) {
                    float rate=GetFactionEventRate(p.employer,event?FactionEventTrainLocomotiveLoss:FactionEventTrainCargoLoss);
                    if(std::isfinite(rate))ApplyFactionReputationChange(reputation,rate,p.employer,true);
                    p.command=CargoRoute::Command::AcknowledgePenalty;p.penalties|=bit;request(p);
                }
            }
            OnMissionFail();return;
        }
        if(p.objectiveSystem && lastStage!=p.stage && ship) {
            ActNnPath path(this);path.SystemId=p.objectiveSystem;path.Position=p.objectivePosition;
            path.TravelIds=path.TargetIds=CargoRouteIds::Objective;
            // Only resource text without location tokens: NNPath must not reveal systems.
            if(path.Execute()) {lastStage=p.stage;GetOrCreatePlayer(PlayerId)->ClearObjectives();}
        }
    }
};
}
IDLL* CreateCargoRoute(char const*,unsigned id,void const* parms) {
    return new RouteMission(&id,static_cast<FStoryMissionCreateParms const*>(parms));
}
CargoRoute::Result CargoRouteOffer(unsigned base) {
    CargoRoute::Packet p;
    p.command=CargoRoute::Command::Available;
    p.base=base;
    if(!request(p) || !rejectedSave.empty())return CargoRoute::Result::Invalid;
    return p.result;
}
void CancelCargoRouteIssue(unsigned player, unsigned controller) {
    // Issue runs in the constructor, before the group joins the new controller.
    if(routePlayer!=player || (mission && mission->ControllerId!=controller))return;
    if(mission && !mission->bPendingDestroy)mission->detach();
    mission=nullptr;
    CargoRoute::Packet p;
    p.player=player;
    p.command=CargoRoute::Command::Reset;
    request(p);
    routePlayer=0;
}
void CargoFleetJump(bool arriving,unsigned const* values) {
    if(!routePlayer || !values)return;
    unsigned ship=0;
    pub::Player::GetShip(routePlayer,ship);
    if(!ship || values[arriving?1:0]!=ship)return;
    CargoRoute::Packet p;
    p.player=routePlayer;
    p.command=arriving?CargoRoute::Command::JumpEnd:CargoRoute::Command::JumpBegin;
    if(arriving) {
        p.system=values[0];
    } else {
        unsigned gate=0;
        if(pub::SpaceObj::GetJumpTarget(values[1],p.system,gate)!=0 || !p.system)return;
    }
    request(p);
}
void CargoRouteUpdate(float dt) {
    if(!routePlayer)return;
    CargoRoute::Packet p;p.player=routePlayer;p.command=CargoRoute::Command::Tick;p.dt=dt;request(p);
}
void CargoRouteOnPlayerSave(unsigned player,FILE* file) {
    if(player!=routePlayer || !file)return;
    if(!rejectedSave.empty()) {std::fwrite(rejectedSave.data(),1,rejectedSave.size(),file);return;}
    std::vector<char> buffer(262144);
    CargoRoute::Packet p;p.player=player;p.command=CargoRoute::Command::Save;
    p.buffer=buffer.data();p.bufferSize=unsigned(buffer.size());
    if(request(p))std::fwrite(buffer.data(),1,p.bytes,file);
    else FDUMP(0x100001,"CargoRoute: refused invalid snapshot for player=%u",player);
}
void CargoRouteOnPlayerLoad(unsigned player,INI_Reader* reader) {
    if(!reader) {
        if(mission)mission->detach();mission=nullptr;
        CargoRoute::Packet p;p.player=player;p.command=CargoRoute::Command::Reset;request(p);
        routePlayer=0;rejectedSave.clear();return;
    }
    reader->reset();
    std::string contract,fleet;
    while(reader->read_header()) {
        bool vehicle=reader->is_header("CargoFleet");
        if(!vehicle && !reader->is_header("CargoRouteSave"))continue;
        auto& section=vehicle?fleet:contract;
        section+=vehicle?"[CargoFleet]\n":"[CargoRouteSave]\n";
        while(reader->read_value()) {section+=reader->get_line_ptr();section+='\n';}
    }
    reader->reset();
    std::string text=contract+fleet;
    if(text.empty())return;
    CargoRoute::Packet p;p.player=player;p.command=CargoRoute::Command::Load;
    p.buffer=&text[0];p.bytes=unsigned(text.size());p.bufferSize=p.bytes;
    if(!request(p)){routePlayer=player;rejectedSave=text;notice(player,CargoRouteIds::RestoreError);return;}
    routePlayer=player;
    if(!p.title) {
        if(!contract.empty())notice(player,CargoRouteIds::RestoreError);
        return;
    }
    if((p.outcome==1 && p.paid) || (p.outcome>=2 && (!p.accepted || (p.penalties&1)) &&
        (!p.locomotiveLost || (p.penalties&2))))return;
    FStoryMissionCreateParms parms;parms.PlayerId=player;parms.StoryEvents=nullptr;
    restoring=true;
    unsigned id=pub::Controller::Create("content.dll","CargoRoute",&parms,pub::Controller::ABOVE_NORMAL);
    restoring=false;if(!id)return;
    auto* state=FindContentPlayerState(player);ID_String noNpc;noNpc.clear();
    unsigned base=state->GetBaseRecord()?state->GetBaseRecord()->BaseId:0;
    state->JoinMissionAsGroup(id,base,&noNpc,false,0);
    pub::Controller::_SendMessage(id,pub::Controller::EMessage::MissionStart,nullptr);
}
#else
IDLL* CreateCargoRoute(char const*,unsigned,void const*) {return nullptr;}
CargoRoute::Result CargoRouteOffer(unsigned) {return CargoRoute::Result::None;}
void CancelCargoRouteIssue(unsigned,unsigned) {}
void CargoFleetJump(bool,unsigned const*) {}
void CargoRouteUpdate(float) {}
void CargoRouteOnPlayerLoad(unsigned,INI_Reader*) {}
void CargoRouteOnPlayerSave(unsigned,FILE*) {}
#endif
