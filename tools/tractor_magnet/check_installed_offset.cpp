// Read the user's real equipment through the installed Common DLL, headless.
#include "common_archetype.h"
#include "common_id.h"
#include "tractor_magnet.h"
#include "DALib.h"
#include <windows.h>
#include <cstdio>
#include <cmath>

int main(int argc,char** argv) {
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
    setvbuf(stdout,nullptr,_IONBF,0);
    if(argc!=3||!DALib::Startup(nullptr,"check_dacom.ini"))return 1;
    DALib::OpenData(argv[1]);
    int result=Archetype::LoadEquipment(argv[2],false,nullptr);
    auto* arch=dynamic_cast<Archetype::Tractor*>(Archetype::GetEquipment(CreateID("tractor01")));
    if(!arch){std::printf("FAIL equipment load result=%d\n",result);return 2;}
    using Read=TractorMagnet::Settings const& (__cdecl*)(Archetype::Tractor const&);
    auto read=reinterpret_cast<Read>(GetProcAddress(GetModuleHandleW(L"Common.dll"),
        "?GetSettings@TractorMagnet@@YAABUSettings@1@ABUTractor@Archetype@@@Z"));
    if(!read)return 3;
    auto const& s=read(*arch);
    std::printf("tractor01: force=%.9g offset=(%.9g, %.9g, %.9g) range=%.9g max_length=%.9g\n",
        s.force,s.offset[0],s.offset[1],s.offset[2],s.range,arch->MaxLength);
    if(s.force!=200||s.offset[0]!=0||s.offset[1]!=0||s.offset[2]!=-100)return 4;
    std::puts("PASS: installed DLL reads the user's 100 m hold offset from the real INI");
}
