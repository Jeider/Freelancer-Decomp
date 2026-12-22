#include "RP9ShaderStartup.h"
#include <cassert>

int main(int argc, char** argv)
{
    assert(argc == 3);
    std::string Directory = argv[1], Error;
    assert(SetEnvironmentVariableA("FREELANCER_SHADER_CACHE_DIR", argv[2]));
    std::vector<Rp9Startup::FJob> Jobs, Effects;
    if (!Rp9Startup::Build(Directory, Jobs, Error, 3, 3, 3))
    {
        puts(Error.c_str());
        return 1;
    }
    bool Wall = false;
    for (auto& Job : Jobs)
    {
        if (!Job.Optional)
            continue;
        if (Job.Name == "energy_wall.hlsl" && !strcmp(Job.Entry, "PSOpen"))
            Wall = true;
        Effects.push_back(Job);
    }
    assert(Wall && !Effects.empty());
    for (int Pass = 0; Pass < 2; ++Pass)
    {
        std::vector<Rp9Startup::Result> Results;
        auto Progress = [](unsigned, unsigned) { return true; };
        assert(Rp9Startup::Prepare(Effects, Directory, Results, Progress));
        unsigned Hits = 0;
        for (size_t I = 0; I < Effects.size(); ++I)
        {
            auto& R = Results[I];
            if (FAILED(R.Hr) || R.Code.empty())
            {
                printf("%s %s %s\n", Effects[I].Name.c_str(), Effects[I].Entry, R.Message.c_str());
                return 1;
            }
            if (R.Hit)
                ++Hits;
        }
        printf("PASS %u programs including PSOpen, %u cache hits\n", unsigned(Effects.size()), Hits);
        assert(!Pass || Hits == Effects.size());
    }
}
