// Included by cli_asteroid.cpp. Placement and fade belong to the asteroid
// field. All gas mines share one density texture and its filtered levels.
namespace GasPuff
{
    static FRPExProgram* Program = nullptr;
    static FRPExTexture* Smoke[3] = {};
    static double StartTime = 0;
    static bool Failed = false;

    bool UsesModel(char const* Path)
    {
        if (!Path) return false;
        auto const* Name = Path;
        for (auto P = Path; *P; ++P)
            if (*P == '\\' || *P == '/') Name = P + 1;
        return !_stricmp(Name, "mine_gas.3db");
    }

    void Shutdown()
    {
        auto* Ex = RenderEx::GetPipelineEx();
        if (Program && Ex) Ex->DestroyExProgram(Program);
        Program = nullptr;
        for (auto& Texture : Smoke)
        {
            if (Texture && Ex) Ex->DestroyExTexture(Texture);
            Texture = nullptr;
        }
        Failed = false;
    }

    bool LoadSmoke()
    {
        // CreateExVolumeTexture accepts one tightly packed level at a time.
        char Path[MAX_PATH] = {};
        GetFileSysPath(Path, "VOLUMETRIC\\gas_puff.bin", RenderEx::GetExtraData());
        FILE* File = fopen(Path, "rb");
        if (!File) return false;
        unsigned Header[4] = {};
        bool Ok = fread(Header, sizeof(Header), 1, File) == 1 && Header[0] == 0x31534147 &&
                  Header[1] == 128 && Header[2] == 32 && Header[3] == 16;
        std::vector<unsigned> Data;
        for (int I = 0; Ok && I < 3; ++I)
        {
            unsigned Size = Header[I+1];
            Data.resize(Size * Size * Size);
            Ok = fread(Data.data(), sizeof(unsigned), Data.size(), File) == Data.size() &&
                 RenderEx::GetPipelineEx()->CreateExVolumeTexture(Size, Size, Size,
                     RPExFormatA8R8G8B8, Data.data(), &Smoke[I]) == GR_OK;
        }
        Ok = Ok && fgetc(File) == EOF && !ferror(File);
        fclose(File);
        return Ok;
    }

    bool Prepare()
    {
        if (Failed || !RenderEx::IsAvailable()) return false;
        if (Program) return true;
        auto* Ex = RenderEx::GetPipelineEx();
        if (Ex->CreateExProgram(RenderEx::GetExtraData(), "SHADERS\\gas_puff_volume.hlsl",
                                "VSMain", "PSMain", &Program) != GR_OK || !LoadSmoke())
        {
            Shutdown();
            Failed = true;
            FDUMP(0x100002, "%s(%d) : WARNING:Gas volume unavailable, using native gas mines",
                  __FILE__, __LINE__);
            return false;
        }
        StartTime = Timing::GetGlobalTime();
        return true;
    }

    using Entries = std::list<CmnAsteroid::AsteroidCubeArchEntry>;

    void Collect(ICamera* Camera, const Entries& Mines, const std::vector<VisibleCube>& Cubes,
                 const float* Projection, std::vector<Mine>& Visible)
    {
        const float* View = Camera->GetViewTransform();
        const float* Eye = Camera->GetPosition();
        const float Far = Camera->GetZFar();
        for (auto const& Cube : Cubes)
        {
            const auto& T = Cube.Transform.Translation;
            const float Delta[3] = {T.X - Eye[0], T.Y - Eye[1], T.Z - Eye[2]};
            float Rows[3][4] = {};
            for (int Row = 0; Row < 3; ++Row)
                for (int K = 0; K < 3; ++K)
                {
                    float Axis = View[Row * 3 + K] * (Row == 2 ? -1.f : 1.f);
                    for (int Col = 0; Col < 3; ++Col)
                        Rows[Row][Col] += Axis * Cube.Transform.Rotation.D[K][Col];
                    Rows[Row][3] += Axis * Delta[K];
                }
            const float Phase = T.X * .00431f + T.Y * .00797f + T.Z * .00273f;
            for (auto const& Entry : Mines)
            {
                const auto& P = Entry.Extent;
                Mine Gas = {};
                for (int R = 0; R < 3; ++R)
                    Gas.Centre[R] = Rows[R][0]*P.x + Rows[R][1]*P.y + Rows[R][2]*P.z + Rows[R][3];
                if (!AsteroidBoundsInFrustum(Gas.Centre[0], Gas.Centre[1], Gas.Centre[2], Radius,
                                             1.f/Projection[0], 1.f/Projection[5], Far))
                    continue;

                const auto& Local = reinterpret_cast<const FMatrix&>(Entry.Orient);
                for (int R = 0; R < 3; ++R)
                    for (int Col = 0; Col < 3; ++Col)
                        for (int K = 0; K < 3; ++K)
                            Gas.Axes[R][Col] += Rows[R][K] * Local.D[K][Col];

                Gas.Alpha = Cube.Alpha;
                Gas.Phase = Phase + (P.x*.0217f + P.y*.0363f + P.z*.0179f);
                Gas.Offset = Phase*.7548777f + (P.x*.01823f + P.y*.01139f + P.z*.01357f);
                Visible.push_back(Gas);
            }
        }
    }

    bool Draw(ICamera* Camera, const Entries& Mines, const std::vector<VisibleCube>& Cubes,
              const float* Material)
    {
        auto* Pipe = DALib::Pipeline;
        auto* Ex = RenderEx::GetPipelineEx();
        FRPExTexture* Depth = nullptr;
        unsigned long W = 0, H = 0;
        float Projection[16], MinZ, MaxZ;
        if (Ex->GetSceneDepth(&Depth) != GR_OK || !Depth ||
            Ex->GetExTextureSize(Depth, &W, &H) != GR_OK || !W || !H ||
            Pipe->GetProjection(Projection) != GR_OK || Projection[0] <= 0 || Projection[5] <= 0 ||
            Pipe->GetDepthRange(&MinZ, &MaxZ) != GR_OK || MaxZ <= MinZ)
            return false;

        std::vector<Mine> Visible;
        Collect(Camera, Mines, Cubes, Projection, Visible);
        if (Visible.empty()) return true;
        std::vector<Vertex> Vertices;
        BuildQuads(Visible, Vertices);

        // BeginExPass uses the entire colour target, including for a sub-viewport.
        const int* Rect = Camera->GetViewport();
        float V[8] = {Projection[0], Projection[5], float(Timing::GetGlobalTime() - StartTime),
                      float(GraphicsSettings::Get(GraphicsSettings::Nebulae))};
        V[4] = float(Rect[2] - Rect[0] + 1) / W;
        V[5] = float(Rect[3] - Rect[1] + 1) / H;
        V[6] = 2.f * Rect[0] / W + V[4] - 1.f;
        V[7] = 1.f - 2.f * Rect[1] / H - V[5];

        float P[16] = {Material[0], Material[1], Material[2]};
        int Fog = 0;
        Pipe->GetRenderState(D3DRS_FOGENABLE, &Fog);
        if (Fog)
        {
            int Start = 0, End = 0, Color = 0;
            Pipe->GetRenderState(D3DRS_FOGSTART, &Start);
            Pipe->GetRenderState(D3DRS_FOGEND, &End);
            Pipe->GetRenderState(D3DRS_FOGCOLOR, &Color);
            float Near, Far;
            memcpy(&Near, &Start, 4);
            memcpy(&Far, &End, 4);
            if (Far > Near)
            {
                P[3] = Near;
                P[4] = ((Color >> 16) & 255) / 255.f;
                P[5] = ((Color >> 8) & 255) / 255.f;
                P[6] = (Color & 255) / 255.f;
                P[7] = 1.f / (Far - Near);
            }
        }
        // Device depth = A + B / viewZ, including the current depth range.
        P[8] = Projection[10] * (MaxZ - MinZ) + MinZ;
        P[9] = Projection[11] * (MaxZ - MinZ);
        P[10] = 1.f/W;
        P[11] = 1.f/H;
        P[12] = Radius;
        P[13] = Camera->GetZNear();

        int WriteMask = 15;
        Pipe->GetRenderState(D3DRS_COLORWRITEENABLE, &WriteMask);
        FRPExPassDesc Pass = {};
        if (Ex->BeginExPass(&Pass) != GR_OK) return false;
        Pipe->SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE);
        Pipe->SetRenderState(D3DRS_ALPHATESTENABLE, 0);
        Pipe->SetRenderState(D3DRS_COLORWRITEENABLE, WriteMask);
        Pipe->SetRenderState(D3DRS_ZENABLE, 0);
        Pipe->SetRenderState(D3DRS_ZWRITEENABLE, 0);
        Pipe->SetRenderState(D3DRS_FOGENABLE, 0);
        Pipe->SetRenderState(D3DRS_ALPHABLENDENABLE, 1);
        Pipe->SetRenderState(D3DRS_SRCBLEND, D3DBLEND_ONE);
        Pipe->SetRenderState(D3DRS_DESTBLEND, D3DBLEND_INVSRCALPHA);
        Pipe->SetRenderState(D3DRS_BLENDOP, D3DBLENDOP_ADD);
        FRPExSamplerState Linear = {RPExFilterLinear, RPExMipNone,
            RPExAddressMirror, RPExAddressMirror, RPExAddressMirror};
        FRPExSamplerState Point = {RPExFilterPoint, RPExMipNone,
            RPExAddressClamp, RPExAddressClamp, RPExAddressClamp};
        bool Ok = Ex->BindExProgram(Program) == GR_OK &&
                  Ex->BindExTexture(0, Depth, &Point) == GR_OK &&
                  Ex->BindExTexture(1, Smoke[0], &Linear) == GR_OK &&
                  Ex->BindExTexture(2, Smoke[1], &Linear) == GR_OK &&
                  Ex->BindExTexture(3, Smoke[2], &Linear) == GR_OK &&
                  Ex->SetExVertexConstants(0, V, 2) == GR_OK &&
                  Ex->SetExPixelConstants(0, P, 4) == GR_OK &&
                  RenderEx::GetDrawEx()->DrawExPrimitiveUp(D3DPT_TRIANGLELIST, Fvf, Vertices.data(),
                                                           unsigned(Vertices.size())) == GR_OK;
        Ex->EndExPass();
        return Ok;
    }
}
