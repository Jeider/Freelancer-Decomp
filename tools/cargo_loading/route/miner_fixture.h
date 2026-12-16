// Only the native equipment boundary is simulated. The route and its save state
// come from the same functions as the server.
using CEqObj=CShip;
namespace Archetype {
struct Equipment {
    virtual ~Equipment()=default;
    unsigned id=CreateID("comm_roid_niobium");
    unsigned get_id() const {return id;}
    unsigned IdsName=0;
    float HitPts=200;
    Equipment* get_pod_appearance();
} ore,consumer,gas,scrap,glass,alloy,cells;
struct CargoPod:Equipment {} shell,consumerShell,gasShell,scrapShell,industrialShell,hightech;
Equipment* Equipment::get_pod_appearance() {
    if(this==&gas)return &gasShell;
    if(this==&scrap || this==&glass)return &scrapShell;
    if(this==&alloy)return &industrialShell;
    if(this==&cells)return &hightech;
    return this==&consumer ? &consumerShell : &shell;
}
Equipment* GetEquipment(unsigned id) {
    if(id==consumer.id)return &consumer;
    if(id==shell.id)return &shell;
    if(id==ore.id)return &ore;
    if(id==gasShell.id)return &gasShell;
    if(id==scrap.id)return &scrap;
    if(id==scrapShell.id)return &scrapShell;
    if(id==glass.id)return &glass;
    if(id==alloy.id)return &alloy;
    if(id==cells.id)return &cells;
    if(id==hightech.id)return &hightech;
    if(id==industrialShell.id)return &industrialShell;
    return id==gas.id?&gas:nullptr;
}
}
namespace CargoLoading {
struct Pod {
    unsigned short equipment=0,contents=0;
    Archetype::Equipment *shell=nullptr,*commodity=nullptr;
    struct {const char* Value=nullptr;} hardpoint;
    unsigned count=0;
    float shellHealth=100,contentsHealth=200;
};
unsigned swaps=0;
bool ReplacePod(CEqObj* source,Pod const& current,Pod const* next) {
    ++swaps;
    auto* slot=source->EquipManager.FindByID(current.contents);
    slot->count=next?next->count:0;
    slot->gasShell=next && next->shell==&Archetype::gasShell;
    return true;
}
bool RestorePod(CEqObj* source,Pod const& pod) {
    assert(source==&terminal);
    unsigned n=std::stoul(pod.hardpoint.Value+(pod.hardpoint.Value[7]=='A'?8:7));
    source->EquipManager.cargo[n-1].count=pod.count;
    source->EquipManager.cargo[n-1].gasShell=pod.shell==&Archetype::gasShell;
    return true;
}
}
bool routeReadPod(CEqObj* source,std::string const& hp,CargoLoading::Pod& pod) {
    bool ore=hp[7]=='A';
    unsigned n=std::stoul(hp.substr(ore?8:7));
    assert(n>=1 && n<=(ore?14:15));
    pod.equipment=static_cast<unsigned short>(n);
    pod.contents=static_cast<unsigned short>(100+n);
    pod.shell=source->EquipManager.cargo[n-1].gasShell?&Archetype::gasShell:&Archetype::shell;
    pod.commodity=ore?&Archetype::ore:&Archetype::gas;
    if(source->Id==CreateID("rh_stut_61")) {
        assert(n<=3);
        pod.shell=&Archetype::hightech;
        pod.commodity=&Archetype::cells;
    }
    if(source->Id==CreateID("rh_biz_51")) {
        pod.shell=&Archetype::scrapShell;
        pod.commodity=&Archetype::scrap;
    }
    if(source->Id==CreateID("rh_biz_52")) {
        pod.commodity=n<=4?&Archetype::glass:&Archetype::alloy;
        pod.shell=pod.commodity->get_pod_appearance();
    }
    pod.hardpoint={hp.c_str()};
    pod.count=source->EquipManager.cargo[n-1].count;
    return pod.count!=0;
}
bool routePrepareMiner(CEqObj*,CargoRoute::Port const&,std::vector<CargoRoute::Box*> const&);
bool routePrepareSource(CargoRoute::Port const& port,CShip*) {
    std::vector<CargoRoute::Box*> boxes;
    for(auto& box:runtime.saved.boxes)
        if(box.source==port.nickname)boxes.push_back(&box);
    return routePrepareMiner(&terminal,port,boxes);
}
