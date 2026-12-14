#include "procedural_asteroid_client.h"
#include "procedural_asteroid_replica.h"
#include "far_rocks.h"
#include "client_gameobj.h"
#include "client_objdb.h"
#include "common_server.h"
#include "common_id.h"
#include "common_csys.h"
#include "login_mgr.h"
#include "player_spawn.h"
#include "globals.h"
#include "x86math.h"
#include <windows.h>
#include <unordered_set>
#include <unordered_map>
#include <algorithm>

namespace {
namespace P=ProceduralAsteroids;
struct ClientField {
    P::Replica State;
    unsigned Revision=0;
    double Clock=0;
    DWORD Sent=0;
    bool Rendering=false;
    std::unordered_map<P::Key,P::Rock> Live;
    std::unordered_set<P::Key> FreeSpin;
    std::vector<P::Key> Changes,NativeVisuals,DrawnVisuals;
};
struct RockRef {unsigned zone;P::Key key;bool poseCurrent=false;};
std::map<unsigned,ClientField> Fields;
unsigned System=0,Serial=0;
std::unordered_map<unsigned,RockRef> Objects;
std::unordered_map<unsigned,FClientGameobj*> Bodies;
struct SpatialState {Vector position;float radius=0;bool valid=false;};
std::unordered_map<unsigned,SpatialState> Spatial;
std::unordered_set<unsigned> Retired;
bool VisualsCommitted=false;
ClientField* Find(unsigned zone) {
    auto it=Fields.find(zone);return it==Fields.end()?nullptr:&it->second;
}
bool RegularSpin(P::Entry const& e){return std::fabs(e.spin[0])<1e-5f&&std::fabs(e.spin[2])<1e-5f&&std::fabs(e.spin[1]-P::SpinRate)<1e-5f;}
void Track(unsigned zone,ClientField& f,P::Key key) {
    auto const& e=f.State.entries.at(key);
    if(e.object){Objects[e.object]={zone,key};Retired.erase(e.object);}
    if(!(e.flags&(P::Dead|P::Active|P::Blocked))&&!RegularSpin(e))f.FreeSpin.insert(key);else f.FreeSpin.erase(key);
    if(!(e.flags&P::Active))f.Live.erase(key);
    f.Changes.push_back(key);
}
void Index(unsigned zone,ClientField& f) {
    std::vector<unsigned> old;
    for(auto it=Objects.begin();it!=Objects.end();) {
        if(it->second.zone==zone){old.push_back(it->first);it=Objects.erase(it);}else ++it;
    }
    f.FreeSpin.clear();f.Live.clear();f.Changes.clear();
    for(auto const& item:f.State.entries){
        Track(zone,f,item.first);
        unsigned id=item.second.object;
        if(id&&!Bodies.count(id)){auto* body=ClientObjDb_FindObject(id,0);if(body)Bodies.emplace(id,body);}
    }
    for(unsigned id:old)if(!Objects.count(id)&&Bodies.count(id))Retired.insert(id);
    ++f.Revision;
}
}
void ProceduralAsteroidClientEnter(unsigned system) {
    System=system;Fields.clear();Objects.clear();Bodies.clear();Retired.clear();Spatial.clear();VisualsCommitted=false;
}
void ProceduralAsteroidClientTick(unsigned system) {
    if(system!=System)ProceduralAsteroidClientEnter(system);
    double dt=GetClientFrameTimeRaw();
    DWORD now=GetTickCount();
    for(auto& item:Fields){auto& f=item.second;
        if(std::isfinite(dt)&&dt>0)f.Clock+=dt;
        if((!f.State.ready||f.State.refresh||f.State.receiving)&&G_ChatServer&&(!f.Sent||now-f.Sent>=2500)){
            P::Packet p;p.header.kind=P::Request;p.header.system=System;p.header.zone=item.first;
            if(!++Serial)++Serial;
            f.State.token=Serial;p.header.token=Serial;f.Sent=now;
            static_cast<IChatServer*>(G_ChatServer)->SubmitChat(CHAT_ID(GetPlayerConnectionId()&0xffffu),P::Bytes(p),&p,CHAT_ID(P::Channel),-1);
        }
        if(dt>0)for(auto key:f.FreeSpin)f.Changes.push_back(key);
    }
    // Object IDs are global, but procedural keys and clocks belong to their field.
    static auto* Math=Acquire3DMathEngine();
    for(auto& item:Objects){
        auto* field=Find(item.second.zone);if(!field)continue;
        auto& f=*field;auto key=item.second.key;
        item.second.poseCurrent=false;
        // Native geometry already owns this frame's visible pose. Resolve reads
        // the current body directly when its proxy is needed again.
        if(std::binary_search(f.NativeVisuals.begin(),f.NativeVisuals.end(),key))continue;
        auto found=Bodies.find(item.first);auto* obj=found==Bodies.end()?nullptr:found->second;
        if(!obj||obj->Slot154()||!Math){if(dt>0)f.Changes.push_back(key);continue;}
        auto previous=f.Live.find(key);
        auto rock=previous==f.Live.end()?P::Generate(key,f.State.recipe.seed,f.State.recipe.models):previous->second;
        auto const& pos=obj->get_position();std::memcpy(rock.position,&pos.x,sizeof(rock.position));
        Quaternion q;Math->MatrixToQuaternion(reinterpret_cast<FQuaternion&>(q),reinterpret_cast<FMatrix const&>(obj->get_orientation()));
        rock.rotation[0]=q.x;rock.rotation[1]=q.y;rock.rotation[2]=q.z;rock.rotation[3]=q.w;
        item.second.poseCurrent=true;
        if(previous==f.Live.end()||std::memcmp(previous->second.position,rock.position,12)||std::memcmp(previous->second.rotation,rock.rotation,16))
            {f.Live[key]=rock;f.Changes.push_back(key);}
    }
    // A subscribed field can remain outside the camera for many frames.
    // Bound its pending queue even while no renderer consumes the changes.
    for(auto& item:Fields){auto& f=item.second;
        if(f.Changes.size()>(std::max)(size_t(1024),f.State.entries.size()*2)){
            std::sort(f.Changes.begin(),f.Changes.end());
            f.Changes.erase(std::unique(f.Changes.begin(),f.Changes.end()),f.Changes.end());
        }
    }
}
bool ProceduralAsteroidClientReceive(unsigned sender,unsigned size,void const* bytes) {
    if(sender!=P::Channel)return false;
    P::Packet p;
    if(!P::Decode(bytes,size,p)||p.header.system!=System)return true;
    auto* field=Find(p.header.zone);if(!field)return true;
    auto& f=*field;
    std::vector<unsigned> old;
    if(p.header.kind==P::Delta)for(unsigned i=0;i<p.header.count;++i){
        auto found=f.State.entries.find(p.entries[i].key);old.push_back(found==f.State.entries.end()?0:found->second.object);
    }
    if(f.State.Accept(p)){
        if(p.header.kind==P::End||std::fabs(f.Clock-p.header.clock)>.1)f.Clock=p.header.clock;
        if(p.header.kind==P::End)Index(p.header.zone,f);
        else for(unsigned i=0;i<p.header.count;++i){
            auto const& e=p.entries[i];
            if(old[i]&&old[i]!=e.object){Objects.erase(old[i]);if(Bodies.count(old[i]))Retired.insert(old[i]);}
            Track(p.header.zone,f,e.key);
        }
    }
    return true;
}
bool ProceduralAsteroidClientRecipe(unsigned zone,unsigned& seed,unsigned& models,unsigned& revision,bool proceduralDebris) {
    if(!proceduralDebris && !P::EnabledField(System,zone,CreateID))return false;
    auto& f=Fields[zone]; // Subscribe only when this near field is in camera range.
    if(!f.State.ready)return false;
    seed=f.State.recipe.seed;models=f.State.recipe.models;revision=f.Revision;return true;
}
bool ProceduralAsteroidClientResolve(unsigned zone,P::Rock& rock) {
    auto* f=Find(zone);if(!f||!f->State.ready)return false;
    auto found=f->State.entries.find(rock.key);
    if(found!=f->State.entries.end()){
        auto const& e=found->second;if(e.flags&(P::Dead|P::Blocked))return false;
        std::memcpy(rock.position,e.position,sizeof(e.position));std::memcpy(rock.rotation,e.rotation,sizeof(e.rotation));
        if(e.flags&P::Active){
            auto live=f->Live.find(rock.key);
            auto reference=Objects.find(e.object);
            if(live!=f->Live.end()&&reference!=Objects.end()&&reference->second.poseCurrent)rock=live->second;
            else {
              auto body=Bodies.find(e.object);static auto* Math=Acquire3DMathEngine();
              if(body!=Bodies.end()&&!body->second->Slot154()&&Math){
                auto const& pos=body->second->get_position();std::memcpy(rock.position,&pos.x,12);
                Quaternion q;Math->MatrixToQuaternion(reinterpret_cast<FQuaternion&>(q),reinterpret_cast<FMatrix const&>(body->second->get_orientation()));
                rock.rotation[0]=q.x;rock.rotation[1]=q.y;rock.rotation[2]=q.z;rock.rotation[3]=q.w;
                f->Live[rock.key]=rock;
                if(reference!=Objects.end())reference->second.poseCurrent=true;
              }else if(live!=f->Live.end())rock=live->second;
              else P::Spin(rock.rotation,e.spin,float(f->Clock)-e.stamp);
            }
            rock.colour&=~255u;return true;
        }
        if(!RegularSpin(e)){
            P::Spin(rock.rotation,e.spin,float(f->Clock)-e.stamp);rock.colour&=~255u;return true;
        }
        P::Spin(rock.rotation,-e.stamp);
    }
    rock.colour|=255u;return true;
}
void ProceduralAsteroidClientExtras(unsigned zone,std::vector<P::Rock>& rocks) {
    rocks.clear();
    auto* f=Find(zone);if(!f||!f->State.ready)return;
    for(auto const& item:f->State.entries)if(!(item.second.flags&(P::Dead|P::Blocked))){
        auto rock=P::Generate(item.first,f->State.recipe.seed,f->State.recipe.models);
        if(ProceduralAsteroidClientResolve(zone,rock))rocks.push_back(rock);
    }
}
void ProceduralAsteroidClientRenderer(unsigned zone,bool available) {
    if(auto* f=Find(zone))f->Rendering=available;
}
float ProceduralAsteroidClientClock(unsigned zone){auto* f=Find(zone);return f?float(f->Clock):0;}
void ProceduralAsteroidClientChanges(unsigned zone,std::vector<P::Key>& keys){
    keys.clear();if(auto* f=Find(zone)){
        auto& pending=f->Changes;
        std::sort(pending.begin(),pending.end());
        pending.erase(std::unique(pending.begin(),pending.end()),pending.end());
        keys.assign(pending.begin(),pending.end());pending.clear();
    }
}
bool ProceduralAsteroidClientOwns(FClientGameobj* object) {
    return object&&Retired.count(object->get_id())!=0;
}
bool ProceduralAsteroidClientPhysical(FClientGameobj* object) {
    return object&&Objects.count(object->get_id())!=0;
}
void ProceduralAsteroidClientBeginVisuals() {
    for(auto& item:Fields)item.second.DrawnVisuals.clear();
    VisualsCommitted=false;
}
void ProceduralAsteroidClientDrawn(FClientGameobj* object) {
    if(!object)return;
    auto found=Objects.find(object->get_id());
    if(found!=Objects.end())if(auto* f=Find(found->second.zone))f->DrawnVisuals.push_back(found->second.key);
}
void ProceduralAsteroidClientCommitVisuals() {
    if(VisualsCommitted)return;
    for(auto& item:Fields){auto& f=item.second;
        // A culled native body keeps its proxy. Never borrow another field's key.
        std::sort(f.DrawnVisuals.begin(),f.DrawnVisuals.end());
        f.DrawnVisuals.erase(std::unique(f.DrawnVisuals.begin(),f.DrawnVisuals.end()),f.DrawnVisuals.end());
        size_t old=0,now=0;
        while(old<f.NativeVisuals.size()||now<f.DrawnVisuals.size()){
            if(now==f.DrawnVisuals.size()||(old<f.NativeVisuals.size()&&f.NativeVisuals[old]<f.DrawnVisuals[now]))
                f.Changes.push_back(f.NativeVisuals[old++]);
            else if(old==f.NativeVisuals.size()||f.DrawnVisuals[now]<f.NativeVisuals[old])
                f.Changes.push_back(f.DrawnVisuals[now++]);
            else {++old;++now;}
        }
        f.NativeVisuals.swap(f.DrawnVisuals);
    }
    VisualsCommitted=true;
}
bool ProceduralAsteroidClientNativeVisual(unsigned zone,P::Key key) {
    auto* f=Find(zone);return f&&std::binary_search(f->NativeVisuals.begin(),f->NativeVisuals.end(),key);
}
void ProceduralAsteroidClientObserve(FClientGameobj* object) {
    if(object&&object->get_id())Bodies[object->get_id()]=object;
}
bool ProceduralAsteroidClientSpatialUpdate(FClientGameobj* object,Vector const& position,float radius){
    auto& last=Spatial[object->get_id()];
    if(last.valid&&last.radius==radius&&!std::memcmp(&last.position.x,&position.x,12))return false;
    last.position=position;last.radius=radius;last.valid=true;return true;
}
void ProceduralAsteroidClientForget(FClientGameobj* object) {
    for(auto it=Bodies.begin();it!=Bodies.end();) {
        if(it->second!=object){++it;continue;}
        Retired.erase(it->first);Spatial.erase(it->first);
        auto key=Objects.find(it->first);if(key!=Objects.end())if(auto* f=Find(key->second.zone)){
            f->Live.erase(key->second.key);f->Changes.push_back(key->second.key);
            f->NativeVisuals.erase(std::remove(f->NativeVisuals.begin(),f->NativeVisuals.end(),key->second.key),f->NativeVisuals.end());
            f->DrawnVisuals.erase(std::remove(f->DrawnVisuals.begin(),f->DrawnVisuals.end(),key->second.key),f->DrawnVisuals.end());
        }
        it=Bodies.erase(it);
    }
}
