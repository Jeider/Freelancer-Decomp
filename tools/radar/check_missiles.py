"""Run the production missile collection with mocked live objects/database."""
import os
from pathlib import Path
import subprocess

repo = Path(__file__).resolve().parents[2]
out = repo / 'src/obj/radar_missiles_check'
out.mkdir(parents=True, exist_ok=True)
source = (repo / 'src/freelancer/Client/hud_radar.cpp').read_text()

def extract(signature, source=source):
    start = source.index(signature)
    end = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]

stub = r'''
#include <cassert>
#include <cstdio>
#include <cstring>
#include <limits>
#include <vector>
#include "../../freelancer/Client/radar_symbols.h"
struct Vector {float x=0,y=0,z=0;};
struct Transform {Vector Translation;struct {float E[3][3]={{1,0,0},{0,1,0},{0,0,1}};} Rotation;};
struct CObject {enum {ClassGuided=0xa7};unsigned ObjectClass=ClassGuided;};
unsigned GetPlayerConnectionId() {return 1;}
unsigned StarSysGetActiveSystemId() {return 9;}
namespace MissionRadar {
struct View { float detection=0; };
float detection=0;
void Read(unsigned player,unsigned ship,unsigned system,View& view){
    assert(player==1 && ship==1 && system==9);
    view.detection=detection;
}
}
bool disabled=false;
enum { HpTypeTorpedo=0xa, HpTypeTorpedoSpecial1=0x24, HpTypeTorpedoSpecial2=0x23 };
namespace Archetype {
struct Munition {
    unsigned HpType=4;
    struct { char const* Value=nullptr; } DaArchetype;
    bool bAutoMark=false;
    static bool AutoMarkDisabled(unsigned player) {assert(player==1);return disabled;}
};
}
struct CGuided:CObject {unsigned owner=2;bool alive=true;
    Archetype::Munition ammo;
    Archetype::Munition const* munitionarch() const {return &ammo;}
    bool is_alive()const{return alive;}unsigned get_owner()const{return owner;}};
struct Watchable {};
struct IObjRW:Watchable {CObject* object=nullptr;unsigned id=0;int attitude=0,targetResult=0;
    IObjRW* target=nullptr;bool dying=false,targetable=true;float interference=0;Transform transform;
    CObject const* cobject(){return object;}bool is_dying(){return dying;}
    bool is_targetable(){return targetable;}float get_scanner_interference(){return interference;}
    Transform const& get_transform(){return transform;}
    Vector velocity;
    Vector get_velocity()const{return velocity;}
    Vector const& get_position(){return transform.Translation;}
    unsigned get_id(){return id;}int get_target(IObjRW*& result){result=target;return targetResult;}};
struct IObjDB {std::vector<IObjRW*> objects,owners;size_t cursor=0;int visits=0;
    IObjRW* GetNext(void* raw){
        struct Iter{void* cursor;void* head;unsigned mask;};auto* iter=static_cast<Iter*>(raw);
        assert(iter->mask==RadarSymbols::MissileMask);
        if(!iter->head){cursor=0;iter->head=this;}++visits;
        return cursor<objects.size()?objects[cursor++]:nullptr;}
    IObjRW* FindById(unsigned const* id){for(auto* o:owners)if(o->id==*id)return o;return nullptr;}};
struct CEScanner {struct Arch {float RadarRange=1000;} arch;
    IObjRW owner;
    IObjRW* Owner=&owner;
    float range=1000;
    bool working=true;
    bool IsFunctioning()const{return working;}
    float GetRadarRange()const{return range;}
    struct Entry {Watchable* obj=nullptr;Watchable const* target(){return obj;}};
    struct {int Count=0;Entry Entries[256];} Scans;
    Arch const* ScannerArch()const{return &arch;}};
struct ScanList {struct Filter {virtual bool add_obj(IObjRW*)=0;};};
struct CSimple:CObject {unsigned TypeBits=0x10000;};
struct CShip:CSimple {
    CShip(){ObjectClass=0x503;}
    unsigned Id=1;
    Vector WorldPosition;
    IObjDB* ObjectDb=nullptr;
    struct {CEScanner* scanner=nullptr; CEScanner* FindFirst(unsigned type){
        assert(type==0x80000);return scanner;
    }} EquipManager;
    bool is_enemy(IObjRW* other){return other->attitude==-1 && other->object->ObjectClass==0x503;}
};
struct FClientGameobj:IObjRW {bool bWatchListed=false;};
struct FClientShipGameobj:FClientGameobj {IObjRW* PickNextTarget(int);};
FClientGameobj gunboat;
FClientGameobj* ClientObjDb_FindObject(unsigned id,int){return id==gunboat.id ? &gunboat : nullptr;}
int GetAttitudeClass(IObjRW*,IObjRW* owner){return owner?owner->attitude:0;}
'''
hud = (repo / 'src/freelancer/Client/hud_targetable_objects.cpp').read_text(encoding='utf-8')
brackets = extract('void HudTargetableObjects::DrawContactMarkers(', hud)
edge = extract('void HudTargetableObjects::DrawOffScreenContact(', hud)
marker_test = r'''
struct ContactRecord {
    unsigned TypeFlags=RadarSymbols::MissileMask;
    bool bWatchListed=false,bHot=false,bIsBestPath=false,bOnScreen=true;
    float Distance=4200;
};
constexpr unsigned long G_NnPaletteArgb_679ba4=0xff52eaf5;
unsigned long bracket;
bool HudIsMousePickBlocked(){return false;}
bool HudCommIsWatchedObjectId(unsigned){return false;}
void NnUiPulseBlendFromArgb(unsigned long* out,unsigned long color){*out=color;}
void DrawContactBracket(ContactRecord const*,unsigned long const* color,bool,bool){bracket=*color;}
bool NeedsLead(IObjRW* Player,IObjRW* Contact){
    ContactRecord Record;
    Record.bWatchListed=IsAutoMarkedMissile(Contact);
    unsigned long Color=0xffffffff;
    bool bHostile=false;
    bracket=0;
    do {
        // MARKER
        return true;
    } while(false);
    return false;
}
int EdgeAlpha(IObjRW* missile){
    ContactRecord entry;
    entry.bWatchListed=IsAutoMarkedMissile(missile);
    auto* Record=&entry;
    unsigned TypeFlags=entry.TypeFlags;
    bool bLoot=false,bIsTarget=false;
    // EDGE
    return Alpha;
}
'''
marker_test = marker_test.replace('// MARKER', brackets[brackets.index('unsigned const TypeFlags = Record.TypeFlags;'):
                                                        brackets.index('Vector Lead;')])
marker_test = marker_test.replace('// EDGE', edge[edge.index('bool const markedMissile ='):
                                                  edge.index('unsigned char const BackgroundRgba')])
checks = r'''
void TestClosestEnemy()
{
    CShip playerShip, otherShip;
    IObjDB db;
    CEScanner scanner;
    playerShip.ObjectDb=&db;
    playerShip.EquipManager.scanner=&scanner;
    FClientShipGameobj player;
    player.object=&playerShip;
    playerShip.WorldPosition=player.transform.Translation={0,0,50000};
    IObjRW fighter, dread;
    fighter.object=gunboat.object=&otherShip;
    fighter.id=3;gunboat.id=2;gunboat.bWatchListed=true;
    fighter.attitude=gunboat.attitude=-1;
    gunboat.transform.Translation={120,0,50000};
    fighter.transform.Translation={50,0,50000};
    scanner.Scans.Count=2;
    scanner.Scans.Entries[0].obj=&fighter;
    scanner.Scans.Entries[1].obj=&gunboat;
    auto pick=[&](){return player.PickNextTarget(1);};
    assert(pick()==&gunboat);
    CGuided normal, torpedo;
    torpedo.ammo.bAutoMark=true;
    IObjRW ordinary, nearShot, farShot;
    ordinary.object=&normal;
    ordinary.transform.Translation={5,0,50000};
    nearShot.object=farShot.object=&torpedo;
    nearShot.target=farShot.target=&dread;
    nearShot.transform.Translation={0,300,50400};
    farShot.transform.Translation={0,0,51000};
    db.objects.assign(300,&ordinary);
    db.objects.push_back(&farShot);
    db.objects.push_back(&nearShot);
    assert(pick()==&nearShot); // Ahead of both closer ships, not limited by scan list capacity.
    nearShot.dying=true;assert(pick()==&farShot);
    nearShot.dying=false;nearShot.targetable=false;assert(pick()==&farShot);
    nearShot.targetable=true;
    disabled=true;assert(pick()==&gunboat);disabled=false;
    assert(pick()==&nearShot); // Mission switch also applies to shots already in flight.
    scanner.range=499;assert(pick()==&gunboat);
    MissionRadar::detection=5000;
    nearShot.transform.Translation={0,0,55000};
    farShot.transform.Translation={0,0,55001};
    assert(pick()==&nearShot);
    scanner.owner.interference=.1f;assert(pick()==&gunboat);
    scanner.owner.interference=0;
    nearShot.interference=.1f;assert(pick()==&gunboat);
    nearShot.interference=0;
    MissionRadar::detection=0;
    assert(pick()==&gunboat);
    nearShot.transform.Translation={0,300,50400};
    farShot.transform.Translation={0,0,51000};
    scanner.range=500;assert(pick()==&nearShot);
    nearShot.interference=.75f;assert(pick()==&gunboat);
    nearShot.interference=0;
    torpedo.owner=1;assert(pick()==&gunboat);
    torpedo.owner=2;torpedo.alive=false;assert(pick()==&gunboat);
    torpedo.alive=true;scanner.Scans.Count=0;assert(pick()==&nearShot);
    scanner.working=false;assert(!pick());
    scanner.working=true;scanner.Scans.Count=2;
    torpedo.ammo.bAutoMark=false;gunboat.bWatchListed=false;assert(pick()==&fighter);
    puts("PASS: R picks the nearest marked torpedo, then a marked enemy, then an ordinary enemy");
}
int main(){
    TestClosestEnemy();
    RadarProjection::Layout layout;
    assert(RadarProjection::MakeLayout({0,0,1919,1079},.5f,.845f,.3f,.32f,.94f,layout));
    IObjRW player,enemy,ally,missile;player.id=1;enemy.id=2;enemy.attitude=-1;ally.id=3;ally.attitude=1;
    CGuided projectile;missile.object=&projectile;missile.id=10;missile.transform.Translation={100,0,0};
    IObjDB db;db.objects={&missile};db.owners={&player,&enemy,&ally};CEScanner scanner;Blip b;
    auto sample=[&](float phase=0.f,float range=1000.f){
        return MissileBlip(&missile,&db,{&scanner,0},&player,nullptr,range,layout,phase,b);};
    scanner.arch.RadarRange=scanner.range=2500;
    SensorDetection::Radar mission(&scanner,5000);
    MissionRadarFilter filter(&player,mission);
    enemy.transform.Translation=missile.transform.Translation={4750,0,0};
    assert(filter.add_obj(&enemy) && !filter.add_obj(&player));
    enemy.targetable=false;assert(!filter.add_obj(&enemy));enemy.targetable=true;
    enemy.interference=.1f;assert(!filter.add_obj(&enemy));enemy.interference=0;
    assert(!sample(0,5000));
    assert(MissileBlip(&missile,&db,mission,&player,nullptr,5000,layout,0,b));
    assert(!MissileBlip(&missile,&db,mission,&player,nullptr,2500,layout,0,b));
    missile.interference=.1f;
    assert(!MissileBlip(&missile,&db,mission,&player,nullptr,5000,layout,0,b));
    missile.interference=0;
    scanner.working=false;assert(SensorDetection::Radar(&scanner,5000).range==0);
    scanner.working=true;
    scanner.arch.RadarRange=scanner.range=1000;
    missile.transform.Translation={100,0,0};
    enemy.transform.Translation={};
    SensorDetection::Radar radar(&scanner,0);
    puts("PASS: M09 ships and guided contacts, mission range, zoom, interference and reset");
    assert(sample() && b.color==0xff4438u && !b.incoming);
    assert(b.kind==RadarSymbols::Kind::Missile);
    projectile.ammo.HpType=HpTypeTorpedo;
    assert(sample() && b.kind==RadarSymbols::Kind::Torpedo);
    projectile.ammo.HpType=4;
    projectile.ammo.DaArchetype.Value="equipment/models/torpedoes_old/missile.3db";
    assert(sample() && b.kind==RadarSymbols::Kind::Missile);
    // Both story gunboats use hp_gun and a torpedo model. Target can be outside the radar.
    projectile.ammo.DaArchetype.Value="equipment\\models\\torpedoes\\li_ultra_torpedo.3db";
    missile.target=&ally;
    ally.transform.Translation={100,0,-5000};
    missile.velocity={5,0,0};
    assert(sample() && b.kind==RadarSymbols::Kind::Torpedo && b.direction.y==-1);
    missile.target=&player;
    assert(sample() && b.direction.x==-1 && b.incoming);
    missile.targetResult=-3;
    assert(sample() && b.direction.x==1 && !b.incoming);
    missile.targetResult=0;missile.target=nullptr;
    assert(sample() && b.direction.x==1);
    projectile.ammo.DaArchetype.Value="equipment/models/weapons/missile.3db";
    assert(sample() && b.kind==RadarSymbols::Kind::Missile && b.direction.x==0);
    projectile.owner=3;assert(sample() && b.color==0x55f293u);
    projectile.owner=1;assert(sample() && b.color==0x55f293u);
    projectile.owner=999;assert(sample() && b.color==0xc1d8deu); // Owner gone/unknown.
    missile.target=&player;assert(sample() && b.incoming && b.color==0xff4438u);
    assert(sample(.3f) && b.color==0xffe35bu); // Warning survives missing owner.
    missile.target=&ally;assert(sample(.3f) && !b.incoming && b.color==0xc1d8deu);
    projectile.ammo.bAutoMark=true;
    projectile.ammo.DaArchetype.Value="EQUIPMENT/MODELS/TORPEDOES/li_ultra_torpedo.3db";
    assert(sample() && b.marked && !b.incoming && b.color==0xffe35bu);
    assert(b.kind==RadarSymbols::Kind::Torpedo);
    assert(NeedsLead(&player,&missile) && bracket==G_NnPaletteArgb_679ba4 && EdgeAlpha(&missile)==255);
    assert(!sample(0,50));
    missile.dying=true;assert(!IsAutoMarkedMissile(&missile));missile.dying=false;
    disabled=true;
    assert(sample() && !b.marked && b.color==0xc1d8deu);
    assert(b.kind==RadarSymbols::Kind::Torpedo);
    assert(!NeedsLead(&player,&missile) && !bracket && EdgeAlpha(&missile)==0);
    disabled=false;
    missile.target=&player;
    assert(sample() && b.marked && b.incoming && b.color==0xff4438u);
    projectile.ammo.bAutoMark=false;
    projectile.ammo.DaArchetype.Value=nullptr;
    assert(NeedsLead(&player,&missile) && !bracket); // Standard incoming missile.
    missile.target=&player;missile.targetResult=-3;assert(sample(.3f) && !b.incoming);
    missile.targetResult=0;missile.target=nullptr;
    assert(!sample(0,50)); // Zoom restricts displayed range.
    missile.interference=.95f;assert(!sample());
    missile.interference=1;assert(!sample());
    missile.interference=std::numeric_limits<float>::quiet_NaN();assert(!sample());
    missile.interference=0;assert(sample());
    missile.dying=true;assert(!sample());missile.dying=false;
    projectile.alive=false;assert(!sample());projectile.alive=true;
    missile.targetable=false;assert(!sample());missile.targetable=true;
    projectile.ObjectClass=0x27;assert(!sample());projectile.ObjectClass=CObject::ClassGuided;
    missile.object=nullptr;assert(!sample());missile.object=&projectile;
    missile.transform.Translation.x=std::numeric_limits<float>::infinity();assert(!sample());
    missile.transform.Translation={0,-100,0};assert(sample() && b.point.below);
    assert(MissileBlip(&missile,&db,radar,&player,&missile,1000,layout,0,b) && b.selected);
    // More missiles than native scanner slots; late incoming threats must still win.
    std::vector<IObjRW> contacts(600);db.objects.clear();
    for(unsigned i=0;i<contacts.size();++i){
        auto& m=contacts[i];m=missile;m.id=100+i;m.transform.Translation={float(600-i),0,0};
        db.objects.push_back(&m);
    }
    contacts[598].target=&player;contacts[598].transform.Translation.x=800;
    contacts[599].target=&player;contacts[599].transform.Translation.x=900;
    Blip output[258]={};output[0].color=123;output[257].color=456;
    assert(CollectMissiles(&db,radar,&player,&contacts[300],1000,layout,.3f,output+1,256)==256);
    assert(output[0].color==123 && output[257].color==456);
    std::sort(output+1,output+257,BlipBefore);
    assert(output[1].incoming && output[1].point.distanceSquared==800*800);
    assert(output[2].incoming && output[3].selected);
    assert(output[4].point.distanceSquared==9); // Nearest remaining missile (x=3).
    CGuided torpedo;
    torpedo.ammo.bAutoMark=true;
    contacts[0].object=&torpedo;
    assert(CollectMissiles(&db,radar,&player,nullptr,1000,layout,0,output,3)==3);
    std::sort(output,output+3,BlipBefore);
    assert(output[0].incoming && output[1].incoming && output[2].marked);
    int const visits=db.visits;
    assert(!CollectMissiles(&db,radar,&player,nullptr,0,layout,0,output,256));
    assert(!CollectMissiles(nullptr,radar,&player,nullptr,1000,layout,0,output,256));
    assert(!CollectMissiles(&db,{nullptr,0},&player,nullptr,1000,layout,0,output,256));
    assert(!CollectMissiles(&db,radar,&player,nullptr,1000,layout,0,output,0));
    assert(db.visits==visits);
    assert(CollectMissiles(&db,radar,&player,nullptr,1000,layout,0,output,1)==1 && output[0].incoming);
    db.objects.clear();assert(!CollectMissiles(&db,radar,&player,nullptr,1000,layout,0,output,256));
    puts("PASS: live missile ownership/retargeting, death, scanner/zoom, projection, 600 contacts, threat priority and bounded storage");
}
'''
marks = (repo / 'src/freelancer/Client/missile_marks.h').read_text()
gameobj = (repo / 'src/freelancer/Client/client_gameobj.cpp').read_text(encoding='utf-8')
sensors = (repo / 'src/include/sensor_detection.h').read_text(encoding='utf-8')
code = stub + extract('inline bool IsAutoMarkedMissile(', marks) + '\n'
code += 'namespace SensorDetection {\n' + extract('inline float EffectiveRange(', sensors) + '\n'
code += extract('struct Radar', sensors) + ';\n' + extract('inline bool InRange(', sensors) + '\n}\n'
code += extract('struct MissionRadarFilter') + ';\n'
code += extract('static IObjRW* NearestAutoMarkedMissile(', gameobj) + '\n'
code += extract('IObjRW* FClientShipGameobj::PickNextTarget(', gameobj) + '\n'
code += extract('struct Blip') + ';\n'
code += '\n'.join(extract(s) for s in ('bool BlipBefore(', 'bool IsRadarTorpedo(', 'bool MissileBlip(', 'int CollectMissiles('))
(out / 'check.cpp').write_text(code + marker_test + checks,encoding='utf-8')
vc = Path('C:/Program Files/Microsoft Visual Studio/18/Community/VC/Tools/MSVC/14.51.36231')
sdk = Path('C:/Program Files (x86)/Windows Kits/10'); version = '10.0.26100.0'
env = dict(os.environ)
env['INCLUDE'] = ';'.join(str(p) for p in [vc/'include'] + [sdk/'Include'/version/x for x in ('ucrt','shared','um')])
env['LIB'] = ';'.join(str(p) for p in [vc/'lib/x86'] + [sdk/'Lib'/version/x/'x86' for x in ('ucrt','um')])
subprocess.run([str(vc/'bin/Hostx64/x86/cl.exe'), '/nologo', '/std:c++17', '/W4', '/WX', '/EHsc', '/MT',
                'check.cpp', '/Fecheck.exe'], cwd=out, env=env, check=True)
subprocess.run([str(out/'check.exe')], cwd=out, check=True)
