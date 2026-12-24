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
client = native[native.index('namespace NativeSubtitles'):]
code = r'''
#define NOMINMAX
#define _CRT_SECURE_NO_WARNINGS
#include <windows.h>
#include <cstdio>
#include <cstring>
#include <cassert>
#include <fstream>
#include <filesystem>
#include <iostream>
#include <memory>
#include "common_exports.h"
#undef COMMON_API
#define COMMON_API
#include "common_id.h"
#include "dacom.h"
#define FDUMP(...) ((void)0)
#include "language_fonts.cpp"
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
unsigned outlineTint=0;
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
unsigned NomadConfigString(char const*,char const* key,char const* fallback,char* name,size_t count){
    if (!strcmp(key,"subtitles_xml") && (!strcmp(fallback,"subtitles_ru.xml") || !strcmp(fallback,"subtitles_en.xml"))) {
        sprintf_s(name,count,"D:/Games/FL_MOD/bin/%s",fallback);
        return unsigned(strlen(name));
    }
    strcpy_s(name,count,fallback);
    return unsigned(strlen(name));
}
char const* NomadExeDirectory(){return R"(__DATA_PATH__)";}
bool englishInterface=false;
char const* NomadLegacyLanguage(){return englishInterface ? "en" : "ru";}
char const* NomadDifficulty(){return "normal";}
unsigned NomadLegacyLanguageString(char const*, char const*, char* name, size_t count){
    sprintf_s(name,count,"D:/Games/FL_MOD/bin/subtitles_%s.xml",NomadLegacyLanguage());
    return unsigned(strlen(name));
}
float NomadConfigFloat(char const*,char const*,float value){return value;}
int NomadConfigInt(char const*,char const*,int value){return value;}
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
    if((testTint & 0x00ffffffu)==0){++outlineDraws;outlineTint=testTint;}
    else drawn.push_back({*at,line->text,testTint});
}
#include "story_language.cpp"
// CLIENT_IMPLEMENTATION
using namespace NativeSubtitles;
using namespace StoryLanguage;
void SelectLanguage(int choice) {
    StoryLanguage::Select(choice);
    NativeSubtitles::RefreshLanguage();
}
void CheckSpaceDefaults() {
    assert(GetSpaceMode()==AboveRadar);
    assert(Get(SpaceSize)==120 && Get(SpaceFont)==Square && Get(SpaceColor)==Blue);
    assert(Get(SpaceTransparency)==30);
}
int wmain(int argc, wchar_t** argv) {
    StoryLanguage::Initialize();
    if(argc==2 && std::wstring(argv[1])==L"--partial") {
        assert(GetSpaceMode()==SpaceOff && !AreaEnabled(L"Ingame"));
        assert(Get(SpaceSize)==120 && Get(SpaceTransparency)==30);
        assert(Get(SpaceFont)==Square && Get(SpaceColor)==Green);
        assert(CutsceneEnabled() && Get(CutsceneSize)==100);
        return 0;
    }
    if(argc==2 && std::wstring(argv[1])==L"--saved-off") {
        assert(!CutsceneEnabled());
        assert(!AreaEnabled(L"Cinematic"));
        assert(GetSpaceMode()==BelowPortrait && AreaEnabled(L"Ingame"));
        assert(StoryLanguage::Get()==French);
        assert(Get(SpaceTransparency)==60 && Get(CutsceneTransparency)==35);
        assert(Get(SpaceSize)==85 && Get(SpaceFont)==Smooth && Get(SpaceColor)==Yellow);
        assert(Get(CutsceneSize)==125 && Get(CutsceneFont)==Square && Get(CutsceneColor)==Pink);
        return 0;
    }
    if(argc==2 && std::wstring(argv[1])==L"--invalid") {
        assert(StoryLanguage::Get()==GameLanguage);
        CheckSpaceDefaults();
        assert(!CutsceneEnabled() && Get(CutsceneTransparency)==0);
        assert(Get(CutsceneSize)==100 && Get(CutsceneFont)==Smooth && Get(CutsceneColor)==White);
        return 0;
    }
    assert(AddFontResourceExW(L"D:/Games/FL_MOD/DATA/FONTS/agency_fb_cyr.ttf",FR_PRIVATE,nullptr)>0);
    hudFont.SetName("Normal");
    movieFont.SetName("ConfirmPlayerText");
    assert(hudFont.Init({"Agency FB Cyrillic",.0345f,false,false,false}));
    assert(movieFont.Init({"Arial",.035f,false,false,false}));
    assert(CutsceneEnabled() && AreaEnabled(L"Cinematic"));
    CheckSpaceDefaults();
    Set(SpacePosition, SpaceOff);
    assert(!AreaEnabled(L"Ingame") && !AreaEnabled(L"Ingame_NN") && !AreaEnabled(L"Ingame_BG"));
    assert(AreaEnabled(L"News") && AreaEnabled(L"Cinematic"));
    Set(SpacePosition, AboveRadar);Set(SpacePosition, 10);assert(GetSpaceMode()==AboveRadar);
    Set(Cutscenes, false);
    assert(!AreaEnabled(L"Cinematic") && AreaEnabled(L"Ingame"));
    Set(Cutscenes, true);assert(AreaEnabled(L"Cinematic"));
    Set(Cutscenes, false);
    assert(StoryLanguage::Get()==GameLanguage);
    SelectLanguage(French);
    Set(SpacePosition,BelowPortrait);
    Set(SpaceTransparency,60);Set(CutsceneTransparency,35);
    Set(SpaceSize,85);Set(SpaceFont,Smooth);Set(SpaceColor,Yellow);
    Set(CutsceneSize,125);Set(CutsceneFont,Square);Set(CutsceneColor,Pink);
    FILE* prefs=nullptr;fopen_s(&prefs,"PerfOptions.ini","w");assert(prefs);
    WritePreferences(prefs);fclose(prefs);
    for (auto setting : {SpacePosition, SpaceSize, SpaceFont, SpaceColor, SpaceTransparency})
        Set(setting,Default(setting));
    CheckSpaceDefaults();
    assert(!CutsceneEnabled() && Get(CutsceneTransparency)==35 && Get(CutsceneSize)==125);
    assert(Get(CutsceneFont)==Square && Get(CutsceneColor)==Pink && StoryLanguage::Get()==French);
    SelectLanguage(GameLanguage);
    for (auto setting : {CutsceneSize, CutsceneFont, CutsceneColor, CutsceneTransparency})
        Set(setting,Default(setting));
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
    char const* data = R"(__DATA_PATH__)";
    for (auto locale : {"", "ru", "en-US", "ru-RU", "en"})
    {
        LanguageFonts::Initialize(data, locale);
        assert(!strcmp(LanguageFonts::InterfaceFace("Agency FB Cyrillic"), "Agency FB Cyrillic"));
        assert(!strcmp(LanguageFonts::InterfaceFace("Arial"), "Arial"));
        LanguageFonts::Shutdown();
    }
    for (auto locale : {"de", "fr-FR", "bg", "cs", "sr-Cyrl"})
    {
        LanguageFonts::Initialize(data, locale);
        assert(!strcmp(LanguageFonts::InterfaceFace("Agency FB Cyrillic"), "Sofia Sans Extra Condensed"));
        assert(!strcmp(LanguageFonts::InterfaceFace("Arial"), "Arial"));
        assert(!strcmp(LanguageFonts::InterfaceFace("Custom"), "Custom"));
        LanguageFonts::Shutdown();
    }
    LanguageFonts::Initialize(data, "zh-Hans");
    assert(!strcmp(LanguageFonts::InterfaceFace("Agency FB Cyrillic"), "Sarasa Mono SC"));
    assert(!strcmp(LanguageFonts::InterfaceFace("Arial"), "Sarasa Mono SC"));
    assert(!strcmp(LanguageFonts::SubtitleFace(L"en",false),"Agency FB Cyrillic"));
    LanguageFonts::Shutdown();

    LanguageFonts::Initialize(data, "en");
    auto checkFace = [&](char const* lang, char const* face, wchar_t const* sample) {
        auto xml = std::string("<Subtitles language='") + lang + "'/>";
        assert(load(xml.c_str()));
        for (auto position : {true,false})
        {
            auto* font = SubtitleFont(position,db.language);
            assert(font && font != &movieFont && font != &hudFont);
            HDC dc = CreateCompatibleDC(nullptr);
            auto old = SelectObject(dc, font->Slot03());
            char actual[LF_FACESIZE] = {};
            assert(GetTextFaceA(dc,LF_FACESIZE,actual) && !strcmp(actual,face));
            int const count = int(wcslen(sample));
            WORD glyphs[64];
            assert(GetGlyphIndicesW(dc,sample,count,glyphs,GGI_MARK_NONEXISTING_GLYPHS)==DWORD(count));
            for (int i=0;i<count;++i) assert(glyphs[i]!=0xffff && glyphs[i]!=0);
            SelectObject(dc,old);
            DeleteDC(dc);
        }
        Shutdown();
    };
    Set(CutsceneFont,Square);
    checkFace("bg","Sofia Sans Extra Condensed",L"\u041f\u044a\u0442\u044f\u0442 \u045d");
    Set(CutsceneFont,Smooth);
    checkFace("zh-Hans","Sarasa Mono SC",L"\u4efb\u52a1\u822a\u8def\u70b9");
    assert(!strcmp(hudFont.GetLogFont()->lfFaceName,"Agency FB Cyrillic"));
    assert(!strcmp(movieFont.GetLogFont()->lfFaceName,"Arial"));
    assert(Entries.language.empty());
    Archetype::ISound intro;
    intro.file="Audio\\MOD_ENG\\m01\\m01_intro_0010_trent.wav";
    Profile alaric{CreateID("echo_m01"),{}};
    FVoiceMsg radio;radio.Owner=&alaric;radio.Id.Id=CreateID("dx_m01_0010_alaric");
    Archetype::ISound nextMission;nextMission.file="Audio\\MOD\\m02\\m02_offer_0010_trent.wav";
    Set(Cutscenes,true);
    Start(&radio,&radio);
    Start(&intro,&intro);
    Start(&nextMission,&nextMission);
    Sync(&intro,0.25,true,false,0);
    assert(Playing.size()==3);
    auto const* m02=Playing.at(&nextMission).play.entry;
    auto const* m01=Playing.at(&intro).play.entry;
    assert(m01==Entries.FindFile(L"mod/m01/m01_intro_0010_trent.wav"));
    for (int language : {German,French,SimplifiedChinese,Bulgarian,English,Russian,GameLanguage}) {
        SelectLanguage(language);
        auto const& pack=language==GameLanguage ? Entries : Translation;
        auto& current=Playing.at(&intro);
        assert(current.play.entry==pack.FindFile(L"mod/m01/m01_intro_0010_trent.wav"));
        assert(current.play.entry==pack.FindFile(L"mod_eng/m01/m01_intro_0010_trent.wav"));
        assert(current.play.time==.25 && current.play.started);
        assert(Playing.at(&radio).play.entry==&pack.voices.at({alaric.id,radio.Id.Id}));
        if(language>=German) {
            assert(pack.files.size()==Entries.files.size() && pack.voices.size()==Entries.voices.size());
            assert(Playing.at(&nextMission).play.entry==pack.FindFile(L"mod/m02/m02_offer_0010_trent.wav"));
            assert(Playing.at(&nextMission).translated);
            for (auto const& item : pack.files) {
                assert(item.first.find(L"mod/")==0);
                assert(pack.FindFile(L"mod_eng/"+item.first.substr(4))==&item.second);
            }
        }
        drawn.clear();Draw();
        assert(drawn.size()==1 && drawn[0].text==current.play.entry->text);
        if(language==English) assert(drawn[0].text==L"Good day, everyone.");
        if(language==SimplifiedChinese) assert(drawn[0].text==L"\u5404\u4f4d\u597d\u554a\u3002");
        if(language==GameLanguage) {
            assert(current.play.entry==m01 && Translation.files.empty());
            assert(Playing.at(&nextMission).play.entry==m02 && !Playing.at(&nextMission).translated);
        }
    }
    Shutdown();
    englishInterface=true;
    SelectLanguage(French);
    intro.file="Audio\\MOD\\m01\\m01_intro_0010_trent.wav";
    Start(&intro,&intro);
    Start(&nextMission,&nextMission);
    Start(&radio,&radio);
    assert(Playing.at(&intro).play.entry->text==L"Bonjour \u00e0 tous.");
    assert(Playing.at(&nextMission).play.entry==Translation.FindFile(L"mod_eng/m02/m02_offer_0010_trent.wav"));
    assert(Playing.at(&nextMission).play.entry && Playing.at(&nextMission).translated);
    assert(Playing.at(&radio).translated);
    // Simulate a partial translation now that the real packs include mission 2.
    Translation.files.erase(L"mod/m02/m02_offer_0010_trent.wav");
    Playing.at(&nextMission).SelectText();
    assert(Playing.at(&nextMission).play.entry==Entries.FindFile(L"mod_eng/m02/m02_offer_0010_trent.wav"));
    assert(!Playing.at(&nextMission).translated);
    SelectLanguage(GameLanguage);
    assert(Playing.at(&intro).play.entry->text==L"Good day, everyone.");
    assert(!Playing.at(&radio).translated);
    Shutdown();
    englishInterface=false;
    Loaded=true; // The following tests supply their own database.
    puts("PASS: real mission XML, all subtitle choices, both audio paths, mid-line changes and fallback");
    {
        Preview sample;
        wcscpy_s(sample.text,L"\u8fc7\u573a\u52a8\u753b\u5b57\u5e55\u793a\u4f8b");
        drawn.clear();
        sample.Draw(10,100,520,38,false,{100,Square,White,0,SimplifiedChinese});
        assert(drawn.size()==1 && drawn[0].text==sample.text);
        wcscpy_s(sample.text,L"Exemple de sous-titres");
        drawn.clear();
        sample.Draw(10,100,520,38,false,{100,Square,White,0,French});
        assert(drawn.size()==1 && drawn[0].text==sample.text);
    }
    LanguageFonts::Shutdown();
    puts("PASS: private locale fonts, separate XML language, real GDI faces and glyphs");
    assert(load("<Subtitles><Dynamic AudioFile='test.wav' TextArea='Cinematic'><Part Start='1:02.5' End='1:03'>A &amp; B</Part></Dynamic></Subtitles>"));
    assert(db.files.at(L"test.wav").At(62.5)==L"A & B");
    assert(!load("<Subtitles><Static AudioFile='test.wav' TextArea='Cinematic'>bad"));
    assert(db.files.at(L"test.wav").At(62.5)==L"A & B"); // failed parse is atomic
    assert(load(R"(<Subtitles>
        <Static AudioFile="MOD\line.wav" TextArea="Cinematic">first</Static>
        <Static AudioFile="MOD_ENG\line.wav" TextArea="Cinematic">second</Static>
    </Subtitles>)"));
    assert(db.FindFile(L"mod/line.wav")->text==L"first");
    assert(db.FindFile(L"mod_eng/line.wav")->text==L"second");
    assert(!db.FindFile(L"another/line.wav"));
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
    Start(&kim,&kim);draw();assert(drawn.empty());
    Sync(&kim,0,true,false,0);
    CheckSpaceDefaults();
    SetRadarPosition(683,579);draw();
    assert(drawn.size()==1 && drawn[0].color==ColorTint(Blue,30));
    assert(drawn[0].at.Field10==1 && drawn[0].at.Height>hudFont.GetLineHeight());
    assert(drawn[0].at.Y+drawn[0].at.Height<579);
    Set(SpacePosition, BelowPortrait);
    Set(SpaceSize,100);Set(SpaceTransparency,25);
    SetPortraitPosition(25,156);draw();
    assert(drawn.size()==1 && drawn[0].text==L"Chrysanthemum, status.");
    auto pos=drawn[0].at;
    assert(pos.X==25 && pos.Y>=187 && pos.Y<216 && pos.X+pos.Scale<=263 && !pos.Field10);
    checkHud();
    int const pilotHeight=hudFont.GetLineHeight();
    int const originalMovieHeight=movieFont.GetLineHeight();
    DWORD const handles=GetGuiResources(GetCurrentProcess(),GR_GDIOBJECTS);
    {
        Preview cutscene, space;
        wcscpy_s(cutscene.text,L"\u041f\u0440\u0438\u043c\u0435\u0440 \u0441\u0443\u0431\u0442\u0438\u0442\u0440\u043e\u0432 \u0432 \u043a\u0430\u0442\u0441\u0446\u0435\u043d\u0435");
        wcscpy_s(space.text,L"\u041f\u0440\u0438\u043c\u0435\u0440 \u0441\u0443\u0431\u0442\u0438\u0442\u0440\u043e\u0432 \u0432 \u043a\u043e\u0441\u043c\u043e\u0441\u0435");
        for (unsigned h : {600u,768u,1080u,1440u,2160u}) {
            G_RenderSurfaceHeight=h;G_RenderSurfaceWidth=h*16/9;++G_FontLayoutGeneration;
            int const width=int(h*.676f), height=int(h*.0494f);
            for (int face : {Square,Smooth}) for (int size : {50,100,150,200}) {
                drawn.clear();outlineDraws=0;
                cutscene.Draw(10,100,width,height,false,{size,face,Pink,50});
                space.Draw(10,330,width,height,true,{size,face,Blue,25});
                assert(drawn.size()==2 && testTint==42 && outlineDraws==8 && outlineTint==0x80000000u);
                assert(drawn[0].text==cutscene.text && drawn[1].text==space.text);
                assert(drawn[0].color==ColorTint(Pink,50) && drawn[1].color==pilotColour);
                for(auto const& sample:drawn) {
                    assert(sample.at.Height>0 && sample.at.Height<=height && sample.at.Field10==1);
                    assert(sample.at.Scale==width);
                    if (size==100) assert(sample.at.Height==(face==Square?hudFont:movieFont).GetLineHeight());
                }
            }
        }
        drawn.clear();outlineDraws=0;
        cutscene.Draw(10,100,520,38,false,{125,Square,Green,100});
        assert(drawn.empty() && !outlineDraws);
        G_RenderSurfaceWidth=1366;G_RenderSurfaceHeight=768;++G_FontLayoutGeneration;
    }
    assert(GetGuiResources(GetCurrentProcess(),GR_GDIOBJECTS)==handles);
    draw();checkHud();
    puts("PASS: preview samples, size fitting, tint, transparency and playback isolation");
    Set(SpaceFont,Smooth);draw();
    assert(LastBaseFont==&movieFont && outlineDraws==0 && drawn[0].color==pilotColour);
    Set(SpaceTransparency,100);draw();assert(drawn.empty() && !outlineDraws);
    Set(SpaceTransparency,50);draw();assert((drawn[0].color>>24)==128);
    Set(SpaceTransparency,0);
    for(int color=White;color<=Pink;++color){
        Set(SpaceColor,color);draw();
        assert(drawn[0].color==ColorTint(color));
        for(int prev=White;prev<color;++prev)assert(ColorTint(color)!=ColorTint(prev));
    }
    Set(SpaceFont,Square);Set(SpaceSize,175);Set(SpaceColor,White);draw();
    assert(LastBaseFont==&hudFont);
    assert(drawn.size()>1 && drawn[0].at.Height>pilotHeight && drawn[0].color==0xffffffffu);
    assert(hudFont.GetLineHeight()==pilotHeight && outlineDraws==0);
    Set(SpaceTransparency,25);Set(SpaceSize,75);Set(SpaceColor,Blue);draw();
    assert(drawn.size()==1 && drawn[0].at.Height<pilotHeight && drawn[0].color==pilotColour);
    Set(SpaceSize,201);Set(SpaceColor,100);Set(SpaceSize,0);
    assert(Get(SpaceSize)==75 && Get(SpaceColor)==Blue);
    for(int i=0;i<100;++i){Set(SpaceSize,70+i);draw();}
    Set(SpaceSize,100);draw();checkHud();
    assert(GetGuiResources(GetCurrentProcess(),GR_GDIOBJECTS)==handles);
    Set(SpacePosition, AboveRadar);SetRadarPosition(683,579);draw();
    pos=drawn[0].at;
    assert(pos.Field10==1 && pos.X>=282 && pos.X+pos.Scale<=1090 && pos.X+pos.Scale/2==683);
    assert(pos.Y>530 && pos.Y+pos.Height<579);
    checkHud();
    ReserveCruiseCaption();SetRadarPosition(683,579);draw();
    assert(drawn[0].at.Y+pos.Height<pos.Y);
    SetRadarPosition(600,490);draw();assert(drawn[0].at.Y+pos.Height<490);
    draw();assert(drawn[0].at.Y==pos.Y); // no stale HUD anchor
    Set(SpaceTransparency,0);Set(SpaceSize,125);Set(SpaceColor,White);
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
    Set(SpaceTransparency,25);Set(SpaceSize,100);Set(SpaceColor,Blue);draw();checkHud();
    testPaused=true;draw();assert(drawn.empty());testPaused=false;
    Set(SpacePosition, SpaceOff);draw();assert(drawn.empty());
    Set(Cutscenes, true);
    auto checkCinema=[&](){
        draw();
        assert(drawn.size()==1 && drawn[0].at.Field10==1 && drawn[0].at.Y>600);
        assert(drawn[0].color==0xffffffffu && drawn[0].at.Height==movieFont.GetLineHeight() && outlineDraws==8);
    };
    g_client.current_state=Base;
    Set(CutsceneTransparency,100);draw();assert(drawn.empty() && !outlineDraws);
    Set(CutsceneTransparency,50);draw();
    assert(drawn[0].color==0x80ffffffu && outlineDraws==8 && outlineTint==0x80000000u);
    Set(CutsceneTransparency,0);
    Set(CutsceneFont,Square);Set(CutsceneColor,Green);draw();
    assert(LastBaseFont==&hudFont && drawn[0].color==ColorTint(Green) && outlineDraws==8);
    Set(CutsceneFont,Smooth);Set(CutsceneSize,150);Set(CutsceneColor,Blue);draw();
    assert(LastBaseFont==&movieFont);
    assert(drawn[0].at.Height>originalMovieHeight && drawn[0].color==ColorTint(Blue) && outlineDraws==8);
    assert(movieFont.GetLineHeight()==originalMovieHeight);
    Set(CutsceneSize,100);Set(CutsceneColor,White);checkCinema();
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
    Set(SpacePosition, AboveRadar);Set(Cutscenes, false);draw();assert(drawn.empty());
    G_SpaceApp.camera=Player;draw();checkHud();
    FVoiceMsg scene=kim;scene.Id.Id=CreateID("dx_m09_1340_kim");
    Start(&scene,&scene);Sync(&scene,0,true,false,0);draw();
    assert(drawn[0].text==L"CallThorn");checkHud();
    G_SpaceApp.camera=kSpaceCameraScript;Set(Cutscenes, true);checkCinema();
    assert(drawn[0].text==L"CallThorn");
    Stop(&scene);G_SpaceApp.camera=Player;
    puts("PASS: pilot font and tint, no HUD outline, cinematic font and outline restored");
    Set(SpacePosition, BelowPortrait);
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
    Set(Cutscenes, true);
    Archetype::ISound movie;Start(&movie,&movie);Sync(&movie,0,true,false,0);draw();
    assert(drawn[0].text==L"Movie" && drawn[0].at.Y>600 && drawn[0].at.Field10==1);
    Set(Cutscenes, false);draw();assert(drawn[0].text==L"Chrysanthemum, status.");
    Stop(&movie);Stop(&kim);draw();assert(drawn.empty());
    Shutdown();
    puts("PASS: Voice + Msg, WAV fallback, source priority, dynamic intervals, both HUD zones, pause and stop");
    for(int i=1;i<argc;++i) {
        if(!ReadXml(argv[i],db,error)) {std::wcerr<<error<<L"\n";return 1;}
        assert(!db.files.empty() || !db.voices.empty());
        if(i==1) assert(db.files.at(L"mod/m01/m01_intro_0010_trent.wav").text.front()==L'\u0412');
        std::wcout<<L"Parsed "<<db.files.size()<<L" files, "<<db.voices.size()<<L" voice messages: "<<argv[i]<<L"\n";
    }
    CFLIDMaker::Shutdown();
    std::cout<<"PASS: keys, UTF IDs, intervals, entities, invalid XML, DTD rejection and atomic load\n";
}
'''
code=code.replace('__DATA_PATH__',str(root / 'src'))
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
(out/'PerfOptions.ini').unlink(missing_ok=True)
subprocess.run([out/'check.exe', game/'bin/subtitles_ru.xml',game/'bin/subtitles_en.xml'],cwd=out,check=True)
subprocess.run([str(out/'check.exe'),'--saved-off'],cwd=out,check=True)
(out/'PerfOptions.ini').write_text('[Subtitles]\nspace = 0\nspace_color = 3\n')
subprocess.run([str(out/'check.exe'),'--partial'],cwd=out,check=True)
(out/'PerfOptions.ini').write_text('[Subtitles]\ncutscenes = 0\nspace = 9\n'
    'language = 99\nspace_transparency = -1\ncutscene_transparency = 105\n'
    'space_color = 5\nspace_font = -1\nspace_size_percent = 201\n'
    'cutscene_color = -1\ncutscene_font = 2\ncutscene_size_percent = 49\n')
subprocess.run([str(out/'check.exe'),'--invalid'],cwd=out,check=True)
print('PASS: above radar at 120%, blue square font, 30% transparency, reset, restart, partial and invalid settings')
