"""Exercise production PerfOptions load/save and HUD configuration using real fixture files.

Use the client registry and detail callbacks with a Win32 INI adapter.
The test never starts the game or accesses a player's files.
"""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

repo = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(repo / 'tools/nebula_control'))
from build_asf_hq import compiler_env

client = repo / 'src/freelancer/Client'
source = (client / 'perf_options.cpp').read_text(encoding='utf-8')
engine = (client / 'engine_init.cpp').read_text(encoding='utf-8')
startup = engine[engine.index('    if (!bPerfOptionsCurrent)'):engine.index('    DALib::Alchemy->CreateVertexBuffer();')]

registry = source[source.index('    FPerfOption G_Options[]'):]
registry = registry[:registry.index('\n}')]
audio = source[source.index('    void ApplySoundMaxDistScale('):source.index('    void ApplyEnableTooltips(')]
detail = source[source.index('    bool G_bLevelOfDetailLow'):source.index('    // The registry.')]
production = audio + detail
for callback in re.findall(r'-1\.f, ([\w:]+) \}', registry):
    if 'void ' + callback + '(' in production:
        continue
    if callback == 'RtcSlider::set_slider':
        production += 'namespace RtcSlider { void set_slider(float) {} }\n'
    else:
        production += f'void {callback}(float) {{}}\n'
production += registry + '\n'
production += source[source.index('FPerfOption* FindPerfOption('):source.index('float GetPerfOptionSlot(')]
production += source[source.index('void ApplyChangedPerfOptions('):source.index('bool GetSkipMachineWarnings(')]
production += source[source.index('bool LoadPerfOptions('):]
stub = r'''
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define _CRT_SECURE_NO_WARNINGS
#include <windows.h>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>
#include "hud_tilt.h"
#include "perf_options.h"
#define COMMON_EXPORTS
#include "graphics_settings.h"
int GraphicsSettings::Get(int setting,bool){return Default(setting);}
void GraphicsSettings::WriteAutoProfile(FILE*) {}
namespace ColorGrade { int ConfiguredPreset(){return 0;} void WritePreferences(FILE*){} }
namespace NativeSubtitles { bool CutsceneEnabled(){return false;} void WritePreferences(FILE*){} }
constexpr int kPerfSlotCount=7;
float G_Slots[kPerfSlotCount]={};
int G_MaxSubmittedSounds=32, SoundLod=-1;
void SetClientSoundLod(int lod){SoundLod=lod;}
int G_LevelOfDetailEnumerator;
namespace Archetype {
    void CliObjSetArchLodGlobals(int,float){}
    void EnumSimples(int*){}
    void EnumShips(int*){}
    void EnumEquipment(int*){}
    void EnumSolars(int*){}
}
void SolarSpheresApplyDetail(float){}
bool G_bSkipMachineWarnings=false;
struct {int width=1920,height=1080,color_bpp=32,depth_bpp=24;} g_display;
int Ftol(float value){return int(value);}
void GetUserDataPath(char* path){GetCurrentDirectoryA(MAX_PATH,path);}
#define FDUMP(...) ((void)0)
struct INI_Reader {
    char path[MAX_PATH]={};std::vector<std::string> headers,entries;
    size_t header=0,entry=0;std::string name,value;
    bool open(char const* file,bool){
        GetFullPathNameA(file,MAX_PATH,path,nullptr);
        if(GetFileAttributesA(path)==INVALID_FILE_ATTRIBUTES)return false;
        char names[4096]={};GetPrivateProfileSectionNamesA(names,sizeof(names),path);
        for(char const* n=names;*n;n+=strlen(n)+1)headers.emplace_back(n);
        return true;
    }
    bool read_header(){
        if(header==headers.size())return false;
        entries.clear();entry=0;
        char data[8192]={};GetPrivateProfileSectionA(headers[header++].c_str(),data,sizeof(data),path);
        for(char const* n=data;*n;n+=strlen(n)+1)entries.emplace_back(n);
        return true;
    }
    bool is_header(char const* s){return _stricmp(headers[header-1].c_str(),s)==0;}
    bool read_value(){
        if(entry==entries.size())return false;
        auto const& line=entries[entry++];auto split=line.find('=');
        name=line.substr(0,split);value=line.substr(split+1);
        while(!name.empty()&&name.back()==' ')name.pop_back();
        return true;
    }
    bool is_value(char const* s){return _stricmp(name.c_str(),s)==0;}
    char const* get_name_ptr(){return name.c_str();}
    float get_value_float(int){return strtof(value.c_str(),nullptr);}
    bool get_value_bool(int){return value=="TRUE";}
    int get_value_int(int index){return atoi(value.c_str()+(index?value.find(',')+1:0));}
    void close(){}
};
'''
checks = r'''
std::string Read(char const* path){std::ifstream f(path);return {std::istreambuf_iterator<char>(f),{}};}
void Write(std::string const& text){std::ofstream f("PerfOptions.ini");f<<text;}
int main(int argc, char** argv){
    if(argc==2){
        const bool bPerfOptionsCurrent=LoadPerfOptions("PerfOptions.ini",nullptr);
''' + startup + r'''
        if(strcmp(argv[1],"first")==0){
            assert(!bPerfOptionsCurrent);
            assert(!G_bLevelOfDetailLow && G_LevelOfDetailScale==2.f);
            assert(SoundLod==0 && G_MaxSubmittedSounds==100);
            assert(G_Slots[2]==1.f && G_Slots[3]==1.f && G_Slots[4]==0.f);
        }else{
            assert(bPerfOptionsCurrent);
            assert(G_bLevelOfDetailLow && G_LevelOfDetailScale==0.5f);
            assert(SoundLod==2 && G_MaxSubmittedSounds==24);
        }
        return 0;
    }
    for(unsigned i=0;i<kOptionCount;++i){
        G_Options[i].Value=G_Options[i].Applied=float(i)/100;
    }
    assert(HudTilt::ConfiguredAngle()==0);
    SavePerfOptions("PerfOptions.ini");auto flat=Read("PerfOptions.ini");
    assert(flat.find("[PerfCount]\ncount=36")!=std::string::npos);
    auto legacy=flat.substr(0,flat.find("\n[HUD]"));
    HudTilt::SetConfiguredAngle(13);Write(legacy);
    FPerfDisplaySettings display;
    assert(LoadPerfOptions("PerfOptions.ini",&display));
    assert(HudTilt::ConfiguredAngle()==0&&display.Width==1920&&display.Height==1080);
    for(unsigned i=0;i<kOptionCount;++i)assert(G_Options[i].Applied==float(i)/100);
    for(int degrees:{0,2,12,20,30,46,50}){
        HudTilt::SetConfiguredAngle(float(degrees));SavePerfOptions("PerfOptions.ini");
        HudTilt::SetConfiguredAngle(7);assert(LoadPerfOptions("PerfOptions.ini",nullptr));
        assert(HudTilt::ConfiguredAngle()==degrees);
    }
    for(auto const& sample:std::vector<std::pair<char const*,int>>{{"-5",0},{"200",50},{"12.6",12},{"45",46},{"1",2},{"nan",0},{"inf",0}}){
        Write(legacy+"\n[HUD]\nhud_tilt_degrees = "+sample.first+"\n");
        assert(LoadPerfOptions("PerfOptions.ini",nullptr));assert(HudTilt::ConfiguredAngle()==sample.second);
    }
    HudTilt::SetConfiguredAngle(10);HudTilt::SetAngle(18);SavePerfOptions("PerfOptions.ini");
    assert(Read("PerfOptions.ini").find("hud_tilt_degrees = 10")!=std::string::npos);
    assert(!LoadPerfOptions("absent.ini",nullptr)&&HudTilt::ConfiguredAngle()==0);
    puts("PASS: default zero, legacy PerfCount/settings/display preserved, file save/reload, clamping and configured/runtime separation");
}
'''

defaults = """mouse_speed = 0.50
gamma_ramp = 0.30
DitherControl = 1.00
MipFilterControlCallback = 1.00
TurnSensitivity = 0.00
generic_effect_perf = 1.00
Nebula = 1.00
SunEffect = 1.00
Asteroids = 1.00
space_dust_detail = 1.00
star_sphere = 1.00
AtmosphereMaterialConfig = 1.00
HUDAnimConfig = 1.00
level_of_detail = 1.00
use_environment_maps = 1.00
high_detail_textures = 1.00
sound_max_dist_scale = 1.00
sound_level_of_detail = 1.00
USE_3D_SOUNDS = 0.00
audio_music = 1.00
audio_ambient = 1.00
audio_sfx = 1.00
audio_interface = 1.00
audio_voice = 1.00
rtc_performance = 1.00
general_graphics = 1.00
advanced_graphics = 1.00
default_graphics = 1.00
skip_transition_scripts = 1.00
enable_tooltips = 1.00
enable_rollover = 1.00
cockpit = 1.00
USE_DYNAMIC_COMM_HEAD = 1.00
DIFFICULTY_SCALE = 1.00
autohide_maneuver_bar = 0.00
max_submitted_sounds = 1.00"""


def check_startup(out, exe):
    # Launch only the probe. Each process starts with untouched static defaults.
    path = out / 'PerfOptions.ini'
    header = '[PerfVersion]\nversion=5\n[PerfCount]\ncount=36\n[PerfOptions]\n'
    for initial in (None, '[Graphics]\nshadows = 3\n', header + 'level_of_detail = 0\n',
                    header + defaults.replace('mouse_speed = 0.50', 'mouse_speed = 0.11')
                                     .replace('max_submitted_sounds = 1.00', 'max_submitted_sounds = -1.00'),
                    header.replace('version=5', 'version=4') + defaults):
        if initial is not None:
            path.write_text(initial)
        subprocess.run([exe, 'first'], cwd=out, check=True)
        saved = path.read_text()
        assert '[PerfCount]\ncount=36\n' in saved
        assert saved.split('[PerfOptions]\n')[1].split('\n\n')[0] == defaults

    custom = saved.replace('\nlevel_of_detail = 1.00', '\nlevel_of_detail = 0.00')
    custom = custom.replace('sound_level_of_detail = 1.00', 'sound_level_of_detail = 0.00')
    custom = custom.replace('max_submitted_sounds = 1.00', 'max_submitted_sounds = 0.24')
    custom = custom.replace('audio_music = 1.00', 'audio_music = 0.37')
    path.write_text(custom)
    subprocess.run([exe, 'existing'], cwd=out, check=True)
    assert path.read_text() == custom
    print('PASS: all 36 first-run values, graphics-only file, invalid profiles, saved player settings')


compiler, env = compiler_env()
with tempfile.TemporaryDirectory() as temp:
    out = Path(temp)
    exe = out / 'check.exe'
    (out / 'check.cpp').write_text(stub + production + checks, encoding='utf-8')
    subprocess.run([compiler / 'cl.exe', '/nologo', '/std:c++17', '/utf-8', '/W4', '/WX', '/EHsc', '/MT',
                    f'/I{client}', f'/I{repo / "src/include"}', 'check.cpp', client / 'hud_tilt.cpp',
                    '/Fecheck.exe'], cwd=out, env=env, check=True)
    check_startup(out, exe)
    subprocess.run([exe], cwd=out, check=True)
