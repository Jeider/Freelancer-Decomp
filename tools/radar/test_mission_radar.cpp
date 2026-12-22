#include "server_exports.h"
#undef SERVER_API
#define SERVER_API
#include "MissionAct.h"
#include "common_id.h"
#include "radar_danger.h"
#include <cassert>
#include <map>
#include <string>

struct TestPlayer
{
    unsigned SpaceObjId = 100, SystemId = 20;
    TestPlayer* ShipObject = this;
    TestPlayer* GetSystemRecord() { return this; }
};

struct FMissionScript
{
    unsigned PlayerId = 1, ControllerId = 14;
    TestPlayer state;
    TestPlayer* PlayerState = &state;
    std::multimap<unsigned, unsigned> FormationMembers;
    void SetRadarRange(float);
    void SetRadarDetection(float);
    void SetRadarDangerZone(TString<0x30> const&,float,float);
    void UpdateMissionRadar();
    void ClearMissionRadar();
    void Save(FILE*);
    void Load(INI_Reader*);
};

FContentPlayerState* FindContentPlayerState(unsigned id) { return reinterpret_cast<FContentPlayerState*>(id); }
unsigned dead = 0;
float x = 8500;
int pub::SpaceObj::ExistsAndAlive(unsigned id) { return id==dead ? -2 : 0; }
int pub::SpaceObj::GetSystem(unsigned id,unsigned& system) { system=id==18 ? 21 : 20; return 0; }
int pub::SpaceObj::GetLocation(unsigned id,Vector& p,Matrix&)
{
    p.x=x; p.y=p.z=0;
    return id==19 ? -2 : 0;
}
void __cdecl QuietDump(int,const char*,...) {}

// ACT_BASE
// RADAR_ACTIONS
// RADAR_RULES

void FMissionScript::Save(FILE* File)
{
    fprintf(File,"[MissionState]\n");
    // SAVE_RADAR
}
void FMissionScript::Load(INI_Reader* Reader)
{
    ClearMissionRadar();
    assert(Reader->read_header() && Reader->is_header("MissionState"));
    while (Reader->read_value())
    {
        // LOAD_RADAR
    }
}

void Run(Act& action,char const* args)
{
    std::string ini = std::string("[Trigger]\nact = ") + args + "\n";
    INI_Reader reader;
    assert(reader.open_memory(ini.data(),unsigned(ini.size())) && reader.read_header() && reader.read_value());
    action.Parse(reader);
    assert(action.Execute());
}

void TestMission()
{
    FMissionScript m;
    ActRadarRange range(&m);
    ActRadarDetection detection(&m);
    ActRadarDangerZone zones(&m);
    auto read=[](unsigned player=1,unsigned ship=100,unsigned system=20) {
        MissionRadar::View view;
        MissionRadar::Read(player,ship,system,view);
        return view;
    };
    Run(detection,"5000");
    assert(read().detection==5000 && read().range==0 && read().contacts.empty());
    Run(range,"5000");
    Run(detection,"DEFAULT");
    assert(read().detection==0 && read().range==5000);
    Run(detection,"7500");
    Run(range,"10000");
    Run(zones,"cloak_checker, 1750, 4000");
    assert(read().range==10000 && read().contacts.empty());
    auto const label = CreateID("cloak_checker");
    for (unsigned id : {11,12,13,14,15,12,18,19,100}) m.FormationMembers.emplace(label,id);
    m.FormationMembers.emplace(CreateID("ordinary"),16);
    m.UpdateMissionRadar();
    assert(read().contacts.size()==5 && read().contacts.front().x==8500);
    assert(read(2).range==0 && read(1,111).contacts.empty() && read(1,100,21).range==0);
    assert(!read(2).detection && !read(1,111).detection && !read(1,100,21).detection);
    x=2400;
    dead=11;
    m.UpdateMissionRadar();
    assert(read().contacts.size()==4 && read().contacts.front().x==2400);
    m.FormationMembers.emplace(CreateID("second"),12);
    Run(zones,"second, 2000, 5000");
    assert(read().contacts.size()==4 && read().contacts.front().danger==2000);
    Run(zones,"second, OFF");
    for (auto bad : {"", "0", "-1", "nan", "7000x", "default, 1", "9000, 5"}) Run(range,bad);
    for (auto bad : {"", "0", "-1", "inf", "nan", "7000x", "default, 1", "9000, 5"}) Run(detection,bad);
    assert(read().detection==7500);
    for (auto bad : {"", "cloak_checker, 1", "cloak_checker, off, 4", "cloak_checker, 5, 1",
                     "cloak_checker, -1, 2000", "cloak_checker, 0, 4000", "cloak_checker, 2, 4, 6"}) Run(zones,bad);
    assert(read().range==10000 && read().contacts.front().danger==1750);
    FILE* file=fopen("radar_state.txt","wb+");
    assert(file);
    m.Save(file);
    rewind(file);
    char save[1024]={};
    size_t n=fread(save,1,sizeof(save)-1,file);
    fclose(file);
    assert(strstr(save,"radar_range = 10000") && strstr(save,"radar_danger_zone = cloak_checker, 1750, 4000"));
    assert(strstr(save,"radar_detection = 7500"));
    Run(zones,"cloak_checker, off");
    assert(read().range==10000 && read().contacts.empty());
    Run(range,"default");
    assert(read().range==0 && read().detection==7500);
    Run(detection,"default");
    assert(read().range==0 && MissionRadars.empty());
    m.FormationMembers.clear();
    m.FormationMembers.emplace(label,88);
    INI_Reader loaded;
    assert(loaded.open_memory(save,unsigned(n)));
    m.Load(&loaded);
    assert(read().detection==7500);
    assert(read().range==10000 && read().contacts.size()==1 && read().contacts.front().id==88);
    m.state.ShipObject=nullptr;
    m.UpdateMissionRadar();
    assert(read().range==0 && !read().detection && read().contacts.empty());
    m.state.ShipObject=&m.state;
    m.UpdateMissionRadar();
    assert(read().range==10000 && read().contacts.front().warning==4000);
    FMissionScript other;
    other.ControllerId=15;
    other.SetRadarRange(12000);
    other.SetRadarDetection(9000);
    assert(read().range==12000 && read().detection==9000);
    other.ClearMissionRadar();
    assert(read().range==10000 && read().detection==7500);
    Run(range,"DEFAULT");
    assert(!read().range && read().contacts.size()==1);
    INI_Reader old;
    char const legacy[]="[MissionState]\natt_clamp = false\n";
    assert(old.open_memory(legacy,sizeof(legacy)-1));
    m.Load(&old);
    assert(!read().detection && read().contacts.empty() && MissionRadars.empty());
    puts("PASS radar actions, five late spawns, movement, death, systems, labels, invalid input, saves, respawn and reset");
}

void TestGeometry()
{
    float const rotation[3][3]={{1,0,0},{0,1,0},{0,0,1}};
    for (bool top : {true,false})
    {
        RadarProjection::Layout l;
        assert(RadarProjection::MakeLayout({0,0,1919,1079},.5f,.845f,.3f,.32f,.94f,l,top));
        l.radius*=RadarFrame::GridRadius;
        auto normal=l;
        float reach=RadarDanger::ScanRange(1250,10000,normal);
        assert(reach==1250 && normal.radius==l.radius*.125f);
        RadarProjection::Contact p;
        assert(!RadarProjection::Project({1251,0,0},{},rotation,reach,normal,p));
        assert(RadarProjection::Project({1000,0,0},{},rotation,reach,normal,p));
        assert(std::fabs(p.x-l.x-.1f*l.radius)<.001f);
        assert(!RadarDanger::ScanRange(0,10000,normal));
        RadarDanger::Zone z;
        MissionRadar::Contact c={42,9800,0,0,1750,4000};
        auto project=[&]() {return RadarDanger::Project(c,{},rotation,10000,l,z);};
        assert(project() && z.color==0xe0f6ffu && std::fabs(z.radius-.175f*l.radius)<.001f);
        int lines=0;
        float minY=l.contactBottom, maxY=l.contactTop;
        auto point=[&](float x,float y) {
            assert(std::isfinite(x) && std::isfinite(y));
            assert(std::fabs(x-l.x)<=l.radius+.002f);
            assert(y>=l.contactTop-.002f && y<=l.contactBottom+.002f);
            if (top) assert(std::hypot(x-l.x,y-l.y)<=l.radius+.002f);
            minY=(std::min)(minY,y);
            maxY=(std::max)(maxY,y);
        };
        auto line=[&](float x,float y,float a,float b,unsigned color,float w) {
            assert(color>>24 && w>0);
            point(x,y);point(a,b);++lines;
        };
        RadarDanger::Emit(z,l,1,line);
        assert(lines>10);
        c.x=10001;assert(!project());
        c.x=4000;assert(project() && z.color==0xffb335u);
        c.x=1750;assert(project() && z.color==0xff4438u);
        c.y=1400;assert(project() && z.color==0xffb335u && std::fabs(z.radius-.175f*l.radius)<.001f);
        c.y=1800;assert(project() && z.radius>0);
        lines=0;minY=l.contactBottom;maxY=l.contactTop;
        RadarDanger::Emit(z,l,1,line);
        assert(lines>10 && std::fabs(minY-(z.point.tipY-z.radius))<.002f);
        assert(std::fabs(maxY-(z.point.tipY+z.radius))<.002f);
        if (!top) assert(maxY<z.point.baseY+3.f);
        c.x=0;c.y=0;c.danger=25000;assert(project());
        RadarDanger::Emit(z,l,1,line);assert(lines>10);
    }
    puts("PASS scanner limit, separate scale, warning colors, full detector sphere at ship height, top/oblique clipping");
}

int main()
{
    FDUMP=QuietDump;
    TestMission();
    TestGeometry();
}
