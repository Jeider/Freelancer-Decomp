#include "dacom.h"
#include "dacom_iids.h"
#include "engine/engbase.h"
#include "dalib_core.h"
#include "readfile.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <cstdarg>
#include <initializer_list>
namespace DALib { DALIB_API extern ICOManager* Dacom; DALIB_API extern IFileSystem* Data; }
static void __cdecl logDump(int,const char* fmt,...){va_list a;va_start(a,fmt);std::vfprintf(stderr,fmt,a);va_end(a);}
static void need(bool ok,const char* msg){if(!ok){std::fprintf(stderr,"FAIL %s\n",msg);std::exit(1);}}
static void* find(IEngine* e,void* root,const char* name){
    FEngineName n={};e->GetInstanceName(&n,root);
    if(n.Text&&!std::strcmp(n.Text,name))return root;
    void* it=G_InvalidEngineHandle;
    while((it=e->GetRelatedInstance(root,1,it))!=G_InvalidEngineHandle){
        void* child=find(e,it,name);if(child!=G_InvalidEngineHandle)return child;
    }
    return G_InvalidEngineHandle;
}
int main(int argc,char**argv){
    setvbuf(stdout,nullptr,_IONBF,0);SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
    need(argc==4,"ini, CMP, expected missing count");FDUMP=logDump;
    DALib::Dacom=DACOM_Acquire();need(DALib::Dacom->SetINIConfig(argv[1],0)>=0,"DACOM init");
    char loaded[MAX_PATH]={};GetModuleFileNameA(GetModuleHandleA("EngBase.dll"),loaded,MAX_PATH);
    std::printf("ENGBASE %s\n",loaded);
    DALib::OpenData(".");need(DALib::Data!=nullptr,"filesystem");
    struct Desc{unsigned long size;const char* name;}desc={8,"Engine"};IEngine* e=nullptr;
    need(DALib::Dacom->CreateInstance((AGGDESC*)&desc,(void**)&e)>=0,"Engine");
    need(e->LoadEngineComponents(nullptr)>=0,"components");IAnimation2* a=nullptr;
    need(e->QueryInterface(Iids::Animation2,(void**)&a)>=0,"Animation");e->SetFilesystem(DALib::Data);
    IFileSystem* fs=nullptr;need(e->CreateFileSystem(argv[2],(void**)&fs,nullptr)>=0&&fs,"CMP filesystem");
    FEngineName name={argv[2],DACOM_CRC::GetCRC32(argv[2])};void* arch=e->CreateArchetypeHandle(&name,fs);
    need(arch&&arch!=G_InvalidEngineHandle,"archetype");
    fs->OpenNode("\\");void* script=a->OpenScript(fs);need(script&&script!=G_InvalidEngineHandle,"script");
    void* root=e->CreateInstance(arch,nullptr);need(root&&root!=G_InvalidEngineHandle,"instance");
    const char* names[]={"bf28_crown_lod1","bf28_cargo_port_lift","bf28_cargo_star_lift"};
    int missing=0;
    for(auto part:names){void* p=find(e,root,part);bool absent=p==G_InvalidEngineHandle;
        std::printf("PART %s %s\n",part,absent?"MISSING":"FOUND");missing+=absent;}
    need(missing==std::atoi(argv[3]),"expected missing parts");
    if(missing==0){
        for(auto part:{"baydoor01_lod1","baydoor02_lod1"}){
            void* p=find(e,root,part);need(p!=G_InvalidEngineHandle,"baydoor exists");
            FEngineName parent={};e->GetInstanceName(&parent,e->GetInstanceParent(p));
            const char* expected=!std::strcmp(part,"baydoor01_lod1")?"bf28_cargo_star_lift":"bf28_cargo_port_lift";
            need(parent.Text&&!std::strcmp(parent.Text,expected),"native door parent");
        }
        for(auto action:{"Sc_launch extend","Sc_open baydoor"}){
            auto playback=a->PlayScript(script,root,action,nullptr,nullptr);need(playback!=~0ul,"playback");
            float duration=a->GetScriptDuration(AsOpaqueDword(playback));need(duration>0,"duration");
            a->EvalPlayback(playback,0,0,1,nullptr,AsOpaqueDword(1.f),AsOpaqueDword(1.f),nullptr);
            for(unsigned frame=0;frame<=32;++frame){
                a->MixerWalk((unsigned long)root,frame?duration/32.f:0);e->UpdateInstance(root,0,nullptr);
                void* crown=find(e,root,"bf28_crown_lod1");float* m=e->GetInstanceTransform(crown);
                need(m!=nullptr,"crown matrix");for(int k=0;k<12;++k)need(std::isfinite(m[k]),"finite crown");
            }
            a->DestroyScript(AsOpaqueDword(playback));std::printf("PASS %s\n",action);
        }
    }
    e->DestroyInstance(root);a->CloseScript(script);e->ReleaseHandle(arch);
    std::puts("PASS native part enumeration");return 0;
}
