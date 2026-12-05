// Actual client replica and persistent placement updater, controlled engine I/O.
#include <algorithm>
#include <cassert>
#include <chrono>
#include <cstdio>
#include <map>
#include <set>
#include <unordered_set>
#include <unordered_map>
#include <vector>
#include <cstdlib>
#include <new>
bool CountAllocations=false;
size_t AllocationCount=0;
void* operator new(size_t size){if(CountAllocations)++AllocationCount;if(void* p=std::malloc(size?size:1))return p;throw std::bad_alloc();}
void operator delete(void* p)noexcept{std::free(p);}
void operator delete(void* p,size_t)noexcept{std::free(p);}
#include "procedural_asteroid_client.h"
#include "procedural_asteroid_replica.h"
using DWORD=unsigned long;
class Vector {public: float x=0,y=0,z=0;};
struct Quaternion {float w=1,x=0,y=0,z=0;};using FQuaternion=Quaternion;
struct FMatrix {Quaternion q;};
struct IObjInspect {};
struct FSpaceCamera {};
struct FClientGameobj:IObjInspect {unsigned id=0,drawResult=0xffff0004u;Vector pos;FMatrix matrix;
 unsigned* Slot188(unsigned* out,FSpaceCamera*,unsigned,void*,void*){*out=drawResult;return out;}
 unsigned get_id()const{return id;}bool Slot154()const{return false;}
 Vector const& get_position()const{return pos;}FMatrix const& get_orientation()const{return matrix;}};
struct MathEngine {void MatrixToQuaternion(Quaternion& q,FMatrix const& m){q=m.q;}} math;
MathEngine* Acquire3DMathEngine(){return &math;}
float frameDt=1.f/60;double GetClientFrameTimeRaw(){return frameDt;}
unsigned CreateID(char const* s){
 if(!strcmp(s,"om15"))return 15;if(!strcmp(s,"ku_tgk"))return 16;
 unsigned index=0;if(sscanf(s,"Zone_ku_tgk_ast%u_asteroids",&index)==1&&index>=1&&index<=13)return 100+index;
 if(!strcmp(s,"Zone_om15_ast1_asteroids"))return 25;
 unsigned h=0;while(*s)h=h*31+static_cast<unsigned char>(*s++);return h;
}
DWORD GetTickCount(){return 2000;}
unsigned GetPlayerConnectionId(){return 1;}
struct CHAT_ID {unsigned id;explicit CHAT_ID(unsigned n):id(n){}};
std::vector<ProceduralAsteroids::Packet> requests;
struct IChatServer {void SubmitChat(CHAT_ID,unsigned size,void* data,CHAT_ID,int){
 ProceduralAsteroids::Packet p;assert(ProceduralAsteroids::Decode(data,size,p));requests.push_back(p);}};
IChatServer* G_ChatServer=nullptr;
FClientGameobj* ClientObjDb_FindObject(unsigned,int){return nullptr;}
bool FarRocksProceduralAvailable(){return true;}
#include "client_production.inl"
struct FZItemGameObject {IObjInspect* Object;unsigned LodWord=0;void Draw(FSpaceCamera*);};
#include "native_submit.inl"
using Buffer=std::vector<unsigned char>;
struct FMeshInstance {float CentreRadius[4]={},Rotation[4]={};unsigned Colour=0;};
struct Mesh {float SourceRadius=40;bool Upright=false;std::vector<FMeshInstance> Instances;std::vector<unsigned> RockIndices;
 std::vector<FMeshInstance> DrawInstances;
 std::vector<size_t> DrawIndices,DrawSlots,DirtySlots,DirtyDraws;
 size_t PlacementCapacity=0;Buffer* Placement=nullptr;};
struct FFarField {unsigned ZoneId=0,LocalRevision=0,RockCount=0;int LocalCell[3]={},TexCount=3;
 unsigned LocalMeshRevision=0,LocalCellRevision=0;
 bool bLocalCellValid=false,bFailed=false;double Anchor[3]={};float MaxRockRadius=40;
 struct LocalSlot {int model;size_t index;float position[3];unsigned revision=0;};
 std::unordered_map<ProceduralAsteroids::Key,LocalSlot> LocalSlots;Mesh Meshes[4];
 std::vector<ProceduralAsteroids::Key> ChangedKeys;
 std::vector<ProceduralAsteroids::Rock> ExtraRocks;
 struct Class {unsigned count;float radius;};std::vector<Class> Classes;};
int zoneChecks=0,fullBuilds=0;bool exclusion=false;
struct ZoneStub {unsigned id=25;unsigned GetId()const{return id;}float GetImmersion(Vector const&){++zoneChecks;return 1;}} zoneStub;
struct FCliAsteroid {ZoneStub* Zone=&zoneStub;};
void ZoneRadii(ZoneStub*,float* p){p[0]=p[1]=p[2]=50000;}
void ZoneAxis(ZoneStub*,int k,double* p){for(int i=0;i<3;++i)p[i]=i==k?1:0;}
double Clamp01(double v){return std::clamp(v,0.,1.);}
bool CliAsteroidExcludesLocalMesh(FCliAsteroid const*,Vector const&,float){return exclusion;}
int mediumQueries=0;
namespace NebulaVolume {bool DynamicAsteroidOpaqueAt(float const* p){++mediumQueries;return p[0]<0;}}
struct RuntimeHitchScope {RuntimeHitchScope(char const*,char const* s){if(!strcmp(s,"procedural asteroid cell build"))++fullBuilds;}};
constexpr int GR_OK=0;
struct Pipeline {int creates=0,updates=0;size_t bytes=0;bool failCreate=false,failUpdate=false;
 int CreateExVertexBuffer(unsigned n,void const* p,Buffer** b){++creates;if(failCreate)return 1;*b=new Buffer(n);memcpy((*b)->data(),p,n);return 0;}
 int UpdateExVertexBuffer(Buffer* b,unsigned offset,unsigned n,void const* p){++updates;if(failUpdate)return 1;bytes+=n;assert(offset+n<=b->size());memcpy(b->data()+offset,p,n);return 0;}
 void DestroyExVertexBuffer(Buffer* b){delete b;}} pipeline;
namespace RenderEx {Pipeline* GetPipelineEx(){return &pipeline;}}
#include "procedural_asteroid_mesh.inl"
#include "asteroid_multifield_client.inl"
size_t CheckPlacements(FFarField const& cache){
 size_t count=0;
 for(auto const& m:cache.Meshes){
  assert(m.DrawInstances.size()==m.DrawSlots.size());count+=m.DrawInstances.size();
  for(size_t slot=0;slot<m.Instances.size();++slot){size_t draw=m.DrawIndices[slot];
   assert((draw!=SIZE_MAX)==(m.Instances[slot].CentreRadius[3]>0));
   if(draw!=SIZE_MAX){assert(m.DrawSlots[draw]==slot);assert(!memcmp(&m.Instances[slot],&m.DrawInstances[draw],sizeof(FMeshInstance)));}}
  if(!m.DrawInstances.empty())assert(!memcmp(m.Placement->data(),m.DrawInstances.data(),m.DrawInstances.size()*sizeof(FMeshInstance)));
 }
 return count;
}
void CheckPlacementMutations(){
 FFarField cache;auto& m=cache.Meshes[0];unsigned random=123;
 for(int frame=0;frame<220;++frame){
  size_t old=m.Instances.size();m.Instances.resize(old+7);
  for(size_t i=old;i<m.Instances.size();++i){m.Instances[i].CentreRadius[3]=40;m.DirtySlots.push_back(i);}
  for(int edit=0;edit<71;++edit){random=random*1664525u+1013904223u;size_t i=random%m.Instances.size();
   m.Instances[i].CentreRadius[3]=random&256?40.f:0.f;m.Instances[i].CentreRadius[0]=float(frame);
   m.DirtySlots.push_back(i);if(edit%3==0)m.DirtySlots.push_back(i);}
  assert(UpdateAsteroidPlacements(m,&pipeline,false));CheckPlacements(cache);
 }
 for(size_t i=0;i<m.Instances.size();++i){m.Instances[i].CentreRadius[3]=0;m.DirtySlots.push_back(i);}
 assert(UpdateAsteroidPlacements(m,&pipeline,false));assert(CheckPlacements(cache)==0);
 for(size_t i=0;i<m.Instances.size();++i){m.Instances[i].CentreRadius[3]=40;m.DirtySlots.push_back(i);}
 assert(UpdateAsteroidPlacements(m,&pipeline,false));assert(CheckPlacements(cache)==m.Instances.size());
 auto* original=m.Placement;pipeline.failCreate=true;m.PlacementCapacity=0;m.DirtySlots.push_back(0);
 assert(!UpdateAsteroidPlacements(m,&pipeline,false)&&m.Placement==original);pipeline.failCreate=false;
 m.DirtySlots.push_back(0);assert(UpdateAsteroidPlacements(m,&pipeline,false));CheckPlacements(cache);
 pipeline.failUpdate=true;m.DirtySlots.push_back(0);assert(!UpdateAsteroidPlacements(m,&pipeline,false));pipeline.failUpdate=false;
 delete m.Placement;puts("PASS dense slot churn, duplicate edits, growth, empty/restore, allocation and update failures");
}
void CheckUprightClient(){
 namespace P=ProceduralAsteroids;
 ProceduralAsteroidClientEnter(15);auto& state=Fields[25].State;state.token=1;
 P::Packet packet;auto& h=packet.header;h.kind=P::Begin;h.system=15;h.zone=25;h.seed=802;h.models=3;h.epoch=1;h.token=1;
 auto send=[&](){assert(ProceduralAsteroidClientReceive(P::Channel,P::Bytes(packet),&packet));};
 send();h.kind=P::End;send();
 FCliAsteroid field;FFarField cache;cache.Meshes[1].Upright=true;double eye[3]={};
 assert(UpdateLocalMeshes(&field,cache,eye));unsigned counts[3]={};P::Key picked=0;
 for(auto const& entry:cache.LocalSlots){auto const& slot=entry.second;
  auto seed=P::Generate(entry.first,h.seed,3);auto const& instance=cache.Meshes[slot.model].Instances[slot.index];
  assert(!memcmp(seed.position,slot.position,12));++counts[slot.model];
  if(slot.model==1){picked=entry.first;P::Upright(seed.rotation);assert(instance.Rotation[0]==0&&instance.Rotation[2]==0);}
  assert(!memcmp(seed.rotation,instance.Rotation,16));
 }
 assert(counts[0]>100&&counts[1]>100&&counts[2]>100);
 // Physical contact can tilt an upright rock. Both patch and full rebuild
 // must keep its authoritative pose, not force it back to the recipe's yaw.
 h.kind=P::Delta;h.count=1;++h.revision;auto& e=packet.entries[0];e.key=picked;
 auto seed=P::Generate(picked,h.seed,3);memcpy(e.position,seed.position,12);memcpy(e.rotation,seed.rotation,16);
 e.spin[0]=e.spin[1]=e.spin[2]=0;e.stamp=float(Fields[25].Clock);send();
 for(bool full:{false,true}){cache.bLocalCellValid=!full;assert(UpdateLocalMeshes(&field,cache,eye));
  auto slot=cache.LocalSlots.at(picked);auto const& instance=cache.Meshes[slot.model].Instances[slot.index];
  assert(!memcmp(instance.Rotation,e.rotation,16));
 }
 for(auto& mesh:cache.Meshes)delete mesh.Placement;
 ProceduralAsteroidClientEnter(0);pipeline={};fullBuilds=0;
 puts("PASS upright client: per-model yaw, unchanged seeds, collision tilt survives updates and cell rebuild");
}
int main(){
 CheckUprightClient();
 namespace P=ProceduralAsteroids;
 ProceduralAsteroidClientEnter(15);auto& State=Fields[25].State;auto& Clock=Fields[25].Clock;State.token=1;
 P::Packet packet;auto& h=packet.header;h.kind=P::Begin;h.system=15;h.zone=25;h.seed=802;h.models=3;h.epoch=1;h.token=1;
 auto send=[&](){assert(ProceduralAsteroidClientReceive(P::Channel,P::Bytes(packet),&packet));};
 send();h.kind=P::End;send();assert(State.ready);
 FCliAsteroid field;FFarField cache;double eye[3]={0,0,0};
 assert(UpdateLocalMeshes(&field,cache,eye));assert(cache.RockCount>7500&&pipeline.creates==3&&fullBuilds==1);
 for(auto const& entry:cache.LocalSlots){auto const& s=entry.second;auto const& r=cache.Meshes[s.model].Instances[s.index];
  assert((r.Colour>>24)==(s.position[0]<0?255u:0u));}
 int initialMediumQueries=mediumQueries;
 auto resident=cache.RockCount;int z=zoneChecks,uploads=pipeline.updates;
 auto start=std::chrono::steady_clock::now();
 for(int i=0;i<600;++i){ProceduralAsteroidClientTick(15);assert(UpdateLocalMeshes(&field,cache,eye));}
 double idle=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count()/600;
 assert(fullBuilds==1&&zoneChecks==z&&pipeline.updates==uploads&&pipeline.creates==3);
 assert(mediumQueries==initialMediumQueries);
 // The server can refuse a collider because a ship or displaced asteroid
 // occupies its seed. That key must leave both the CPU and GPU draw lists.
 auto blockedKey=cache.LocalSlots.begin()->first;auto blockedSlot=cache.LocalSlots.at(blockedKey);
 auto blockedRock=P::Generate(blockedKey,h.seed,3);
 h.kind=P::Delta;h.count=1;++h.revision;packet.entries[0]=P::Entry{};
 auto& blocked=packet.entries[0];blocked.key=blockedKey;blocked.flags=P::Blocked;
 memcpy(blocked.position,blockedRock.position,12);memcpy(blocked.rotation,blockedRock.rotation,16);send();
 ProceduralAsteroidClientTick(15);assert(UpdateLocalMeshes(&field,cache,eye));
 assert(cache.Meshes[blockedSlot.model].Instances[blockedSlot.index].CentreRadius[3]==0);
 assert(cache.Meshes[blockedSlot.model].DrawIndices[blockedSlot.index]==SIZE_MAX);CheckPlacements(cache);
 auto resolved=blockedRock;assert(!ProceduralAsteroidClientResolve(25,resolved));
 std::vector<P::Rock> extra;ProceduralAsteroidClientExtras(25,extra);assert(extra.empty());
 // Rebuilding the cell must not resurrect the recipe entry either.
 cache.bLocalCellValid=false;assert(UpdateLocalMeshes(&field,cache,eye));
 assert(cache.LocalSlots.find(blockedKey)==cache.LocalSlots.end());
 blocked.flags=0;++h.revision;send();assert(UpdateLocalMeshes(&field,cache,eye));
 auto restored=cache.LocalSlots.at(blockedKey);
 assert(cache.Meshes[restored.model].Instances[restored.index].CentreRadius[3]>0);CheckPlacements(cache);
 puts("PASS blocked client: hidden CPU/GPU placement, absent after full rebuild, restored after authoritative clearance");
 int built=fullBuilds;
 std::vector<FClientGameobj> bodies(700);unsigned i=0;
 h.kind=P::Delta;h.count=1;
 for(auto const& item:cache.LocalSlots){if(i==bodies.size())break;
  auto rock=P::Generate(item.first,h.seed,3);auto& b=bodies[i];b.id=++i;
  memcpy(&b.pos.x,rock.position,12);b.matrix.q={rock.rotation[3],rock.rotation[0],rock.rotation[1],rock.rotation[2]};
  ProceduralAsteroidClientObserve(&b);auto& e=packet.entries[0];e=P::Entry{};e.key=rock.key;e.object=b.id;e.flags=P::Active;
  memcpy(e.position,rock.position,12);memcpy(e.rotation,rock.rotation,16);++h.revision;h.clock=float(Clock);send();
 }
 ProceduralAsteroidClientTick(15);assert(UpdateLocalMeshes(&field,cache,eye));
 z=zoneChecks;uploads=pipeline.updates;size_t uploadBytes=pipeline.bytes;AllocationCount=0;CountAllocations=true;
 start=std::chrono::steady_clock::now();
 for(int frame=0;frame<300;++frame){
  for(auto& b:bodies){auto& q=b.matrix.q;float r[4]={q.x,q.y,q.z,q.w};P::Spin(r,frameDt);q={r[3],r[0],r[1],r[2]};}
  ProceduralAsteroidClientTick(15);assert(UpdateLocalMeshes(&field,cache,eye));
 }
 double moving=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count()/300;
 CountAllocations=false;size_t movingAllocations=AllocationCount;
 assert(movingAllocations==0);CheckPlacements(cache);
 printf("MEASURE rotating proxies: %.4f ms, %.1f allocations, %.1f uploaded bytes, %.1f updates per frame\n",moving,
        double(movingAllocations)/300,double(pipeline.bytes-uploadBytes)/300,double(pipeline.updates-uploads)/300);
 assert(fullBuilds==built&&zoneChecks==z&&pipeline.creates==3&&pipeline.updates-uploads>=900);
 // Two changed poses at separated positions in one model's placement stream.
 unsigned first=0,last=0;size_t lo=SIZE_MAX,hi=0;
 for(unsigned j=0;j<bodies.size();++j){auto s=cache.LocalSlots.at(Objects.at(bodies[j].id).key);if(s.model!=0)continue;
  if(s.index<lo){lo=s.index;first=j;}if(s.index>=hi){hi=s.index;last=j;}}
 assert(lo<hi);uploadBytes=pipeline.bytes;uploads=pipeline.updates;
 bodies[first].matrix.q.x+=.01f;bodies[last].matrix.q.x+=.01f;
 ProceduralAsteroidClientTick(15);assert(UpdateLocalMeshes(&field,cache,eye));
 printf("MEASURE sparse poses: %zu uploaded bytes, %d updates; changed slots %zu and %zu\n",pipeline.bytes-uploadBytes,pipeline.updates-uploads,lo,hi);
 assert(pipeline.bytes-uploadBytes==2*sizeof(FMeshInstance)&&pipeline.updates-uploads==2);CheckPlacements(cache);
 // A real pushed body moves the same visual slot, and updates spatial index once.
 auto& body=bodies[0];auto key=Objects.at(body.id).key;auto slot=cache.LocalSlots.at(key);
 assert(ProceduralAsteroidClientSpatialUpdate(&body,body.pos,40));
 assert(!ProceduralAsteroidClientSpatialUpdate(&body,body.pos,40));body.pos.x+=100;
 assert(ProceduralAsteroidClientSpatialUpdate(&body,body.pos,40));
 ProceduralAsteroidClientTick(15);assert(UpdateLocalMeshes(&field,cache,eye));
 auto& instance=cache.Meshes[slot.model].Instances[slot.index];assert(instance.CentreRadius[0]==body.pos.x);
 assert((instance.Colour>>24)==(body.pos.x<0?255u:0u));
 // Actual native queue callback takes over only after a successful mesh submit.
 assert(ProceduralAsteroidClientPhysical(&body)&&!ProceduralAsteroidClientOwns(&body));
 auto frame=[&](bool native,bool duplicate=false){
  ProceduralAsteroidClientBeginVisuals();
  if(native)for(auto& b:bodies){FZItemGameObject node{&b};node.Draw(nullptr);if(duplicate)node.Draw(nullptr);}
  ProceduralAsteroidClientTick(15);assert(UpdateLocalMeshes(&field,cache,eye));
 };
 size_t visible=CheckPlacements(cache);
 frame(true,true);frame(true,true);assert(instance.CentreRadius[3]==0&&ProceduralAsteroidClientNativeVisual(25,key));
 assert(CheckPlacements(cache)==visible-bodies.size());
 auto generation=cache.LocalMeshRevision;uploads=pipeline.updates;z=zoneChecks;
 AllocationCount=0;CountAllocations=true;start=std::chrono::steady_clock::now();
 for(int f=0;f<120;++f){
  if(f==50)body.pos.x+=37;
  for(auto& b:bodies){auto& q=b.matrix.q;float rot[4]={q.x,q.y,q.z,q.w};P::Spin(rot,frameDt);q={rot[3],rot[0],rot[1],rot[2]};}
  frame(true);
 }
 CountAllocations=false;
 assert(AllocationCount==0);
 printf("MEASURE native visible: %.4f ms, %.1f allocations per frame\n",
        std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count()/120,double(AllocationCount)/120);
 assert(pipeline.updates==uploads&&cache.LocalMeshRevision==generation&&zoneChecks==z);
 // Culling/missing model restores even an unmoved proxy. Draw return codes are
 // the real native low/high-word contract, including signed high=-1.
 for(unsigned rejected:{0xffff0000u,0xffff0002u,0x00020004u}){
  body.drawResult=rejected;frame(true);assert(instance.CentreRadius[3]>0&&!ProceduralAsteroidClientNativeVisual(25,key));
  body.drawResult=0xffff0004u;frame(true);assert(instance.CentreRadius[3]==0);
 }
 frame(false);assert(instance.CentreRadius[3]>0&&instance.CentreRadius[0]==body.pos.x);
 assert(CheckPlacements(cache)==visible);
 assert(instance.Rotation[0]==body.matrix.q.x&&instance.Rotation[3]==body.matrix.q.w);
 frame(true);assert(instance.CentreRadius[3]==0);
 // Clock-only deltas do not recreate the recipe or placements.
 h.count=0;++h.revision;h.clock=float(Clock);send();assert(UpdateLocalMeshes(&field,cache,eye));assert(fullBuilds==built);
 // Suspend with arbitrary impact spin; preserve pose, keep rotating, then death removes slot.
 h.count=1;++h.revision;auto& e=packet.entries[0];e=P::Entry{};e.key=key;memcpy(e.position,&body.pos.x,12);
 auto q=body.matrix.q;e.rotation[0]=q.x;e.rotation[1]=q.y;e.rotation[2]=q.z;e.rotation[3]=q.w;
 e.stamp=h.clock;e.spin[0]=.1f;send();
 assert(ProceduralAsteroidClientOwns(&body)&&!ProceduralAsteroidClientPhysical(&body));
 frameDt=0;frame(true);frameDt=1.f/60;assert(instance.CentreRadius[3]>0);
 ProceduralAsteroidClientForget(&body);assert(!ProceduralAsteroidClientOwns(&body));
 auto r=P::Generate(key,h.seed,3);assert(ProceduralAsteroidClientResolve(25,r));assert(!memcmp(r.rotation,e.rotation,16));
 ProceduralAsteroidClientTick(15);assert(ProceduralAsteroidClientResolve(25,r));assert(memcmp(r.rotation,e.rotation,16));
 ++h.revision;e.flags=P::Dead;send();assert(UpdateLocalMeshes(&field,cache,eye));assert(instance.CentreRadius[3]==0);
 eye[0]=1001;assert(UpdateLocalMeshes(&field,cache,eye));assert(fullBuilds==built+1);CheckPlacements(cache);
 // Off-camera fields must not accumulate an unbounded per-frame change queue.
 ProceduralAsteroidClientBeginVisuals();ProceduralAsteroidClientCommitVisuals();
 for(int tick=0;tick<4000;++tick){bodies[1].pos.x+=.01f;ProceduralAsteroidClientTick(15);}
 assert(Fields.at(25).Changes.size()<=State.entries.size()*2);
 assert(UpdateLocalMeshes(&field,cache,eye));CheckPlacements(cache);
 // Compare cell reuse to explicitly discarding the same cache: identical
 // content, with allocations for entering keys rather than every resident.
 std::unordered_map<P::Key,FMeshInstance> reference[2];
 for(int mode=0;mode<2;++mode){size_t allocations=0;double elapsed=0;
  for(int step=0;step<12;++step){eye[0]=step%2?1001:1;
   if(!mode)cache.LocalSlots.clear();AllocationCount=0;CountAllocations=true;
   auto begin=std::chrono::steady_clock::now();assert(UpdateLocalMeshes(&field,cache,eye));
   elapsed+=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-begin).count();
   CountAllocations=false;allocations+=AllocationCount;CheckPlacements(cache);
   auto& expected=reference[step%2];
   if(!mode){expected.clear();for(auto const& item:cache.LocalSlots){auto const& s=item.second;expected[item.first]=cache.Meshes[s.model].Instances[s.index];}}
   else {assert(cache.LocalSlots.size()==expected.size());for(auto const& item:cache.LocalSlots){auto const& s=item.second;
    assert(!memcmp(&expected.at(item.first),&cache.Meshes[s.model].Instances[s.index],sizeof(FMeshInstance)));}}
  }
  printf("MEASURE cell %s: %.4f ms, %.1f allocations per crossing\n",mode?"reuse":"discard",elapsed/12,double(allocations)/12);
 }
 // A failed upload disables the shared renderer so native fallback can recover.
 pipeline.failUpdate=true;bodies[1].pos.x+=1;ProceduralAsteroidClientTick(15);
 assert(!UpdateLocalMeshes(&field,cache,eye)&&cache.bFailed&&!Fields.at(25).Rendering);pipeline.failUpdate=false;
 for(auto& m:cache.Meshes)delete m.Placement;
 printf("PASS actual client/placement code: %u residents; stationary %.4f ms/frame, 700 rotating bodies %.4f ms/frame\n",resident,idle,moving);
 puts("PASS no cell rebuild, allocation or zone checks for rotations; sparse uploads; dense GPU mappings; push/spatial/suspend/spin/death/clock/cell transition");
 puts("PASS native submit takes over; culled native restores proxy; 700 native rotations cause zero proxy uploads/regroups; suspension recovers pose");
 CheckMultipleClientFields();
 CheckPlacementMutations();
}
