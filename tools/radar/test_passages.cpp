// Standalone check with the installed Common INI reader and the Sphere source template.
#define NOMINMAX
#include <windows.h>
#include <gdiplus.h>
#include "common_csys.h"
#include "../../src/freelancer/Client/radar_passages.h"
#include <cassert>
#include <cstdio>
#include <string>

namespace
{
    using RadarProjection::Vec3;
    using RadarPassages::Field;
    using Cell = std::tuple<int,int,int>;

    // Sphere's selected zones use only solid boxes and spheres without edge falloff.
    struct Zone
    {
        std::string shape;
        Vector pos{}, size{};
        Matrix basis = EulerMatrix({});

        Vector GetPos() const { return pos; }
        float GetRadius() const
        {
            if (shape == "SPHERE") return size.x;
            assert(shape == "BOX");
            return std::hypot(size.x,size.y,size.z)*.5f;
        }
        double GetImmersion(Vector const& point) const
        {
            float const x = point.x-pos.x, y = point.y-pos.y, z = point.z-pos.z;
            if (shape == "SPHERE") return x*x+y*y+z*z < size.x*size.x;
            auto local = [&](int i) {
                return std::abs(x*basis.E[0][i] + y*basis.E[1][i] + z*basis.E[2][i]);
            };
            return local(0)<size.x*.5f && local(1)<size.y*.5f && local(2)<size.z*.5f;
        }
    };

    Vector ReadVector(INI_Reader& in)
    {
        return {float(in.get_value_float(0)), float(in.get_value_float(1)), float(in.get_value_float(2))};
    }

    Field ReadSphere(std::string const& data)
    {
        std::map<std::string, Zone> zones;
        std::string file, mainZone, prefix;
        INI_Reader source;
        assert(source.open((data+"/UNIVERSE/SPECIAL/SPHERE/sphere_dev.ini").c_str(),false));
        while (source.read_header())
        {
            if (source.is_header("Asteroids"))
            {
                while (source.read_value())
                {
                    if (source.is_value("file")) file = source.get_value_string();
                    if (source.is_value("zone")) mainZone = source.get_value_string();
                    if (source.is_value("radar_passage_prefix")) prefix = source.get_value_string(0);
                }
            }
            else if (source.is_header("Zone"))
            {
                Zone zone;
                std::string name;
                while (source.read_value())
                {
                    if (source.is_value("nickname")) name = source.get_value_string(0);
                    if (source.is_value("pos")) zone.pos = ReadVector(source);
                    if (source.is_value("rotate")) zone.basis = EulerMatrix(ReadVector(source));
                    if (source.is_value("shape")) zone.shape = source.get_value_string(0);
                    if (source.is_value("size"))
                    {
                        zone.size.x = float(source.get_value_float(0));
                        if (!source.is_value_empty(1)) zone.size = ReadVector(source);
                    }
                }
                zones[name] = zone;
            }
        }
        assert(prefix=="Zone_sphere_CORE_");
        assert(RadarPassages::Matches("zone_SPHERE_core_box01",prefix.c_str()));
        assert(!RadarPassages::Matches("Zone_sphere_CORE_box01",""));
        INI_Reader reader;
        assert(reader.open((data+"/"+file).c_str(),false));
        int pitch = 0;
        std::set<std::string> seen;
        std::vector<Zone const*> selected;
        while (reader.read_header())
        {
            if (reader.is_header("Field"))
            {
                while (reader.read_value())
                    if (reader.is_value("cube_size")) pitch = int(reader.get_value_float(0));
            }
            else if (reader.is_header("Exclusion Zones"))
            {
                while (reader.read_value())
                {
                    if (!reader.is_value("exclusion")) continue;
                    std::string name = reader.get_value_string(0);
                    if (!seen.insert(name).second) continue;
                    bool const allowed = RadarPassages::Matches(name.c_str(),prefix.c_str());
                    assert(allowed == (name.find("OPTIMIZATION")==std::string::npos));
                    if (allowed) selected.push_back(&zones.at(name));
                }
            }
        }
        assert(seen.size()==45 && selected.size()==31 && pitch==1650);
        auto const& main = zones.at(mainZone);
        Field map;
        assert(map.Build(pitch,main,selected));

        // Independent, exhaustive scan including cells beyond the field. Compare
        // every unit of wall and ensure no duplicate/internal edges or sealed exits.
        auto cell = [pitch](int x,int y,int z) {
            return Vector{(x+.5f)*pitch,(y+.5f)*pitch,(z+.5f)*pitch};
        };
        std::set<Cell> open;
        for (int x=-25; x<25; ++x)
            for (int y=-25; y<25; ++y)
                for (int z=-25; z<25; ++z)
                {
                    auto const p = cell(x,y,z);
                    if (!main.GetImmersion(p)) continue;
                    for (auto zone : selected)
                        if (zone->GetImmersion(p)) { open.emplace(x,y,z); break; }
                }
        assert(open.count({-16,0,-4}) && open.count({-13,-1,-4}));
        assert(open.count({-7,-1,-13}) && !open.count({-7,0,-13}));
        std::set<std::tuple<int,bool,int,int>> expected;
        int exits = 0;
        for (auto const& [x,y,z] : open)
            for (int d : {-1,1})
            {
                if (!main.GetImmersion(cell(x+d,y,z))) ++exits;
                else if (!open.count({x+d,y,z})) expected.emplace(y,false,x+(d>0),z);
                if (!main.GetImmersion(cell(x,y,z+d))) ++exits;
                else if (!open.count({x,y,z+d})) expected.emplace(y,true,z+(d>0),x);
            }
        size_t const original = expected.size();
        int lines = 0;
        for (auto const& [level,slice] : map.levels)
            for (auto const& wall : slice.walls)
            {
                ++lines;
                for (float i=wall.start; i<wall.end; i+=pitch)
                    assert(expected.erase({level,wall.alongX,int(wall.side/pitch),int(i/pitch)})==1);
            }
        assert(expected.empty() && exits>0 && size_t(lines)<original);
        auto const& hints = map.levels.at(0).openings;
        assert(std::any_of(hints.begin(), hints.end(), [](auto h) {
            return h.direction==-1 && h.x==-10725 && h.z==-21450;
        }));
        printf("PASS 31/45 exclusions, no optimization zones. %zu open cells, %zu levels, "
               "%zu edges -> %d walls, %d open exit edges.\n",open.size(),map.levels.size(),original,lines,exits);
        return map;
    }

    void CheckProjection(Field const& map)
    {
        Vec3 const locations[] = {{-9000,825,20595}, {-25580,825,-4900}, {-10720,-825,-21600},
                                  {-10720,825,-21600}, {-10720,-4800,-25650}, {0,0,38000}, {0,0,65000}};
        int frames=0;
        for (bool top : {false,true})
            for (int mode=0; mode<3; ++mode)
                for (auto p : locations)
                    for (int angle=0; angle<360; angle+=15)
                    {
                        Matrix const rotation = EulerMatrix({angle*.25f,float(angle),angle*.125f});
                        RadarProjection::Layout layout{};
                        assert(RadarProjection::MakeLayout({0,0,1365,767},.5f,.845f,.3f,.32f,.94f,layout,top));
                        int count=0;
                        auto check = [&](float x,float y) {
                            float const dx=(x-layout.x)/layout.radius;
                            float const dy=(y-layout.y)/(layout.radius*layout.ellipse);
                            assert(dx*dx+dy*dy <= 1.0001f);
                        };
                        map.Draw(p,rotation.E,float(2500<<mode),layout,1,
                            [&](float x,float y,float a,float b,unsigned,float) {
                                check(x,y); check(a,b); ++count;
                            });
                        if (p.z==65000) assert(!count);
                        if (p.z==-4900 && !angle) assert(count);
                        ++frames;
                    }
        printf("PASS %d radar frames, 3 ranges, top and oblique views, pitch, roll, yaw and empty exterior.\n",frames);
    }

    void Preview(Field const& map)
    {
        using namespace Gdiplus;
        Bitmap image(968,936,PixelFormat32bppARGB);
        Graphics g(&image);
        g.SetSmoothingMode(SmoothingModeAntiAlias);
        g.SetTextRenderingHint(TextRenderingHintAntiAliasGridFit);
        g.Clear(Color(255,7,18,27));
        FontFamily family(L"Segoe UI");
        Font title(&family,24,FontStyleBold,UnitPixel), text(&family,16,FontStyleRegular,UnitPixel);
        SolidBrush cyan(Color(255,105,219,237)), white(Color(255,218,237,245)), disk(Color(255,16,37,52));
        g.DrawString(L"Сфера  /  Контуры ходов", -1, &title, PointF(26,18), &white);
        g.DrawString(L"Проверка HUD     •     Радиус 10 км     •     Только астероидное поле",-1,&text,PointF(26,55),&cyan);
        struct View { Vec3 pos; wchar_t const* name; wchar_t const* elevation; };
        View const views[] = {
            {{-25580,825,-2200},L"Второй тоннель",L"Y = +825 м"},
            {{-10720,825,-24900},L"Третий тоннель",L"Y = +825 м"},
            {{-10720,-825,-24900},L"Тот же участок",L"Y = −825 м"}
        };
        ::Matrix const rotation = EulerMatrix({});
        float y = 228;
        for (auto const& view : views)
        {
            Pen divider(Color(255,28,58,74));
            g.DrawLine(&divider,26.f,y-136,942.f,y-136);
            g.DrawString(view.name,-1,&text,PointF(26,y-25),&white);
            g.DrawString(view.elevation,-1,&text,PointF(26,y+3),&cyan);
            for (bool top : {false,true})
            {
                RadarProjection::Layout layout{};
                assert(RadarProjection::MakeLayout({0,0,1365,767},.50f,.845f,.30f,.32f,.94f,layout,top));
                layout.x=top ? 809.f : 415.f;
                layout.y=y;
                layout.contactTop=0; layout.contactBottom=936;
                auto const frame=layout;
                layout.radius*=RadarFrame::GridRadius;
                float const rx=layout.radius, ry=rx*layout.ellipse;
                g.FillEllipse(&disk,layout.x-rx,y-ry,2*rx,2*ry);
                auto line = [&](float x1,float y1,float x2,float y2,unsigned color,float width) {
                    Pen pen(Color(color),width);
                    g.DrawLine(&pen,x1,y1,x2,y2);
                };
                map.Draw(view.pos,rotation.E,10000,layout,.8f,line);
                RadarFrame::Emit(frame,2,.8f,line,2.4f);
            }
            y+=276;
        }
        CLSID const png={0x557cf406,0x1a04,0x11d3,{0x9a,0x73,0,0,0xf8,0x1e,0xf3,0x2e}};
        assert(image.Save(L"passages.png",&png)==Ok);
    }
}

int main(int argc, char** argv)
{
    assert(argc==2);
    auto const map = ReadSphere(argv[1]);
    CheckProjection(map);
    Gdiplus::GdiplusStartupInput input;
    ULONG_PTR token;
    assert(Gdiplus::GdiplusStartup(&token,&input,nullptr)==Gdiplus::Ok);
    Preview(map);
    Gdiplus::GdiplusShutdown(token);
}
