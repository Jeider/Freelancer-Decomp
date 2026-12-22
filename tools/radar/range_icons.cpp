// Native HUD masks. Coordinates are in the same 32-unit square as the weapon groups.
#define NOMINMAX
#include <windows.h>
#include <gdiplus.h>
#include <cassert>
#include <cstdio>
#include "radar_danger.h"

using namespace Gdiplus;

void Icon(Graphics& g, int number, FontFamily const& font)
{
    g.SetSmoothingMode(SmoothingModeAntiAlias);
    g.SetPixelOffsetMode(PixelOffsetModeHalf);
    Color const steel(255,172,172,172);
    Pen lens(steel,2.4f);
    Pen handle(steel,4.7f);
    handle.SetEndCap(LineCapRound);
    g.DrawLine(&handle,21.f,21.f,27.75f,27.75f);
    g.DrawEllipse(&lens,2.1f,2.1f,22.8f,22.8f);

    // Centre the ink, not the advance box. Keep Vibrocentric's native proportions.
    WCHAR const text[] = {WCHAR(L'0' + number), 0};
    GraphicsPath digit;
    assert(digit.AddString(text,1,&font,FontStyleRegular,100.f,PointF(0,0),
                           StringFormat::GenericTypographic())==Ok);
    RectF box;
    assert(digit.GetBounds(&box)==Ok && box.Height>0);
    float const scale=11.6f/box.Height;
    float const center=number==1 ? 12.85f : 13.5f;
    Matrix transform(scale,0,0,scale,center-(box.X+box.Width*.5f)*scale,13.5f-(box.Y+box.Height*.5f)*scale);
    digit.Transform(&transform);
    SolidBrush ink(Color::White);
    g.FillPath(&ink,&digit);
    Pen stroke(Color::White,.45f);
    stroke.SetLineJoin(LineJoinRound);
    g.DrawPath(&stroke,&digit);
}

void PreviewRadar(Graphics& g)
{
    RadarProjection::Layout layout = {230,228,190,1,0,10,448,true};
    auto const frame = layout;
    layout.radius *= RadarFrame::GridRadius;
    float const rotation[3][3] = {{1,0,0},{0,1,0},{0,0,1}};
    MissionRadar::Contact const ships[] = {
        {1,-5800,0,-4100,1750,4000}, {2,2400,0,-2300,1750,4000},
        {3,9200,0,-100,1750,4000}, {4,-1900,0,5400,1750,4000}, {5,-3300,1400,-500,1750,4000}
    };
    auto line = [&](float x,float y,float a,float b,unsigned color,float w) {
        Pen pen(Color(color),w);
        g.DrawLine(&pen,x,y,a,b);
    };
    RadarDanger::Zone zones[5];
    for (int i=0; i<5; ++i)
    {
        assert(RadarDanger::Project(ships[i],{},rotation,10000,layout,zones[i]));
        RadarDanger::Emit(zones[i],layout,.95f,line);
    }
    RadarFrame::Emit(frame,2,.95f,line,2.4f);
    for (auto const& z : zones)
        RadarSymbols::Emit(z.point,RadarSymbols::Kind::Diamond,0,10000,layout,z.color,false,1,6.6f,line);
}

int wmain(int argc, wchar_t** argv)
{
    assert(argc==2);
    GdiplusStartupInput input;
    ULONG_PTR token;
    assert(GdiplusStartup(&token,&input,nullptr)==Ok);
    {
        PrivateFontCollection fonts;
        assert(fonts.AddFontFile(argv[1])==Ok);
        FontFamily font(L"Vibrocentric",&fonts);
        assert(font.GetLastStatus()==Ok && font.IsStyleAvailable(FontStyleRegular));
        Bitmap preview(844,456,PixelFormat32bppARGB);
        Graphics g(&preview);
        g.Clear(Color(255,7,18,30));
        g.SetSmoothingMode(SmoothingModeAntiAlias);
        PreviewRadar(g);
        for (int number=1; number<=3; ++number)
        {
            constexpr int side = 64;
            Bitmap mask(side,side,PixelFormat32bppARGB);
            {
                Graphics p(&mask);
                p.ScaleTransform(2,2);
                Icon(p,number,font);
            }
            char file[80];
            sprintf_s(file,"HUD_radar_range%d_icon.tga",number);
            FILE* out = nullptr;
            assert(fopen_s(&out,file,"wb")==0);
            unsigned char const header[18] = {0,0,2,0,0,0,0,0,0,0,0,0,side,0,side,0,32,8};
            fwrite(header,1,18,out);
            for (int y=side-1; y>=0; --y)
                for (int x=0; x<side; ++x)
                {
                    Color c;
                    mask.GetPixel(x,y,&c);
                    unsigned pixel = c.GetValue();
                    fwrite(&pixel,4,1,out);
                }
            fclose(out);
            // Same neutral mask in all three selected states. The game applies its own tint.
            for (int row=1; row<=3; ++row)
            {
                bool const active = row==number;
                ColorMatrix colors = {};
                colors.m[0][0]=active ? 1.f : .53f;
                colors.m[1][1]=active ? 1.f : .765f;
                colors.m[2][2]=active ? 0.f : .88f;
                colors.m[3][3]=colors.m[4][4]=1.f;
                ImageAttributes tint;
                tint.SetColorMatrix(&colors);
                g.DrawImage(&mask,Rect(490+(number-1)*113,73+(row-1)*110,82,82),0,0,side,side,UnitPixel,&tint);
                if (row==3)
                    g.DrawImage(&mask,Rect(387+(number-1)*48,393,33,33),0,0,side,side,UnitPixel,&tint);
            }
        }
        CLSID const png = {0x557cf406,0x1a04,0x11d3,{0x9a,0x73,0,0,0xf8,0x1e,0xf3,0x2e}};
        assert(preview.Save(L"preview.png",&png)==Ok);
    }
    GdiplusShutdown(token);
}
