#pragma once

#include <string.h>

enum class EDebrisShader : unsigned char
{
    Auto,
    Material,
    Ship,
    Debris,
    Asteroid,
    Ice
};

inline bool ReadDebrisShader(const char* Value, EDebrisShader& Shader)
{
    if (!Value) return false;
    if (_stricmp(Value, "auto") == 0) Shader = EDebrisShader::Auto;
    else if (_stricmp(Value, "material") == 0) Shader = EDebrisShader::Material;
    else if (_stricmp(Value, "ship") == 0) Shader = EDebrisShader::Ship;
    else if (_stricmp(Value, "debris") == 0) Shader = EDebrisShader::Debris;
    else if (_stricmp(Value, "asteroid") == 0) Shader = EDebrisShader::Asteroid;
    else if (_stricmp(Value, "ice") == 0) Shader = EDebrisShader::Ice;
    else return false;
    return true;
}

// Only pieces taken from a ship's instance tree inherit its hull finish.
// Loose explosion innards use their own authored materials by default.
inline EDebrisShader ResolveDebrisShader(EDebrisShader Shader, bool ShipPart)
{
    if (Shader != EDebrisShader::Auto) return Shader;
    return ShipPart ? EDebrisShader::Ship : EDebrisShader::Material;
}
