#include "render/AsteroidFieldSurface.h"
#include <cstdio>
#include <fcntl.h>
#include <io.h>
#include <vector>

int main()
{
    using namespace AsteroidFieldSurface;
    for (unsigned scope = 0; scope < 64; ++scope)
    {
        unsigned expected = scope >= 17 && scope <= 28 ? scope - 16 : Native;
        if (FromScope(scope) != expected) return 1;
    }

    // Include a white vertex used only by the HUD wire, then try referencing it.
    unsigned char vertices[88] = {};
    unsigned short face[] = { 1, 1, 1 };
    std::memset(vertices + 24, 255, 4);
    std::memset(vertices + 44 + 24, 255, 4);
    vertices[44 + 24] = 220 + Rock;
    if (Detect(vertices, 2, face, 3) != Rock) return 2;
    face[1] = 0;
    if (Detect(vertices, 2, face, 3) != Native) return 3;
    vertices[24] = 220 + Ice;
    if (Detect(vertices, 2, face, 3) != Native) return 4;
    face[1] = 2;
    if (Detect(vertices, 2, face, 3) != Native) return 5;

    _setmode(_fileno(stdin), _O_BINARY);
    unsigned count;
    if (std::fread(&count, 4, 1, stdin) != 1) return 6;
    for (unsigned i = 0; i < count; ++i)
    {
        unsigned header[3];
        if (std::fread(header, 4, 3, stdin) != 3) return 7;
        unsigned nv = header[0], ni = header[1];
        if (!nv || nv > 65535 || !ni || ni > 16384 || ni % 3) return 8;
        std::vector<unsigned char> data(44 * nv);
        std::vector<unsigned short> indices(ni);
        if (std::fread(data.data(), 44, nv, stdin) != nv ||
            std::fread(indices.data(), 2, ni, stdin) != ni) return 9;
        unsigned actual = Detect(data.data(), nv, indices.data(), ni);
        if (actual != header[2])
        {
            std::fprintf(stderr, "Record %u: expected %u, got %u\n", i, header[2], actual);
            return 10;
        }
    }
    return std::fgetc(stdin) == EOF ? 0 : 11;
}
