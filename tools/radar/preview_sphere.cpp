// Standalone 1366x768 reference layout. Draw only the radar area at native scale.
#define NOMINMAX
#include <windows.h>
#include <gdiplus.h>
#include <cassert>
#include <cstdio>
#include "radar_danger.h"

using namespace Gdiplus;

static void DrawRadar(Graphics& g, bool top)
{
    RadarProjection::Layout l;
    assert(RadarProjection::MakeLayout({0,0,1365,767},.50f,.845f,.30f,.32f,.94f,l,top));
    auto const frame=l;
    l.radius *= RadarFrame::GridRadius;
    float const rotation[3][3]={{1,0,0},{0,1,0},{0,0,1}};
    // The first patrol is 70 pixels to the right of the player in oblique view.
    MissionRadar::Contact const ships[]={{1,3550,1250,3000,1750,4000},{2,-3200,0,-1400,1750,4000}};
    RadarDanger::Zone zones[2];
    SolidBrush disk(Color(220,13,35,52));
    g.FillEllipse(&disk,l.x-l.radius,l.y-l.radius*l.ellipse,2*l.radius,2*l.radius*l.ellipse);
    auto line=[&](float x,float y,float a,float b,unsigned color,float w){
        Pen pen(Color(color),w);
        g.DrawLine(&pen,x,y,a,b);
    };
    for (int i=0;i<2;++i)
    {
        assert(RadarDanger::Project(ships[i],{},rotation,10000,l,zones[i]));
        RadarDanger::Emit(zones[i],l,.8f,line);
    }
    RadarFrame::Emit(frame,2,.8f,line,2.4f);
    for (auto const& z : zones)
        RadarSymbols::Emit(z.point,RadarSymbols::Kind::Diamond,0,10000,l,z.color,false,.8f,l.radius*.022f*1.6f,line);

    // The right-hand panel starts at x=916 in the supplied reference.
    Pen border(Color(200,158,196,219),1.2f);
    g.DrawLine(&border,916,612,916,767);
    for (int i=0;i<3;++i)
    {
        char path[128];
        sprintf_s(path,"icons/HUD_radar_range%d_icon.tga",i+1);
        FILE* file=nullptr;
        assert(fopen_s(&file,path,"rb")==0);
        unsigned char header[18];
        assert(fread(header,1,18,file)==18 && header[12]==64 && header[14]==64 && header[16]==32);
        Bitmap icon(64,64,PixelFormat32bppARGB);
        for (int y=63;y>=0;--y)
            for (int x=0;x<64;++x)
            {
                unsigned pixel=0;
                assert(fread(&pixel,4,1,file)==1);
                Color c(pixel);
                int shade=c.GetR();
                icon.SetPixel(x,y,i==2 ? Color(c.GetA(),shade,shade,0) :
                              Color(c.GetA(),shade*135/255,shade*195/255,shade*224/255));
            }
        fclose(file);
        float x=RadarProjection::RangeButtonX(frame,990,i);
        float y=frame.y+frame.radius*(top?.55f:frame.ellipse);
        g.DrawImage(&icon,x-15.5f,y-15.5f,31.f,31.f);
    }
}

int main()
{
    GdiplusStartupInput input;
    ULONG_PTR token;
    assert(GdiplusStartup(&token,&input,nullptr)==Ok);
    {
        Bitmap image(528,506,PixelFormat32bppARGB);
        Graphics g(&image);
        g.SetSmoothingMode(SmoothingModeAntiAlias);
        g.SetInterpolationMode(InterpolationModeHighQualityBicubic);
        g.Clear(Color(255,8,21,31));
        g.TranslateTransform(-419.f,-540.f);
        DrawRadar(g,false);
        g.ResetTransform();
        Pen divider(Color(255,32,55,72));
        g.DrawLine(&divider,12,230,516,230);
        g.TranslateTransform(-419.f,-262.f);
        DrawRadar(g,true);
        CLSID const png={0x557cf406,0x1a04,0x11d3,{0x9a,0x73,0,0,0xf8,0x1e,0xf3,0x2e}};
        assert(image.Save(L"preview.png",&png)==Ok);
    }
    GdiplusShutdown(token);
}
