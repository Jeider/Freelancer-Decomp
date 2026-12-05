#include "vendor_fixture.inc"
#include "vendor_runtime.inc"

void reset(Dialog const& tree,unsigned node){
    hasPlayer=hasBase=true;createFails=joinFails=startFails=endConversation=false;
    routeAvailable=false;
    controller=creates=picked=messages=0;repError=attitudeError=0;attitude=.9f;
    queriedFaction=0;missingFile.clear();unknownBase.clear();overrides.clear();
    player.base.BaseId=tree.CourierBase;G_Spoken[1]={tree.Id,node};
}
unsigned choose(Dialog const& tree,unsigned node,int index=0){return RpgDialogChoose(tree.Id,node,index,1);}
void checkOwner(char const* base,char const* file){
    unsigned id=RpgDialogLoadFile(file);assert(id);
    Dialog tree=G_Dialogs.at(id);assert(tree.CourierBase==CreateID(base));
    assert(tree.ReputationFaction && tree.StrictReputation && tree.MinimumReputation==0);
    assert(!tree.SceneGroup.empty() && !tree.SessionScript.empty());
    unsigned greeting=tree.Start,offer=CreateID("offer"),failed=CreateID("failed"),busy=CreateID("busy"),bad=CreateID("bad_reputation");
    for(unsigned node:{greeting,offer,failed,busy,bad,CreateID("issued")}){
        assert(tree.Nodes.count(node) && !tree.Nodes.at(node).Ru.empty());
    }
    reset(tree,greeting);assert(choose(tree,greeting)==offer && creates==0);
    assert(queriedFaction==tree.ReputationFaction);
    for(float rep:{-.9f,0.f,std::numeric_limits<float>::quiet_NaN()}){
        reset(tree,greeting);attitude=rep;assert(choose(tree,greeting)==bad && creates==0);
    }
    reset(tree,greeting);attitude=.00001f;assert(choose(tree,greeting)==offer);
    reset(tree,greeting);controller=123;assert(choose(tree,greeting)==busy && creates==0);
    reset(tree,greeting);repError=-2;assert(choose(tree,greeting)==failed);
    reset(tree,greeting);attitudeError=-2;assert(choose(tree,greeting)==failed);
    reset(tree,greeting);hasPlayer=false;assert(choose(tree,greeting)==failed);
    reset(tree,greeting);hasBase=false;assert(choose(tree,greeting)==failed);
    reset(tree,greeting);player.base.BaseId=0;assert(choose(tree,greeting)==failed);
    std::vector<unsigned> wagons={2,5,10,20};
    if(tree.CourierBase==CreateID("rh_biz_01_base") && tree.Nodes.at(offer).Choices.size()==1)wagons={4};
    assert(tree.Nodes.at(offer).Choices.size()==wagons.size());
    for(int i=0;i<int(wagons.size());++i){
        reset(tree,offer);assert(choose(tree,offer,i)==CreateID("issued"));
        assert(creates==1 && messages==1 && controller==777 && picked==wagons[i]);
        assert(G_PendingCourierWagons==0);
        assert(choose(tree,offer,i)==0 && creates==1);
        reset(tree,offer);controller=123;assert(choose(tree,offer,i)==busy && creates==0);
        reset(tree,offer);attitude=-.1f;assert(choose(tree,offer,i)==bad && creates==0);
        reset(tree,offer);createFails=true;assert(choose(tree,offer,i)==failed && messages==0);
        reset(tree,offer);joinFails=true;assert(choose(tree,offer,i)==failed);
        reset(tree,offer);startFails=true;assert(choose(tree,offer,i)==failed && !controller);
        startFails=false;G_Spoken[1]={id,offer};assert(choose(tree,offer,i)==CreateID("issued"));
    }
    reset(tree,offer);G_Spoken.clear();assert(choose(tree,offer)==0 && creates==0);
    reset(tree,offer);G_Spoken[1].DialogId=0;assert(choose(tree,offer)==0 && creates==0);
    reset(tree,offer);assert(choose(tree,offer,-1)==0 && choose(tree,offer,int(wagons.size()))==0 && creates==0);
    reset(tree,offer);endConversation=true;assert(choose(tree,offer)==0 && creates==1);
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
    if(tree.CourierBase==CreateID("rh_biz_01_base")) {
        reset(tree,offer);routeAvailable=true;missingFile="missions/traincourier/catalog.ini";
        assert(choose(tree,offer)==CreateID("issued") && creates==1);
    }
    printf("PASS: %s: bar eligibility, 2/5/10/20, failures/retry, DATA dependencies\n",base);
}
int main(int argc,char** argv){
    _set_error_mode(_OUT_TO_STDERR);
    _set_abort_behavior(0, _WRITE_ABORT_MSG | _CALL_REPORTFAULT);
    assert(argc==2);dataRoot=argv[1];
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
    #include "vendor_owners.inc"
    puts("PASS: production Config::load, boardingPoint, TrainCourierCanStart, dialog parsers, RpgDialogChoose and StartScript; engine/controller simulated");
}
