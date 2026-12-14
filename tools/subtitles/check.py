"""Exercise the XML reader, real CreateID, playback and layout without starting the game."""
from pathlib import Path
import os
import subprocess

root = Path(__file__).resolve().parents[2]
out = root / 'src/obj/subtitle_check'
out.mkdir(parents=True, exist_ok=True)
test = out / 'check.cpp'
native = (root/'src/freelancer/Client/native_subtitles.cpp').read_text(encoding='utf-8')
camera = (root/'src/freelancer/Client/space_camera.cpp').read_text(encoding='utf-8')
start = camera.index('bool IsSpaceCinematic()')
cinematic = camera[start:camera.index('\n}', start)+2]
font = (root/'src/freelancer/Client/font_imp.cpp').read_text(encoding='utf-8')
font = font[font.index('#include <cmath>'):font.index('int LoadFonts(')]
common = (root/'src/Common/common_id.cpp').read_text(encoding='utf-8')
ids = common[common.index('struct FFlidCrcState'):common.index('void ID_String::clear()')]
client = native[native.index('namespace NativeSubtitles'):native.index('    void Load()')]
client += '    void Load() { Loaded=true; }\n' + native[native.index('    int Priority('):]
code = r'''
#define NOMINMAX
#define _CRT_SECURE_NO_WARNINGS
#include <windows.h>
#include <cstdio>
#include <cstring>
#include <cassert>
#include <fstream>
#include <iostream>
#include <memory>
#include "common_exports.h"
#undef COMMON_API
#define COMMON_API
#include "common_id.h"
#define FDUMP(...) ((void)0)
// ID_IMPLEMENTATION
#include "subtitle_data.cpp"
#include "native_subtitles.h"
bool GetUserDataPath(char* path){return GetCurrentDirectoryA(MAX_PATH,path)!=0;}
struct Profile {
    unsigned id;
    std::string UtfPath;
    unsigned GetId() const { return id; }
};
namespace Archetype {
    struct ISound {
        const char* file="Audio\\MOD\\line.wav";
        virtual char const* GetFileName(){return file;}
        virtual ~ISound()=default;
    };
}
struct FVoiceMsg : Archetype::ISound {Profile* Owner=nullptr;ID_String Id={};};
#include "font_imp.h"
unsigned G_RenderSurfaceWidth=1366,G_RenderSurfaceHeight=768,testTint=42;
int G_FontLayoutGeneration=1;
#define FREELANCER_WIDESCREEN_SUPPORT
float WidescreenEquivalentSurfaceWidth(){return G_RenderSurfaceHeight*4.f/3.f;}
// FONT_IMPLEMENTATION
FontImp hudFont, movieFont;
unsigned char G_HudChromeColorRgba[4]={0x87,0xc3,0xe0,0xc0};
constexpr unsigned pilotColour=0xc0e0c387u;
int outlineDraws=0;
struct FFontString {std::wstring text;};
struct FFontStringDrawOrigin {float X,Y,Scale,Height;unsigned Field10;};
struct Drawn {FFontStringDrawOrigin at;std::wstring text;unsigned color;};
std::vector<Drawn> drawn;
bool testPaused=false;
bool IsClientServerTickPaused(){return testPaused;}
enum Environment {Space, Base, Briefing};
struct { Environment current_state=Space; } g_client;
Environment GetSpaceState(){return Space;}
enum CameraSlot {Player, kSpaceCameraScript, kSpaceCameraStatic, kSpaceCameraDocking};
struct {
    bool bSpaceReady=false, bDockingPending=false;
    CameraSlot camera=Player;
} G_SpaceApp;
int* CameraForSlot(CameraSlot slot){static int cameras[4];return &cameras[slot];}
int* GetActiveSpaceCamera(){return CameraForSlot(G_SpaceApp.camera);}
// CAMERA_IMPLEMENTATION
int spacePercent=100, cutscenePercent=100;
char const* spaceColor="";
char const* cutsceneColor="";
void NomadConfigString(char const*,char const* key,char const* fallback,char* name,size_t count){
    if(!strcmp(key,"font"))fallback="ConfirmPlayerText";
    if(!strcmp(key,"space_color"))fallback=spaceColor;
    if(!strcmp(key,"cutscene_color"))fallback=cutsceneColor;
    strcpy_s(name,count,fallback);
}
float NomadConfigFloat(char const*,char const*,float value){return value;}
int NomadConfigInt(char const*,char const* key,int value){
    if(!strcmp(key,"space_size_percent"))return spacePercent;
    if(!strcmp(key,"cutscene_size_percent"))return cutscenePercent;
    return value;
}
IFont* FindMenuFontImp(char const* name){
    if(!strcmp(name,"Normal"))return &hudFont;
    assert(!strcmp(name,"ConfirmPlayerText"));
    return &movieFont;
}
void FontStringSetFont(FFontString*,IFont*){}
void FontStringSetText(FFontString* line,wchar_t const* text){line->text=text;}
void Win3DGetViewport(int,int*){}
void UiOverlayPrepPipeline(){}
void Win3DSetViewportRect(int,int,int,int,char const*,int){}
unsigned FontAtlasDrawColor(){return testTint;}
void FontAtlasSetDrawColor(unsigned value){testTint=value;}
void FontStringDrawChildren(FFontStringDrawOrigin* at,FFontString* line,void*,void*){
    if(testTint==0xff000000u) ++outlineDraws;
    else drawn.push_back({*at,line->text,testTint});
}
// CLIENT_IMPLEMENTATION
using namespace NativeSubtitles;
int wmain(int argc, wchar_t** argv) {
    if(argc==2 && std::wstring(argv[1])==L"--saved-off") {
        assert(!CutsceneEnabled());
        assert(!AreaEnabled(L"Cinematic"));
        assert(GetSpaceMode()==AboveRadar && AreaEnabled(L"Ingame"));
        return 0;
    }
    if(argc==2 && std::wstring(argv[1])==L"--invalid") {
        assert(GetSpaceMode()==DefaultSpaceMode && !CutsceneEnabled());
        return 0;
    }
    assert(AddFontResourceExW(L"D:/Games/FL_MOD/DATA/FONTS/agency_fb_cyr.ttf",FR_PRIVATE,nullptr)>0);
    hudFont.SetName("Normal");
    movieFont.SetName("ConfirmPlayerText");
    assert(hudFont.Init({"Agency FB Cyrillic",.0345f,false,false,false}));
    assert(movieFont.Init({"Arial",.035f,false,false,false}));
    DeleteFileA("PerfOptions.ini");
    assert(CutsceneEnabled() && AreaEnabled(L"Cinematic"));
    assert(GetSpaceMode()==DefaultSpaceMode);
    SetSpaceMode(SpaceOff);
    assert(!AreaEnabled(L"Ingame") && !AreaEnabled(L"Ingame_NN") && !AreaEnabled(L"Ingame_BG"));
    assert(AreaEnabled(L"News") && AreaEnabled(L"Cinematic"));
    SetSpaceMode(AboveRadar);SetSpaceMode(10);assert(GetSpaceMode()==AboveRadar);
    SetCutsceneEnabled(false);
    assert(!AreaEnabled(L"Cinematic") && AreaEnabled(L"Ingame"));
    SetCutsceneEnabled(true);assert(AreaEnabled(L"Cinematic"));
    SetCutsceneEnabled(false);
    FILE* prefs=nullptr;fopen_s(&prefs,"PerfOptions.ini","w");assert(prefs);
    WritePreferences(prefs);fclose(prefs);
    assert(AudioKey(L"D:\\game\\DATA\\AUDIO\\Echo.utf|0xAbC") == L"echo.utf|0x00000abc");
    assert(AudioKey(L"AUDIO\\MOD\\m01\\line.wav") == L"mod/m01/line.wav");
    Entry entry; entry.parts={{.05,5.48,L"first"},{5.85,9.49,L"second"}};
    assert(entry.At(0).empty() && entry.At(.05)==L"first" && entry.At(5.48).empty());
    assert(entry.At(5.85)==L"second" && entry.At(10).empty());
    entry.parts.clear(); entry.text=L"static"; assert(entry.At(200)==L"static");
    Playback play{&entry};
    play.Sync(-1,false,false,1); assert(!play.started && play.time==0);
    play.Sync(-1,true,false,1); assert(play.started && play.time==1);
    play.Sync(-1,true,true,20); assert(play.time==1); // streamed pause freezes
    play.Sync(-1,true,false,.5f); assert(play.time==1.5);
    play.Sync(6,true,false,1); assert(play.time==6); // WAV follows audio, not frame delta
    play.Sync(.25,true,false,1); assert(play.time==.25); // seek/replay
    Database& db=Entries; std::wstring error;
    auto load = [&](char const* xml) {
        {std::ofstream f("fixture.xml",std::ios::binary);f<<xml;}
        return ReadXml(L"fixture.xml",db,error);
    };
    assert(load("<Subtitles><Dynamic AudioFile='test.wav' TextArea='Cinematic'><Part Start='1:02.5' End='1:03'>A &amp; B</Part></Dynamic></Subtitles>"));
    assert(db.files.at(L"test.wav").At(62.5)==L"A & B");
    assert(!load("<Subtitles><Static AudioFile='test.wav' TextArea='Cinematic'>bad"));
    assert(db.files.at(L"test.wav").At(62.5)==L"A & B"); // failed parse is atomic
    assert(!load("<!DOCTYPE Subtitles [<!ENTITY a SYSTEM 'file:///C:/secret'>]><Subtitles><Static AudioFile='x' TextArea='Cinematic'>&a;</Static></Subtitles>"));
    assert(!load("<Subtitles><Dynamic AudioFile='test.wav' TextArea='Cinematic'><Part Start='2' End='1'>x</Part></Dynamic></Subtitles>"));
    assert(!load("<Subtitles><Static AudioFile='x' TextArea='Cinematic'/><Static AudioFile='x' TextArea='News'/></Subtitles>"));
    assert(!load("<Subtitles><Static AudioFile='x'/></Subtitles>"));
    assert(!load("<Subtitles><Static Voice='v' Msg='m' TextArea='Typo'/></Subtitles>"));
    assert(!load("<Subtitles><Static Voice='v' TextArea='Ingame'/></Subtitles>"));
    assert(!load("<Subtitles><Static Msg='m' TextArea='Ingame'/></Subtitles>"));
    assert(!load("<Subtitles><Static Voice='v' Msg='m' AudioFile='x' TextArea='Ingame'/></Subtitles>"));
    assert(!load("<Subtitles><Static Voice='v' Msg='m' TextArea='Ingame'/><Static Voice='V' Msg='M' TextArea='Ingame'/></Subtitles>"));
    assert(load(R"(<Subtitles>
        <Static Voice="echo_m09" Msg="dx_m09_0840_kim">Chrysanthemum, status.</Static>
        <Static Voice="echo_m09" Msg="dx_m09_1340_kim" TextArea="Cinematic">CallThorn</Static>
        <Dynamic Voice="other" Msg="dx_m09_0840_kim" TextArea="Ingame">
            <Part Start="0" End="1.5">A &amp; B</Part>
            <Part Start="2" End="4">This line wraps below the comm portrait. Keep flying.</Part>
        </Dynamic>
        <Static AudioFile="MOD\line.wav" TextArea="Cinematic">Movie</Static>
    </Subtitles>)"));
    assert(db.files.size()==1 && db.voices.size()==3);
    Profile echo{CreateID("ECHO_M09"),{}},other{CreateID("other"),{}};
    FVoiceMsg kim;
    kim.Owner=&echo;kim.Id.Id=CreateID("DX_M09_0840_KIM");
    FVoiceMsg second=kim;second.Owner=&other;second.file="Audio\\MOD_ENG\\different.wav";
    auto draw=[](){drawn.clear();outlineDraws=0;Draw();assert(testTint==42);};
    auto checkHud=[](){
        assert(!drawn.empty() && outlineDraws==0);
        assert(drawn[0].color==pilotColour && drawn[0].at.Height==hudFont.GetLineHeight());
    };
    SetSpaceMode(BelowPortrait);
    Start(&kim,&kim);draw();assert(drawn.empty());
    Sync(&kim,0,true,false,0);
    SetPortraitPosition(25,156);draw();
    assert(drawn.size()==1 && drawn[0].text==L"Chrysanthemum, status.");
    auto pos=drawn[0].at;
    assert(pos.X==25 && pos.Y>=187 && pos.Y<216 && pos.X+pos.Scale<=263 && !pos.Field10);
    checkHud();
    int const pilotHeight=hudFont.GetLineHeight();
    int const originalMovieHeight=movieFont.GetLineHeight();
    DWORD const handles=GetGuiResources(GetCurrentProcess(),GR_GDIOBJECTS);
    spacePercent=175;spaceColor="WHITE";draw();
    assert(drawn.size()>1 && drawn[0].at.Height>pilotHeight && drawn[0].color==0xffffffffu);
    assert(hudFont.GetLineHeight()==pilotHeight && outlineDraws==0);
    spacePercent=75;spaceColor="blue";draw();
    assert(drawn.size()==1 && drawn[0].at.Height<pilotHeight && drawn[0].color==pilotColour);
    spacePercent=201;spaceColor="unknown";draw();checkHud();
    spacePercent=0;draw();checkHud();
    for(int i=0;i<100;++i){spacePercent=70+i;draw();}
    spacePercent=100;spaceColor="";draw();checkHud();
    assert(GetGuiResources(GetCurrentProcess(),GR_GDIOBJECTS)==handles);
    SetSpaceMode(AboveRadar);SetRadarPosition(683,579);draw();
    pos=drawn[0].at;
    assert(pos.Field10==1 && pos.X>=282 && pos.X+pos.Scale<=1090 && pos.X+pos.Scale/2==683);
    assert(pos.Y>530 && pos.Y+pos.Height<579);
    checkHud();
    ReserveCruiseCaption();SetRadarPosition(683,579);draw();
    assert(drawn[0].at.Y+pos.Height<pos.Y);
    SetRadarPosition(600,490);draw();assert(drawn[0].at.Y+pos.Height<490);
    draw();assert(drawn[0].at.Y==pos.Y); // no stale HUD anchor
    spacePercent=125;spaceColor="white";
    for (unsigned w : {1024u,1920u,2560u}) {
        G_RenderSurfaceWidth=w;
        G_RenderSurfaceHeight=w==1024 ? 768 : 1080;
        ++G_FontLayoutGeneration;
        float margin=.35f*G_RenderSurfaceHeight;
        SetRadarPosition(w*.5f,.7f*G_RenderSurfaceHeight);draw();
        auto radar=drawn[0].at;
        assert(radar.Height>hudFont.GetLineHeight() && drawn[0].color==0xffffffffu);
        assert(radar.X>=margin && radar.X+radar.Scale<=w-margin);
        assert(radar.Y+radar.Height<.7f*G_RenderSurfaceHeight);
    }
    G_RenderSurfaceWidth=1366;G_RenderSurfaceHeight=768;
    ++G_FontLayoutGeneration;
    spacePercent=100;spaceColor="";draw();checkHud();
    testPaused=true;draw();assert(drawn.empty());testPaused=false;
    SetSpaceMode(SpaceOff);draw();assert(drawn.empty());
    SetCutsceneEnabled(true);
    auto checkCinema=[&](){
        draw();
        assert(drawn.size()==1 && drawn[0].at.Field10==1 && drawn[0].at.Y>600);
        assert(drawn[0].color==0xffffffffu && drawn[0].at.Height==movieFont.GetLineHeight() && outlineDraws==8);
    };
    g_client.current_state=Base;
    cutscenePercent=150;cutsceneColor="BLUE";draw();
    assert(drawn[0].at.Height>originalMovieHeight && drawn[0].color==pilotColour && outlineDraws==8);
    assert(movieFont.GetLineHeight()==originalMovieHeight);
    cutscenePercent=100;cutsceneColor="white";checkCinema();
    puts("PASS: real GDI scaling, live changes, wrapping, font isolation, resolution reset and handle count");
    for (auto state : {Base, Briefing}) {
        g_client.current_state=state;checkCinema();
    }
    g_client.current_state=Space;
    G_SpaceApp.bSpaceReady=true;checkCinema();
    G_SpaceApp.bSpaceReady=false;draw();assert(drawn.empty());
    G_SpaceApp.bDockingPending=true;checkCinema();
    G_SpaceApp.bDockingPending=false;
    for (auto camera : {kSpaceCameraStatic,kSpaceCameraDocking,kSpaceCameraScript}) {
        G_SpaceApp.camera=camera;checkCinema();
    }
    SetSpaceMode(AboveRadar);SetCutsceneEnabled(false);draw();assert(drawn.empty());
    G_SpaceApp.camera=Player;draw();checkHud();
    FVoiceMsg scene=kim;scene.Id.Id=CreateID("dx_m09_1340_kim");
    Start(&scene,&scene);Sync(&scene,0,true,false,0);draw();
    assert(drawn[0].text==L"CallThorn");checkHud();
    G_SpaceApp.camera=kSpaceCameraScript;SetCutsceneEnabled(true);checkCinema();
    assert(drawn[0].text==L"CallThorn");
    Stop(&scene);G_SpaceApp.camera=Player;
    puts("PASS: pilot font and tint, no HUD outline, cinematic font and outline restored");
    SetSpaceMode(BelowPortrait);
    Start(&second,&second);Sync(&second,1,true,false,0);draw();
    assert(drawn[0].text==L"A & B");
    G_SpaceApp.camera=kSpaceCameraScript;checkCinema();assert(drawn[0].text==L"A & B");
    G_SpaceApp.camera=Player;draw();assert(!drawn[0].at.Field10);
    puts("PASS: base, briefing, launch, docking, static camera, CallThorn, RevertCam and both XML labels");
    Sync(&second,1.5,true,false,0);draw();assert(drawn[0].text==L"Chrysanthemum, status.");
    Sync(&second,2,true,false,0);draw();assert(drawn.size()==2);
    assert(drawn[0].text+L" "+drawn[1].text==L"This line wraps below the comm portrait. Keep flying.");
    Stop(&second);draw();assert(drawn.size()==1);
    kim.file="Audio\\MOD_ENG\\echo_m09\\dx_m09_0840_kim.wav";
    Start(&kim,&kim);Sync(&kim,0,true,false,0);draw();
    assert(drawn[0].text==L"Chrysanthemum, status.");
    SetCutsceneEnabled(true);
    Archetype::ISound movie;Start(&movie,&movie);Sync(&movie,0,true,false,0);draw();
    assert(drawn[0].text==L"Movie" && drawn[0].at.Y>600 && drawn[0].at.Field10==1);
    SetCutsceneEnabled(false);draw();assert(drawn[0].text==L"Chrysanthemum, status.");
    Stop(&movie);Stop(&kim);draw();assert(drawn.empty());
    Shutdown();
    puts("PASS: Voice + Msg, WAV fallback, source priority, dynamic intervals, both HUD zones, pause and stop");
    for(int i=1;i<argc;++i) {
        if(!ReadXml(argv[i],db,error)) {std::wcerr<<error<<L"\n";return 1;}
        assert(!db.files.empty() || !db.voices.empty());
        if(i==1) { assert(db.files.size()==896); assert(db.files.at(L"mod/m01/m01_intro_0010_trent.wav").text.front()==L'\u041f'); }
        std::wcout<<L"Parsed "<<db.files.size()<<L" files, "<<db.voices.size()<<L" voice messages: "<<argv[i]<<L"\n";
    }
    CFLIDMaker::Shutdown();
    std::cout<<"PASS: keys, UTF IDs, intervals, entities, invalid XML, DTD rejection and atomic load\n";
}
'''
code=code.replace('// CAMERA_IMPLEMENTATION',cinematic)
code=code.replace('// FONT_IMPLEMENTATION',font)
code=code.replace('// ID_IMPLEMENTATION',ids).replace('// CLIENT_IMPLEMENTATION',client)
test.write_text(code,encoding='utf-8')
vc = Path('C:/Program Files/Microsoft Visual Studio/18/Community/VC/Tools/MSVC/14.51.36231')
sdk = Path('C:/Program Files (x86)/Windows Kits/10')
version = '10.0.26100.0'
env = os.environ.copy()
env['INCLUDE'] = ';'.join(map(str, [vc/'include']+[sdk/'Include'/version/x for x in ('ucrt','shared','um','winrt')]))
env['LIB'] = ';'.join(map(str, [vc/'lib/x86']+[sdk/'Lib'/version/x/'x86' for x in ('ucrt','um')]))
subprocess.run([str(vc/'bin/Hostx64/x86/cl.exe'), '/nologo','/std:c++17','/EHsc','/W4','/WX',
                '/I'+str(root/'src/freelancer/Client'), '/I'+str(root/'src/include'), str(test),
                '/Fecheck.exe','/link','ole32.lib','gdi32.lib','user32.lib'],cwd=out,env=env,check=True)
game=Path('D:/Games/FL_MOD')
subprocess.run([out/'check.exe', game/'BUILDS/RU_NORMAL/EXE/subtitles.xml',
                game/'bin/subtitles_ru.xml',game/'bin/subtitles_en.xml'],cwd=out,check=True)
subprocess.run([str(out/'check.exe'),'--saved-off'],cwd=out,check=True)
(out/'PerfOptions.ini').write_text('[Subtitles]\ncutscenes = 0\nspace = 9\n')
subprocess.run([str(out/'check.exe'),'--invalid'],cwd=out,check=True)
print('PASS: independent space and cutscene settings, restart and invalid value')
