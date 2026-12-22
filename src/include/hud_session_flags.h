#pragma once

// Shared by SetInterfaceState and both save writers. Older saves used bits
// 20..21 for auto mode (0..2), so 3 marks the new per-save radar choice.
namespace HudSession
{
    constexpr unsigned Native = 0xfu;
    constexpr unsigned RadarSaved = 3u << 20;
    constexpr unsigned RadarEnabled = 1u << 17;
    constexpr unsigned RadarSuppressed = 1u << 18;

    constexpr bool HasRadar(unsigned flags)
    {
        return (flags & RadarSaved) == RadarSaved;
    }

    constexpr unsigned SaveFlags(unsigned flags)
    {
        if (!HasRadar(flags)) return flags & Native;
        return flags & (Native | RadarSaved | RadarEnabled | RadarSuppressed);
    }
}
