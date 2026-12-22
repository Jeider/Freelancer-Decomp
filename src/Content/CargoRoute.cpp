#include "ContentInternal.h"
#include "CargoRoute.h"
#include "cargo_route_bridge.h"
#include "cargo_route_ids.h"
#include "cargo_route_dispatch.h"
#include "MissionObject.h"
#include "SpaceSupport.h"
#include "SystemConnections.h"
#include "SystemInfo.h"
#include <algorithm>
#include <cstring>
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
#include "Voices.h"
#include "common_ini.h"
#include "common_archetype.h"
#include "common_misc.h"
#include "common_id.h"
#include "common_server.h"
#include "nomad_config.h"
#include <cstdio>
#include <cstring>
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
float dispatchMessage(unsigned player,unsigned ship,CargoRoute::Dispatcher& dispatcher,
                      CargoRoute::Cue cue,CargoRoute::DispatchInfo const* info=nullptr) {
    using CargoRoute::Cue;
    auto const& line=CargoRoute::RadioTemplates[unsigned(cue)];
    unsigned const variant=dispatcher.variant(cue,GetTickCount());
    bool const destination=cue==Cue::Destination;
    bool const travel=destination || cue==Cue::Collect || cue==Cue::Deliver;
    unsigned hint=0;
    if(cue==Cue::Load && dispatcher.stage==0 && !dispatcher.magnetExplained) {
        hint=CargoRouteIds::MagnetHint;
        dispatcher.magnetExplained=true;
    }
    unsigned name=0,site=0;
    if(travel) {
        name=destination?info->destinationName:info->manifest.items[0].name;
        site=destination?info->destinationVoice:info->voiceName;
    }

    FmtStr lead;
    lead.begin_mad_lib(line.first+variant-1);
    if(travel)lead.append_string(name);
    lead.end_mad_lib();

    FmtStr text;
    if(hint) {
        text.begin_mad_lib(CargoRouteIds::RadioInstruction);
        text.append_fmt_str(lead);
        text.append_string(hint);
        text.end_mad_lib();
    } else text=lead;
    pub::Player::DisplayMissionMessage(player,text,static_cast<MissionMessageType>(2),false);
    if(!ship)return 5.f;

    bool const russian=std::strcmp(NomadLegacyVoice(),"ru")==0;
    unsigned voice=CreateID(russian?"dispatcher01":"atc_leg_m01_new");
    unsigned ids[2]{};
    char code[64];
    sprintf_s(code,"%s_%02u%c",line.code,variant,travel?'+':'-');
    ids[0]=CreateID(code);
    unsigned count=1;
    float duration=FindVoiceLineDuration(&voice,&ids[0]);
    if(!(duration>0))return 5.f;
    if(travel) {
        if(!site) {
            sprintf_s(code,"cr_site_%u-",name);
            site=CreateID(code);
        }
        float seconds=FindVoiceLineDuration(&voice,&site);
        if(!(seconds>0))return 5.f;
        ids[count++]=site;
        duration+=seconds;
    } else if(hint) {
        unsigned extra=CreateID("cr_magnet_hint-");
        float seconds=FindVoiceLineDuration(&voice,&extra);
        if(seconds>0) {
            ids[count++]=extra;
            duration+=seconds;
        }
    }
    Costume costume{};
    costume.PartIds[0]=CreateID("br_brighton_head");
    costume.PartIds[1]=CreateID("rh_male_guard_body");
    costume.PartIds[2]=CreateID("benchmark_male_hand_left");
    costume.PartIds[3]=CreateID("benchmark_male_hand_right");
    // The final flag broadcasts to every ship in the system.
    int result=pub::SpaceObj::SendComm(0,ship,voice,&costume,CargoRouteIds::Dispatcher,ids,count,0,.5f,false);
    return result==0 ? (std::max)(duration+.5f,5.f) : 5.f;
}
class RouteMission final:public FMissionScript {
    unsigned lastStage=unsigned(-1);
    unsigned objectiveObject=0;
    CargoRoute::Dispatcher dispatcher;
    bool ready=false;
    void updateBriefing(CargoRoute::Packet const& p) {
        unsigned title=p.accepted?p.title:CargoRouteIds::Contract;
        unsigned description=p.accepted?p.description:CargoRouteIds::ChooseContract;
        if(Field_0x50.MadLibId==title && Field_0x68.MadLibId==description)return;
        // The native NavMap reads mission_title and mission_offer together
        // with the next set of objectives, including the first accepted offer.
        Field_0x50.begin_mad_lib(title);
        Field_0x50.end_mad_lib();
        Field_0x68.begin_mad_lib(description);
        Field_0x68.end_mad_lib();
        lastStage=unsigned(-1);
    }
    void launchObjective(CargoRoute::Packet const& p) {
        auto* player=GetOrCreatePlayer(PlayerId);
        if(!player)return;
        auto* front=player->Objectives.GetFront();
        if(front && front->Ids==CargoRouteIds::LaunchIntoSpace)return;

        // Same docked notification as a bar mission. Show the terminal on the
        // map now, but let SpaceEnter plan the flight from the actual ship.
        NnPath.Reset();
        objectiveObject=0;
        lastStage=unsigned(-1);
        player->ClearObjectives();
        auto* goal=static_cast<FNNObjectiveNavMarker*>(player->Objectives.Add(2,this));
        if(!goal)return;
        goal->bHidden=0;
        goal->Ids=CargoRouteIds::LaunchIntoSpace;
        goal->Objective.Type=0x10;
        goal->Marker.Data[0]=p.objectiveSystem;
        goal->Marker.Data[1]=0;
        std::memcpy(&goal->Marker.Data[2],&p.objectivePosition,sizeof(Vector));
        RenumberObjectives(PlayerId);
    }
    void updatePath(CargoRoute::Packet const& p) {
        if(!p.objectiveSystem || !PlayerState || (lastStage==p.stage && objectiveObject==p.objective))return;
        ActNnPath path(this);
        path.SystemId=p.objectiveSystem;
        path.Position=p.objectivePosition;
        path.TravelIds=path.TargetIds=CargoRouteIds::Objective;
        if(!path.Execute())return;
        objectiveObject=p.objective;
        lastStage=p.stage;
        if(auto* player=GetOrCreatePlayer(PlayerId))player->ClearObjectives();
    }
    void updateObjective(CargoRoute::Packet const& p) {
        if(!PlayerState || !p.objectiveSystem)return;
        if(PlayerState->ShipObject)updatePath(p);
        else if(!p.accepted && PlayerState->GetBaseRecord())launchObjective(p);
    }
public:
    bool BuildPathObjectives(FSystemInfo* system,std::list<FNnPathLeg>* legs,
                             FMissionObjectiveList* list,int firstIds,int legIds,int targetIds,
                             unsigned target,int firstType,int legType,int targetType,
                             std::list<FMissionObjective*>::iterator const* where) override {
        // Only the destination in its own system belongs to the terminal. The
        // normal path builder resolves the gates and individual lane rings.
        if(objectiveObject && system->SystemId==NnPath.SystemId && list==&NnPath.Objectives) {
            unsigned liveSystem=0;
            if(pub::SpaceObj::GetSystem(objectiveObject,liveSystem)==0 && liveSystem==system->SystemId)
                target=objectiveObject;

            // NNPath ends inside the arrival radius. Hail still needs a selectable
            // destination there, including when a contract starts at this port.
            if(legs->empty()) {
                Vector from;
                PlayerState->GetPosition(&from);
                legs->push_back({1,from,NnPath.Position,0,0});
            }
        }
        return FMissionScript::BuildPathObjectives(system,legs,list,firstIds,legIds,targetIds,
                                                    target,firstType,legType,targetType,where);
    }

    RouteMission(unsigned const* id,FStoryMissionCreateParms const* parms):FMissionScript(id,parms) {
        CargoRoute::Packet p;p.player=PlayerId;p.command=restoring?CargoRoute::Command::Query:CargoRoute::Command::Issue;
        ready=request(p) && p.active;
        if(ready) {routePlayer=PlayerId;mission=this;}
        updateBriefing(p);
        Reward=0;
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
        NnPath.Reset();
        unsigned ship=0;pub::Player::GetShip(PlayerId,ship);
        if(ready && ship)dispatchMessage(PlayerId,ship,dispatcher,CargoRoute::Cue::Failed);
        else notice(PlayerId,CargoRouteIds::Failed);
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
        if(message==M::SpaceEnter && values && values[1]==PlayerId && !NnPath.bActive) {
            // Install the path before OnSpaceEnter sends the player's objectives.
            CargoRoute::Packet p;p.player=PlayerId;
            if(request(p) && !p.outcome)updatePath(p);
        }
        FMissionScript::HandleMissionMessage(message,data);
        if((message!=M::MissionStart && message!=M::Heartbeat) || bPendingDestroy)return;
        CargoRoute::DispatchInfo info;
        CargoRoute::Packet p;p.player=PlayerId;
        p.buffer=reinterpret_cast<char*>(&info);
        p.bufferSize=sizeof(info);
        if(!request(p))return;
        updateBriefing(p);
        if(message==M::MissionStart) {
            if(!p.outcome)updateObjective(p);
            return;
        }
        unsigned ship=0;pub::Player::GetShip(PlayerId,ship);
        if(p.outcome==1) {
            if(!p.paid && pub::Player::AdjustCash(PlayerId,p.reward)!=0)return;
            p.command=CargoRoute::Command::AcknowledgePayment;request(p);
            dispatchMessage(PlayerId,ship,dispatcher,CargoRoute::Cue::Paid);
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
        if(ship) {
            float dt=data?*static_cast<float const*>(data):0.f;
            auto cue=dispatcher.next(p,info,dt);
            if(cue!=CargoRoute::Cue::None)dispatcher.wait=dispatchMessage(PlayerId,ship,dispatcher,cue,&info);
        }
        updateObjective(p);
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
    bool ready=request(p);
    if(!ready && p.bytes>=buffer.size()) {
        buffer.resize(size_t(p.bytes)+1);
        p.buffer=buffer.data();p.bufferSize=unsigned(buffer.size());
        ready=request(p);
    }
    if(ready)std::fwrite(buffer.data(),1,p.bytes,file);
    else FDUMP(0x100001,"CargoRoute: refused invalid snapshot for player=%u",player);
}
void CargoRouteOnPlayerLoad(unsigned player,INI_Reader* reader) {
    if(!reader) {
        if(mission)mission->detach();mission=nullptr;
        CargoRoute::Packet p;p.player=player;p.command=CargoRoute::Command::Reset;request(p);
        routePlayer=0;rejectedSave.clear();return;
    }
    reader->reset();
    std::string contract,fleet,history;
    while(reader->read_header()) {
        bool vehicle=reader->is_header("CargoFleet");
        bool journal=reader->is_header("CargoHistory");
        if(!vehicle && !journal && !reader->is_header("CargoRouteSave"))continue;
        auto& section=journal?history:(vehicle?fleet:contract);
        section+=journal?"[CargoHistory]\n":(vehicle?"[CargoFleet]\n":"[CargoRouteSave]\n");
        while(reader->read_value()) {section+=reader->get_line_ptr();section+='\n';}
    }
    reader->reset();
    std::string text=contract+fleet+history;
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
