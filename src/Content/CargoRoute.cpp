#include "ContentInternal.h"
#include "CargoRoute.h"
#include "cargo_route_bridge.h"
#include "cargo_route_ids.h"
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
    unsigned lastStage=unsigned(-1);
    bool ready=false;
public:
    RouteMission(unsigned const* id,FStoryMissionCreateParms const* parms):FMissionScript(id,parms) {
        CargoRoute::Packet p;p.player=PlayerId;p.command=restoring?CargoRoute::Command::Query:CargoRoute::Command::Issue;
        ready=request(p) && p.active;
        if(ready) {routePlayer=PlayerId;mission=this;}
        Field_0x50.begin_mad_lib(CargoRouteIds::Title);Field_0x50.end_mad_lib();Reward=0;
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
        if(message==M::DockComplete && values && values[0]==ship) {
            unsigned system=0,gate=0;
            if(pub::SpaceObj::GetJumpTarget(values[1],system,gate)==0 && system) {
                CargoRoute::Packet p;p.player=PlayerId;p.command=CargoRoute::Command::JumpBegin;p.system=system;
                request(p);
            }
        }
        if(message==M::JumpInComplete && values && values[1]==ship) {
            CargoRoute::Packet p;p.player=PlayerId;p.command=CargoRoute::Command::JumpEnd;request(p);
        }
        FMissionScript::HandleMissionMessage(message,data);
        if(message!=M::Heartbeat || bPendingDestroy)return;
        CargoRoute::Packet p;p.player=PlayerId;
        if(!request(p))return;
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
bool CargoRouteCanStart(unsigned base) {
    if(!rejectedSave.empty())return false;
    CargoRoute::Packet p;p.command=CargoRoute::Command::Available;p.base=base;
    return request(p) && p.result==CargoRoute::Result::Ready;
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
    reader->reset();std::string text;bool found=false;
    while(reader->read_header())if(reader->is_header("CargoRouteSave")) {
        found=true;text+="[CargoRouteSave]\n";
        while(reader->read_value()) {text+=reader->get_line_ptr();text+='\n';}
    }
    reader->reset();if(!found)return;
    CargoRoute::Packet p;p.player=player;p.command=CargoRoute::Command::Load;
    p.buffer=&text[0];p.bytes=unsigned(text.size());p.bufferSize=p.bytes;
    if(!request(p)){routePlayer=player;rejectedSave=text;notice(player,CargoRouteIds::RestoreError);return;}
    routePlayer=player;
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
bool CargoRouteCanStart(unsigned) {return false;}
void CargoRouteUpdate(float) {}
void CargoRouteOnPlayerLoad(unsigned,INI_Reader*) {}
void CargoRouteOnPlayerSave(unsigned,FILE*) {}
#endif
