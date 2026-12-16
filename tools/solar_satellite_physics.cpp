#define main TrainCheck
#include "train_consist/check.cpp"
#undef main
#include "../src/Server/solar_satellite.h"
#include "common_cobjdb.h"
#include "common_animdb.h"
#include "common_universe.h"
#include "common_ini.h"
#include <fstream>
#include <string>
using namespace SolarSatellite;

struct LoadingSystem : Universe::ISystem {
    TString<64> prefix;
    std::list<Universe::FSystemZone> zones;
    unsigned GetId() const override {return 1;}
    TString<64> const& GetMsgIdPrefix() const override {return prefix;}
    char const* GetNickname() const override {return "loading_test";}
    int GetStridName() const override {return 0;}
    int GetIdsInfo() const override {return 0;}
    char const* GetFile() const override {return "";}
    std::list<Universe::FSystemZone> const* GetZones() const override {return &zones;}
    ISpatialPartition* GetZoneTree() const override {return nullptr;}
    unsigned GetSphereProperties(Geometry::Sphere const*) const override {return 0;}
    unsigned GetNestedProperties(Geometry::Sphere const*) const override {return 0;}
    Universe::IZone const* GetSmallestZoneAt(Vector const*) const override {return nullptr;}
    Universe::IZone const* GetSmallestPhysicalZoneAt(Vector const*) const override {return nullptr;}
    Universe::IZone const* GetSmallestZoneWithPropertiesAt(Vector const*,unsigned) const override {return nullptr;}
    int GetConnectionCount() const override {return 0;}
    bool GetConnection(unsigned,Universe::FSystemConnection*) const override {return false;}
    int GetObjectCount() const override {return 0;}
    bool GetSystemObject(unsigned,Universe::FSystemObject*) const override {return false;}
    Vector const* GetPos() const override {return &Pos;}
    unsigned char GetVisit() const override {return 0;}
    void SetVisit(unsigned char) override {}
    float GetNavMapScale() const override {return 1;}
    unsigned GetSpaceMusic() const override {return 0;}
};
struct LoadingWorld : IObjDB {
    LoadingSystem system;
    IObjRW* GetNext(void*) override {return nullptr;}
    IObjRW* FindById(unsigned const*) override {return nullptr;}
    Universe::ISystem* GetZoneDb() override {return &system;}
};
static LoadingWorld loadingWorld;

static void readSection(Archetype::Root* arch, const char* path, const char* nickname) {
    std::ifstream in(path);
    std::string data((std::istreambuf_iterator<char>(in)),{});
    INI_Reader reader;
    need(reader.open_memory(data.data(),(unsigned)data.size()),"INI");
    bool found=false;
    while (!found && reader.read_header()) {
        while (reader.read_value()) {
            if (reader.is_value("nickname") && !_stricmp(reader.get_value_string(),nickname)) {
                need(arch->read(reader),"nickname");
                found=true;
                break;
            }
        }
    }
    need(found,"named test section");
    while (reader.read_value()) {
        // These are consumed by the client's appearance companion.
        if (reader.is_value("material_library") || reader.is_value("envmap_material") ||
            reader.is_value("LODranges")) continue;
        need(arch->read(reader),"native archetype field");
    }
}

static bool ray(CObject* o,float x,float y,float sign) {
    PhySys::RayHit hits[8];
    return PhySys::FindRayIntersect(o,{x,y,18*sign},{x,y,11.04f*sign},hits,8)>0;
}

int main(int argc,char** argv) {
    setvbuf(stdout,nullptr,_IONBF,0);
    SetUnhandledExceptionFilter(fault);
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
    bool current = argc==5 && !strcmp(argv[4],"--current");
    need((argc==4 || current) && DALib::Startup(nullptr,"check_dacom.ini"),"startup");
    DALib::OpenData(argv[1]);
    PhySys::Startup(1);
    auto* ordinary=new Archetype::Solar;
    auto* ultra=new Archetype::Solar;
    readSection(ordinary,argv[2],"solar_satellite_core");
    readSection(ultra,argv[2],"solar_satellite_core_ultra");
    auto* arch=current ? ultra : ordinary;
    need(isGenerator(arch)==false && arch->ObjectType && arch->HitPts>0,"solar fields");
    auto* solar=static_cast<CSolar*>(CObject::Alloc(CObject::ClassSolar));
    solar->CObject::open(arch);
    solar->Id=81001;
    solar->set_hit_pts(arch->HitPts);
    need(arch->is_loaded() && arch->create_instance(solar)!=-1,"load solar");
    DALib::Engine->UpdateInstance((void*)solar->EngineInstanceId,0,nullptr);
    PhySys::CreateParms p={};
    p.Mass=10000;p.Type=1;p.CollisionGroupId=1;p.bFlag1c=1;p.bEnableCollisions=1;
    p.LinearDamping=1e6f;
    p.AngularDamping[0]=p.AngularDamping[1]=p.AngularDamping[2]=1e6f;
    strcpy_s(p.Name,"81001");
    PhySys::BuildIVP_Real(solar,p);
    auto* key=find(solar->EngineInstanceId,"Key");
    need(isCore(solar) && key && key!=solar && key->BodyPtr,"key has independent IVP");
    SolarAnimation::StarterConfig config;
    need(SolarAnimation::GetStarterConfig(ordinary,config) && config.Effect==CreateID(current ? "li_shield_bang" : "gf_manufacturingplatformwhite") &&
         config.Sound==CreateID("hacking03") && !config.Fuse[0],"ordinary starter settings");
    auto checkSettings = [&]() {
        need(config.GrabSound==CreateID("tractor_loot_grabbed") &&
             config.MountSound==CreateID("ui_equip_mount02") &&
             config.RemoveSound==CreateID("ui_equip_mount03"),"mechanism sounds");
        need(config.Scale==1.5 && config.CaptureRadius==10 && config.ReceiveRadius==20 && config.ArrowRadius==3,"radii");
    };
    checkSettings();
    need(SolarAnimation::GetStarterConfig(ultra,config) && config.Effect==CreateID(current ? "rh_shield_bang" : "gf_manufacturingplatformgreen") &&
         config.Sound==CreateID("hacking00") && !strcmp(config.Fuse,current ? "fuse_solar_gen_done" : "solar_satellite_key"),"ultra starter settings");
    checkSettings();
    std::printf("PASS ordinary and ultra starter settings, fuse=%s\n",config.Fuse);
    using Starter = SolarSatellite::Switch;
    Starter sw;
    T hub, tip;
    int hits=0, grabs=0;
    auto frameStep = [&](T const* beam) {
        SolarSatellite::Guide visual;
        visual.scale = config.Scale;
        if(sw.step(solar,hub,beam,config.ArrowRadius,1.f/60,visual)) ++hits;
        if(visual.aiming && visual.attached) ++grabs;
        AnimDB::Update(1.f/60);
        PhySys::Update(1,1.f/60);
        solar->update_tree();
        return visual;
    };
    auto checkPose = [&](double angle) {
        Transform pose;
        need(CargoLoading::Pose(key,pose),"key pose");
        auto axis=frame(pose).r.axes[0];
        std::printf("theta %g x/y=%g,%g\n",angle,axis.x,axis.y);
        need(std::abs(axis.x-std::cos(angle))<.035 && std::abs(axis.y-std::sin(angle))<.035,"IVP follows shaft");
        for (float face : {1.f,-1.f}) {
            need(ray(key,9*std::cos(angle),9*std::sin(angle),face),"pad on rotated ray");
            need(!ray(key,-9*std::sin(angle),9*std::cos(angle),face),"previous position clear");
        }
    };
    for(int face : {-1,1}) for(int end : {-1,1}) for(int direction : {-1,1}) {
        Arrow pad{face,end,direction,config.Scale};
        tip = {};
        tip.p=pad.centre(hub,0);
        V source = tip.p + V{0,0,20.*face};
        T past = tip, cursor;
        past.p.z = -60.*face;
        need(projectBeam(hub,source,past,cursor,config.Scale) && (cursor.p-tip.p).length()<.001,"near face only");
        need(clearBeam(1,nullptr,source,cursor.p),"line of sight to front pad");
        need(!clearBeam(1,nullptr,source,past.p),"ray blocked behind core");
        need(!projectBeam(hub,{},past,cursor,config.Scale),"no through-body grip");
        past.p.z = (8.99*config.Scale+2.99)*face;
        need(projectBeam(hub,source,past,cursor,config.Scale) && closestArrow(hub,cursor.p,config.ArrowRadius,config.Scale).face==face,
             "nearby glow on visible side");
        past.p.z = (8.99*config.Scale+3.01)*face;
        need(projectBeam(hub,source,past,cursor,config.Scale) && !closestArrow(hub,cursor.p,config.ArrowRadius,config.Scale).face,
             "finite beam stops short");
        auto pick=closestArrow(hub,tip.p,config.ArrowRadius,config.Scale);
        need(pick.face==face && pick.end==end && pick.direction==direction,"specific chevron");
        int before=hits;
        for(int i=0;i<60;++i) frameStep(&tip);
        need(sw.phase==Starter::Phase::Gripped && sw.angle==0 && hits==before,"no automatic turn");
        checkPose(0);
        for(int step=1;step<=90;step++) {
            double theta=step*Starter::Stop/90*(end>0 ? -direction : direction);
            if(end>0) {
                tip.r.axes[0]={std::cos(theta),std::sin(theta),0};
                tip.r.axes[1]={-std::sin(theta),std::cos(theta),0};
            } else tip.p=pad.centre(hub,theta);
            auto display=frameStep(&tip);
            need(display.attached,"wire on grip");
            need((frame(display.arrow).point({0,1.45*config.Scale,0})-pad.centre(hub,theta)).length()<.001,"wire follows arrow");
            if(step==45) {
                for (int j=0;j<4;++j) frameStep(&tip);
                checkPose(theta);
            }
        }
        for(int j=0;j<4;++j) frameStep(&tip);
        checkPose(Starter::Stop*(end>0 ? -direction : direction));
        for(int j=0;j<90;++j) frameStep(&tip);
        need(grabs==before+1 && hits==before+1 && sw.angle==0,"one trip then return");
        checkPose(0);
        frameStep(nullptr);
    }
    puts("PASS front beam from either side, all four arrows, no through-grip, one grab per stroke");
    tip={};
    tip.p=V{5.01,0,8.99}*config.Scale;
    need(closestArrow(hub,tip.p,config.ArrowRadius,config.Scale).face==1,"shared grip between both arrows");
    for(int i=0;i<25;++i) frameStep(&tip);
    tip.p=V{3,4,8.99}*config.Scale;
    frameStep(&tip);
    need(sw.angle>.2,"partial turn");
    for(int j=0;j<60;++j) frameStep(nullptr);
    need(hits==8 && sw.angle==0,"release before stop does not trip");
    checkPose(0);
    puts("PASS key IVP, 8 chevrons, roll / drag +/-90, no idle trip, early release and return");
    auto* gen=new Archetype::CargoPod;
    readSection(gen,argv[3],"solar_satellite_generator");
    need(isGenerator(gen) && gen->Mass==5 && gen->UnitsPerContainer==1,"generator fields");
    need(!generatorsReady(solar),"empty core");
    for(unsigned i=0;i<3;++i) {
        auto slot=SolarSatellite::socket(i);
        need(slot.locate(solar) && std::abs((slot.entry.p-slot.seat.p).length()-18)<1e-4,"travel");
        need(slot.mount(solar,gen,4567,false),"connect");
        need(generatorsReady(solar)==(i==2),"must mount all three generators");
        for(int j=0;j<2;++j) {
            auto* pod=CECargoPod::cast(slot.equipment(solar));
            need(pod && pod->IsConnected() && !pod->GetContents() && pod->GetHitPoints()==4567,"one pod");
            need(pod->GetPhysicsOwner()->BodyPtr && pod->GetPhysicsOwner()->BodyPtr->core==solar->BodyPtr->core,"weld");
            auto pose=frame(*reinterpret_cast<Transform const*>(DALib::Engine->GetInstanceTransform((void*)pod->GetRootIndex())));
            std::printf("%s r=%g, axial=%g\n",slot.name,pose.p.length(),pose.r.axes[2].dot(slot.seat.r.axes[2]));
            need((pose.p-slot.seat.p).length()<.001 && orientationCosine(pose.r,slot.seat.r)>.99999,"seat orientation");
            need(!slot.mount(solar,gen,4567,false),"no double occupancy");
            need(slot.detach(solar,pod),"remove");
            need(!generatorsReady(solar),"detaching disables starter immediately");
            need(slot.mount(solar,gen,4567,false),"re-mount");
            need(generatorsReady(solar)==(i==2),"re-check mounted generators");
        }
    }
    puts("PASS 3 loadout sockets, live IVP welds, 6 detach/remount cycles");

    auto* ship=static_cast<CShip*>(CObject::Alloc(CObject::ClassShip));
    auto* shipArch=new Archetype::Ship;
    shipArch->HitPts=100;
    ship->CObject::open(shipArch);
    ship->ObjectDb=&loadingWorld;
    ship->Id=72000;
    ship->set_hit_pts(100);
    ship->set_power(10000);
    PhySys::CreateParms physics={};
    physics.Mass=200;physics.CollisionGroupId=1;physics.bEnableCollisions=1;
    strcpy_s(physics.Name,"72000");
    PhySys::BuildIVP_Sphere(ship,2,physics);
    Archetype::Tractor beam;
    beam.HitPts=100;
    INI_Reader reader;
    const char cfg[]="[Tractor]\nmagnet_force = 200\nmagnet_power_usage = 2\nmagnet_move_power = 20\nmagnet_turn_power = 0.1\nmagnet_turn_torque = 50000\nmagnet_operating_sound = tractor_operating_low\nmagnet_offset = 0, 0, -80\nmax_length = 1500\n";
    need(reader.open_memory(cfg,sizeof(cfg)-1)&&reader.read_header(),"tractor config");
    while (reader.read_value()) beam.read(reader);
    need(TractorMagnet::GetSettings(beam).operatingSound==CreateID("tractor_operating_low"),"tractor loop");
    CETractor magnet(ship,70,&beam,false);
    magnet.SetHitPoints(100);

    // Sample the real magnet on a rolling ship, including the offset to its tip.
    V goal = Arrow{1,1,1,config.Scale}.centre(hub,0);
    for (int i=0;i<120;++i) {
        double turn = (std::max)(0,i-29)*Starter::Stop/90;
        T shipPose;
        shipPose.r.axes[0] = {std::cos(turn),std::sin(turn),0};
        shipPose.r.axes[1] = {-std::sin(turn),std::cos(turn),0};
        shipPose.p = goal+V{0,0,23};
        auto current = native(shipPose);
        PhySys::BeamR(ship,current.Translation,current.Rotation,false);
        Transform physical;
        need(CargoLoading::Pose(ship,physical),"flight pose");
        tip = frame(physical)*frame(TractorMagnet::GetPoint(magnet,false));
        T cursor;
        V source = frame(physical).point(v(TractorMagnet::GetBeamSource(magnet,false,false)));
        need(projectBeam(hub,source,tip,cursor,config.Scale) && clearBeam(1,ship,source,cursor.p),"actual ray");
        frameStep(&cursor);
    }
    need(hits==9 && sw.phase==Starter::Phase::Stopper,"physical roll trips starter");
    for(int i=0;i<75;i++) frameStep(nullptr);
    checkPose(0);
    puts("PASS physical ship roll with CETractor");
    CargoLoadingTest::Packet load;
    entrances(solar,{},3,load,config.ReceiveRadius);
    need(load.zoneCount==0,"no placement preview when full");
    for(unsigned i=0;i<3;++i) {
        auto slot=SolarSatellite::socket(i);
        need(slot.locate(solar),"seat");
        auto* pod=CECargoPod::cast(slot.equipment(solar));
        auto* cargo=static_cast<CLoot*>(CObject::Alloc(CObject::ClassLoot));
        cargo->open(gen);
        need(gen->create_instance(cargo)!=-1,"independent generator");
        CLoot::CreateParms params;
        params.Id=72001+i;
        params.ObjDb=&loadingWorld;
        params.HitPts=params.ContentsHitPts=pod->GetHitPoints();
        params.ContentsArch=gen;params.Units=1;
        params.Pos=native(slot.seat.p);
        params.Orient=native(slot.seat).Rotation;
        CargoLoading::Prepare(params.Id,gen->Mass);
        cargo->init(params);
        need(CargoLoading::Bind(cargo),"loose registered");
        // Default Matrix construction leaves the coefficients uninitialised.
        Matrix identity(1,0,0,0,1,0,0,0,1);
        auto placeTip = [&](double offset) {
            PhySys::BeamR(ship,native(slot.seat.point({0,0,offset})+V{0,0,80}),identity,false);
            return TractorMagnet::CanGrab(magnet,cargo);
        };
        need(placeTip(19)==TractorMagnet::Result::OutOfRange,"ordinary cargo retains its own radius");
        CargoLoading::RestoreLoose(cargo,arch,nullptr);
        need(placeTip(9.9)==TractorMagnet::Result::Ready,"10m generator radius");
        need(placeTip(10.1)==TractorMagnet::Result::OutOfRange,"beyond 10m");
        need(!slot.take(solar,pod,cargo,magnet) && slot.equipment(solar)==pod,"failed acquisition keeps pod");
        // The lower lip of the hub lies inside the old 30 m pickup sphere.
        // Sample it on the socket side and check that the mounted pod stays put.
        V lip = slot.seat.r.axes[2]*12 + V{0,0,9};
        double gap = (lip-slot.seat.p).length();
        need(gap>20 && gap<30,"hub lip between pickup boundaries");
        PhySys::BeamR(ship,native(lip+V{0,0,80}),identity,false);
        need(!slot.take(solar,pod,cargo,magnet) && slot.equipment(solar)==pod,"no pickup at hub lip");
        need(placeTip(0)==TractorMagnet::Result::Ready,"generator centre");
        need(slot.take(solar,pod,cargo,magnet),"immediate pickup");
        need(!generatorsReady(solar),"loose generator at the seat does not count");
        Transform pose;
        need(!slot.equipment(solar) && TractorMagnet::GetTarget(magnet)==params.Id,"same tick transfer");
        need(!CargoLoading::Installing(cargo) && CargoLoading::Pose(cargo,pose),"physical load");
        need((v(pose.Translation)-slot.seat.p).length()<.001,"no scripted ejection");
        need(!clearedMouth(slot.entry,slot.seat.p,config),"no return during extraction");
        need(!clearedMouth(slot.entry,slot.entry.point({0,0,21.9}),config),"mouth hysteresis");
        need(clearedMouth(slot.entry,slot.entry.point({0,0,22.1}),config),"clear mouth axially");
        need(clearedMouth(slot.entry,slot.entry.point({18.1,0,0}),config),"clear mouth laterally");
        entrances(solar,slot.entry.p,i,load,config.ReceiveRadius);
        need(load.zoneCount==1 && !load.zones[0].ready && !load.zones[0].highlighted,"no self recapture");
        entrances(solar,slot.entry.point({0,0,20.1}),3,load,config.ReceiveRadius);
        need(load.zoneCount==1 && load.zones[0].highlighted && !load.zones[0].ready,"show free mouth");
        entrances(solar,slot.entry.point({15.9,15.9,19.9}),3,load,config.ReceiveRadius);
        need(load.zones[0].ready && load.zones[0].slot==i,"placement within tolerance");
        Dwell dwell;
        for(int j=0;j<14;j++) need(!dwell.update(solar->Id,i+1,true,1./60,.25),"alignment hold");
        need(dwell.update(solar->Id,i+1,true,1./60+.001,.25),"automatic insertion");
        // Move only the ship. The magnet and real IVP contacts must get the
        // generator through the bore without another call to Start().
        for (int tick=0;tick<600;tick++) {
            double offset = clamp((tick-60)*.25,0.,60.);
            if (tick>=360) offset=clamp(60.-(tick-360)*.25,18.,60.);
            placeTip(offset);
            magnet.Update(1.f/60,0);
            PhySys::Update(1,1.f/60);
            need(CargoLoading::Pose(cargo,pose),"physics pickup pose");
            V centre = v(pose.Translation);
            if (tick%60==59 || TractorMagnet::GetTarget(magnet)!=params.Id) std::printf("pull %d r=%.3f target=%u power=%.2f\n",tick,centre.length(),TractorMagnet::GetTarget(magnet),ship->get_power());
            need(TractorMagnet::GetTarget(magnet)==params.Id,"continuous pickup");
            if (tick==59) need((centre-slot.seat.p).length()<1,"no forced movement at rest");
            if (tick==359) need(clearedMouth(slot.entry,centre,config),"player pulled clear of mouth");
        }
        entrances(solar,v(pose.Translation),3,load,config.ReceiveRadius);
        need(load.zones[0].ready,"returned by hand");
        Vector low,high;
        need(cargo->get_surface_extents(low,high),"held bounds");
        for (double gapToBox : {29.9,30.1}) {
            V target=frame(pose).point({0,0,high.z+gapToBox});
            PhySys::BeamR(ship,native(target+V{0,0,80}),identity,false);
            magnet.Update(1.f/60,0);
            need(TractorMagnet::GetTarget(magnet)==(gapToBox<30 ? params.Id : 0),"30m automatic break");
        }
        Transfer motion;
        motion.begin(solar,i,cargo,frame(pose),slot.entry);
        unsigned consumed=0;
        for(int tick=0;tick<80 && !consumed;++tick) {
            consumed=motion.advance(1.f/60);
            need(generatorsReady(solar)==(consumed!=0),"only a committed mount counts");
            PhySys::Update(1,1.f/60);
        }
        need(consumed==params.Id && slot.equipment(solar) && slot.equipment(solar)->GetHitPoints()==4567,"mount commits");
        CargoLoading::Forget(consumed);
        cargo->Release();
        std::printf("PASS %s 36 -> magnet -> 36, health preserved\n",slot.name);
    }
    for (unsigned i=0;i<3;++i) {
        auto rail=SolarSatellite::socket(i);
        need(rail.detach(solar,CECargoPod::cast(rail.equipment(solar))),"remove for sorting test");
    }
    for (unsigned i=0;i<3;++i) {
        auto rail=SolarSatellite::socket(i);
        need(rail.locate(solar),"entry pose");
        entrances(solar,rail.entry.p,3,load,config.ReceiveRadius);
        need(load.zoneCount==3 && load.zones[0].slot==i && load.zones[0].ready && load.zones[0].highlighted,
             "aiming chooses nearest empty socket");
    }
    puts("PASS hub lip excluded, capture 10m, receive 16/16/20m, automatic break 30m");
    puts("PASS mounted / blocked / ready / nearest placement guides");
    for (unsigned mask=0;mask<8;++mask) {
        for (unsigned i=0;i<3;++i) {
            auto rail=SolarSatellite::socket(i);
            auto* pod=CECargoPod::cast(rail.equipment(solar));
            if (mask & (1u<<i)) {
                if (!pod) need(rail.mount(solar,gen,4567,false),"populate socket");
            } else if (pod) need(rail.detach(solar,pod),"clear socket");
        }
        need(generatorsReady(solar)==(mask==7),"only a full core is ready");
        std::printf("PASS socket mask=%u ready=%d\n",mask,generatorsReady(solar));
    }
    for (unsigned i=0;i<3;++i) {
        auto* pod=CECargoPod::cast(SolarSatellite::socket(i).equipment(solar));
        pod->SetHitPoints(0);
        need(!generatorsReady(solar),"zero health generator cannot power starter");
        pod->SetHitPoints(4567);
        need(generatorsReady(solar),"three healthy generators");
    }
    puts("PASS removal, insertion in progress, remount and zero health on each socket");
}
