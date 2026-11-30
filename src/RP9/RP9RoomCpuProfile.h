#pragma once
#include <windows.h>
#include <cstdint>

// Read-only PDB diagnostics for base rendering. No file I/O, GPU queries or
// waits in the render thread. Sections are inclusive (e.g. Draw includes State).
enum class ERoomCpuSection { Frame, Draw, State, MaterialSelect, MaterialBind,
    ShadowBegin, ShadowBind, ShadowEnd, Contact, DeviceDraw, IndexUpload, Count };
struct FRoomCpuSample { std::int64_t Ticks=0; unsigned Calls=0; };
struct FRoomCpuProfile {
    bool Active=false;
    std::int64_t Start=0,Frequency=0;
    unsigned Frames=0;
    FRoomCpuSample Current[(unsigned)ERoomCpuSection::Count]={};
    FRoomCpuSample Completed[(unsigned)ERoomCpuSection::Count]={};
    static std::int64_t Now(){LARGE_INTEGER t;QueryPerformanceCounter(&t);return t.QuadPart;}
    void Frame(bool begin) {
        if(begin && !Active) {
            if(!Frequency){LARGE_INTEGER f;QueryPerformanceFrequency(&f);Frequency=f.QuadPart;}
            for(auto& s:Current)s={};Start=Now();Active=true;
        } else if(!begin && Active) {
            Current[0]={Now()-Start,1};Active=false;
            for(unsigned i=0;i<(unsigned)ERoomCpuSection::Count;++i)Completed[i]=Current[i];
            ++Frames;
        }
    }
};
extern FRoomCpuProfile G_RoomCpuProfile;
struct FRoomCpuScope {
    ERoomCpuSection Section;std::int64_t Start;
    explicit FRoomCpuScope(ERoomCpuSection s):Section(s),Start(G_RoomCpuProfile.Active?FRoomCpuProfile::Now():0){}
    ~FRoomCpuScope(){Stop();}
    void Stop(){if(Start){auto& s=G_RoomCpuProfile.Current[(unsigned)Section];s.Ticks+=FRoomCpuProfile::Now()-Start;++s.Calls;Start=0;}}
};
