#pragma once

namespace MainPreferences
{
#ifdef FREELANCER_DLSS5
    constexpr int MouseRow = 6;
#else
    constexpr int MouseRow = 5;
#endif

    constexpr float RowY(int row, bool inGame)
    {
        return (inGame ? .195f : .205f) - row * .035f;
    }

    // The selectors use the top of the text box, the mouse slider uses its centre.
    constexpr float LanguageTop(bool inGame)
    {
        return RowY(MouseRow, inGame) - .036f;
    }

    constexpr float RingOffset = .043f;
    constexpr float CharacterOffset = .111f;
    constexpr float HelmetOffset = .154f;
}
