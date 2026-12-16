// Standalone nickname conversion with the same ID maker as the game.
#include <cstdio>
#include <cstring>
#include <string>

#pragma warning(push, 3)
#include "common_exports.h"
#undef COMMON_API
#define COMMON_API
#include "dacom.h"
#define FDUMP(flags, ...) std::fprintf(stderr, __VA_ARGS__)
#include "../../src/Common/common_id.cpp"
#pragma warning(pop)

// common_id.cpp also defines CHARACTER_ID comparisons. Keep those local to the CRT.
int CallDacomStricmp(const char* Left, const char* Right)
{
    return _stricmp(Left, Right);
}

namespace
{
    struct Options
    {
        bool Faction = false;
        bool Hex = false;
        bool Signed = false;
        char Format = 't';
    };

    void Usage()
    {
        std::puts("Usage: createid [-fhm] [-oc|-oi|-om] nickname [nickname ...]\n"
                  "  -f  Calculate 16-bit faction IDs\n"
                  "  -h  Include hexadecimal IDs\n"
                  "  -m  Include signed IDs\n"
                  "  -oc CSV   -oi IONCROSS   -om MiniTrue   (default: tab-separated)\n"
                  "Use base/room for locations. Use -- before nicknames starting with '-'.");
    }

    unsigned int GetId(const char* Name, bool Faction)
    {
        if (Faction)
            return MakeId(Name);

        const char* Slash = std::strchr(Name, '/');
        if (!Slash)
            return CreateID(Name);

        std::string Base(Name, Slash);
        return MakeLocationID(CreateID(Base.c_str()), Slash + 1);
    }

    void PrintId(const char* Name, const Options& Opt)
    {
        const unsigned int Id = GetId(Name, Opt.Faction);
        const int SignedId = static_cast<int>(Id);
        if (Opt.Format == 'i')
        {
            std::printf("%10u = %s, %s\n", Id, Name, Name);
            return;
        }
        if (Opt.Format == 'm')
        {
            std::printf("%10u = \"%s\"", Id, Name);
            if (Opt.Hex)
                std::printf("\t# %#10x", Id);
            if (Opt.Signed)
                std::printf(Opt.Hex ? "  %11d" : "\t# %11d", SignedId);
            std::putchar('\n');
            return;
        }

        const char Separator = Opt.Format == 'c' ? ',' : '\t';
        std::printf("%10u%c", Id, Separator);
        if (Opt.Hex)
            std::printf("%#10x%c", Id, Separator);
        if (Opt.Signed)
            std::printf("%11d%c", SignedId, Separator);
        std::printf(Opt.Format == 'c' ? "\"%s\"\n" : "%s\n", Name);
    }
}

int main(int argc, char** argv)
{
    Options Opt;
    int First = 1;
    for (; First < argc && argv[First][0] == '-' && argv[First][1]; ++First)
    {
        const char* Arg = argv[First];
        if (std::strcmp(Arg, "--help") == 0)
        {
            Usage();
            return 0;
        }
        if (std::strcmp(Arg, "--") == 0)
        {
            ++First;
            break;
        }
        for (const char* Flag = Arg + 1; *Flag; ++Flag)
        {
            switch (*Flag)
            {
            case 'f': Opt.Faction = true; break;
            case 'h': Opt.Hex = true; break;
            case 'm': Opt.Signed = true; break;
            case 'o':
                if (Flag[1] == 'c' || Flag[1] == 'i' || Flag[1] == 'm')
                {
                    Opt.Format = *++Flag;
                    break;
                }
                std::fprintf(stderr, "Expected -oc, -oi or -om.\n");
                return 2;
            default:
                std::fprintf(stderr, "Unsupported option -%c. See --help.\n", *Flag);
                return 2;
            }
        }
    }
    if (First == argc)
    {
        Usage();
        return 2;
    }
    for (int Index = First; Index < argc; ++Index)
        PrintId(argv[Index], Opt);
    CFLIDMaker::Shutdown();
    return 0;
}
