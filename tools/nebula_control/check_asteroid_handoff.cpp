// Appended to the production server spawner compiled with engine fixtures.
#include "procedural_asteroid_replica.h"
#include <chrono>
#include <set>

void CheckBadlandsPlacement(){
    // Recorded transition on 3 December: key 1125749582987284 disappears
    // into Blocked next to live body 826/key 1688699536408597, 287 m away.
    PhyArch::Part part{{-10.035f,-151.082f,-31.938f},{53.421f,123.459f,30.842f}};
    Vector proposed{20865.544922f,769.961365f,-34242.054688f};
    Quaternion pose{-.935667515f,0,-.352882832f,0};
    CObject neighbour;neighbour.pos={21135.955078f,762.392334f,-34338.132812f};
    neighbour.bounds=true;neighbour.low=part.ExtentsMin;neighbour.high=part.ExtentsMax;
    auto& zone=Universe::zone;zone.pos=proposed;zone.radius=50000;
    PhySys::overlaps={&neighbour};
    // Previous sphere-only placement refuses this broad-phase candidate.
    assert(!ValidPlacement(zone,{},proposed,156.103f));
    assert(ValidPlacement(zone,{},proposed,156.103f,&part,&pose));
    // Yaw does not make upright, separated pillars overlap.
    for(float yaw:{0.f,.6f,1.3f}){
        Quaternion q{std::cos(yaw*.5f),0,std::sin(yaw*.5f),0};
        Server_QuatToMatrix(neighbour.Orientation,q);
        assert(ValidPlacement(zone,{},proposed,156.103f,&part,&pose));
    }
    neighbour.pos=proposed;
    assert(!ValidPlacement(zone,{},proposed,156.103f,&part,&pose));
    neighbour.pos.x+=100;
    assert(ValidPlacement(zone,{},proposed,156.103f,&part,&pose));
    Quaternion tilted{.70710678f,0,0,.70710678f};Server_QuatToMatrix(neighbour.Orientation,tilted);
    assert(!ValidPlacement(zone,{},proposed,156.103f,&part,&pose));
    neighbour.bounds=false;
    assert(!ValidPlacement(zone,{},proposed,156.103f,&part,&pose));
    neighbour.bounds=true;neighbour.pos.x+=1000;
    CObject touching=neighbour;touching.pos=proposed;
    PhySys::overlaps.assign(32,&neighbour);PhySys::overlaps.push_back(&touching);
    assert(!ValidPlacement(zone,{},proposed,156.103f,&part,&pose));
    PhySys::overlaps.pop_back();assert(ValidPlacement(zone,{},proposed,156.103f,&part,&pose));
    // Exercise archetype-bound lookup and the actual procedural promotion,
    // not only the geometry helper. A previously blocked key can recover.
    neighbour.pos={21135.955078f,762.392334f,-34338.132812f};neighbour.Orientation=Matrix{};
    PhySys::overlaps={&neighbour};Archetype::arch.part=&part;
    zone.system=CreateID("rh_mnh");zone.id=CreateID("Zone_rh_mnh_ast1_asteroids");
    StarSystem system;system.SystemInfo->id=zone.system;Field recipe;recipe.archetype=CreateID("rock");
    assert(Proc::Load(system,zone,{recipe},{},{}));
    auto& field=Proc::Worlds.at(zone.system).at(zone.id);
    assert(field.models[0].collisionPart==&part);
    auto& state=field.states[1125749582987284ull];state.body.pos=proposed;state.body.orientation=pose;state.blocked=true;
    Proc::Update(system,{proposed},.1f);
    assert(state.body.id && !state.blocked && !state.body.dead);
    assert(state.published.flags==ProceduralAsteroids::Active);
    Proc::Unload(system);Proc::Worlds.clear();system.clear();Archetype::arch.part=nullptr;
    PhySys::overlaps.clear();zone.pos={};
    puts("PASS captured Badlands placement: separated pillars survive promotion; real/tilted overlaps, missing SUR and full query buffers stay blocked");
}

void Step(StarSystem& system,std::vector<Vector> const& players,float dt){
    for(auto* obj:system.objects)if(!obj->destroyed){
        auto& b=obj->raw;auto& q=b.Orientation.q;float xyzw[4]={q.x,q.y,q.z,q.w};
        ProceduralAsteroids::Spin(xyzw,&b.spin.x,dt);q={xyzw[3],xyzw[0],xyzw[1],xyzw[2]};
        b.pos.x+=b.velocity.x*dt;b.pos.y+=b.velocity.y*dt;b.pos.z+=b.velocity.z*dt;
    }
    Proc::Update(system,players,dt);
}

#include "asteroid_multifield_server.inl"
void CheckExcludedSeed(){
    using namespace ProceduralAsteroids;
    auto& zone=Universe::zone;zone.system=CreateID("ku_tgk");zone.id=CreateID("Zone_ku_tgk_ast1_asteroids");
    zone.pos={-5000,0,-25000};zone.radius=50000;
    Universe::excluded.pos={-8000,0,-30000};Universe::excluded.radius=3000;
    StarSystem system;system.SystemInfo->id=zone.system;Field recipe;recipe.archetype=CreateID("rock");
    assert(Proc::Load(system,zone,{recipe,recipe,recipe},{&Universe::excluded},{}));
    auto& field=Proc::Worlds.at(zone.system).at(zone.id);field.seed=2389040232u;
    field.models[0].modelRadius=63.304435f;
    // Captured live key/position: client mesh radius 36.40 m, only 37.41 m
    // outside the exclusion. Native placement uses the larger model extent.
    Key key=1407237444730870ull;auto rock=Generate(key,field.seed,3);
    Vector pos{rock.position[0],rock.position[1],rock.position[2]};
    assert(rock.model==0&&std::fabs(pos.x+9878.100586f)<.01f);
    assert(!Universe::excluded.InZone(pos,36.402744f));
    assert(Universe::excluded.InZone(pos,field.models[0].modelRadius));
    std::vector<Vector> players{{-9855.540039f,1660.735596f,-31647.927734f}};
    Step(system,players,.1f);
    auto& blocked=field.states.at(key);
    assert(blocked.blocked&&!blocked.body.id&&!blocked.body.dead);
    assert(Proc::Entry(key,blocked).flags==Blocked);
    Universe::excluded.pos={100000,0,0};Step(system,players,.1f);
    assert(!blocked.blocked&&blocked.body.id&&!blocked.body.dead);
    Proc::Unload(system);Proc::Worlds.clear();system.clear();zone.pos={};
    puts("PASS captured Ku seed: exclusion radius mismatch hides proxy, authoritative clearance creates physical body");
}
void CheckUprightServer(){
 using namespace ProceduralAsteroids;
 // Exercise the actual field parser, then the procedural creation path.
 files.clear();decorationsOnly=0;
 auto& zone=Universe::zone;zone.system=CreateID("ku_tgk");zone.id=CreateID("Zone_ku_tgk_ast1_asteroids");
 zone.pos={};zone.radius=10000;
 StarSystem system;system.SystemInfo->id=zone.system;
 files["system"]={{"Asteroids",{{"file","field"},{"zone","zone"}}}};
 files["field"]={{"ServerDynamicAsteroids",{{"asteroid","rock"},{"count","20"},{"upright","1"}}}};
 LoadServerAsteroidFields(system);
 auto& field=Proc::Worlds.at(zone.system).at(zone.id);assert(field.models[0].settings.upright);
 Step(system,{{0,0,0}},.1f);assert(!field.states.empty());
 for(auto const& item:field.states){auto const& s=item.second;assert(s.body.orientation.x==0&&s.body.orientation.z==0);
  auto rock=Generate(item.first,field.seed,1);Upright(rock.rotation);Spin(rock.rotation,float(field.clock));
  auto const& q=s.body.orientation;float actual[4]={q.x,q.y,q.z,q.w};
  for(int k=0;k<4;++k)assert(std::fabs(actual[k]-rock.rotation[k])<1e-6f);
 }
 for(unsigned i=0;i<1000;++i){auto rock=Generate(Id(int(i),-1,2,i%PerCell),801,3);
  auto original=Proc::Make(rock),upright=Proc::Make(rock,true);
  assert(original.body.orientation.x==rock.rotation[0]&&original.body.orientation.z==rock.rotation[2]);
  Proc::Advance(upright,10000);auto const& q=upright.body.orientation;
  assert(q.x==0&&q.z==0&&std::fabs(q.w*q.w+q.y*q.y-1)<1e-5f);
 }
 auto moved=Proc::Make(Generate(Id(0,0,0,0),801,1),true);
 moved.body.spin={.1f,.2f,.3f};Proc::Advance(moved,2);
 assert(std::fabs(moved.body.orientation.x)+std::fabs(moved.body.orientation.z)>.1f);
 float singular[4]={1,0,0,0};Upright(singular);assert(singular[0]==0&&singular[3]==1);
 Proc::Unload(system);Proc::Worlds.clear();system.clear();files.clear();zone=Universe::IZone{};
 puts("PASS upright server: INI parsing, authoritative spawn, matching client yaw, long spin and physical tilt");
}
void CheckDebrisServer(){
 using namespace ProceduralAsteroids;
 files.clear();decorationsOnly=0;
 auto& zone=Universe::zone;zone.system=CreateID("rh_biz");zone.id=CreateID("zone_rh_biz_deb1_debris");
 zone.pos={};zone.radius=10000;
 StarSystem system;system.SystemInfo->id=zone.system;
 files["system"]={{"Asteroids",{{"file","field"},{"zone","zone"}}}};
 files["field"]={{"FarRocks",{{"type","debris"},{"procedural_debris","1"}}}};
 for(unsigned i=0;i<MaxModels;++i){
  files["field"].push_back({"DynamicAsteroids",{{"asteroid","rock"},{"count","0"},{"decoration_lod","1"}}});
  files["field"].push_back({"ServerDynamicAsteroids",{{"asteroid","rock"},{"count","20"},{"spawn_mode","forward"}}});
 }
 assert(!EnabledField(zone.system,zone.id,CreateID));
 LoadServerAsteroidFields(system);
 auto& field=Proc::Worlds.at(zone.system).at(zone.id);
 assert(field.models.size()==4);
 Step(system,{{0,0,0}},.1f);
 unsigned seen=0;
 for(auto const& item:field.states){
  auto const rock=Generate(item.first,field.seed,4);
  assert(item.second.model==rock.model);
  seen|=1u<<rock.model;
 }
 assert(seen==15);
 UnloadServerAsteroidFields(system);Proc::Worlds.clear();system.clear();
 files["field"].front().values.pop_back();
 LoadServerAsteroidFields(system);
 assert(Proc::Worlds.count(zone.system)==0);
 UnloadServerAsteroidFields(system);system.clear();files.clear();zone=Universe::IZone{};
 puts("PASS debris: four server models match the local recipe, legacy panels stay opt-in");
}
int main(){
    CheckDebrisServer();
    CheckUprightServer();
    LegacyMain();
    using namespace ProceduralAsteroids;
    auto start=std::chrono::steady_clock::now();
    std::map<Key,Rock> a,b;
    float eye[3]={30000,0,20000},next[3]={31000,0,20000};
    Around(eye,View,802,3,[&](Rock const& r){assert(a.emplace(r.key,r).second);});
    Around(next,View,802,3,[&](Rock const& r){b.emplace(r.key,r);});
    double recipeMs=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count();
    unsigned overlap=0;
    for(auto const& it:a){auto found=b.find(it.first);if(found!=b.end()){
        assert(!memcmp(it.second.position,found->second.position,12));
        assert(!memcmp(it.second.rotation,found->second.rotation,16));++overlap;}}
    assert(a.size()>5000&&a.size()<5900&&overlap>4000);
    for(auto const& item:a)for(auto const& other:a)if(item.first<other.first){
        double distance2=0;for(int k=0;k<3;++k){double d=item.second.position[k]-other.second.position[k];distance2+=d*d;}
        assert(distance2>=200.*200.);
    }
    assert(Cell(-.01f)==-1&&Cell(-1000)==-1&&Cell(-1000.1f)==-2);
    auto negative=Generate(Id(-30,-2,-20,5),802,3);assert(negative.position[0]<-29000&&negative.position[0]>=-30000);
    printf("PASS recipe: %zu rocks in 6 km, %u unchanged across 1 km travel; generation %.3f ms\n",a.size(),overlap,
           recipeMs);

    auto& zone=Universe::zone;zone.system=CreateID("om15");zone.id=CreateID("Zone_om15_ast1_asteroids");zone.radius=50000;
    Universe::excluded.pos={1000,0,0};Universe::excluded.radius=400;
    StarSystem system;system.SystemInfo->id=zone.system;Archetype::arch.loaded=true;
    Field recipe;recipe.archetype=CreateID("rock");recipe.seed=801;recipe.count=60;recipe.fromPlayer=true;
    CmnAsteroid::LootableZoneEntry loot;loot.DynamicLootContainerId.Id=11;loot.DynamicLootCommodityId.Id=12;zone.loot=&loot;
    assert(Proc::Load(system,zone,{recipe,recipe,recipe},{&Universe::excluded},{&zone}));
    assert(!Populations.count(&system)); // no legacy random stream in the opted-in field
    auto& f=Proc::Worlds.at(zone.system).at(zone.id);
    std::vector<Vector> players{{0,0,0},{0,0,0}};
    PhySys::blocked=true;Step(system,players,.1f);assert(!f.states.empty());
    for(auto const& item:f.states){
        auto e=Proc::Entry(item.first,item.second);
        assert(item.second.blocked&&!item.second.body.dead&&!e.object&&e.flags==Blocked);
        Packet wire=Proc::Packet(f,Records,7),decoded;wire.header.count=1;wire.entries[0]=e;
        assert(Decode(&wire,Bytes(wire),decoded)&&decoded.entries[0].flags==Blocked);
        wire.entries[0].flags=Blocked|Dead;assert(!Decode(&wire,Bytes(wire),decoded));
        wire.entries[0].flags=Blocked|Active;wire.entries[0].object=1;assert(!Decode(&wire,Bytes(wire),decoded));
    }
    auto blockedRevision=f.revision;Step(system,players,.1f);assert(f.revision==blockedRevision);
    // No player nearby: keep the blocked proxy hidden while the obstruction
    // remains, then restore decoration without allocating a physical object.
    Step(system,{},.1f);assert(f.states.begin()->second.blocked);
    PhySys::blocked=false;Step(system,{},.1f);
    for(auto const& item:f.states){
        assert(!item.second.body.id&&!item.second.body.dead);
        assert(item.second.blocked==Universe::excluded.InZone(item.second.body.pos,50));
    }
    PhySys::blocked=true;Step(system,players,.1f);
    for(auto const& item:f.states)assert(item.second.blocked&&!item.second.body.id);
    PhySys::blocked=false;
    Step(system,players,.1f);
    unsigned createdCount=0;for(auto const& item:f.states)if(item.second.body.id)++createdCount;
    assert(createdCount==32);
    for(int n=0;n<35;++n)Step(system,players,.1f);
    size_t initial=0;for(auto const& item:f.states)if(item.second.body.id)++initial;
    assert(initial>160&&initial<240);
    std::set<unsigned> ids;
    for(auto const& item:f.states){auto const& state=item.second;
        if(state.blocked){assert(!state.body.id&&Universe::excluded.InZone(state.body.pos,50));continue;}
        assert(!state.blocked&&ids.insert(state.body.id).second);assert(length(state.body.pos)<=Activate);
        assert(!Universe::excluded.InZone(state.body.pos,50));
        auto rock=Generate(item.first,f.seed,3);
        assert(!memcmp(rock.position,&state.body.pos.x,12));
        ProceduralAsteroids::Spin(rock.rotation,state.stamp);
        auto const& q=state.body.orientation;
        assert(std::fabs(rock.rotation[0]*q.x+rock.rotation[1]*q.y+rock.rotation[2]*q.z+rock.rotation[3]*q.w)>.99999f);}
    auto* cachedCandidates=f.candidates.data();unsigned lookups=objectLookups;
    auto oldRevision=f.revision;start=std::chrono::steady_clock::now();
    for(int n=0;n<300;++n)Step(system,players,.1f);
    double populationMs=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count()/300;
    assert(objectLookups==lookups&&cachedCandidates==f.candidates.data());
    assert(f.revision-oldRevision<=16); // only two-second clocks, no pose flood for uniform spin
    printf("PASS server steady state: %zu rotating bodies %.4f ms/tick; zero object lookups or candidate rebuilds\n",initial,populationMs);
    puts("PASS blocked placement: explicit hidden records, no repeated deltas, retry after clearance, distant proxy restored without physics");
    Step(system,{{10000,0,0},{0,0,0}},.1f);
    for(auto const& item:f.states)if(length(item.second.body.pos)<=Activate&&!item.second.blocked)assert(item.second.body.id); // other player retains
    auto activeState=std::find_if(f.states.begin(),f.states.end(),[](auto const& item){return item.second.body.id!=0;});
    auto key=activeState->first;auto& damaged=activeState->second;
    auto* body=Server_LookupGameObject(damaged.body.id);body->raw.hp=1234;body->raw.pos.x+=17;
    // Collision impulse must still translate the rock and preserve arbitrary spin.
    body->raw.velocity={10,0,0};body->raw.spin={.1f,.2f,.3f};float px=body->raw.pos.x;
    Step(system,players,.1f);assert(std::fabs(body->raw.pos.x-px-1)<.001f);
    body->raw.velocity={}; // Keep the original pose-retention assertions exact below.
    Vector retained=body->raw.pos;
    auto deadState=std::find_if(std::next(activeState),f.states.end(),[](auto const& item){return item.second.body.id!=0;});
    auto deadKey=deadState->first;auto deadId=f.states.at(deadKey).body.id;
    auto deadPos=f.states.at(deadKey).body.pos;
    OnServerAsteroidKilled(system,deadId,deadPos);assert(f.states.at(deadKey).body.dead&&system.drops.size()==1);
    OnServerAsteroidKilled(system,deadId,deadPos);assert(system.drops.size()==1);
    Server_LookupGameObject(deadId)->destroy(1,0);
    Step(system,{},.1f);assert(damaged.body.id==0&&!damaged.body.dead&&damaged.body.hitPoints==1234);
    assert(!memcmp(&retained,&damaged.body.pos,sizeof(Vector)));
    Proc::Unload(system);system.clear();
    assert(f.owner==nullptr&&f.states.at(deadKey).body.dead);
    assert(Proc::Load(system,zone,{recipe,recipe,recipe},{&Universe::excluded},{&zone}));
    for(int n=0;n<35;++n)Step(system,players,.1f);
    assert(f.states.at(deadKey).body.dead&&!f.states.at(deadKey).body.id);
    assert(damaged.body.id&&Server_LookupGameObject(damaged.body.id)->raw.hp==1234);
    assert(Server_LookupGameObject(damaged.body.id)->raw.spin.x==.1f);
    assert(!memcmp(&retained,&damaged.body.pos,sizeof(Vector)));
    printf("PASS lifecycle: %zu near bodies; shared players, exclusions, bounded spawn, HP/pose restored across unload, one loot roll, death retained\n",initial);

    // Exercise actual server snapshot sender and client transaction decoder.
    Players[1].system_id=zone.system;sent.clear();Packet request;request.header.kind=Request;
    request.header.system=zone.system;request.header.zone=zone.id;request.header.token=7;
    ServerProceduralAsteroidRequest(1,Bytes(request),&request);assert(sent.size()>2);
    Replica replica;replica.token=7;
    for(auto const& wire:sent){Packet p;assert(Decode(wire.data(),unsigned(wire.size()),p));replica.Accept(p);}
    assert(replica.ready&&replica.entries.size()==f.states.size()&&(replica.entries.at(deadKey).flags&Dead));
    auto before=replica.entries.size();auto p=Proc::Packet(f,Begin,7);replica.Accept(p);
    p=Proc::Packet(f,Records,7);p.header.count=1;p.entries[0]=Proc::Entry(key,damaged);replica.Accept(p);
    assert(replica.entries.size()==before);p=Proc::Packet(f,End,7);p.header.epoch++;replica.Accept(p);
    assert(replica.entries.size()==before&&replica.refresh);
    sent.clear();f.subscribers.clear();request.header.token=8;ServerProceduralAsteroidRequest(1,Bytes(request),&request);
    replica.token=8;for(auto const& wire:sent){Packet decoded;assert(Decode(wire.data(),unsigned(wire.size()),decoded));replica.Accept(decoded);}
    sent.clear();OnServerAsteroidKilled(system,damaged.body.id,damaged.body.pos);
    for(auto const& wire:sent){Packet decoded;assert(Decode(wire.data(),unsigned(wire.size()),decoded));replica.Accept(decoded);}
    assert(replica.entries.at(key).flags&Dead);
    p=Proc::Packet(f,Delta,8);p.header.revision+=2;replica.Accept(p);assert(replica.refresh);
    Packet bad=Proc::Packet(f,Delta,8),decoded;bad.header.count=1;bad.entries[0]=Proc::Entry(key,damaged);
    assert(Decode(&bad,Bytes(bad),decoded));bad.entries[0].rotation[0]=NAN;assert(!Decode(&bad,Bytes(bad),decoded));
    bad=Proc::Packet(f,Delta,8);bad.header.count=17;assert(!Decode(&bad,sizeof(bad),decoded));
    assert(!Decode(&request,Bytes(request)-1,decoded));
    sent.clear();request.header.system=123;ServerProceduralAsteroidRequest(1,Bytes(request),&request);assert(sent.empty());
    printf("PASS protocol: authenticated system, bounded packets, snapshot commit, stale epoch/token and gap rejection, authoritative destruction\n");

    // No respawn decisions on the client. Cap exhausted leaves the seed proxies intact.
    std::vector<Vector> crowd;
    for(int x=-1;x<=1;++x)for(int y=-1;y<=1;++y)crowd.push_back({x*9000.f,y*9000.f,0});
    crowd.push_back({0,0,9000});crowd.push_back({0,0,-9000});crowd.push_back({9000,9000,9000});
    for(int n=0;n<110;++n)Step(system,crowd,.1f);
    int count=0;for(auto const& item:f.states)if(item.second.body.id)++count;
    assert(count==Proc::Limit);
    auto oldEpoch=f.epoch;ResetServerProceduralAsteroids();assert(f.states.empty()&&f.epoch!=oldEpoch&&f.owner==&system);
    Step(system,players,.1f);count=0;for(auto const& item:f.states)if(item.second.body.id)++count;assert(count==32);
    Proc::Unload(system);Proc::Worlds.clear();system.clear();
    puts("PASS budget: 2048 maximum physical bodies; save/world reset keeps loaded recipe and removes old state");

    // Parse real-shaped system/cloud INI definitions; switch radii without any
    // camera travel so the cached candidates cannot hide a boundary bug.
    files["system"]={{"Nebula",{{"file","cloud"},{"zone","nebula"}}},
                     {"Nebula",{{"file","missing"},{"zone","nebula"}}}};
    files["cloud"]={{"Exclusion Zones",{{"exclusion","clearing"}}}};
    Universe::nebula.radius=5000;Universe::nebula.pos={};
    Universe::clearing.radius=300;Universe::clearing.pos={10000,0,0};
    assert(Proc::Load(system,zone,{recipe,recipe,recipe},{&Universe::excluded},{&zone}));
    auto& fog=Proc::Worlds.at(zone.system).at(zone.id);assert(fog.nebulae.size()==1);
    assert(Proc::ActivationRadius(fog,{0,0,0})==1000&&Proc::ActivationRadius(fog,{7000,0,0})==2000);
    auto activeCount=[&](){unsigned n=0;for(auto const& item:fog.states)if(item.second.body.id)++n;return n;};
    for(int n=0;n<12;++n)Step(system,{{0,0,0}},.1f);
    unsigned fogCount=activeCount();assert(fogCount>=15&&fogCount<=40);
    for(auto const& item:fog.states)if(item.second.body.id)assert(length(item.second.body.pos)<=1000);
    // A clear pocket restores the larger bubble even though the player did not move.
    Universe::clearing.pos={};assert(Proc::ActivationRadius(fog,{0,0,0})==2000);
    for(int n=0;n<12;++n)Step(system,{{0,0,0}},.1f);
    unsigned clearCount=activeCount();assert(clearCount==initial);
    Universe::clearing.pos={10000,0,0};Step(system,{{0,0,0}},.1f);
    unsigned kept=activeCount();assert(kept<clearCount&&kept>=fogCount);
    for(auto const& item:fog.states)if(item.second.body.id)assert(length(item.second.body.pos)<=1200.01f);
    // Mixed players: an outside observer keeps their own 2 km sphere.
    assert(Proc::NearPlayers({6800,0,0},{{0,0,0},{8500,0,0}},{1000,2000}));
    assert(!Proc::NearPlayers({1300,0,0},{{0,0,0},{8500,0,0}},{1000,2000},true));
    assert(Proc::NearPlayers({1100,0,0},{{0,0,0}},{1000},true));
    printf("PASS adaptive physics: clear %u bodies at 2 km, nebula %u at 1 km; %u retained within 1.2 km after shrink; exclusions/multiple players\n",clearCount,fogCount,kept);
    Proc::Unload(system);Proc::Worlds.clear();system.clear();
    decorationsOnly=1;
    assert(Proc::Load(system,zone,{recipe,recipe,recipe},{&Universe::excluded},{&zone}));
    auto& decor=Proc::Worlds.at(zone.system).at(zone.id);auto allocated=CFLIDMaker::GetInstance()->next;auto priorLookups=objectLookups;
    for(int n=0;n<200;++n)Step(system,{{n*100.f,0,0},{0,n*100.f,0}},.1f);
    assert(decor.decorationsOnly&&decor.states.empty()&&decor.candidates.empty()&&system.objects.empty());
    assert(CFLIDMaker::GetInstance()->next==allocated&&objectLookups==priorLookups&&decor.clock>19);
    sent.clear();request.header.system=zone.system;request.header.token=77;
    ServerProceduralAsteroidRequest(1,Bytes(request),&request);assert(sent.size()==2);
    Replica empty;empty.token=77;
    for(auto const& bytes:sent){Packet wire;assert(Decode(bytes.data(),unsigned(bytes.size()),wire));empty.Accept(wire);}
    assert(empty.ready&&empty.entries.empty()&&empty.recipe.models==3&&empty.recipe.clock>19);
    puts("PASS decorations-only: zero physical bodies/IDs/lookups/candidates; valid empty snapshot supplies mesh recipe and advancing spin clock");
    Proc::Unload(system);Proc::Worlds.clear();system.clear();decorationsOnly=0;
    CheckMultipleServerFields();
    CheckExcludedSeed();
    CheckBadlandsPlacement();
    // Every audited Pythonlancer field reaches the same production lifecycle.
    // Names are real; engine/physics I/O remains controlled by this fixture.
    struct ScopedField {unsigned system,zone;};auto id=CreateID;
    ScopedField const scoped[]={
#include "pythonlancer_asteroid_fields.inl"
    };
    for(auto const& field:scoped){
        zone.system=field.system;zone.id=field.zone;zone.radius=50000;
        system.SystemInfo->id=field.system;files.clear();
        assert(Proc::Load(system,zone,{recipe,recipe,recipe},{},{}));
        for(int tick=0;tick<9;++tick)Step(system,{{0,0,0}},.1f);
        auto const& cache=Proc::Worlds.at(field.system).at(field.zone);
        unsigned bodies=0;for(auto const& item:cache.states)if(item.second.body.id)++bodies;
        assert(bodies>150&&bodies<260);assert(!Populations.count(&system));
        Proc::Unload(system);Proc::Worlds.clear();system.clear();
    }
    assert(!EnabledField(CreateID("tau29"),CreateID("Zone_tau29_astring1_asteroids"),CreateID));
    printf("PASS %zu ordinary field lifecycles: OM15 density/activation, no duplicate legacy stream, planetary ring opt-out\n",sizeof(scoped)/sizeof(scoped[0]));
    return 0;
}
