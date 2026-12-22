// Opaque stone. Refit BC1 endpoints against the uncompressed mip at each
// level so a shift in brightness does not produce green and violet spots.
#define NOMINMAX
#include <windows.h>
#include <d3dx9.h>
#include <algorithm>
#include <climits>
#include <cstdio>
#include <cstdlib>
#include <cstring>

struct Colour
{
    int R, G, B;
};

static Colour Unpack(unsigned short Word)
{
    int R = Word >> 11, G = (Word >> 5) & 63, B = Word & 31;
    return {(R << 3) | (R >> 2), (G << 2) | (G >> 4), (B << 3) | (B >> 2)};
}

static Colour Mix(Colour A, Colour B)
{
    return {(2*A.R+B.R+1)/3, (2*A.G+B.G+1)/3, (2*A.B+B.B+1)/3};
}

static int Error(Colour Sample, Colour Decoded)
{
    int R = Sample.R - Decoded.R, G = Sample.G - Decoded.G, B = Sample.B - Decoded.B;
    int Hue = (R-G)*(R-G) + (G-B)*(G-B) + (B-R)*(B-R);
    return 2*(R*R+G*G+B*B) + Hue;
}

struct Block
{
    unsigned short A, B;
    unsigned Indices;
};

static void Fit(Colour Pixels[16], Block& Best)
{
    int Score = INT_MAX;
    auto Try = [&](int A, int B)
    {
        if (A < B) std::swap(A, B);
        if (A == B) return;
        Colour U = Unpack(A), V = Unpack(B);
        Colour Palette[4] = {U, V, Mix(U,V), Mix(V,U)};
        unsigned Bits = 0;
        int Total = 0;
        for (int I=0; I<16; ++I)
        {
            int Nearest = 0, Cost = Error(Pixels[I], Palette[0]);
            for (int J=1; J<4; ++J)
            {
                int D = Error(Pixels[I], Palette[J]);
                if (D < Cost) { Nearest = J; Cost = D; }
            }
            Bits |= unsigned(Nearest) << (I*2);
            Total += Cost;
            if (Total >= Score) return;
        }
        Best = {static_cast<unsigned short>(A), static_cast<unsigned short>(B), Bits};
        Score = Total;
    };

    // Explore the nearest RGB565 values around both the D3DX fit and
    // the original block's darkest/brightest samples.
    unsigned short Values[16];
    for (int I=0; I<16; ++I)
    {
        Colour C = Pixels[I];
        Values[I] = ((C.R*31+127)/255 << 11) | ((C.G*63+127)/255 << 5) | ((C.B*31+127)/255);
    }
    const auto Range = std::minmax_element(Values,Values+16);
    Try(Best.A, Best.B);
    Try(*Range.second, *Range.first);
    if (Score == INT_MAX) Try(Values[0], Values[0]^1);
    for (int Pass=0; Pass<3 && Score>0; ++Pass)
    {
        int Start = Score;
        for (int Mask : {0xf800,0x07e0,0x001f})
        {
            int Step = Mask & -Mask;
            int Left = Best.A, Right = Best.B;
            for (int A=Left-Step; A<=Left+Step; A+=Step)
                for (int B=Right-Step; B<=Right+Step; B+=Step)
                    if (((Left^A)&~Mask)==0 && ((Right^B)&~Mask)==0)
                        Try(A,B);
        }
        if (Start == Score) break;
    }
}

static void Check(HRESULT H)
{
    if (FAILED(H)) { std::printf("D3D9 error %08lx\n", H); std::exit(2); }
}

int main(int argc, char** argv)
{
    bool const Grain = argc==4 && !std::strcmp(argv[3],"--ku-grain");
    if (argc != 3 && !Grain) return 1;
    HWND Window = CreateWindowA("STATIC","BC1",WS_POPUP,0,0,16,16,nullptr,nullptr,nullptr,nullptr);
    auto* Api = Direct3DCreate9(D3D_SDK_VERSION);
    if (!Api) return 2;
    D3DPRESENT_PARAMETERS Params = {};
    Params.Windowed = TRUE;
    Params.SwapEffect = D3DSWAPEFFECT_DISCARD;
    Params.hDeviceWindow = Window;
    IDirect3DDevice9* Device = nullptr;
    Check(Api->CreateDevice(0,D3DDEVTYPE_HAL,Window,D3DCREATE_SOFTWARE_VERTEXPROCESSING,&Params,&Device));
    auto Load = [&](D3DFORMAT Format)
    {
        IDirect3DTexture9* Texture = nullptr;
        Check(D3DXCreateTextureFromFileExA(Device,argv[1],D3DX_DEFAULT,D3DX_DEFAULT,0,0,Format,
            D3DPOOL_SYSTEMMEM,D3DX_FILTER_NONE,D3DX_FILTER_BOX,0,nullptr,nullptr,&Texture));
        return Texture;
    };
    auto* Reference = Load(D3DFMT_A8R8G8B8);
    auto* Compressed = Load(D3DFMT_DXT1);
    for (unsigned Level=0; Level<Compressed->GetLevelCount(); ++Level)
    {
        D3DSURFACE_DESC Desc;
        Check(Compressed->GetLevelDesc(Level,&Desc));
        D3DLOCKED_RECT Src, Dest;
        Check(Reference->LockRect(Level,&Src,nullptr,D3DLOCK_READONLY));
        Check(Compressed->LockRect(Level,&Dest,nullptr,0));
        for (unsigned Y=0; Y<Desc.Height; Y+=4)
        {
            Block* Row = reinterpret_cast<Block*>(static_cast<BYTE*>(Dest.pBits)+(Y/4)*Dest.Pitch);
            for (unsigned X=0; X<Desc.Width; X+=4)
            {
                Colour Pixels[16];
                for (unsigned I=0; I<16; ++I)
                {
                    auto* Pixel = static_cast<BYTE*>(Src.pBits)+std::min(Y+I/4,Desc.Height-1)*Src.Pitch
                                   +4*std::min(X+I%4,Desc.Width-1);
                    if (Pixel[3]!=255) return 3;
                    Pixels[I] = {Pixel[2],Pixel[1],Pixel[0]};
                    if (Grain)
                    {
                        // Ku Tgk detailmap_rock01 averages 102.4. MODULATE2X needs
                        // 127.5 to leave the underlying atlas at its own exposure.
                        int Value = int(128.f + .73f * (Pixel[1] - 102.4f));
                        Pixels[I] = {Value,Value,Value};
                    }
                }
                Fit(Pixels,Row[X/4]);
            }
        }
        Check(Reference->UnlockRect(Level));
        Check(Compressed->UnlockRect(Level));
    }
    Check(D3DXSaveTextureToFileA(argv[2],D3DXIFF_DDS,Compressed,nullptr));
    Compressed->Release();
    Reference->Release();
    Device->Release();
    Api->Release();
    DestroyWindow(Window);
}

