// Load the selected Server.dll in an isolated process and use the same request as the bar.
#define NOMINMAX
#include <windows.h>
#include <cstdio>
#include <cstdarg>
#include <cstring>
#include "dacom.h"
#include "dalib_core.h"
#include "readfile.h"
#include "common_archetype.h"
#include "common_misc.h"
#include "cargo_route_catalog.h"
#include "cargo_route_bridge.h"

namespace DALib {
    DALIB_API extern ICOManager* Dacom;
    DALIB_API extern IFileSystem* Data;
}

struct BeamFixture : Archetype::Munition {
    static void DisableMesh() { BEAM_ARCH_INDEX = 0; }
};

static void __cdecl diagnostic(int, char const* format, ...) {
    if (!format || !std::strstr(format, "CargoRoute")) return;
    va_list args;
    va_start(args, format);
    std::vfprintf(stderr, format, args);
    va_end(args);
    std::fputc('\n', stderr);
}

int main(int argc, char** argv) {
    if (argc != 3) return 2;
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    auto module = LoadLibraryA(argv[1]);
    if (!module) {
        std::fprintf(stderr, "LoadLibrary failed (Win32 %lu)\n", GetLastError());
        return 2;
    }
    auto bridge = reinterpret_cast<CargoRoute::Bridge>(GetProcAddress(module, CargoRoute::Export));
    if (!bridge || !SinglePlayer()) {
        std::fprintf(stderr, "CargoRouteBridge unavailable\n");
        return 2;
    }

    DALib::Dacom = DACOM_Acquire();
    if (DALib::Dacom->SetINIConfig("filesystem.cfg", 0) < 0) return 2;
    DALib::OpenData(argv[2]);
    if (!DALib::Data) {
        std::fprintf(stderr, "Cannot open DATA\n");
        return 2;
    }
    FDUMP = diagnostic;
    BeamFixture::DisableMesh();
    std::string data = argv[2];
    for (auto file : {"\\EQUIPMENT\\comm_equip.ini", "\\EQUIPMENT\\GENERATED\\comm_equip.ini"}) {
        if (Archetype::LoadEquipment((data + file).c_str(), false, nullptr) <= 0) {
            std::fprintf(stderr, "Failed to load %s\n", file);
            return 2;
        }
    }

    // The source parser enumerates the expected boards. Only the DLL decides availability.
    INI_Reader reader;
    CargoRoute::Catalog catalog;
    if (!reader.open((data + "\\MISSIONS\\CargoRoute\\contracts.ini").c_str(), false) ||
        !catalog.read(reader) || catalog.boards.empty()) {
        std::fprintf(stderr, "Source reader rejected the installed catalog\n");
        return 2;
    }
    reader.close();
    CargoRoute::Packet unknown;
    unknown.command = CargoRoute::Command::Available;
    unknown.player = 1;
    if (!bridge(&unknown) || unknown.result != CargoRoute::Result::None) {
        std::fprintf(stderr, "Expected no cargo license for an unknown base\n");
        return 2;
    }
    for (auto const& board : catalog.boards) {
        CargoRoute::Packet request;
        request.command = CargoRoute::Command::Available;
        request.player = 1;
        request.base = board.first;
        if (!bridge(&request)) {
            std::fprintf(stderr, "Server rejected Available packet, version %u\n", request.version);
            return 2;
        }
        std::printf("%s %u %s\n", board.second.front().base.c_str(), board.first,
                    request.result == CargoRoute::Result::Ready ? "ready" : "rejected");
    }
    return 0;
}
