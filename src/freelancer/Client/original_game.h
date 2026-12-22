#pragma once

#define IDS_ORIGINAL_MISSING 279
#define IDS_ORIGINAL_MISMATCH 280
#define IDS_ORIGINAL_UNREADABLE 281

#ifndef RC_INVOKED
#include <windows.h>
#include <bcrypt.h>
#include <string>

#pragma comment(lib, "bcrypt.lib")

// The mod runs from bin. Only the original EXE\dacom.dll (1.11.173)
// belongs to the underlying game. Read it as data, never load it.
inline int OriginalGameError()
{
    wchar_t Module[32768];
    DWORD const Length = GetModuleFileNameW(nullptr, Module, ARRAYSIZE(Module));
    if (!Length || Length == ARRAYSIZE(Module))
        return IDS_ORIGINAL_UNREADABLE;

    std::wstring Path(Module, Length);
    auto const Bin = Path.rfind(L'\\');
    if (Bin == std::wstring::npos || !Bin)
        return IDS_ORIGINAL_UNREADABLE;
    auto const Root = Path.rfind(L'\\', Bin - 1);
    if (Root == std::wstring::npos)
        return IDS_ORIGINAL_MISSING;
    Path.resize(Root);
    Path += L"\\EXE";
    DWORD const Attributes = GetFileAttributesW(Path.c_str());
    if (Attributes != INVALID_FILE_ATTRIBUTES && (Attributes & FILE_ATTRIBUTE_REPARSE_POINT))
        return IDS_ORIGINAL_UNREADABLE;
    Path += L"\\dacom.dll";
    HANDLE const File = CreateFileW(Path.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr,
                                    OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT, nullptr);
    if (File == INVALID_HANDLE_VALUE)
    {
        DWORD const Error = GetLastError();
        if (Error == ERROR_FILE_NOT_FOUND || Error == ERROR_PATH_NOT_FOUND)
            return IDS_ORIGINAL_MISSING;
        return IDS_ORIGINAL_UNREADABLE;
    }

    BYTE Data[31232];
    LARGE_INTEGER Size;
    if (!GetFileSizeEx(File, &Size))
    {
        CloseHandle(File);
        return IDS_ORIGINAL_UNREADABLE;
    }
    if (Size.QuadPart != sizeof(Data))
    {
        CloseHandle(File);
        return IDS_ORIGINAL_MISMATCH;
    }
    DWORD Read = 0;
    BOOL const Ok = ReadFile(File, Data, sizeof(Data), &Read, nullptr);
    CloseHandle(File);
    if (!Ok || Read != sizeof(Data))
        return IDS_ORIGINAL_UNREADABLE;

    static BYTE const Expected[32] = {
        0x1c, 0x2c, 0x80, 0x9d, 0x87, 0x10, 0xa1, 0xcb, 0xed, 0xf3, 0x7b, 0xe7, 0x50, 0xd0, 0x3f, 0x14,
        0x64, 0x47, 0x5d, 0x7b, 0x79, 0x06, 0x52, 0xb5, 0xa9, 0x14, 0xb3, 0x92, 0xbf, 0x29, 0x7a, 0xbb
    };
    // Windows 7 requires an explicit provider and a streaming hash.
    BCRYPT_ALG_HANDLE Provider = nullptr;
    if (BCryptOpenAlgorithmProvider(&Provider, BCRYPT_SHA256_ALGORITHM, nullptr, 0) < 0)
        return IDS_ORIGINAL_UNREADABLE;
    BCRYPT_HASH_HANDLE Digest = nullptr;
    BYTE Hash[32];
    bool const Hashed = BCryptCreateHash(Provider, &Digest, nullptr, 0, nullptr, 0, 0) >= 0 &&
                        BCryptHashData(Digest, Data, Read, 0) >= 0 &&
                        BCryptFinishHash(Digest, Hash, sizeof(Hash), 0) >= 0;
    if (Digest)
        BCryptDestroyHash(Digest);
    BCryptCloseAlgorithmProvider(Provider, 0);
    if (!Hashed)
        return IDS_ORIGINAL_UNREADABLE;
    return memcmp(Hash, Expected, sizeof(Hash)) == 0 ? 0 : IDS_ORIGINAL_MISMATCH;
}
#endif
