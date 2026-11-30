// Included by RP9Ex.cpp: shares the compiler/cache and legacy state helpers.
#include "RP9FullHairMaterials.h"

static std::string RoomDataPath(const char* Relative)
{
    char Module[MAX_PATH] = {}; GetModuleFileNameA(nullptr, Module, MAX_PATH);
    char* Slash = strrchr(Module, '\\'); if (!Slash) return {};
    Slash[1] = 0; return std::string(Module) + "../DATA_EXTRA/ROOM_MATERIALS/" + Relative;
}

struct RoomFinishRule
{
    std::string Section;
    bool Prefix = false;
    bool Global = false;
    std::string Pattern;
    float Kind = 0;
};

static std::vector<RoomFinishRule> GRoomFinishRules;
static bool GRoomFinishLoaded = false;

static float RoomFinishKind(char const* Text)
{
    if (Text == nullptr)
        return 0;
    if (_stricmp(Text, "marble") == 0 || _stricmp(Text, "granite") == 0 || _stricmp(Text, "stone") == 0)
        return 1;
    if (_stricmp(Text, "glass") == 0 || _stricmp(Text, "bottle") == 0)
        return 2;
    if (_stricmp(Text, "weapon") == 0 || _stricmp(Text, "gun") == 0 || _stricmp(Text, "rifle") == 0 ||
        _stricmp(Text, "metal") == 0)
        return 3;
    if (_stricmp(Text, "wood") == 0)
        return 4;
    return 0;
}

static void RoomFinishTrim(char* Text)
{
    char* Start = Text;
    while (*Start == ' ' || *Start == '\t')
        ++Start;
    if (Start != Text)
        memmove(Text, Start, strlen(Start) + 1);
    size_t Length = strlen(Text);
    while (Length > 0 && (Text[Length - 1] == ' ' || Text[Length - 1] == '\t' ||
                          Text[Length - 1] == '\r' || Text[Length - 1] == '\n'))
        Text[--Length] = 0;
}

static void RoomFinishLoad()
{
    if (GRoomFinishLoaded)
        return;
    GRoomFinishLoaded = true;
    FILE* File = fopen(RoomDataPath("finishes.ini").c_str(), "rb");
    if (File == nullptr)
        return;
    char Line[512];
    std::string Section = "*";
    bool Prefix = false;
    while (fgets(Line, sizeof(Line), File))
    {
        RoomFinishTrim(Line);
        if (Line[0] == 0 || Line[0] == ';' || Line[0] == '#')
            continue;
        if (Line[0] == '[')
        {
            char* End = strchr(Line, ']');
            if (End == nullptr)
                continue;
            *End = 0;
            RoomFinishTrim(Line + 1);
            Section = LowerString(Line + 1);
            Prefix = !Section.empty() && Section.back() == '*';
            if (Prefix)
                Section.pop_back();
            if (Section.empty())
                Section = "*";
            continue;
        }
        char* Eq = strchr(Line, '=');
        if (Eq == nullptr)
            continue;
        *Eq = 0;
        RoomFinishTrim(Line);
        RoomFinishTrim(Eq + 1);
        float Kind = RoomFinishKind(Eq + 1);
        if (Line[0] == 0 || Kind == 0)
            continue;
        RoomFinishRule Rule;
        Rule.Section = Section;
        Rule.Prefix = Prefix;
        Rule.Global = Section == "props";
        Rule.Pattern = LowerString(Line);
        Rule.Kind = Kind;
        GRoomFinishRules.push_back(Rule);
    }
    fclose(File);
}

static float RoomFinishMatch(std::string const& Base, std::string const& Key)
{
    float Kind = 0;
    int Score = -1;
    for (size_t I = 0; I < GRoomFinishRules.size(); ++I)
    {
        RoomFinishRule const& Rule = GRoomFinishRules[I];
        bool SectionOk = Rule.Global || Rule.Section == "*" || Rule.Section == Base ||
                         (Rule.Prefix && Base.compare(0, Rule.Section.size(), Rule.Section) == 0);
        if (!SectionOk || Rule.Pattern.empty() || Key.find(Rule.Pattern) == std::string::npos)
            continue;
        int Next = static_cast<int>(Rule.Pattern.size());
        if (Rule.Global)
            Next += 3000;
        else if (Rule.Section != "*")
            Next += Rule.Prefix ? 1000 : 2000;
        if (Next >= Score)
        {
            Score = Next;
            Kind = Rule.Kind;
        }
    }
    return Kind;
}

GENRESULT DACOM_API FDirectX9::SetRoomProp(unsigned long Prop)
{
    auto* E = Ex_;
    if (!E)
        return GR_GENERIC;
    E->bRoomProp = Prop != 0;
    return GR_OK;
}

GENRESULT DACOM_API FDirectX9::SetRoomBase(char const* Nickname)
{
    auto* E = Ex_;
    if (!E)
        return GR_GENERIC;
    if (E->bRoomBaseRead && _stricmp(E->RoomBaseInput.c_str(), Nickname ? Nickname : "") == 0)
    {
        E->bRoomBrick = E->bRoomBaseBrick;
        return GR_OK;
    }
    std::string Raw = Nickname != nullptr ? LowerString(Nickname) : std::string();
    E->bRoomBaseRead = true;
    E->RoomBaseInput = Raw;
    std::string RoomFile;
    size_t Sep = Raw.find('|');
    if (Sep != std::string::npos)
    {
        RoomFile = Raw.substr(Sep + 1);
        Raw.resize(Sep);
    }
    E->RoomBase = Raw;
    // Every visitable base room. PetalDB marks those meshes as room, not prop.
    E->bRoomPolish = !Raw.empty();
    E->bRoomBar = false;
    E->bRoomBrick = false;
    if (!RoomFile.empty())
    {
        size_t Slash = RoomFile.find_last_of("/\\");
        std::string Name = Slash == std::string::npos ? RoomFile : RoomFile.substr(Slash + 1);
        size_t Dot = Name.rfind('.');
        if (Dot != std::string::npos)
            Name.resize(Dot);
        E->bRoomBar = Name.size() >= 4 && Name.compare(Name.size() - 4, 4, "_bar") == 0;
        if (Name.find("havana") != std::string::npos || Name.find("bw_02_bar") != std::string::npos ||
            Name.find("co_cad_01_bar") != std::string::npos || Name.find("co_och_01_bar") != std::string::npos ||
            Name.find("ku06_01_bar") != std::string::npos)
            E->bRoomBrick = true;
        else
        {
            char Module[MAX_PATH] = {};
            GetModuleFileNameA(nullptr, Module, MAX_PATH);
            char* ModuleSlash = strrchr(Module, '\\');
            if (ModuleSlash)
            {
                ModuleSlash[1] = 0;
                std::string Path = std::string(Module) + "..\\DATA\\" + RoomFile;
                for (char& Ch : Path)
                    if (Ch == '/')
                        Ch = '\\';
                FILE* File = fopen(Path.c_str(), "rb");
                if (File)
                {
                    char Buf[4096];
                    size_t N = fread(Buf, 1, sizeof(Buf) - 1, File);
                    fclose(File);
                    Buf[N] = 0;
                    for (size_t I = 0; I < N; ++I)
                        Buf[I] = (char)tolower((unsigned char)Buf[I]);
                    E->bRoomBrick = strstr(Buf, "bw_02_bar") != nullptr || strstr(Buf, "hi_havana") != nullptr;
                }
            }
        }
    }
    E->bRoomBaseBrick = E->bRoomBrick;
    {
        char LogPath[MAX_PATH] = {};
        if (GetEnvironmentVariableA("LOCALAPPDATA", LogPath, MAX_PATH))
        {
            strcat(LogPath, "\\Freelancer-Decomp\\Diagnostics\\room_bar.txt");
            if (FILE* Log = fopen(LogPath, "wb"))
            {
                fprintf(Log, "base=%s brick=%d file=%s\n", E->RoomBase.c_str(), (int)E->bRoomBrick, RoomFile.c_str());
                fclose(Log);
            }
        }
    }
    return GR_OK;
}

void FDirectX9::ExRoomMaterialRead()
{
    auto* E = Ex_; if (!E) return;
    if (!E->bRoomRead)
    {
        E->bRoomRead = true;
        E->bRoomEnabled = ReadShadowSetting("room_materials", 1, 0, 1) > .5f;
        if (!E->bRoomEnabled) return;
        FILE* File = fopen(RoomDataPath("profiles.txt").c_str(), "rb");
        if (File)
        {
            char Line[2048], Map[65], Key[1536];
            while (fgets(Line, sizeof(Line), File))
            {
                FRp9ExState::RoomProfile P;
                if (sscanf(Line, "%f %f %f %f %64s %1535[^\r\n]", &P.Normal, &P.Roughness,
                           &P.Specular, &P.Skin, Map, Key) != 6) continue;
                // Only generated hexadecimal filenames; no paths from a profile.
                if (strlen(Map) != 36 || strspn(Map, "0123456789abcdef") != 32 || strcmp(Map+32,".dds")) continue;
                if (!std::isfinite(P.Normal) || !std::isfinite(P.Roughness) || !std::isfinite(P.Specular) || !std::isfinite(P.Skin) ||
                    P.Normal < 0 || P.Normal > 1 || P.Roughness < .16f || P.Roughness > 1 ||
                    P.Specular < 0 || P.Specular > 2 || P.Skin < -1 || P.Skin > 1) continue;
                P.Normal=Rp9UserGraphics("room_normal_strength",P.Normal);
                P.Specular=Rp9UserGraphics("room_specular_strength",P.Specular);
                P.Map = Map; E->RoomProfiles[LowerString(Key)] = P;
            }
            fclose(File);
        }
        E->RoomSelections.clear();E->RoomLoadedMaps.clear();
        E->RoomByTexture.clear();
        for (auto& Item : E->RoomProfiles)
        {
            size_t Bar = Item.first.rfind('|');
            if (Bar != std::string::npos)
            {
                E->RoomByTexture[Item.first.substr(0, Bar)] = &Item.second;
                E->RoomByTexture[Item.first.substr(Bar + 1)] = &Item.second;
            }
        }
        ExLogf(kExFdumpNotice, "NOTICE", __LINE__, "room materials: %u profiles, %s; authored room lights and UVs retained",
            (unsigned)E->RoomProfiles.size(), E->bRoomEnabled ? "enabled" : "disabled");
        RoomFinishLoad();
        E->bRoomFinishLog = ReadShadowSetting("room_finish_log", 0, 0, 1) > .5f;
        ExLogf(kExFdumpNotice, "NOTICE", __LINE__, "room finishes: %u rules",
            (unsigned)GRoomFinishRules.size());
    }
}

GENRESULT DACOM_API FDirectX9::SetRoomMaterialFrame(unsigned long Enabled)
{
    G_RoomCpuProfile.Frame(Enabled!=0);
    auto* E = Ex_; if (!E) return GR_GENERIC;
    ExFlushSurfaceInstances(); ExSurfaceEnd(); ExSurfaceRelease();
    E->RoomCurrent = nullptr; E->bRoomFrame = Enabled != 0; if (!Enabled) E->bRoomProp = false;
    if (!Enabled && Device_) Rp9SetTexture(Device_,14,nullptr);
    if (Enabled) ExRoomMaterialRead();
    if (Enabled)
    {
        E->bRoomPaletteUnsupported = false;
        ++E->RoomFrame;
        // Older clients retain their bounded frame cache. A visit owns all its maps,
        // including characters outside the camera, until its last room is destroyed.
        if (E->RoomCacheOwners.empty() && (E->RoomFrame % 120) == 0)
            for (auto& Item : E->RoomProfiles)
                if (Item.second.Texture && E->RoomFrame - Item.second.LastFrame > 120)
                { Item.second.Texture->Release(); Item.second.Texture = nullptr; Item.second.Tried = false; Item.second.SharedSource = nullptr; }
    }
    return GR_OK;
}

static float RoomDetailKind(const char* Detail)
{
    if (Rp9MaterialContains(Detail,"wood")) return 4;
    if (Rp9MaterialContains(Detail,"marble") || Rp9MaterialContains(Detail,"granite") ||
        Rp9MaterialContains(Detail,"stone")) return 1;
    if (Rp9MaterialContains(Detail,"metal")) return 3;
    if (Rp9MaterialContains(Detail,"glass")) return 2;
    return 0;
}

GENRESULT DACOM_API FDirectX9::SetRoomDetail(const char* Detail)
{
    auto* E = Ex_; if (!E) return GR_GENERIC;
    // The text is diagnostic only; shader selection needs just the finish kind.
    E->RoomDetail.clear();
    if(E->bRoomFinishLog && Detail) E->RoomDetail=LowerString(Detail);
    float Kind = RoomDetailKind(Detail);
    if (Kind != 0)
    {
        E->RoomFinish = Kind;
        if (!E->RoomCurrent && E->bRoomFrame && E->bRoomEnabled)
        {
            E->PropFallback.Normal = 0;
            E->PropFallback.Roughness = 0.16f;
            E->PropFallback.Specular = 1.6f;
            E->PropFallback.Skin = 0;
            E->PropFallback.Tried = true;
            E->RoomCurrent = &E->PropFallback;
        }
    }
    return GR_OK;
}

// Authored Bretonian bar atlases, inspected in the CMP texture libraries.
// 0 = native/general room finish, 1 = restrained relief, 2 = masonry relief.
// Exact atlas stems retain exporter suffixes; unrelated rooms with generic names
// are not selected. Barbican is deliberately excluded.
static int BretonBarRelief(const char* Texture)
{
    if (!Texture) return 0;
    // This selector runs for every room material, including non-Bretonian
    // rooms and shadow passes. Reject foreign atlases by their export stamp
    // before checking stems. Do not allocate ~100 temporary strings per draw.
    // Authored stems contain no '.', and suffixes after the stamp remain legal.
    const char* Dot=std::strchr(Texture,'.');
    if (!Dot) return 0;
    const char* Stem=Texture;
    auto Match=[&](const char* S) {
        const size_t N=std::strlen(S);
        return size_t(Dot-Stem)==N && _strnicmp(Stem,S,N)==0;
    };
    if (_strnicmp(Dot,".tga021211150031",16)==0)
    {
        for (const char* S : {"main_floor-1","main_floor-2","main_floor-3","main_floor-4",
                             "floor_rest","wall-1","wall-2","wall-3","wall-4","arcs+ccol"})
            if(Match(S)) return 2;
        for (const char* S : {"bar_stojka-1","barrels","chairs-1","column_mask","column_mask-1",
                             "quad-table-1","f_place-1","f_place-2","f_place-3","br_bar_equip"})
            if(Match(S)) return 1;
    }
    else if (_strnicmp(Dot,".tga030103145139",16)==0 && _strnicmp(Texture,"bret_bar#2_",11)==0)
    {
        Stem+=11;
        for (const char* S : {"03","04","05","06","10","11","12","13","14"})
            if(Match(S)) return 2;
        for (const char* S : {"01","02","08","09","15","16","18","19","20","21","22","24"})
            if(Match(S)) return 1;
    }
    else if (_strnicmp(Dot,".tga021124165307",16)==0 && _strnicmp(Texture,"bret_bar#3-",11)==0)
    {
        Stem+=11;
        for (const char* S : {"02","10","19","20","21","22","23","28","29","30"})
            if(Match(S)) return 2;
        for (const char* S : {"03","04","05","06","08","11","12","13","14","15","16","24","25","26","27"})
            if(Match(S)) return 1;
    }
    else if (_strnicmp(Dot,".tga021219125156",16)==0 && _strnicmp(Texture,"bsbar-",6)==0)
    {
        Stem+=6;
        for (const char* S : {"1","2","3","4","5","6","7","10","11"})
            if(Match(S)) return 2;
        for (const char* S : {"8","9","12","14","15","16","17","18","19","20"})
            if(Match(S)) return 1;
    }
    return 0;
}

static FRp9ExState::RoomSelection RoomSelectMaterial(FRp9ExState* E, const char* Name,
                                                    const char* Texture, const std::string& Key)
{
    using Selection=FRp9ExState::RoomSelection;
    Selection S;
    // N_CITY architecture on the user's Nomad test base; no shared terrain,
    // smoke or unrelated bases inherit this finish.
    if (E->RoomBase=="co_och_01_base" && Texture &&
        ((_stricmp(Name,"the_n_city")==0 && _stricmp(Texture,"the_n_city.tga")==0) ||
         (_stricmp(Name,"n_city2")==0 && _stricmp(Texture,"n_city2.tga")==0)))
    {
        auto& City=E->RoomProfiles[Key];
        if(City.Map.empty()){City.Map="nomad_city_"+LowerString(Name)+".png";City.Tried=false;}
        City.Normal=.65f;City.Roughness=.36f;City.Specular=.85f;City.Skin=0;
        S.Exact=&City;S.Finish=7.f;S.Route=Selection::City;return S;
    }
    if(_stricmp(Name,"the_n_city")==0 || _stricmp(Name,"n_city2")==0)
    { S.Route=Selection::Native;return S; }
    // This atlas belongs only to the integrated Nomad body, never human skin.
    if (Texture && _stricmp(Name,"alien_nomad_body")==0 && _stricmp(Texture,"alien_nomad_body.tga")==0)
    {
        auto& Alien=E->RoomProfiles["alien_nomad_body|alien_nomad_body.tga"];
        if (Alien.Map.empty()) { Alien.Map="alien_nomad_surface.png"; Alien.Tried=false; }
        Alien.Normal=.65f; Alien.Roughness=.36f; Alien.Specular=.85f; Alien.Skin=0;
        S.Exact=&Alien;S.Finish=6.f;S.Route=Selection::Alien;return S;
    }
    // Exact authored hair-only groups; never activate on a shared face atlas.
    if (Texture && (_strnicmp(Name,"short_hair_",11)==0 ||
                    _strnicmp(Name,"hero_hair_",10)==0 ||
                    _stricmp(Name,"hatcher_hair_v1")==0 ||
                    _stricmp(Name,"hatcher_hat_hair")==0))
    for (auto const& Entry : kFullHairMaterials)
    {
        if (_stricmp(Name,Entry.Name)!=0 || _stricmp(Texture,Entry.Texture)!=0) continue;
        auto& Hair=E->RoomProfiles[Key];
        if (Hair.Map.empty()) { Hair.Map=Entry.Map; Hair.Tried=false; }
        S.Exact=&Hair;S.Finish=5.4f;S.Route=Selection::Hair;return S;
    }
    auto FacePart = [](const char* S) {
        if (!S || !S[0]) return false;
        return Rp9MaterialContains(S,"_head") || Rp9MaterialContains(S,"head0") ||
               Rp9MaterialContains(S,"eyelid") || Rp9MaterialContains(S,"eye") ||
               Rp9MaterialContains(S,"beard") || Rp9MaterialContains(S,"teeth") ||
               Rp9MaterialContains(S,"hair") || Rp9MaterialContains(S,"moust");
    };
    if (FacePart(Name) || FacePart(Texture))
    { S.Route=Selection::Native;return S; }
    S.Finish = RoomFinishMatch(E->RoomBase, Key);
    if (E->bRoomFinishLog && E->RoomFinishLogged.insert(Key).second)
        ExLogf(kExFdumpNotice, "NOTICE", __LINE__, "room finish: %s base %s -> %.0f",
            Key.c_str(), E->RoomBase.c_str(), S.Finish);
    auto Found = E->RoomProfiles.find(Key);
    if (Found != E->RoomProfiles.end())
        S.Exact = &Found->second;
    auto BrickText = [](const char* S) {
        if (!S || !S[0]) return false;
        return Rp9MaterialContains(S,"ispahic");
    };
    const int BretonRelief=BretonBarRelief(Texture);
    S.Breton=BretonRelief!=0;
    S.Brick=BrickText(Name) || BrickText(Texture) || S.Breton;
    if (!S.Exact)
    {
        unsigned Index=0;
        for (const char* Text : {Texture, Name})
        {
            auto& Match=S.ByTexture[Index++];
            if (!Text || !Text[0]) continue;
            std::string Tex = LowerString(Text);
            auto Tga = Tex.find(".tga");
            if (Tga != std::string::npos)
                Tex.resize(Tga + 4);
            auto ByTex = E->RoomByTexture.find(Tex);
            if (ByTex != E->RoomByTexture.end()) Match=ByTex->second;
        }
    }
    S.Masonry=true;
    if(S.Breton) S.Masonry=BretonRelief==2;
    else if(Texture) {
        const char* Number=nullptr;
        if(_strnicmp(Texture,"hispahic_m_",11)==0) Number=Texture+11;
        else if(_strnicmp(Texture,"ispahic_m_",10)==0) Number=Texture+10;
        if(Number) for(const char* Wood : {"08.tga","15.tga","16.tga","17.tga","22.tga","24.tga","26.tga"})
            if(_stricmp(Number,Wood)==0){S.Masonry=false;break;}
    }
    return S;
}

GENRESULT DACOM_API FDirectX9::SetRoomMaterial(const char* Name, const char* Texture)
{
    FRoomCpuScope Profile(ERoomCpuSection::MaterialSelect);
    auto* E=Ex_;if(!E)return GR_GENERIC;
    E->RoomCurrent=nullptr;E->ShipNormalCurrent=nullptr;E->RoomDetail.clear();
    E->RoomFinish=0;
    E->bRoomBrickDraw=E->bRoomMasonry=E->bRoomBretonRelief=false;
    if(E->bShipNormalScope && !E->bRoomFrame && Name) {
        auto& Profiles=E->bSolarNormalScope ? E->SolarNormalProfiles : E->ShipNormalProfiles;
        auto Found=Profiles.find(FRp9MaterialKeyView(Name,Texture));
        if(Found!=Profiles.end())E->ShipNormalCurrent=Found->second;
    }
    if(!E->bRoomFrame || !E->bRoomEnabled || !Name)return GR_OK;
    // Cache only immutable classification. Prop/brick context, quality, texture
    // residency and the active profile remain live; no D3D or caller-pointer keys.
    if(E->RoomSelectionBase!=E->RoomBase || E->RoomSelectionProfiles!=E->RoomProfiles.size()) {
        E->RoomSelections.clear();E->RoomSelectionBase=E->RoomBase;
        E->RoomSelectionProfiles=E->RoomProfiles.size();
    }
    auto Found=E->RoomSelections.find(FRp9MaterialKeyView(Name,Texture));
    if(Found==E->RoomSelections.end()) {
        if(E->RoomSelections.size()>=32768)E->RoomSelections.clear();
        std::string Key=LowerString(std::string(Name)+"|"+(Texture?Texture:""));
        auto Selection=RoomSelectMaterial(E,Name,Texture,Key);
        Found=E->RoomSelections.emplace(std::move(Key),Selection).first;
        E->RoomSelectionProfiles=E->RoomProfiles.size();
    }
    const auto& S=Found->second;
    E->RoomFinish=S.Finish;E->RoomCurrent=S.Exact;
    using Selection=FRp9ExState::RoomSelection;
    if(S.Route==Selection::Hair) {
        const float Quality=Rp9UserGraphics("character_hair",3);
        if(Quality<.5f){E->RoomCurrent=nullptr;E->RoomFinish=0;return GR_OK;}
        auto& Hair=*E->RoomCurrent;
        Hair.Normal=(.36f+.14f*Quality)*1.08f;Hair.Roughness=.50f;
        Hair.Specular=.28f+.07f*Quality;Hair.Skin=.25f;
    }
    if(S.Route!=Selection::General)return GR_OK;
    const bool BrickNamed=S.Brick;
    E->bRoomBretonRelief=S.Breton;
    if(BrickNamed)E->bRoomBrick=true;
    if(!E->RoomCurrent && E->bRoomBrick)
        for(auto* P:S.ByTexture)if(P && P->Skin<-.5f){E->RoomCurrent=P;break;}
    if (!E->RoomCurrent && E->RoomFinish != 0 && !BrickNamed)
    {
        E->PropFallback.Normal = 0;
        E->PropFallback.Roughness = 0.16f;
        E->PropFallback.Specular = 1.6f;
        E->PropFallback.Skin = 0;
        E->PropFallback.Tried = true;
        E->RoomCurrent = &E->PropFallback;
    }
    if (BrickNamed && !E->bRoomProp && (!E->RoomCurrent || E->RoomCurrent->Skin >= -.5f))
    {
        E->PropFallback.Normal = 1.f;
        E->PropFallback.Roughness = 0.45f;
        E->PropFallback.Specular = 0.35f;
        E->PropFallback.Skin = -1.f;
        E->PropFallback.Map.clear();
        E->PropFallback.Tried = true;
        E->PropFallback.Texture = nullptr;
        E->RoomCurrent = &E->PropFallback;
    }
    // Select per material, not per base: Havana/Cadiz rooms share these authored
    // wall and wood textures. Actors and unrelated props must retain their route.
    E->bRoomBrickDraw = BrickNamed && !E->bRoomProp && E->RoomCurrent &&
                        E->RoomCurrent->Skin < -.5f;
    // Full relief across the Havana family, including mixed masonry atlases.
    // Only predominantly wooden panels/furniture retain the quarter treatment.
    E->bRoomMasonry=E->bRoomBrickDraw && Texture && S.Masonry;
    if (E->bRoomFinishLog && E->bRoomBrick) {
        static std::set<std::string> Seen;
        if (Seen.size()<128 && Seen.insert(Found->first).second)
            ExLogf(kExFdumpNotice,"NOTICE",__LINE__,
                "room relief selection: %s prop=%d selected=%d profile=%s",
                Found->first.c_str(),(int)E->bRoomProp,(int)E->bRoomBrickDraw,
                E->RoomCurrent ? E->RoomCurrent->Map.c_str() : "NONE");
    }
    return GR_OK;
}

void FDirectX9::ExRoomMaterialRelease()
{
    auto* E = Ex_; if (!E) return;
    E->RoomSelections.clear();E->RoomLoadedMaps.clear();
    for (auto& Item : E->RoomProfiles)
    {
        if (Item.second.Texture) Item.second.Texture->Release();
        Item.second.Texture = nullptr; Item.second.Tried = false; Item.second.SharedSource = nullptr;
    }
    if (E->RoomVs) E->RoomVs->Release(); E->RoomVs = nullptr;
    if (E->RoomSkinVs) E->RoomSkinVs->Release(); E->RoomSkinVs = nullptr;
    if (E->RoomPs) E->RoomPs->Release(); E->RoomPs = nullptr;
    if (E->RoomAoPs) E->RoomAoPs->Release(); E->RoomAoPs = nullptr;
    E->bRoomAoFailed = false;
    E->RoomCurrent = nullptr; E->bRoomFrame = E->bRoomFailed = E->bRoomSkinFailed = false;
    E->RoomPreloadedMaterials.clear();
}

GENRESULT DACOM_API FDirectX9::BeginRoomMaterialCache(void* Owner, const char* Base)
{
    auto* E = Ex_;
    if (!E || !Owner) return GR_GENERIC;
    E->RoomCacheOwners[Owner] = Base ? LowerString(Base) : std::string();
    ExRoomMaterialRead();
    return GR_OK;
}

GENRESULT DACOM_API FDirectX9::EndRoomMaterialCache(void* Owner)
{
    auto* E = Ex_; if (!E) return GR_GENERIC;
    if (!E->RoomCacheOwners.erase(Owner) || !E->RoomCacheOwners.empty()) return GR_OK;
    E->RoomCurrent=nullptr;
    E->RoomSelections.clear();E->RoomLoadedMaps.clear();
    E->RoomFinishLogged.clear();E->RoomLoggedMaps.clear();
    // Keep compiled shaders; release textures and failed-load entries for the next visit.
    for (auto& Item : E->RoomProfiles)
    {
        if (Item.second.Texture) Item.second.Texture->Release();
        Item.second.Texture = nullptr; Item.second.Tried = false; Item.second.SharedSource = nullptr;
    }
    E->RoomPreloadedMaterials.clear();
    E->bRoomBaseRead = false;
    return GR_OK;
}

bool FDirectX9::ExRoomMaterialPrepare(bool Skin)
{
    auto* E = Ex_;
    if (!E || !Device_ || E->bRoomFailed || (Skin && E->bRoomSkinFailed)) return false;
    if (!E->RoomVs || !E->RoomPs)
        if (!ExCompileShaderPair("room_material.hlsl", &E->RoomVs, &E->RoomPs, "VSMain", "PSMain"))
        { E->bRoomFailed = true; return false; }
    if (Skin && !E->RoomSkinVs)
    {
        IDirect3DPixelShader9* Ps = nullptr;
        bool Ok = ExCompileShaderPair("room_material.hlsl", &E->RoomSkinVs, &Ps, "VSSkin", "PSMain");
        if (Ps) Ps->Release();
        if (!Ok) { E->bRoomSkinFailed=true;return false; }
    }
    return true;
}

void FDirectX9::ExRoomMaterialLoad()
{
    auto* E = Ex_;
    if (!E || !Device_ || !E->RoomCurrent) return;
    auto& P = *E->RoomCurrent;
    P.LastFrame = E->RoomFrame;
    if(P.Tried) {
        // Keep the shared source resident while an alias is used, without a
        // filename lookup on each draw. Profiles outlive their visit textures.
        if(P.SharedSource)P.SharedSource->LastFrame=E->RoomFrame;
        return;
    }
    if(P.Map.empty())return;
    auto Loaded=E->RoomLoadedMaps.find(P.Map);
    // Different authored material names may use the same generated map.
    if(Loaded!=E->RoomLoadedMaps.end() && Loaded->second!=&P && Loaded->second->Tried) {
        P.Tried=true;P.Texture=Loaded->second->Texture;
        P.SharedSource=Loaded->second;P.SharedSource->LastFrame=E->RoomFrame;
        if(P.Texture)P.Texture->AddRef();
        return;
    }
    E->RoomLoadedMaps[P.Map]=&P;
    P.SharedSource=nullptr;
    RuntimeHitchScope Hitch("room_texture", P.Map.c_str());
    P.Tried = true;
    ++E->RoomTextureLoads;
    D3DXCreateTextureFromFileExA(Device_, RoomDataPath(P.Map.c_str()).c_str(), D3DX_DEFAULT, D3DX_DEFAULT,
        D3DX_DEFAULT, 0, D3DFMT_A8R8G8B8, D3DPOOL_MANAGED, D3DX_FILTER_NONE, D3DX_FILTER_NONE, 0, nullptr, nullptr, &P.Texture);
    if (P.Texture) P.Texture->PreLoad();
    else ExLogf(kExFdumpWarning,"WARNING",__LINE__,"room map unavailable: %s; native material retained",P.Map.c_str());
}

GENRESULT DACOM_API FDirectX9::PreloadRoomMaterial(const char* Name, const char* Texture)
{
    auto* E = Ex_;
    if (!E || !Device_ || !Name || !Texture || !E->bRoomEnabled || E->RoomCacheOwners.empty()) return GR_OK;
    // Selection is shared with rendering, but loading must not alter the active draw.
    const auto Current = E->RoomCurrent;
    const auto ShipCurrent = E->ShipNormalCurrent;
    const auto Fallback = E->PropFallback;
    const auto Base = E->RoomBase, Detail = E->RoomDetail;
    const float Finish = E->RoomFinish;
    const bool Frame = E->bRoomFrame, Prop = E->bRoomProp, Brick = E->bRoomBrick;
    const bool BrickDraw = E->bRoomBrickDraw, Masonry = E->bRoomMasonry, Breton = E->bRoomBretonRelief;
    E->bRoomFrame = true; E->bRoomProp = false;
    for (const auto& Owner : E->RoomCacheOwners)
    {
        const std::string Key = Owner.second + "|" + LowerString(std::string(Name) + "|" + Texture);
        if (!E->RoomPreloadedMaterials.insert(Key).second) continue;
        E->RoomBase = Owner.second; E->bRoomBrick = false;
        SetRoomMaterial(Name, Texture);
        if (E->RoomCurrent && E->RoomCurrent->Skin <= .5f)
        {
            ExRoomMaterialPrepare(true);
            ExRoomMaterialLoad();
        }
    }
    E->RoomCurrent = Current; E->ShipNormalCurrent = ShipCurrent; E->PropFallback = Fallback;
    E->RoomBase = Base; E->RoomDetail = Detail; E->RoomFinish = Finish;
    E->bRoomFrame = Frame; E->bRoomProp = Prop; E->bRoomBrick = Brick;
    E->bRoomBrickDraw = BrickDraw; E->bRoomMasonry = Masonry; E->bRoomBretonRelief = Breton;
    return GR_OK;
}

unsigned long DACOM_API FDirectX9::CharacterQualityPass()
{
    static const bool Enabled=ReadShadowSetting("character_dynamic_quality",1,0,1)>.5f;
    if(!Enabled)return 0;
    return !Ex_ ? 0ul : Ex_->bShadowDrawing ? 2ul : Ex_->bRoomFrame ? 1ul : 0ul;
}

float DACOM_API FDirectX9::SetCharacterQuality(float Strength)
{
    if (!Ex_) return 1.f;
    const float Old=Ex_->CharacterQualityStrength;
    Ex_->CharacterQualityStrength=std::isfinite(Strength) ? (std::max)(0.f,(std::min)(1.f,Strength)) : 1.f;
    return Old;
}

bool FDirectX9::ExRoomMaterialBegin()
{
    FRoomCpuScope Profile(ERoomCpuSection::MaterialBind);
    auto* E = Ex_;
    // Bounded diagnostics for the actual authored draw states, not just shader compilation.
    if (E && E->bRoomFrame && E->bRoomEnabled && E->bRoomFinishLog && E->bRoomBrick && Device_) {
        auto State=[&](unsigned S,unsigned T) {auto& V=DeviceStates_.TextureStates[S][T];return V.bValid?V.Value:~0u;};
        char Line[1024];
        sprintf_s(Line,"room relief draw: selected=%d prop=%d profile=%s enabled=%d failed=%d pass=%d shadow=%d active=%d material=%d fvf=%lx blend=%lu stages=%lu/%lu/%lu uv=%lu/%lu transform=%lu/%lu detail=%s",
            (int)E->bRoomBrickDraw,(int)E->bRoomProp,E->RoomCurrent?E->RoomCurrent->Map.c_str():"NONE",
            (int)E->bRoomEnabled,(int)E->bRoomFailed,(int)E->bInPass,(int)E->bShadowDrawing,(int)E->bSurfaceActive,(int)E->bSurfaceMaterialValid,
            (unsigned long)(StreamCache_.Fvf?StreamCache_.Fvf:StreamCache_.VertexBuffer?StreamCache_.VertexBuffer->Fvf:0),
            (unsigned long)RenderStates_.GetPending(D3DRS_ALPHABLENDENABLE),
            (unsigned long)State(0,D3DTSS_COLOROP),(unsigned long)State(1,D3DTSS_COLOROP),(unsigned long)State(2,D3DTSS_COLOROP),
            (unsigned long)State(0,D3DTSS_TEXCOORDINDEX),(unsigned long)State(1,D3DTSS_TEXCOORDINDEX),
            (unsigned long)State(0,D3DTSS_TEXTURETRANSFORMFLAGS),(unsigned long)State(1,D3DTSS_TEXTURETRANSFORMFLAGS),E->RoomDetail.c_str());
        static std::set<std::string> Seen;
        if(Seen.size()<128 && Seen.insert(Line).second) ExLog(kExFdumpNotice,"NOTICE",__LINE__,Line);
    }
    if (!E || !Device_ || !E->bRoomFrame || !E->bRoomEnabled || E->bRoomFailed ||
        E->bInPass || E->bShadowDrawing || E->bSurfaceActive) return false;
    if (!E->RoomCurrent || !E->bSurfaceMaterialValid) return false;
    if (E->CharacterQualityStrength<=0.f) return false;
    // Restore native face shading, including its per-vertex lighting. Merely
    // zeroing the generated normal would retain the new per-pixel facial shading.
    if (E->RoomCurrent->Skin > .5f) return false;
    const bool Hair=E->RoomFinish>=5.f && E->RoomFinish<5.5f && E->RoomCurrent->Skin==.25f;
    const bool Alien=E->RoomFinish==6.f || E->RoomFinish==7.f;
    if (!Hair && !Alien && E->bRoomBrick && E->RoomCurrent->Skin >= -.5f) return false;
    const unsigned Fvf = StreamCache_.Fvf ? StreamCache_.Fvf : StreamCache_.VertexBuffer ? StreamCache_.VertexBuffer->Fvf : 0;
    const unsigned Uvs = (Fvf & D3DFVF_TEXCOUNT_MASK) >> D3DFVF_TEXCOUNT_SHIFT;
    const bool Skin = (Fvf & D3DFVF_POSITION_MASK) == D3DFVF_XYZB4 && (Fvf & D3DFVF_LASTBETA_UBYTE4) &&
                     RenderStates_.GetPending(D3DRS_INDEXEDVERTEXBLENDENABLE) && RenderStates_.GetPending(D3DRS_VERTEXBLEND) == D3DVBF_3WEIGHTS;
    if(Skin && E->RoomFinish==7.f)return false;
    if (Skin && !Hair && !Alien && (E->bRoomBrick || E->bRoomBrickDraw || E->RoomCurrent->Skin < -.5f)) return false;
    const unsigned FvfBody = Fvf;
    if ((!Skin && (FvfBody & D3DFVF_POSITION_MASK) != D3DFVF_XYZ) || !(FvfBody & D3DFVF_NORMAL) ||
        !Uvs || Uvs > 3 || (Fvf & 0xffff0000u) ||
        (RenderStates_.GetPending(D3DRS_ALPHABLENDENABLE) &&
        !(Hair || Alien || (E->RoomFinish > 1.5f && E->RoomFinish < 2.5f)))) return false;
    if (Skin && E->bRoomPaletteUnsupported) return false;
    // Never reinterpret authored reflection vectors or unusual multipass blends.
    auto Tss = [&](unsigned S, unsigned T, unsigned Default) {
        auto& V = DeviceStates_.TextureStates[S][T]; return V.bValid ? V.Value : Default;
    };
    unsigned Stages = 0;
    for (unsigned S = 0; S < 3; ++S)
    {
        unsigned Op = Tss(S, D3DTSS_COLOROP, S ? D3DTOP_DISABLE : D3DTOP_MODULATE);
        if (Op == D3DTOP_DISABLE) break;
        if (S == 2 || Op < 2 || Op > 16 || Tss(S,D3DTSS_ALPHAOP,D3DTOP_SELECTARG1) > 16 ||
            Tss(S,D3DTSS_TEXCOORDINDEX,S) >= Uvs ||
            (Tss(S,D3DTSS_TEXTURETRANSFORMFLAGS,0) != 0 && Tss(S,D3DTSS_TEXTURETRANSFORMFLAGS,0) != D3DTTFF_COUNT2) ||
            Tss(S,D3DTSS_RESULTARG,D3DTA_CURRENT) != D3DTA_CURRENT) return false;
        for (unsigned A : {D3DTSS_COLORARG1, D3DTSS_COLORARG2, D3DTSS_ALPHAARG1, D3DTSS_ALPHAARG2})
            if ((Tss(S,A,A == D3DTSS_COLORARG1 || A == D3DTSS_ALPHAARG1 ? D3DTA_TEXTURE : D3DTA_CURRENT) & 15) > 3) return false;
        if (!DeviceStates_.TextureBindings[S].bValid) return false;
        auto* Tex = PipelineTextureFromHandle(DeviceStates_.TextureBindings[S].Handle);
        if (!Tex || Tex->GetType() != D3DRTYPE_TEXTURE) return false;
        ++Stages;
    }
    if (!Stages) return false;
    if (!ExRoomMaterialPrepare(Skin)) return false;
    auto& P = *E->RoomCurrent;
    ExRoomMaterialLoad();
    if (!P.Texture && !P.Map.empty() && !E->bRoomBrickDraw) return false;
    float Vs[22*4] = {};
    MulMatrix4(Transforms_.World.Values, Transforms_.View.Values, Vs);
    memcpy(Vs+16,Transforms_.Projection.Values,64);
    D3DXMATRIX M,Inv,N; memcpy(&M,Vs,64);
    if (!D3DXMatrixInverse(&Inv,nullptr,&M)) return false; D3DXMatrixTranspose(&N,&Inv); memcpy(Vs+32,&N,64);
    memcpy(Vs+48,DeviceStates_.TextureTransforms[0].Values,64);memcpy(Vs+64,DeviceStates_.TextureTransforms[1].Values,64);
    Vs[80]=(float)Tss(0,D3DTSS_TEXCOORDINDEX,0);Vs[81]=Stages>1 ? (float)Tss(1,D3DTSS_TEXCOORDINDEX,1) : 0;
    Vs[82]=(float)Tss(0,D3DTSS_TEXTURETRANSFORMFLAGS,0);Vs[83]=(float)Tss(1,D3DTSS_TEXTURETRANSFORMFLAGS,0);
    Vs[84]=(Fvf&D3DFVF_DIFFUSE) ? 1.f : 0.f;Vs[85]=(Fvf&D3DFVF_SPECULAR) ? 1.f : 0.f;
    float Ps[64*4] = {};
    auto Set = [&](unsigned R,float X,float Y,float Z,float W){float* V=Ps+R*4;V[0]=X;V[1]=Y;V[2]=Z;V[3]=W;};
    auto Colour = [&](unsigned R,unsigned C){Set(R,((C>>16)&255)/255.f,((C>>8)&255)/255.f,(C&255)/255.f,((C>>24)&255)/255.f);};
    Set(63,E->CharacterQualityStrength,0,0,0);
    const auto& Mat=E->SurfaceMaterial;
    memcpy(Ps,&Mat.Diffuse,16);memcpy(Ps+4,&Mat.Ambient,16);memcpy(Ps+8,&Mat.Emissive,16);memcpy(Ps+12,&Mat.Specular,16);
    static const unsigned MaxLights=(unsigned)ReadShadowSetting("room_light_count",8,1,8);
    D3DLIGHT9 Lights[8];unsigned Count=ExCollectSurfaceLights(Lights,MaxLights);
    Set(4,(float)Count,RenderStates_.GetPending(D3DRS_LIGHTING) ? 1.f : 0.f,P.Texture ? 1.f : 0.f,(float)Stages);
    unsigned FogMode=RenderStates_.GetPending(D3DRS_FOGTABLEMODE);
    if (!FogMode) FogMode=RenderStates_.GetPending(D3DRS_FOGVERTEXMODE);
    if (!RenderStates_.GetPending(D3DRS_FOGENABLE)) FogMode=0;
    Set(5,FloatBits(RenderStates_.GetPending(D3DRS_FOGSTART)),FloatBits(RenderStates_.GetPending(D3DRS_FOGEND)),
        FloatBits(RenderStates_.GetPending(D3DRS_FOGDENSITY)),(float)FogMode);
    Colour(6,RenderStates_.GetPending(D3DRS_FOGCOLOR));Ps[27]=RenderStates_.GetPending(D3DRS_RANGEFOGENABLE) ? 1.f : 0.f;
    for (unsigned S=0;S<Stages;++S)
    {
        Set(7+S,(float)Tss(S,D3DTSS_COLOROP,D3DTOP_MODULATE),(float)Tss(S,D3DTSS_ALPHAOP,D3DTOP_SELECTARG1),
            (float)Tss(S,D3DTSS_COLORARG1,D3DTA_TEXTURE),(float)Tss(S,D3DTSS_COLORARG2,D3DTA_CURRENT));
        Ps[36+S*2]=(float)Tss(S,D3DTSS_ALPHAARG1,D3DTA_TEXTURE);Ps[37+S*2]=(float)Tss(S,D3DTSS_ALPHAARG2,D3DTA_CURRENT);
    }
    Colour(10,RenderStates_.GetPending(D3DRS_TEXTUREFACTOR));
    Set(11,Rp9UserGraphics("room_normal_strength",P.Normal)*E->CharacterQualityStrength,P.Roughness,
        Rp9UserGraphics("room_specular_strength",P.Specular)*E->CharacterQualityStrength,P.Skin);
    Colour(53,RenderStates_.GetPending(D3DRS_AMBIENT));
    memcpy(&M,Transforms_.View.Values,64);
    for (unsigned I=0;I<Count;++I)
    {
        auto& L=Lights[I];D3DXVECTOR3 Pos,Dir;
        D3DXVec3TransformCoord(&Pos,reinterpret_cast<const D3DXVECTOR3*>(&L.Position),&M);
        D3DXVec3TransformNormal(&Dir,reinterpret_cast<const D3DXVECTOR3*>(&L.Direction),&M);
        unsigned R=12+I*5;Set(R,Pos.x,Pos.y,Pos.z,(float)L.Type);Set(R+1,Dir.x,Dir.y,Dir.z,L.Range);
        Set(R+2,L.Diffuse.r,L.Diffuse.g,L.Diffuse.b,L.Falloff);
        bool S=L.Specular.r>0 || L.Specular.g>0 || L.Specular.b>0;
        Set(R+3,S?L.Specular.r:L.Diffuse.r,S?L.Specular.g:L.Diffuse.g,S?L.Specular.b:L.Diffuse.b,std::cos(L.Phi*.5f));
        Set(R+4,L.Attenuation0,L.Attenuation1,L.Attenuation2,std::cos(L.Theta*.5f));
        // Per-lamp ambient follows the same range/attenuation/cone as diffuse.
        // Adding it to global ambient made shader hair glow beside native faces.
        Set(55+I,L.Ambient.r,L.Ambient.g,L.Ambient.b,0);
    }
    const bool ColourVertex=RenderStates_.GetPending(D3DRS_COLORVERTEX)!=0;
    auto Source=[&](unsigned State){unsigned S=RenderStates_.GetPending(State);return ColourVertex &&
        ((S==D3DMCS_COLOR1 && (Fvf&D3DFVF_DIFFUSE)) || (S==D3DMCS_COLOR2 && (Fvf&D3DFVF_SPECULAR))) ? (float)S : 0.f;};
    Set(52,Source(D3DRS_DIFFUSEMATERIALSOURCE),Source(D3DRS_AMBIENTMATERIALSOURCE),Source(D3DRS_EMISSIVEMATERIALSOURCE),E->bRoomBrickDraw ? (E->bRoomMasonry ? 4.f : 2.f)+(E->bRoomBretonRelief ? 4.f : 0.f) : 0.f);
    Set(54,E->RoomFinish,Skin?1.f:0.f,E->bRoomPolish?(E->bRoomProp?.5f:1.f):0.f,E->bRoomBar?1.f:0.f);
    // Periodic bounded phase avoids float precision loss after long uptimes.
    if(Alien) Set(54,E->RoomFinish,Skin?1.f:0.f,0.f,float(GetTickCount64()%8000)*(6.28318530718f/8000.f));
    static const bool Relief=ReadShadowSetting("room_procedural_relief",1,0,1)>.5f;
    static const bool Finish=ReadShadowSetting("room_finish",1,0,1)>.5f;
    if (!Relief) Ps[52*4+3]=0;
    if (!Finish) { Ps[54*4]=0; Ps[54*4+2]=0; }
    HRESULT Hr=Rp9SetVertexShader(Device_,Skin ? E->RoomSkinVs : E->RoomVs);
    if(SUCCEEDED(Hr))Hr=Rp9SetPixelShader(Device_,E->RoomPs);
    if(SUCCEEDED(Hr))Hr=Rp9SetVertexConstants(Device_,0,Vs,22);
    if(Skin && SUCCEEDED(Hr))
    {
        float Rows[192*4];
        for(unsigned I=0;I<64;++I)for(unsigned R=0;R<3;++R)for(unsigned C=0;C<4;++C)
            Rows[I*12+R*4+C]=(I ? E->RoomBones[I] : Transforms_.World.Values)[C*4+R];
        Hr=Rp9SetVertexConstants(Device_,24,Rows,192);
        if(SUCCEEDED(Hr))Hr=Rp9SetVertexConstants(Device_,216,Transforms_.View.Values,4);
    }
    if(SUCCEEDED(Hr))Hr=Rp9SetPixelConstants(Device_,0,Ps,64);
    if(SUCCEEDED(Hr) && P.Texture)Hr=Rp9SetTexture(Device_,14,P.Texture);
    // Match the diffuse address mode for the existing (possibly mirrored) UVs.
    for(unsigned S : {D3DSAMP_ADDRESSU,D3DSAMP_ADDRESSV})
    {
        auto& A=Rp9DeviceCalls();
        unsigned V=A.SamplerValid[0][S] ? A.Samplers[0][S] : D3DTADDRESS_WRAP;
        Rp9SetSamplerState(Device_,14,(D3DSAMPLERSTATETYPE)S,V);
    }
    Rp9SetSamplerState(Device_,14,D3DSAMP_MINFILTER,D3DTEXF_LINEAR);Rp9SetSamplerState(Device_,14,D3DSAMP_MAGFILTER,D3DTEXF_LINEAR);
    Rp9SetSamplerState(Device_,14,D3DSAMP_MIPFILTER,D3DTEXF_LINEAR);Rp9SetSamplerState(Device_,14,D3DSAMP_SRGBTEXTURE,FALSE);
    if(FAILED(Hr)){ExSurfaceRelease();return false;}
    E->bSurfaceActive=true;
    if(E->RoomLoggedMaps.size()<16 && E->RoomLoggedMaps.insert(P.Map).second)
        ExLogf(kExFdumpNotice,"NOTICE",__LINE__,"room material active: map %s, FVF 0x%x, lights %u, normal %.2f, roughness %.2f, skin %.1f",
            P.Map.c_str(),Fvf,Count,P.Normal,P.Roughness,P.Skin);
    return true;
}

GENRESULT DACOM_API FDirectX9::ApplyRoomContactShadows()
{
    FRoomCpuScope Profile(ERoomCpuSection::Contact);
    auto* E=Ex_;
    if(!Device_ || !E || !E->bRoomFrame || !E->bRoomEnabled || E->bRoomAoFailed ||
       E->bInPass || E->bShadowDrawing || !E->SceneDepth.Texture || !E->SceneDepth.Surface) return GR_OK;
    static const float Strength=ReadShadowSetting("room_contact_shadows",.32f,0,.6f);
    if(Strength<=0) return GR_OK;
    IDirect3DSurface9* Depth=nullptr;
    if(FAILED(Device_->GetDepthStencilSurface(&Depth)))return GR_OK;
    if(Depth!=E->SceneDepth.Surface){if(Depth)Depth->Release();return GR_OK;}
    D3DVIEWPORT9 V={};Device_->GetViewport(&V);
    D3DXMATRIX Proj,Inv;memcpy(&Proj,Transforms_.Projection.Values,64);
    if(!D3DXMatrixInverse(&Inv,nullptr,&Proj)){Depth->Release();return GR_OK;}
    if(!E->RoomAoPs)
    {
        std::string Path=RoomDataPath("../SHADERS/room_contact.hlsl"),Source;
        FILE* File=fopen(Path.c_str(),"rb");
        if(File){char Bytes[4096];size_t N;while((N=fread(Bytes,1,sizeof(Bytes),File)))Source.append(Bytes,N);fclose(File);}
        std::vector<unsigned char> Code;
        if(Source.empty() || !CompileStage(Source,Path,nullptr,"PSMain","ps_3_0",&Code) ||
           FAILED(Device_->CreatePixelShader((DWORD*)Code.data(),&E->RoomAoPs)))
        {E->bRoomAoFailed=true;Depth->Release();return GR_GENERIC;}
    }
    ExSurfaceEnd();ExSurfaceRelease();FlushDrawState(Device_);
    HRESULT Hr=E->RoomAoState ? E->RoomAoState->Capture() : Device_->CreateStateBlock(D3DSBT_ALL,&E->RoomAoState);
    if(FAILED(Hr)){Depth->Release();return (GENRESULT)Hr;}
    D3DSURFACE_DESC Desc={};Depth->GetDesc(&Desc);
    float Params[32]={};memcpy(Params,&Inv,64);
    Params[16]=1.f/Desc.Width;Params[17]=1.f/Desc.Height;Params[18]=(float)Desc.Width;Params[19]=(float)Desc.Height;
    Params[20]=(float)V.X;Params[21]=(float)V.Y;Params[22]=(float)V.Width;Params[23]=(float)V.Height;
    Params[24]=V.MinZ;Params[25]=V.MaxZ;Params[26]=.4f;Params[27]=Strength;Params[28]=Proj._22;
    struct Vertex{float X,Y,Z,W,U,V;};
    float X=(float)V.X,Y=(float)V.Y,W=(float)V.Width,H=(float)V.Height,Iw=Params[16],Ih=Params[17];
    Vertex Q[]={{X-.5f,Y-.5f,0,1,X*Iw,Y*Ih},{X+W-.5f,Y-.5f,0,1,(X+W)*Iw,Y*Ih},
                {X-.5f,Y+H-.5f,0,1,X*Iw,(Y+H)*Ih},{X+W-.5f,Y+H-.5f,0,1,(X+W)*Iw,(Y+H)*Ih}};
    Hr=Device_->SetDepthStencilSurface(nullptr);
    if(SUCCEEDED(Hr))Hr=Rp9SetTexture(Device_,14,E->SceneDepth.Texture);
    Rp9SetVertexShader(Device_,nullptr);Rp9SetFvf(Device_,D3DFVF_XYZRHW|D3DFVF_TEX1);
    Rp9SetPixelShader(Device_,E->RoomAoPs);Rp9SetPixelConstants(Device_,0,Params,8);
    Device_->SetTextureStageState(0,D3DTSS_TEXCOORDINDEX,0);Device_->SetTextureStageState(0,D3DTSS_TEXTURETRANSFORMFLAGS,0);
    Rp9SetRenderState(Device_,D3DRS_ZENABLE,FALSE);Rp9SetRenderState(Device_,D3DRS_ZWRITEENABLE,FALSE);
    Rp9SetRenderState(Device_,D3DRS_ALPHATESTENABLE,FALSE);Rp9SetRenderState(Device_,D3DRS_FOGENABLE,FALSE);
    Rp9SetRenderState(Device_,D3DRS_ALPHABLENDENABLE,TRUE);Rp9SetRenderState(Device_,D3DRS_SRCBLEND,D3DBLEND_ZERO);
    Rp9SetRenderState(Device_,D3DRS_DESTBLEND,D3DBLEND_SRCCOLOR);Rp9SetRenderState(Device_,D3DRS_BLENDOP,D3DBLENDOP_ADD);
    Rp9SetRenderState(Device_,D3DRS_COLORWRITEENABLE,7);Rp9SetRenderState(Device_,D3DRS_CULLMODE,D3DCULL_NONE);
    Rp9SetRenderState(Device_,D3DRS_SCISSORTESTENABLE,FALSE);Rp9SetRenderState(Device_,D3DRS_STENCILENABLE,FALSE);
    Rp9SetRenderState(Device_,D3DRS_CLIPPLANEENABLE,0);Rp9SetRenderState(Device_,D3DRS_SRGBWRITEENABLE,FALSE);
    Rp9SetRenderState(Device_,D3DRS_FILLMODE,D3DFILL_SOLID);
    Rp9SetSamplerState(Device_,14,D3DSAMP_MINFILTER,D3DTEXF_POINT);Rp9SetSamplerState(Device_,14,D3DSAMP_MAGFILTER,D3DTEXF_POINT);
    Rp9SetSamplerState(Device_,14,D3DSAMP_MIPFILTER,D3DTEXF_NONE);Rp9SetSamplerState(Device_,14,D3DSAMP_SRGBTEXTURE,FALSE);
    Rp9SetSamplerState(Device_,14,D3DSAMP_ADDRESSU,D3DTADDRESS_CLAMP);Rp9SetSamplerState(Device_,14,D3DSAMP_ADDRESSV,D3DTADDRESS_CLAMP);
    if(SUCCEEDED(Hr))Hr=Device_->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,Q,sizeof(Vertex));
    Rp9SetTexture(Device_,14,nullptr);HRESULT Restore=Device_->SetDepthStencilSurface(Depth);
    if(SUCCEEDED(Restore))Restore=E->RoomAoState->Apply();
    Depth->Release();Rp9DeviceCalls().Invalidate();
    if(SUCCEEDED(Hr) && !E->bRoomAoLogged)
    {E->bRoomAoLogged=true;ExLogf(kExFdumpNotice,"NOTICE",__LINE__,"room contact shading active: strength %.2f, radius 0.4, opaque depth before translucency",Strength);}
    return (GENRESULT)(FAILED(Hr) ? Hr : Restore);
}
