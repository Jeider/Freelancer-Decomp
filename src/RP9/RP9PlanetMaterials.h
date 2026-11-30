#pragma once
#include <string>
#include <string_view>
#include <tuple>

// Own resource names: caller strings and texture addresses can be reused after
// unloading a system. Lookups borrow names only for the duration of the call.
struct FRp9PlanetMaterialView
{
    std::string_view Name,Detail0,Detail1;
    unsigned long Mode;
};
struct FRp9PlanetMaterialKey
{
    std::string Name,Detail0,Detail1;
    unsigned long Mode;
    explicit FRp9PlanetMaterialKey(FRp9PlanetMaterialView v)
        : Name(v.Name),Detail0(v.Detail0),Detail1(v.Detail1),Mode(v.Mode) {}
    operator FRp9PlanetMaterialView() const {return {Name,Detail0,Detail1,Mode};}
};
struct FRp9PlanetMaterialLess
{
    using is_transparent=void;
    bool operator()(FRp9PlanetMaterialView a,FRp9PlanetMaterialView b) const {
        return std::tie(a.Name,a.Mode,a.Detail0,a.Detail1)<std::tie(b.Name,b.Mode,b.Detail0,b.Detail1);
    }
};
struct FRp9PlanetMaterial
{
    bool Excluded=false,Gas=false,Swirl=false;
    unsigned long Water=0;
    float Layers[4]={},Elevation[2]={},Glow[4]={},Surface[4]={},Storms[12]={};
    float Relief=0,Glint=0;
};
struct FRp9AtmosphereMaterial
{
    bool Excluded=false,Prepared=false;
    float Tint[3]={},Alpha=0,Colour[3]={},Density=0;
};
