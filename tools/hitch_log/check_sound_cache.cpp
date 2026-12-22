#include "sound_preload.h"
#include <cassert>
#include <chrono>
#include <fstream>
#include <cstdio>

namespace Original
{
    constexpr int kFdumpError = 1, kFdumpWarning = 2;
    void FdumpWavLib(int, int, char const*) {}
    struct IFileSystem
    {
        std::vector<unsigned char> Bytes;
        int CreateMapping(int,int,int,int,int,int) { return 1; }
        intptr_t MapFileView(int,int,int,int,int) const { return intptr_t(Bytes.data()); }
        unsigned GetSize(int,int) const { return Bytes.size(); }
        void CloseFile(unsigned) {}
    };
    #include "reference.inl"
    struct Compare : FWavSink
    {
        SoundPreload::Clip* Clip;
        unsigned char Consume(const unsigned short* Format, const void* Data, unsigned long N) override
        {
            assert(!memcmp(Format, Clip->Format, 8));
            assert(N == Clip->Bytes.size() && !memcmp(Data, Clip->Bytes.data(), N));
            return 1;
        }
    };
}

int main()
{
    using namespace SoundPreload;
    Cache Workers;
    auto Cancelled = std::make_shared<Bank>(24 * MiB);
    std::weak_ptr<Bank> Previous = Cancelled;
    std::ifstream Input("paths.txt");
    std::string File;
    std::vector<std::string> Names;
    while (std::getline(Input, File))
    {
        if (File.empty())
            continue;
        Workers.Add(Cancelled, File.c_str(), File.c_str());
        Names.push_back(File);
    }
    assert(!Names.empty());
    Cancelled.reset();
    auto Test = std::make_shared<Bank>(80 * MiB);
    auto Start = GetTickCount64();
    for (auto const& Path : Names)
    {
        Workers.Add(Test, Path.c_str(), Path.c_str(), true);
        Workers.Add(Test, Path.c_str(), Path.c_str(), true);
    }
    assert(Test->Files.size() == Names.size());
    for (auto const& Name : Names)
    {
        while (!Test->Find(Name.c_str()))
        {
            if (GetTickCount64() - Start > 8000)
            {
                fprintf(stderr, "timeout: %s\n",Name.c_str());
                return 2;
            }
            Sleep(1);
        }
    }
    printf("%u files ready in %llu ms, %u bytes PCM\n", unsigned(Names.size()), GetTickCount64()-Start,
           80 * MiB - Test->Remaining.load());
    assert(Previous.expired());
    for (auto const& Path : Names)
    {
        std::ifstream Source(Path, std::ios::binary | std::ios::ate);
        Original::IFileSystem Fs;
        Fs.Bytes.resize(size_t(Source.tellg()));
        Source.seekg(0);
        Source.read(reinterpret_cast<char*>(Fs.Bytes.data()),Fs.Bytes.size());
        Original::Compare Verify;
        Verify.Clip = Test->Find(Path.c_str());
        assert(Original::WavLibLoad(&Fs,&Verify));
    }
    if (Original::G_WavLibDriver) acmDriverClose(Original::G_WavLibDriver, 0);
    auto Small = std::make_shared<Bank>(8);
    Workers.Add(Small, "unknown", "does-not-exist.wav");
    Workers.Add(Small, "short", "short.wav");
    Workers.Add(Small, "over-budget", Names.front().c_str());
    for (unsigned i=0; i<2000; ++i)
    {
        if (Small->Files.at("over-budget").use_count() == 1) break;
        Sleep(1);
    }
    Workers.Stop();
    assert(Small->Remaining == 8 && !Small->Find("unknown") && !Small->Find("short") && !Small->Find("over-budget"));
    puts("PASS PCM matches pre-change SoundManager, duplicate, cancelled generation, budget, missing and truncated files");
}
