// Included by nebula_volume.cpp. An exclusion shell is independent of the
// volume profile, including its enabled, minimum_quality and render_in_exclusion.
namespace NebulaShell
{
    namespace
    {
        struct FReplacement
        {
            FNebulaEffect* Owner = nullptr;
            std::string Mesh;
            std::string Shader; // empty inherits the filename rule, "off" overrides it
            std::string Group;
            FNebulaShellLook Look = {1.0f, 1.0f, {1.0f, 1.0f, 1.0f}};
            FRPExProgram* Program = nullptr;
        };

        // The manager sorts pointers, not the zones themselves. Two zones can
        // share a .3db and still have different shaders, colours and opacity.
        std::map<Exclusion::NebulaExclusionZone const*, FReplacement> Shells;
        std::map<std::string, std::string> Defaults;
        std::map<std::string, FRPExProgram*> Programs;

        std::string MeshName(char const* Path)
        {
            std::string Name = Path;
            size_t const Slash = Name.find_last_of("\\/");
            if (Slash != std::string::npos)
                Name.erase(0, Slash + 1);
            for (char& C : Name)
                if (C >= 'A' && C <= 'Z')
                    C += 'a' - 'A';
            return Name;
        }

        std::string ShaderName(char const* Name)
        {
            if (_stricmp(Name, "off") == 0)
                return "off";
            // Only a leaf in DATA_EXTRA/SHADERS, also watched by RenderEx.
            size_t const Length = std::strlen(Name);
            if (Name[0] == '@' && Length > 1 &&
                std::strspn(Name + 1, "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-") == Length - 1)
                return Name;
            if (Length > 5 && Length + sizeof("SHADERS\\") <= MAX_PATH &&
                _stricmp(Name + Length - 5, ".hlsl") == 0 &&
                std::strspn(Name, "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-") == Length - 5)
                return Name;
            FDUMP(0x100002, "Nebula shell: invalid shader filename '%s', shell off", Name);
            return "off";
        }

        void ReadDefault(INI_Reader& Reader)
        {
            // INI_Reader uses one shared scratch buffer for indexed strings.
            if (Reader.get_num_parameters() != 2)
            {
                FDUMP(0x100002, "Nebula shell: expected exclusion_shader = mesh.3db, shader.hlsl");
                return;
            }
            std::string const Mesh = MeshName(Reader.get_value_string(0));
            if (!Mesh.empty())
                Defaults[Mesh] = ShaderName(Reader.get_value_string(1));
        }

        void ReleaseUnusedPrograms()
        {
            // Removing a filename rule must also remove that program from RP9's
            // hot reload list if no other shell uses it.
            auto* Ex = RenderEx::GetPipelineEx();
            for (auto It = Programs.begin(); It != Programs.end();)
            {
                auto* Program = It->second;
                bool const Used = std::any_of(Shells.begin(), Shells.end(),
                    [Program](auto const& Pair) { return Pair.second.Program == Program; });
                if (Used)
                {
                    ++It;
                    continue;
                }
                if (Ex && Program)
                    Ex->DestroyExProgram(Program);
                It = Programs.erase(It);
            }
        }
    }

    bool UseNative()
    {
        // Active graphics settings are frozen until restart.
        return !RenderEx::IsAvailable() || GraphicsSettings::Get(GraphicsSettings::Nebulae) == 0;
    }

    FNebulaShellLook* Add(FNebulaEffect* Nebula, char const* Mesh)
    {
        auto& Shell = Shells[Nebula->ExclusionMgr->back()];
        Shell = FReplacement();
        Shell.Owner = Nebula;
        Shell.Mesh = MeshName(Mesh);
        return &Shell.Look;
    }

    void SetShader(FNebulaEffect* Nebula, INI_Reader& Reader)
    {
        auto& Shell = Shells.at(Nebula->ExclusionMgr->back());
        Shell.Shader = Reader.get_num_parameters() == 1 ? ShaderName(Reader.get_value_string(0)) : "off";
    }

    void PrepareSystem()
    {
        // Resolve once during system load or a volumetric.ini reload. Keep a
        // failed compile's handle so RP9 can repair it on the next HLSL save.
        for (auto& Pair : Shells)
        {
            auto& Shell = Pair.second;
            Shell.Program = nullptr;
            Shell.Group.clear();
            auto const Rule = Defaults.find(Shell.Mesh);
            if (Shell.Shader.empty() && Rule == Defaults.end())
                continue;
            auto const& Name = Shell.Shader.empty() ? Rule->second : Shell.Shader;
            if (Name == "off" || !(Shell.Look.MaxAlpha > 0.0f))
                continue;
            if (Name[0] == '@')
            {
                Shell.Group = Name.substr(1);
                continue;
            }
            auto const Insert = Programs.emplace(Name, nullptr);
            auto& Program = Insert.first->second;
            if (Insert.second)
            {
                std::string const Path = "SHADERS\\" + Name;
                RenderEx::GetPipelineEx()->CreateExProgram(RenderEx::GetExtraData(),
                    Path.c_str(), "VSMain", "PSMain", &Program);
            }
            Shell.Program = Program;
        }
        ReleaseUnusedPrograms();
    }

    void Forget(FNebulaEffect* Nebula)
    {
        for (auto It = Shells.begin(); It != Shells.end();)
        {
            if (It->second.Owner == Nebula)
                It = Shells.erase(It);
            else
                ++It;
        }
        ReleaseUnusedPrograms();
    }

    void Shutdown()
    {
        Shells.clear();
        Defaults.clear();
        ReleaseUnusedPrograms();
    }

    // A hardpoint stays in its own shell even when the camera leaves the exclusion.
    bool FindEnclosingShell(char const* Group, FTransform const& Effect, FTransform& World, float& Radius)
    {
        for (auto const& Pair : Shells)
        {
            auto const& Layer = Pair.second;
            if (!Layer.Owner->FlagLoaded || !Pair.first->ZonePtr || _stricmp(Group, Layer.Group.c_str())) continue;
            auto const& Zone = *Pair.first->ZonePtr;
            auto const& Centre = Zone.GetPos();
            float const X = Effect.Translation.X - Centre.x;
            float const Y = Effect.Translation.Y - Centre.y;
            float const Z = Effect.Translation.Z - Centre.z;
            Radius = Zone.GetRadius() * Layer.Look.ShellScalar;
            if (Radius > 0 && X*X + Y*Y + Z*Z <= Radius*Radius)
            {
                std::memcpy(&World, &Zone.GetTransform(), sizeof(World));
                return true;
            }
        }
        return false;
    }

    void Draw(FNebulaEffect const* Nebula, ICamera* Camera, float Far, NebulaShellPass Phase)
    {
        if (!Nebula->FlagLoaded || !(Far > Camera->GetZNear()))
            return;
        auto const* Exclusion = Nebula->CurrentExclusion;
        // A volume wall is visible from both sides of the zone. The other
        // layers still get the native alpha, including zero outside the pocket.
        for (auto const& Pair : Shells)
        {
            auto const& Layer = Pair.second;
            if (Layer.Owner != Nebula || Layer.Group.empty() || !Pair.first->ZonePtr) continue;
            auto const& Zone = *Pair.first->ZonePtr;
            float const Radius = Zone.GetRadius() * Layer.Look.ShellScalar;
            if (!(Radius > 0)) continue;
            float const Alpha = Pair.first == Exclusion
                ? NebulaShellAlpha(Nebula->ExclusionImmersion, Layer.Look.MaxAlpha) : 0.f;
            FTransform World;
            static_assert(sizeof(World) == sizeof(Zone.GetTransform()), "zone transform layout");
            std::memcpy(&World, &Zone.GetTransform(), sizeof(World));
            EffectSurface::DrawShell(Layer.Group.c_str(), Camera, World, Radius, Alpha, Phase);
        }
        if (Phase != NebulaShellPass::Effects || !Exclusion || !Exclusion->ZonePtr)
            return;
        auto const Found = Shells.find(Exclusion);
        if (Found == Shells.end() || !Found->second.Program)
            return;
        auto const& Shell = Found->second;
        auto const& Look = Shell.Look;
        float const Alpha = NebulaShellAlpha(Nebula->ExclusionImmersion, Look.MaxAlpha);
        auto const& Zone = *Exclusion->ZonePtr;
        float const Radius = Zone.GetRadius();
        if (!(Alpha > 0.0f && Radius > 0.0f))
            return;

        auto* Ex = RenderEx::GetPipelineEx();
        FRPExTexture* Depth = nullptr;
        unsigned long Width = 0, Height = 0;
        if (Ex->GetSceneDepth(&Depth) != GR_OK || !Depth ||
            Ex->GetExTextureSize(Depth, &Width, &Height) != GR_OK || !Width || !Height)
            return;
        float Params[12 * 4] = {};
        if (!NebulaCameraConstants(Params, Camera, Camera->GetZNear(), Far, Width, Height))
            return;
        // c6..c11: camera-relative centre, native shell radius, local axes,
        // faded tint and animation inputs. See nebula_shell.hlsli.
        auto const& Centre = Zone.GetPos();
        auto const* Eye = Camera->GetPosition();
        Set4(Params + 24, Centre.x - Eye[0], Centre.y - Eye[1], Centre.z - Eye[2],
             Radius * Look.ShellScalar);
        auto const& Orientation = Zone.GetOrientation();
        for (int I = 0; I < 3; ++I)
            Set4(Params + 28 + I * 4, Orientation.E[0][I], Orientation.E[1][I], Orientation.E[2][I], 0);
        Set4(Params + 40, Look.Tint[0], Look.Tint[1], Look.Tint[2], Alpha);
        Set4(Params + 44, float(GetClientElapsedTime()), Nebula->ExclusionImmersion, Radius, Look.ShellScalar);

        FRPExPassDesc Pass = {};
        if (Ex->BeginExPass(&Pass) != GR_OK)
            return;
        FRPExSamplerState const Point = {RPExFilterPoint, RPExMipNone,
            RPExAddressClamp, RPExAddressClamp, RPExAddressClamp};
        if (Ex->BindExProgram(Shell.Program) == GR_OK &&
            Ex->BindExTexture(0, Depth, &Point) == GR_OK &&
            Ex->SetExPixelConstants(0, Params, 12) == GR_OK)
        {
            auto* Pipe = DALib::Pipeline;
            Pipe->SetRenderState(D3DRS_ALPHABLENDENABLE, 1);
            Pipe->SetRenderState(D3DRS_SRCBLEND, D3DBLEND_SRCALPHA);
            Pipe->SetRenderState(D3DRS_DESTBLEND, D3DBLEND_INVSRCALPHA);
            Pipe->SetRenderState(D3DRS_BLENDOP, D3DBLENDOP_ADD);
            RenderEx::GetDrawEx()->DrawFullscreenQuad();
        }
        Ex->EndExPass();
    }
}
