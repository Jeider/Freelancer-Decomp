#pragma once

#include "retail_asteroid_damage.h"
#include <cstring>

namespace RetailAsteroids
{
    // Same reliable transport as procedural asteroids, independent channel.
    // Clients can only request a position in the server's destruction log.
    constexpr unsigned Channel = 0x0001ff03;
    constexpr unsigned Version = 1;
    constexpr unsigned PageSize = 64;

    struct Request
    {
        unsigned VersionId = Version;
        unsigned System = 0;
        unsigned Zone = 0;
        unsigned Token = 0;
        unsigned First = 0;
    };

    struct Page
    {
        Request Cursor;
        unsigned Total = 0;
        unsigned Count = 0;
        Rock Entries[PageSize];
    };

    inline unsigned bytes(unsigned count)
    {
        return sizeof(Request) + 2 * sizeof(unsigned) + count * sizeof(Rock);
    }

    inline bool decode(Page& page, void const* data, unsigned size)
    {
        if (!data || size < bytes(0) || size > bytes(PageSize))
            return false;
        std::memcpy(&page, data, size);
        auto const& cursor = page.Cursor;
        return cursor.VersionId == Version && cursor.Token && page.Count <= PageSize &&
               size == bytes(page.Count) && cursor.First <= page.Total &&
               page.Count <= page.Total - cursor.First && (page.Count || cursor.First == page.Total);
    }
}
