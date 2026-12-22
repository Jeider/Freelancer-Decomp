#include <windows.h>
#include <mmsystem.h>
#include <mmreg.h>
#include <msacm.h>
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdio>
#include <fstream>
#include <future>
#include <string>
#include <vector>

constexpr int kFdumpError = 1, kFdumpWarning = 2;
struct RuntimeHitchScope { RuntimeHitchScope(char const*, char const*) {} };
void FdumpWavLib(int, int, const char* What) { fprintf(stderr, "%s\n", What); }
struct IFileSystem
{
    std::vector<unsigned char> Bytes;
    int CreateMapping(int,int,int,int,int,int) { return 1; }
    intptr_t MapFileView(int,int,int,int,int) const { return intptr_t(Bytes.data()); }
    unsigned GetSize(int,int) const { return Bytes.size(); }
    void CloseFile(unsigned) {}
};
#include "decoder.inl"

struct Pcm : FWavSink
{
    std::array<unsigned short,4> Format;
    std::vector<unsigned char> Bytes;
    unsigned char Consume(const unsigned short* F, const void* Data, unsigned long N) override
    {
        memcpy(Format.data(), F, sizeof(Format));
        auto P = static_cast<const unsigned char*>(Data);
        Bytes.assign(P,P+N);
        return 1;
    }
};

using Clock = std::chrono::steady_clock;
double Elapsed(Clock::time_point Start)
{
    return std::chrono::duration<double, std::milli>(Clock::now()-Start).count();
}

int main()
{
    auto Start = Clock::now();
    std::ifstream List("paths.txt");
    std::vector<IFileSystem> Files;
    std::string Name;
    while (std::getline(List,Name))
    {
        std::ifstream File(Name, std::ios::binary | std::ios::ate);
        if (!File || File.tellg()<=0) return 1;
        Files.emplace_back();
        auto& Data = Files.back().Bytes;
        Data.resize(size_t(File.tellg()));
        File.seekg(0);
        if (!File.read(reinterpret_cast<char*>(Data.data()),Data.size())) return 2;
    }
    if (Files.empty()) return 3;
    printf("%u files, read %.3f ms (OS cache state unknown)\n",unsigned(Files.size()),Elapsed(Start));
    std::vector<Pcm> Ref(Files.size());
    auto Decode = [&](std::vector<Pcm>& Out, unsigned Offset, unsigned Step)
    {
        for (unsigned I=Offset; I<Files.size(); I+=Step)
            if (!WavLibLoad(&Files[I], &Out[I])) { fprintf(stderr,"decode failed %u\n",I); exit(4); }
        if (G_WavLibDriver) acmDriverClose(G_WavLibDriver,0);
        G_WavLibDriver = nullptr;
    };
    Start = Clock::now();
    Decode(Ref,0,1);
    size_t Total = 0;
    for (auto& Audio : Ref) Total += Audio.Bytes.size();
    printf("serial %.3f ms, %u PCM bytes\n",Elapsed(Start),unsigned(Total));
    double Times[3][5];
    for (int Round=0; Round<5; ++Round)
    for (int Slot=0; Slot<3; ++Slot)
    {
        int Index = (Round+Slot)%3;
        unsigned Count = 1u << Index;
        std::vector<Pcm> Test(Files.size());
        Start = Clock::now();
        std::vector<std::future<void>> Work;
        for (unsigned I=0; I<Count; ++I)
            Work.push_back(std::async(std::launch::async,Decode,std::ref(Test),I,Count));
        for (auto& Job : Work) Job.get();
        Times[Index][Round] = Elapsed(Start);
        for (unsigned I=0; I<Files.size(); ++I)
            if (Ref[I].Format != Test[I].Format || Ref[I].Bytes != Test[I].Bytes) return 5;
    }
    for (unsigned Index=0; Index<3; ++Index)
    {
        auto& Ms = Times[Index];
        std::sort(Ms,Ms+5);
        printf("PASS %u thread(s) 5 runs median %.3f ms [%.3f, %.3f], all PCM data and formats identical\n",
               1u << Index,Ms[2],Ms[0],Ms[4]);
    }
}
