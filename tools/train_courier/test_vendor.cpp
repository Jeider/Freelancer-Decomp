#include <fstream>
#include "vendor_fixture.inc"
#include "vendor_runtime.inc"

void reset(Dialog const& tree,unsigned node){
    hasPlayer=hasBase=true;createFails=joinFails=startFails=endConversation=false;
    routeReset();createdKind.clear();routePlayer=0;mission=nullptr;issued.reset();rejectedSave.clear();
    dataAvailable=bridgeAvailable=true;
    controller=creates=picked=messages=0;repError=attitudeError=0;attitude=.9f;
    queriedFaction=0;missingFile.clear();unknownBase.clear();overrides.clear();
    player.ShipObject=nullptr;player.base.BaseId=tree.CourierBase;G_Spoken[1]={tree.Id,node};
}
unsigned choose(Dialog const& tree,unsigned node,int index=0){return RpgDialogChoose(tree.Id,node,index,1);}
void checkCargoTutorial(Dialog const& tree){
    unsigned const resume=CreateID("resume");
    assert(!tree.Nodes.count(CreateID("offer")));
    auto const& accept=tree.Nodes.at(tree.Start).Choices.at(0);
    assert(accept.Ru==L"Хочу получить миссии" && accept.En==L"I'd like to take on a job.");
    unsigned starts=0,questions=0;
    for(auto const& entry:tree.Nodes){
        Node const& node=entry.second;
        assert(!node.Ru.empty() && !node.En.empty());
        reset(tree,node.Id);
        assert(node.Fragments.size()==1 && node.Fragments[0]==RpgDialogFragment(tree.Id,node.Id,-1,1));
        if(node.Escape){
            reset(tree,node.Id);
            assert(RpgDialogEscape(tree.Id,node.Id,1)==resume && !creates);
        }
        for(int i=0;i<int(node.Choices.size());++i){
            Choice const& pick=node.Choices[i];
            assert(!pick.Ru.empty() && !pick.En.empty() && tree.Nodes.count(pick.Goto));
            reset(tree,node.Id);
            assert(pick.Fragments.size()==1 && pick.Fragments[0]==RpgDialogFragment(tree.Id,node.Id,i,1));
            if(pick.Action==3){
                assert((node.Id==tree.Start || node.Id==resume) && i==0 && !pick.FirstWagons);
                assert(pick.Ru==accept.Ru && pick.En==accept.En);
                assert(choose(tree,node.Id)==CreateID("issued") && creates==1);
                ++starts;
                continue;
            }
            assert(pick.Action==0);
            assert(choose(tree,node.Id,i)==pick.Goto && !creates && !controller && !runtime.owner);
            ++questions;
        }
    }
    assert(starts==2);
    reset(tree,tree.Start);
    assert(choose(tree,tree.Start,1)==CreateID("hail"));
    assert(choose(tree,CreateID("hail"),1)==CreateID("pickup"));
    assert(choose(tree,CreateID("pickup"))==CreateID("magnet"));
    assert(choose(tree,CreateID("magnet"))==CreateID("carry"));
    assert(choose(tree,CreateID("carry"))==CreateID("mount"));
    assert(RpgDialogEscape(tree.Id,CreateID("mount"),1)==resume);
    assert(choose(tree,resume,3)==CreateID("farewell") && !creates);
    printf("PASS: cargo tutorial, %u non-issuing choices, Esc and decline\n",questions);
}
void checkBremen(Dialog const& tree){
    unsigned offer=tree.Start,issued=CreateID("issued"),failed=CreateID("failed");
    auto const& choice=tree.Nodes.at(offer).Choices.at(0);
    assert(choice.Action==3 && !choice.FirstWagons);
    assert(tree.SceneGroup=="rm0216");
    checkCargoTutorial(tree);
    reset(tree,tree.Start);
    missingFile="missions/traincourier/catalog.ini";
    assert(RpgDialogBeginSession(tree.Id,1)==offer);
    assert(*RpgDialogFragment(tree.Id,offer,-1,1));
    assert(*RpgDialogFragment(tree.Id,offer,0,1));
    assert(choose(tree,offer)==issued);
    assert(*RpgDialogFragment(tree.Id,issued,-1,1));
    assert(createdKind=="CargoRoute" && creates==1 && controller==777 && messages==1);
    assert(runtime.owner==player.PlayerId && runtime.config.base=="rh_biz_01_base");
    assert(runtime.config.vehicle=="ge_transport_player" && runtime.config.trailer.empty());
    auto const& state=runtime.saved;
    assert(state.route=="rh_bremen_delivery" && state.licensed() && !state.accepted);
    assert(state.capacity==2 && state.boxes.size()==2 && state.reward==10000);
    assert(state.current() && state.current()->terminal=="bismarck");
    assert(state.remaining(CargoRoute::Operation::Pickup)==2);
    assert(runtime.config.port("bismarck")->object=="rh_biz_01_tr_point1");
    assert(runtime.config.port("bremen")->object=="rh_biz_02_tr_point1");
    CargoRoute::Itinerary trip;
    CargoRoute::Packet query;
    query.player=runtime.owner;
    query.buffer=reinterpret_cast<char*>(&trip);
    query.bufferSize=sizeof(trip);
    routeDescribe(query);
    assert(query.routeCount==1 && query.routeSystems[0]==CreateID("rh_biz"));
    assert(trip.count==2 && trip.stops[0].system==trip.stops[1].system);
    assert(trip.stops[0].name==runtime.config.port("bismarck")->name);
    assert(trip.stops[1].name==runtime.config.port("bremen")->name);
    assert(trip.stops[0].position.x==41850 && trip.stops[1].position.z < -37000);
    std::set<std::string> goods;
    for(auto const& box:state.boxes) {
        assert(box.source=="bismarck" && box.destination=="bremen" && box.units==1000);
        assert(box.location==CargoRoute::Location::Pending);
        goods.insert(box.commodity);
    }
    assert(goods.count("comm_basic_water") && goods.count("comm_basic_consumer"));
    assert(choose(tree,offer)==0 && creates==1);
    if(tree.SceneGroup=="rm0216"){
        assert(choose(tree,issued,2)==CreateID("delivery"));
        assert(choose(tree,CreateID("delivery"))==CreateID("disembark"));
        assert(choose(tree,CreateID("disembark"))==CreateID("detach"));
        assert(choose(tree,CreateID("detach"))==CreateID("deliver"));
        assert(choose(tree,CreateID("deliver"))==CreateID("backhaul"));
        assert(creates==1 && state.licensed() && !state.accepted);
    }

    // The wagon catalog is available for all failures below. None may issue a train.
    reset(tree,offer);runtime.owner=1;
    assert(choose(tree,offer)==failed && !creates);
    reset(tree,offer);rejectedSave="bad save";
    assert(choose(tree,offer)==failed && !creates);
    reset(tree,offer);bridgeAvailable=false;
    assert(choose(tree,offer)==failed && !creates);
    reset(tree,offer);dataAvailable=false;
    assert(choose(tree,offer)==failed && !creates);
    dataAvailable=true;G_Spoken[1]={tree.Id,offer};
    assert(choose(tree,offer)==issued && createdKind=="CargoRoute");
    reset(tree,offer);player.base.BaseId=CreateID("different_base");
    assert(choose(tree,offer)==failed && !creates);
    printf("PASS: Bismarck greeting -> CargoRoute -> rh_bremen_delivery, ge_transport_player, water + consumer goods, no train on rejection\n");
}
void checkOwner(char const* base,char const* file){
    unsigned id=RpgDialogLoadFile(file);assert(id);
    Dialog tree=G_Dialogs.at(id);assert(tree.CourierBase==CreateID(base));
    assert(!tree.SceneGroup.empty() && !tree.SessionScript.empty());
    bool const bremen=tree.CourierBase==CreateID("rh_biz_01_base");
    bool const cargo=tree.SceneGroup=="rm0216";
    // Installed DATA can still have the original regional gate before regeneration.
    bool const gated=tree.ReputationFaction!=0;
    if(gated)assert(tree.StrictReputation && tree.MinimumReputation==0);
    else assert(cargo);
    unsigned greeting=tree.Start,offer=cargo?greeting:CreateID("offer"),failed=CreateID("failed"),busy=CreateID("busy"),bad=CreateID("bad_reputation");
    unsigned first=cargo?CreateID("issued"):offer;
    if(gated)assert(tree.Nodes.count(bad) && !tree.Nodes.at(bad).Ru.empty());
    for(unsigned node:{greeting,offer,failed,busy,CreateID("issued")}){
        assert(tree.Nodes.count(node) && !tree.Nodes.at(node).Ru.empty());
    }
    reset(tree,greeting);assert(choose(tree,greeting)==first && creates==(cargo?1u:0u));
    assert(queriedFaction==tree.ReputationFaction);
    for(float rep:{-.9f,0.f,std::numeric_limits<float>::quiet_NaN()}){
        reset(tree,greeting);attitude=rep;
        if(gated)assert(choose(tree,greeting)==bad && creates==0);
        else assert(choose(tree,greeting)==first && creates==1 && !queriedFaction);
    }
    reset(tree,greeting);attitude=.00001f;assert(choose(tree,greeting)==first);
    reset(tree,greeting);controller=123;assert(choose(tree,greeting)==busy && creates==0);
    reset(tree,greeting);repError=-2;assert(choose(tree,greeting)==(gated?failed:first));
    reset(tree,greeting);attitudeError=-2;assert(choose(tree,greeting)==(gated?failed:first));
    reset(tree,greeting);hasPlayer=false;assert(choose(tree,greeting)==failed);
    reset(tree,greeting);hasBase=false;assert(choose(tree,greeting)==failed);
    reset(tree,greeting);player.base.BaseId=0;assert(choose(tree,greeting)==failed);
    std::vector<unsigned> wagons=cargo?std::vector<unsigned>{0}:std::vector<unsigned>{2,5,10,20};
    auto const choiceCount=tree.Nodes.at(offer).Choices.size();
    assert(choiceCount==(cargo?4:wagons.size()));
    for(int i=0;i<int(wagons.size());++i){
        reset(tree,offer);assert(choose(tree,offer,i)==CreateID("issued"));
        assert(createdKind==(cargo?"CargoRoute":"TrainCourier"));
        assert(creates==1 && messages==1 && controller==777 && picked==wagons[i]);
        if(cargo){
            assert(runtime.config.base==base && runtime.saved.licensed() && !runtime.saved.accepted);
            auto const& port=runtime.issuingPoint;
            assert(hasBase && !G_Spoken.empty() && issued->notifications==1 && !issued->NnPath.bActive);
            auto* goal=issued->Objectives.GetFront();
            assert(goal && !goal->bHidden && goal->Ids==CargoRouteIds::LaunchIntoSpace);
            assert(goal->Objective.Type==0x10 && goal->Marker.Data[0]==CreateID(port.system.c_str()));
            assert(!goal->Marker.Data[1] && !memcmp(&goal->Marker.Data[2],port.position.data(),sizeof(Vector)));
            CargoRoute::Packet same;same.player=runtime.owner;
            assert(request(same));
            issued->updateObjective(same);
            assert(issued->notifications==1);
            unsigned event[]={42,2};
            issued->HandleMissionMessage(pub::Controller::EMessage::SpaceEnter,event);
            assert(!issued->spacePaths && issued->Objectives.present);
            hasBase=false;player.ShipObject=&player;event[1]=player.PlayerId;
            issued->HandleMissionMessage(pub::Controller::EMessage::SpaceEnter,event);
            auto const& path=issued->NnPath;
            assert(issued->spacePaths==1 && !issued->Objectives.present);
            assert(!port.object.empty() && issued->objectiveObject==CreateID(port.object.c_str()));
            assert(path.SystemId==CreateID(port.system.c_str()) && path.TargetIds==CargoRouteIds::Objective);
            assert(path.Position.x==port.position[0] && path.Position.y==port.position[1] && path.Position.z==port.position[2]);
            printf("PASS: %s -> launch during bar dialogue -> %s on SpaceEnter\n",base,port.object.c_str());
        }
        assert(G_PendingCourierWagons==0);
        assert(choose(tree,offer,i)==0 && creates==1);
        reset(tree,offer);controller=123;assert(choose(tree,offer,i)==busy && creates==0);
        reset(tree,offer);attitude=-.1f;
        if(gated)assert(choose(tree,offer,i)==bad && creates==0);
        else assert(choose(tree,offer,i)==CreateID("issued") && creates==1);
        reset(tree,offer);createFails=true;assert(choose(tree,offer,i)==failed && messages==0);
        reset(tree,offer);joinFails=true;assert(choose(tree,offer,i)==failed && !messages && !runtime.owner);
        reset(tree,offer);startFails=true;assert(choose(tree,offer,i)==failed && !controller);
        assert(!runtime.owner && !mission && !routePlayer);
        startFails=false;G_Spoken[1]={id,offer};assert(choose(tree,offer,i)==CreateID("issued"));
    }
    reset(tree,offer);G_Spoken.clear();assert(choose(tree,offer)==0 && creates==0);
    reset(tree,offer);G_Spoken[1].DialogId=0;assert(choose(tree,offer)==0 && creates==0);
    reset(tree,offer);assert(choose(tree,offer,-1)==0 && choose(tree,offer,int(choiceCount))==0 && creates==0);
    reset(tree,offer);endConversation=true;assert(choose(tree,offer)==0 && creates==1);
    if(bremen){checkBremen(tree);return;}
    if(cargo){checkCargoTutorial(tree);return;}
    for(auto name:{"missions/traincourier/courier.ini","missions/traincourier/catalog.ini","missions/traincourier/descriptions.ini"}){
        reset(tree,offer);missingFile=name;assert(choose(tree,offer)==failed && creates==0);
    }
    reset(tree,offer);Config c;assert(c.load());
    Point const* berth=boardingPoint(c,tree.CourierBase);assert(berth);
    unknownBase=lower(berth->transfer);assert(choose(tree,offer)==failed && creates==0);
    // A malformed unrelated point currently rejects the whole shared catalog.
    reset(tree,offer);assert(!c.points.empty());unknownBase=lower(c.points.back().base);
    assert(choose(tree,offer)==failed && creates==0);
    reset(tree,offer);overrides["missions/traincourier/courier.ini"]="[CourierRules]\nmax_wagons=1\n";
    assert(choose(tree,offer)==failed && creates==0);
    reset(tree,offer);assert(choose(tree,offer)==CreateID("issued"));
    printf("PASS: %s: bar eligibility, 2/5/10/20, failures/retry, DATA dependencies\n",base);
}
void checkPlannedOwner(char const* base,char const* path){
    std::ifstream input(path,std::ios::binary);
    assert(input);
    overrides["planned"].assign(std::istreambuf_iterator<char>(input),{});
    assert(!input.bad() && !overrides["planned"].empty());
    checkOwner(base,"planned");
}
int main(int argc,char** argv){
    _set_error_mode(_OUT_TO_STDERR);
    _set_abort_behavior(0, _WRITE_ABORT_MSG | _CALL_REPORTFAULT);
    assert(argc==2 || argc==3);dataRoot=argv[1];
    FDUMP=Dump;BeamFixture::DisableMesh();
    assert(Archetype::LoadEquipment((dataRoot+"/EQUIPMENT/comm_equip.ini").c_str(),false,nullptr)>0);
    assert(Archetype::LoadEquipment((dataRoot+"/EQUIPMENT/GENERATED/comm_equip.ini").c_str(),false,nullptr)>0);
    INI_Reader reader;assert(OpenContentDataIni("UNIVERSE/universe.ini",&reader));
    while(reader.read_header()){
        bool base=reader.is_header("Base"),system=reader.is_header("System");
        while(reader.read_value())if(reader.is_value("nickname")){
            if(base)bases.insert(lower(reader.get_value_string()));
            if(system)systems.insert(lower(reader.get_value_string()));
        }
    }
    assert(OpenContentDataIni("InitialWorld.ini",&reader));
    while(reader.read_header())if(reader.is_header("Group"))
        while(reader.read_value())if(reader.is_value("nickname"))factions.insert(lower(reader.get_value_string()));
    assert(!bases.empty() && !systems.empty() && !factions.empty());
    if(argc==3){
        assert(strcmp(argv[2],"--planned-bismarck")==0);
        std::string& dialog=overrides["planned_bismarck"];
        for(int c=getchar();c!=EOF;c=getchar())dialog.push_back(char(c));
        assert(dialog.find("scene_group = rm0216")!=std::string::npos);
        checkOwner("rh_biz_01_base","planned_bismarck");
    }else{
        #include "vendor_owners.inc"
    }
    puts("PASS: production Config::load, boardingPoint, TrainCourierCanStart, dialog parsers, RpgDialogChoose and StartScript; engine/controller simulated");
}
