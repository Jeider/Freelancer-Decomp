#pragma once

#include <windows.h>
#include <cstring>

// RP9 and Alchemy also read settings before Common is available.
inline bool NomadConfigPath(char (&path)[MAX_PATH])
{
    constexpr char filename[] = "nomad_legacy_engine.ini";
    DWORD const length = GetModuleFileNameA(nullptr, path, MAX_PATH);
    char* slash = length && length < MAX_PATH ? std::strrchr(path, '\\') : nullptr;
    if (!slash || (slash + 1 - path) + sizeof(filename) > sizeof(path))
    {
        path[0] = '\0';
        return false;
    }
    std::memcpy(slash + 1, filename, sizeof(filename));
    return true;
}
