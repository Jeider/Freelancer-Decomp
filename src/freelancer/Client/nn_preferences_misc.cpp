#include "nn_preferences.h"
#include "nn_button_control.h"
#include "nn_text_control.h"
#include "nn_dropdown.h"
#include "font_imp.h"
#include "language_fonts.h"
#include "story_language.h"
#include "nn_ui_pulse.h"
#include "wire_controls.h"
#include "ui_scroll.h"
#include "ids_strings.h"
#include "hud_interface_ids.h"
#include "game_options.h"
#include "perf_options.h"
#include "player_auto_turrets.h"
#include "nomad_config.h"
#include "navigation_settings.h"
#include "text_win.h"
#include "wing_anim.h"
#include "hud_tilt.h"
#include "common_misc.h"
#include <algorithm>
#include <cmath>
#include <cstring>
#include <string>

namespace
{
    constexpr int HudTiltSetting = 8;
    constexpr int WeaponGroupsSetting = 9;
    constexpr int AutoselectSetting = 10;
    constexpr int WingCruiseSetting = 11;
    constexpr int BaseShipSetting = 12;
    constexpr int SubtitleFirst = 13;
    constexpr int SubtitleTab = 2;
    constexpr int PreviewRow = -1;
    constexpr float LanguageLeft = .129f;
    constexpr float LanguageWidth = .423f - LanguageLeft;

    float MiscRowY(int slot)
    {
        return .1625f - slot * .0325f;
    }

    struct LanguageOption
    {
        int Name;
        int CutsceneSample;
        int SpaceSample;
    };

    constexpr LanguageOption Languages[] = {
        {PreferenceIds::SubtitleGameLanguage, PreferenceIds::CutscenePreview, PreferenceIds::SpacePreview},
        {PreferenceIds::SubtitleRussian, PreferenceIds::CutscenePreviewRussian, PreferenceIds::SpacePreviewRussian},
        {PreferenceIds::SubtitleEnglish, PreferenceIds::CutscenePreviewEnglish, PreferenceIds::SpacePreviewEnglish},
        {PreferenceIds::SubtitleGerman, PreferenceIds::CutscenePreviewGerman, PreferenceIds::SpacePreviewGerman},
        {PreferenceIds::SubtitleFrench, PreferenceIds::CutscenePreviewFrench, PreferenceIds::SpacePreviewFrench},
        {PreferenceIds::SubtitleChinese, PreferenceIds::CutscenePreviewChinese, PreferenceIds::SpacePreviewChinese},
        {PreferenceIds::SubtitleBulgarian, PreferenceIds::CutscenePreviewBulgarian, PreferenceIds::SpacePreviewBulgarian},
        {PreferenceIds::SubtitlePolish, PreferenceIds::CutscenePreviewPolish, PreferenceIds::SpacePreviewPolish},
        {PreferenceIds::SubtitleCzech, PreferenceIds::CutscenePreviewCzech, PreferenceIds::SpacePreviewCzech},
        {PreferenceIds::SubtitleSpanishSpain, PreferenceIds::CutscenePreviewSpanishSpain, PreferenceIds::SpacePreviewSpanishSpain},
        {PreferenceIds::SubtitleJapanese, PreferenceIds::CutscenePreviewJapanese, PreferenceIds::SpacePreviewJapanese},
        {PreferenceIds::SubtitleKorean, PreferenceIds::CutscenePreviewKorean, PreferenceIds::SpacePreviewKorean},
        {PreferenceIds::SubtitlePortugueseBrazil, PreferenceIds::CutscenePreviewPortugueseBrazil, PreferenceIds::SpacePreviewPortugueseBrazil},
        {PreferenceIds::SubtitlePersian, PreferenceIds::CutscenePreviewPersian, PreferenceIds::SpacePreviewPersian},
        {PreferenceIds::SubtitleArabic, PreferenceIds::CutscenePreviewArabic, PreferenceIds::SpacePreviewArabic},
        {PreferenceIds::SubtitleHungarian, PreferenceIds::CutscenePreviewHungarian, PreferenceIds::SpacePreviewHungarian}
    };
    static_assert(sizeof(Languages) / sizeof(Languages[0]) == StoryLanguage::Count);

    std::wstring LanguageLabel(unsigned id)
    {
        wchar_t text[128] = {};
        GetIdsResourceStringW(id, text, 128);
        return text;
    }

    std::wstring TextLanguageCaption()
    {
        auto caption = LanguageLabel(PreferenceIds::TextLanguage);
        auto const* current = StoryLanguage::Find(PreferenceIds::TextLanguage);
        if (!current || current->empty() || *current == caption) return caption;
        if (LanguageFonts::RightToLeft(current->c_str())) caption.insert(0, 1, L'\u200e');
        return caption + L" / " + *current;
    }

    bool SubtitleSize(FPrefMiscRow const& row)
    {
        return row.Setting == SubtitleFirst + NativeSubtitles::CutsceneSize ||
               row.Setting == SubtitleFirst + NativeSubtitles::SpaceSize;
    }

    bool SubtitleTransparency(FPrefMiscRow const& row)
    {
        return row.Setting == SubtitleFirst + NativeSubtitles::CutsceneTransparency ||
               row.Setting == SubtitleFirst + NativeSubtitles::SpaceTransparency;
    }

    bool SubtitleColor(FPrefMiscRow const& row)
    {
        return row.Setting == SubtitleFirst + NativeSubtitles::CutsceneColor ||
               row.Setting == SubtitleFirst + NativeSubtitles::SpaceColor;
    }

    void Visible(WinControl* c, bool show) { if (c) c->SetProperty(1, !show, 0); }
    std::wstring IdText(unsigned id)
    {
        wchar_t text[256] = {};
        GetIdsStringWWithRawFallback(id, text, 256);
        for(auto& c:text) {
            if((c>=L'a'&&c<=L'z') || (c>=L'\u0430'&&c<=L'\u044f')) c-=32;
            else if(c==L'\u0451') c=L'\u0401';
        }
        return text;
    }
    bool Available(NnPreferences const& page, FPrefMiscRow const& row)
    {
        if (row.Setting >= SubtitleFirst) return true;
        if (row.Setting < 0) return FindPerfOptionByIds(row.Option.Id) && !(row.Option.Byte15 && page.bInGame);
        if (row.Setting == HudTiltSetting) {
#if defined(FREELANCER_RP9) && defined(FREELANCER_WIDESCREEN_SUPPORT)
            return true;
#else
            return false;
#endif
        }
        if (row.Setting >= 5 && row.Setting <= 7) {
#ifdef FREELANCER_PLAYER_FLIGHT_ACTIONS
            return true;
#else
            return false;
#endif
        }
        if (row.Setting < 3 || row.Setting == WeaponGroupsSetting ||
            row.Setting == AutoselectSetting || row.Setting == BaseShipSetting) return true;
        if (row.Setting == WingCruiseSetting) {
#ifdef FREELANCER_MOD_PLUGINS
            return true;
#else
            return false;
#endif
        }
#ifdef FREELANCER_PLAYER_AUTO_TURRETS
        return PlayerAutoTurrets::Enabled();
#else
        return false;
#endif
    }
    float ReadValue(FPrefMiscRow const& row)
    {
        if (row.Setting < 0)
        {
            auto* option = FindPerfOptionByIds(row.Option.Id);
            return option ? option->Applied : 0;
        }
        if (row.Setting >= SubtitleFirst)
            return float(NativeSubtitles::Get(NativeSubtitles::Setting(row.Setting - SubtitleFirst)));
        switch (row.Setting)
        {
        case WeaponGroupsSetting: return GetShowWeaponGroups();
        case AutoselectSetting: return GetSavedTargetingAutoselect();
        case WingCruiseSetting: return GetWingCruiseAnimationEnabled();
        case BaseShipSetting: return GetBaseShipExtended();
        case HudTiltSetting: return HudTilt::ConfiguredAngle();
        case 5: case 6: case 7: return float(NavigationSettings::Get(NavigationSettings::Setting(row.Setting-5)));
        case 0: return float(GetSavedRadarAutoMode());
        case 1: return !GetSavedTargetingWindowLocked();
        case 2: return !GetSavedHealthWindowLocked();
#ifdef FREELANCER_PLAYER_AUTO_TURRETS
        case 3: return PlayerAutoTurrets::GetMode() != PlayerAutoTurrets::Mode::Manual;
        case 4: return float(PlayerAutoTurrets::ReservePercent());
#endif
        default: return 0;
        }
    }
    bool ApplyValue(FPrefMiscRow const& row)
    {
        if (row.Setting < 0)
        {
            if (auto* option = FindPerfOptionByIds(row.Option.Id))
            {
                option->Value = row.Value;
                if (option->Applied != row.Value)
                {
                    option->Applied = row.Value;
                    if (option->Apply) option->Apply(row.Value);
                }
            }
            return true;
        }
        switch (row.Setting)
        {
        case WeaponGroupsSetting: SetShowWeaponGroups(row.Value != 0); return HudPreferencesSaved();
        case AutoselectSetting: SetSavedTargetingAutoselect(row.Value != 0); return HudPreferencesSaved();
        case WingCruiseSetting: WingAnimSetCruiseLocked(row.Value == 0); return HudPreferencesSaved();
        case BaseShipSetting: return SetBaseShipExtended(row.Value != 0);
        case HudTiltSetting: HudTilt::SetConfiguredAngle(row.Value); break;
        case 5: case 6: case 7: return NavigationSettings::Set(NavigationSettings::Setting(row.Setting-5),int(row.Value));
        case 0: SetSavedRadarAutoMode(unsigned(row.Value)); break;
        case 1: SetSavedTargetingWindowLocked(row.Value == 0); break;
        case 2: SetSavedHealthWindowLocked(row.Value == 0); break;
#ifdef FREELANCER_PLAYER_AUTO_TURRETS
        case 3: SetSavedAutoTurretsEnabled(row.Value != 0); break;
        case 4: PlayerAutoTurrets::SetReservePercent(unsigned(row.Value)); break;
#endif
        }
        return row.Setting == HudTiltSetting || HudPreferencesSaved();
    }
    bool IsPercentage(FPrefMiscRow const& row)
    {
        return row.Setting < 0 && row.Option.bSlider;
    }
    int CycleMaximum(FPrefMiscRow const& row)
    {
        if (SubtitleSize(row)) return NativeSubtitles::MaxSize;
        if (SubtitleTransparency(row)) return 100;
        if (SubtitleColor(row)) return NativeSubtitles::Pink;
        if (row.Setting == SubtitleFirst + NativeSubtitles::SpacePosition) return NativeSubtitles::AboveRadar;
        if (row.Setting == HudTiltSetting) return int(HudTilt::MaxAngleDegrees);
        return row.Setting == 0 ? 2 : row.Setting == 4 ? 18 : IsPercentage(row) ? 100 : 1;
    }
    bool IsDropdown(FPrefMiscRow const& row)
    {
        if (row.Setting >= SubtitleFirst)
            return row.Setting != SubtitleFirst + NativeSubtitles::Cutscenes &&
                   !SubtitleSize(row) && !SubtitleTransparency(row);
        return row.Setting == 0 || row.Setting == 5 || row.Setting == WeaponGroupsSetting ||
               row.Setting == BaseShipSetting;
    }
    bool IsToggle(FPrefMiscRow const& row)
    {
        if (row.Setting >= SubtitleFirst) return row.Setting == SubtitleFirst + NativeSubtitles::Cutscenes;
        return !IsDropdown(row) && row.Setting != 4 &&
               row.Setting != HudTiltSetting && !IsPercentage(row);
    }
    std::wstring Label(FPrefMiscRow const& row)
    {
        if (row.Setting < 0) return IdText(row.Option.Id);
        if (row.Setting >= SubtitleFirst)
        {
            constexpr int ids[] = {
                PreferenceIds::CutsceneSubtitles, PreferenceIds::SubtitleSize, PreferenceIds::SubtitleFont,
                PreferenceIds::SubtitleColor, PreferenceIds::SubtitleTransparency,
                PreferenceIds::SpaceSubtitles, PreferenceIds::SubtitleSize, PreferenceIds::SubtitleFont,
                PreferenceIds::SubtitleColor, PreferenceIds::SubtitleTransparency
            };
            static_assert(sizeof(ids) / sizeof(ids[0]) == NativeSubtitles::SettingCount);
            return IdText(ids[row.Setting - SubtitleFirst]);
        }
        constexpr int ids[] = {PreferenceIds::RadarAuto,PreferenceIds::TargetAutoOpen,PreferenceIds::HealthAutoOpen,
            PreferenceIds::AutoTurrets,PreferenceIds::AutoTurretReserve,PreferenceIds::RouteGenerator,
            PreferenceIds::RouteFollowF2,PreferenceIds::AutoDock,PreferenceIds::HudTilt,
            PreferenceIds::ShipStatusButtons,PreferenceIds::CapshipAutoselect,PreferenceIds::CruiseWingAnimation,
            PreferenceIds::BaseShipView};
        static_assert(sizeof(ids) / sizeof(ids[0]) == SubtitleFirst);
        return IdText(ids[row.Setting]);
    }
    std::wstring ValueText(FPrefMiscRow const& row)
    {
        if (row.Setting == HudTiltSetting) return std::to_wstring(int(row.Value)) + L"\u00b0";
        if (row.Setting == SubtitleFirst + NativeSubtitles::SpacePosition)
        {
            constexpr int ids[] = {PreferenceIds::GraphicsOff, PreferenceIds::SubtitlesBelowPortrait, PreferenceIds::SubtitlesAboveRadar};
            return IdText(ids[int(row.Value)]);
        }
        if (row.Setting == SubtitleFirst + NativeSubtitles::CutsceneFont ||
            row.Setting == SubtitleFirst + NativeSubtitles::SpaceFont)
            return IdText(row.Value == NativeSubtitles::Smooth ? PreferenceIds::SubtitleSmooth : PreferenceIds::SubtitleSquare);
        if (SubtitleColor(row))
        {
            constexpr int ids[] = {PreferenceIds::SubtitleWhite, PreferenceIds::SubtitleBlue,
                PreferenceIds::SubtitleYellow, PreferenceIds::SubtitleGreen, PreferenceIds::SubtitlePink};
            return IdText(ids[int(row.Value)]);
        }
        if (row.Setting == WeaponGroupsSetting)
            return IdText(row.Value ? PreferenceIds::WeaponGroups : PreferenceIds::ShipAnimation);
        if (row.Setting == BaseShipSetting)
            return IdText(row.Value ? PreferenceIds::BaseShipExtended : PreferenceIds::BaseShipFolded);
        if (row.Setting == 5) return IdText(row.Value ? PreferenceIds::AvoidObstacles : PreferenceIds::Standard);
        if (row.Setting == 0)
        {
            constexpr int ids[] = {PreferenceIds::RadarNever,PreferenceIds::RadarAnyContact,PreferenceIds::RadarEnemy};
            return IdText(ids[(std::max)(0,(std::min)(2,int(row.Value)))]);
        }
        if (SubtitleSize(row) || SubtitleTransparency(row) || row.Setting == 4) return std::to_wstring(int(row.Value)) + L"%";
        if (IsPercentage(row)) return std::to_wstring(int(row.Value * 100)) + L"%";
        return IdText(row.Value > .999f ? 0x65f : 0x67a);
    }
}

bool NnPreferences::CreateTextLanguageRow(float top)
{
    TextLanguageTop = top;
    float const labelAt[] = {-.11f, top, 0}, valueAt[] = {LanguageLeft + .007f, top, 0};
    float const buttonAt[] = {LanguageLeft + LanguageWidth * .5f, top - .0145f, 0};
    float const half[] = {LanguageWidth * .5f, .0145f, 0};
    auto& cell = TextLanguageCell;
    cell.Label = static_cast<NnTextControl*>(CreateTextControl("TextLanguageLabel", "ItemName",
        labelAt, nullptr, .23f, .027f, .9f, 0, 0, 0, 1));
    cell.Value = static_cast<NnTextControl*>(CreateTextControl("TextLanguageValue", "ItemName",
        valueAt, nullptr, LanguageWidth - .035f, .027f, .9f, 0, 1, 0, 1));
    cell.Choice = static_cast<WireButtonControl*>(CreateWireButtonControl("TextLanguageChoice",
        "ui_select_item", buttonAt, half, 0, 0, 0, 0, 0xf));
    TextLanguageDropdown = CreateNnDropdownPopup(this);
    if (!cell.Label || !cell.Value || !cell.Choice || !TextLanguageDropdown) return false;
    cell.Label->SetProperty(0x24, 1, 0);
    cell.Label->Flags &= ~kWin3DPickable;
    cell.Value->Flags &= ~kWin3DPickable;
    SetTextLanguageValue(StoryLanguage::Get());
    SetTextLanguageHidden(true);
    return true;
}

void NnPreferences::SetTextLanguageHidden(bool hidden)
{
    if (hidden && TextLanguageDropdown) TextLanguageDropdown->Close();
    if (!hidden && TextLanguageCell.Label)
    {
        TextLanguageCell.Label->SetFont(LanguageNameFont(StoryLanguage::Get()));
        TextLanguageCell.Label->SetText(TextLanguageCaption().c_str());
    }
    Visible(TextLanguageCell.Label, !hidden);
    Visible(TextLanguageCell.Value, !hidden);
    Visible(TextLanguageCell.Choice, !hidden);
}

void NnPreferences::SetTextLanguageValue(int choice)
{
    TextLanguageValue = choice;
    if (TextLanguageCell.Value)
    {
        TextLanguageCell.Value->SetFont(LanguageNameFont(choice));
        TextLanguageCell.Value->SetText(LanguageLabel(Languages[choice].Name).c_str());
    }
}

bool NnPreferences::TextLanguageProperty(int msg, Win3D* source, uintptr_t value)
{
    if (CurPage != 1 || bFlipping || bClosingAnim || bConfirmMode || bVideoConfirm ||
        !TextLanguageDropdown || !(TextLanguageCell.Choice->Flags & kWin3DVisible)) return false;
    if (source == TextLanguageCell.Choice && msg == 0x26)
    {
        if (VideoModeDropdown) VideoModeDropdown->Close();
        if (GraphicsDropdown) GraphicsDropdown->Close();
        std::vector<std::wstring> choices;
        for (auto const& language : Languages) choices.push_back(LanguageLabel(language.Name));
        TextLanguageDropdown->Open(LanguageLeft, TextLanguageTop, LanguageWidth,
                                   choices, TextLanguageValue, LanguageNameFont);
        return true;
    }
    if (source == TextLanguageDropdown && msg == 0x3e)
    {
        TextLanguageDropdown->Close();
        if (value < StoryLanguage::Count)
        {
            SetTextLanguageValue(int(value));
            UpdateDirty(-1, -1.f);
        }
        return true;
    }
    return false;
}

bool NnPreferences::CreateMiscPage(float columnX, float columnY, float step)
{
    float const buttonAt[3] = {columnX,columnY-step*4,0}, half[3] = {.13f,.026f,0};
    MiscButton = static_cast<NnButtonControl*>(CreateButtonControl("MiscButton",
        "Interface\\NeuroNet\\Inventory\\FRONT_button.cmp",nullptr,"ui_select_item",nullptr,
        buttonAt,nullptr,half,0,0,0,0,0,0,0));
    float const captionAt[3] = {columnX-.13f,buttonAt[1]+.015f,0};
    MiscText = static_cast<NnTextControl*>(CreateTextControl("MiscText","ButtonText",captionAt,
        nullptr,.258f,.03f,1.25f,PreferenceIds::Interface,1,0,1));
    if (!MiscButton || !MiscText) return false;
    MiscButton->SetMontageMode(1);
    MiscText->SetProperty(0x24,1,0);
    MiscText->SetText(IdText(PreferenceIds::Interface).c_str());
    for (int setting = 0; setting < NativeSubtitles::SettingCount; ++setting)
    {
        FPrefMiscRow row;
        row.Setting = SubtitleFirst + setting;
        row.Tab = SubtitleTab;
        MiscRows.push_back(row);
    }
    for (auto const& option : MiscOptions)
    {
        FPrefMiscRow row; row.Option = option;
        row.Tab=(option.Id==1400 || option.Id==1401)?1:0;
        MiscRows.push_back(row);
    }
    for (int setting=0;setting<SubtitleFirst;++setting)
    {
        FPrefMiscRow row; row.Setting=setting; row.Tab=(setting>=5 && setting<=7)?1:0; MiscRows.push_back(row);
    }
    auto text = [&](char const* name,wchar_t const* value,float x,float y,float width,int align,float scale=1.f)
    {
        float const at[3] = {x,y,0};
        auto* c = static_cast<NnTextControl*>(CreateTextControl(name,"ItemName",at,nullptr,width,.027f,scale,0,align,0,1));
        if (c) { c->SetText(value);c->Flags &= ~kWin3DPickable;MiscWidgets.push_back(c); }
        return c;
    };
    constexpr int tabIds[MiscTabCount] = {
        PreferenceIds::GeneralTab, PreferenceIds::NavigationTab, PreferenceIds::SubtitlesTab
    };
    for (int tab=0;tab<MiscTabCount;++tab) {
        char name[40]; sprintf_s(name,"MiscTab%d",tab);
        float const at[3]={-.025f+tab*.18f,.197f,0},halfTab[3]={.085f,.015f,0};
        MiscTabButtons[tab]=static_cast<WireButtonControl*>(CreateWireButtonControl(
            name,"ui_select_item",at,halfTab,0,0,0,0,0xf));
        sprintf_s(name,"MiscTabText%d",tab);
        std::wstring const tabText=IdText(tabIds[tab]);
        MiscTabTexts[tab]=text(name,tabText.c_str(),at[0]-.08f,.211f,.16f,1);
        if (!MiscTabButtons[tab] || !MiscTabTexts[tab]) return false;
        MiscTabButtons[tab]->WireState &= ~0x40;
        MiscWidgets.push_back(MiscTabButtons[tab]);
    }
    MiscSaveHint=text("MiscSaveHint",L"",-.11f,-.275f,.54f,0);
    if (!MiscSaveHint) return false;
    for (int slot=0;slot<MiscVisibleRows;++slot)
    {
        auto& cell = MiscCells[slot];
        float const y = MiscRowY(slot);
        char name[48];
        sprintf_s(name,"MiscLabel%d",slot); cell.Label=text(name,L"",-.11f,y,.28f,0);
        sprintf_s(name,"MiscValue%d",slot); cell.Value=text(name,L"",.188f,y,.193f,1,.9f);
        float const valueAt[3] = {.2845f,y-.0135f,0},valueHalf[3] = {.1045f,.0145f,0};
        sprintf_s(name,"MiscValueRule%d",slot);
        cell.ValueRule=static_cast<WireStaticControl*>(CreateWireStaticControl(name,valueAt,valueHalf,0,0,0,0xf));
        float const arrowAt[3] = {.4f,y-.0135f,0},arrowHalf[3] = {.0105f,.0145f,0};
        sprintf_s(name,"MiscArrowRule%d",slot);
        cell.ArrowRule=static_cast<WireStaticControl*>(CreateWireStaticControl(name,arrowAt,arrowHalf,0,0,0,0xf));
        // Two square hit areas meet at the centre of the frame. All tabs
        // share this fixed layout, including the inverse used for picking.
        float const cycleAt[3] = {.393f,y+.0005f,-1};
        sprintf_s(name,"MiscCycle%d",slot);
        cell.Cycle=CreateUICycle(name,cycleAt,.014f,.028f,0,1,0,0);
        float const toggleAt[3]={.395f,y-.0135f,0},toggleHalf[3]={.015f,.015f,0};
        sprintf_s(name,"MiscToggle%d",slot);
        cell.Toggle=static_cast<NnButtonControl*>(CreateToggleButtonControl(name,
            "Interface\\NeuroNet\\Inventory\\check.3db","Interface\\NeuroNet\\Inventory\\repairblackbox.3db",
            "ui_shipview_select",nullptr,toggleAt,nullptr,toggleHalf,0,0,0,0,0x65f,0x67a));
        float const choiceAt[3]={.295f,y-.0135f,0},choiceHalf[3]={.115f,.0145f,0};
        sprintf_s(name,"MiscChoice%d",slot);
        cell.Choice=static_cast<WireButtonControl*>(CreateWireButtonControl(
            name,"ui_select_item",choiceAt,choiceHalf,0,0,0,0,0xf));
        if (!cell.Label || !cell.Value || !cell.ValueRule || !cell.ArrowRule || !cell.Cycle ||
            !cell.Toggle || !cell.Choice) return false;
        cell.Toggle->SetProperty(0x35,1,0);
        memcpy(cell.Toggle->Colour,&G_NnPaletteArgb_679b94,4);
        cell.Value->SetProperty(0x24,1,0);
        cell.Cycle->SetStepMode(true);cell.Cycle->SetPageField(1);
        for (WinControl* c : {static_cast<WinControl*>(cell.ValueRule),static_cast<WinControl*>(cell.ArrowRule),
                             static_cast<WinControl*>(cell.Cycle),static_cast<WinControl*>(cell.Toggle),
                             static_cast<WinControl*>(cell.Choice)}) MiscWidgets.push_back(c);
    }
    MiscDropdown=CreateNnDropdownPopup(this);
    if (!MiscDropdown) return false;
    SetMiscHidden(true);
    return true;
}

void NnPreferences::SnapshotMisc()
{
    for (auto& row : MiscRows) row.Original=row.Value;
}

bool NnPreferences::CommitMisc()
{
    // Global options are staged until the native Apply confirmation accepts them.
    for (auto const& row : MiscRows)
        if (row.Setting >= 0 && row.Setting < SubtitleFirst && Available(*this,row) &&
            row.Value != row.Original && !ApplyValue(row)) {
            MiscSaveFailed=true;return false;
        }
    // SavePerfOptions runs after confirmation. Keep its values unchanged if a
    // different preference failed to save and the player can still cancel.
    for (auto const& row : MiscRows)
        if (row.Setting >= SubtitleFirst && row.Value != row.Original)
            NativeSubtitles::Set(NativeSubtitles::Setting(row.Setting - SubtitleFirst), int(row.Value));
    MiscSaveFailed=false;
    return true;
}

void NnPreferences::RevertMisc()
{
    MiscSaveFailed=false;
    for (auto& row : MiscRows)
    {
        bool const changed=row.Value!=row.Original;
        row.Value=row.Original;
        if (changed && row.Setting < 0) ApplyValue(row);
    }
    RefreshMiscRows();
}

void NnPreferences::SetMiscHidden(bool hidden)
{
    CloseMiscDropdown();
    for (auto* c : MiscWidgets) Visible(c,!hidden);
    if (!hidden) RefreshMiscRows();
}

void NnPreferences::RefreshMiscRows()
{
    CloseMiscDropdown();
    MiscRowIndices.clear();
    for (int i = 0; i < int(MiscRows.size()); ++i)
    {
        auto const& row = MiscRows[i];
        if (row.Tab != MiscTab) continue;
        MiscRowIndices.push_back(i);
        // Keep a full line below each group, even when its subtitles are off.
        if (SubtitleTransparency(row)) MiscRowIndices.push_back(PreviewRow);
    }
    for (int tab=0;tab<MiscTabCount;++tab) {
        auto colour=tab==MiscTab?G_NnPaletteArgb_679ba4:G_NnPaletteArgb_679bb0;
        MiscTabTexts[tab]->TextColour=colour;
        MiscTabButtons[tab]->bUseColour=true;
        memcpy(MiscTabButtons[tab]->Colour,&colour,4);
    }
    MiscSaveHint->SetText(MiscSaveFailed ? IdText(PreferenceIds::SettingsSaveFailed).c_str() : L"");
    MiscTop=(std::max)(0,(std::min)(MiscTop,int(MiscRowIndices.size())-MiscVisibleRows));
    for (int slot=0;slot<MiscVisibleRows;++slot)
    {
        auto& cell=MiscCells[slot];
        int const visibleIndex=MiscTop+slot;
        bool const exists=visibleIndex<int(MiscRowIndices.size()) && MiscRowIndices[visibleIndex]!=PreviewRow;
        for (WinControl* c : {static_cast<WinControl*>(cell.Label),static_cast<WinControl*>(cell.Value)}) Visible(c,exists);
        for (WinControl* c : {static_cast<WinControl*>(cell.ValueRule),static_cast<WinControl*>(cell.ArrowRule),
                             static_cast<WinControl*>(cell.Cycle),static_cast<WinControl*>(cell.Toggle),
                             static_cast<WinControl*>(cell.Choice)}) Visible(c,false);
        if (!exists) continue;
        auto const& row=MiscRows[MiscRowIndices[visibleIndex]];
        bool const available=Available(*this,row);
        bool const indent = row.Setting >= SubtitleFirst &&
            row.Setting != SubtitleFirst + NativeSubtitles::Cutscenes &&
            row.Setting != SubtitleFirst + NativeSubtitles::SpacePosition;
        cell.Label->SetOffset(indent ? -.09f : -.11f, MiscRowY(slot), 0);
        cell.Label->SetWidth(indent ? .26f : .28f);
        cell.Label->SetText(Label(row).c_str());
        std::wstring const valueText=available ? ValueText(row) : IdText(PreferenceIds::Unavailable);
        cell.Value->SetText(valueText.c_str());
        cell.Label->TextColour=cell.Value->TextColour=available?G_NnPaletteArgb_679bb0:G_NnPaletteArgb_679b94;
        if (SubtitleColor(row)) cell.Value->TextColour = NativeSubtitles::ColorTint(int(row.Value));
        if (IsDropdown(row)) {
            cell.Choice->ButtonState=static_cast<unsigned char>((cell.Choice->ButtonState&~4u)|(available?4u:0));
            Visible(cell.Choice,true);
        } else if (IsToggle(row)) {
            cell.Toggle->SetProperty(0x30,row.Value>.999f,0);
            Visible(cell.Toggle,available);
        } else {
            // Native vertical cycles subtract Step on the upper arrow, including
            // hold-repeat and wheel input. Reverse only these numeric settings.
            int minimum = 0;
            int current = int(row.Value);
            float step = -1.f;
            if (SubtitleSize(row)) {
                minimum = NativeSubtitles::MinSize;
                step = -NativeSubtitles::SizeStep;
            } else if (SubtitleTransparency(row)) {
                step = -5.f;
            } else if (row.Setting == HudTiltSetting) {
                step = -HudTilt::AngleStepDegrees;
            } else if (row.Setting == 4) {
                current /= 5;
            } else {
                current = int(std::round(row.Value * 100));
                step = 1.f;
            }
            cell.Cycle->SetProperty(0x37,minimum,CycleMaximum(row));
            cell.Cycle->SetProperty(0x38,current,0);
            cell.Cycle->SetStep(step);
            Visible(cell.Cycle,available);
            Visible(cell.ValueRule,true);Visible(cell.ArrowRule,true);
        }
    }
    bDirty=0;
    for (auto const& row : MiscRows) if (row.Value!=row.Original) bDirty=1;
    CancelText->TextColour=bDirty?G_NnPaletteArgb_679bb0:G_NnPaletteArgb_679b94;
    CancelButton->bUseColour=!bDirty;
    CancelButton->ButtonState=static_cast<unsigned char>((CancelButton->ButtonState&~4u)|(bDirty?4u:0));
}

void NnPreferences::EnterMiscPage()
{
    if (CurPage==7 && !bFlipping) return;
    if (!bFlipping)
    {
        CurPage=7;bFlipping=1;MiscText->TextColour=G_NnPaletteArgb_679ba4;return;
    }
#ifdef FREELANCER_PLAYER_AUTO_TURRETS
    if (bInGame) PlayerAutoTurrets::Reconcile();
#endif
    for (auto& row : MiscRows) row.Value=ReadValue(row);
    SnapshotMisc();MiscTop=0;
    Title->SetText(IdText(PreferenceIds::Interface).c_str());
    for (WinControl* c : {static_cast<WinControl*>(Title),static_cast<WinControl*>(CancelButton),
                         static_cast<WinControl*>(CancelText),static_cast<WinControl*>(DefaultsButton),
                         static_cast<WinControl*>(DefaultsText)}) Visible(c,true);
    SetMiscHidden(false);
}

void NnPreferences::LeaveMiscPage()
{
    if (bDirty) { ShowConfirmDialog(true);return; }
    SetMiscHidden(true);
    for (WinControl* c : {static_cast<WinControl*>(Title),static_cast<WinControl*>(CancelButton),
                         static_cast<WinControl*>(CancelText),static_cast<WinControl*>(DefaultsButton),
                         static_cast<WinControl*>(DefaultsText)}) Visible(c,false);
    MiscText->TextColour=G_NnPaletteArgb_679bb0;
}

bool NnPreferences::MiscProperty(int msg, Win3D* source, uintptr_t value)
{
    if (source==MiscDropdown && msg==0x3e) {
        int const index=MiscDropdownRow;
        CloseMiscDropdown();
        if (index<0 || index>=int(MiscRows.size())) return true;
        auto& row=MiscRows[index];
        if (CurPage!=7 || row.Tab!=MiscTab || !Available(*this,row) || !IsDropdown(row) ||
            value>unsigned(CycleMaximum(row))) return true;
        row.Value=float(value);
        RefreshMiscRows();return true;
    }
    for (int tab=0;tab<MiscTabCount;++tab) if (msg==0x26 && source==MiscTabButtons[tab]) {
        MiscTab=tab;MiscTop=0;RefreshMiscRows();return true;
    }
    if (msg==0x26 && source==CancelButton) { RevertMisc();return true; }
    if (msg==0x26 && source==DefaultsButton)
    {
        for (auto& row : MiscRows) if (row.Tab==MiscTab && Available(*this,row))
        {
            if (row.Setting < 0)
            {
                if (row.Option.Default < 0) continue;
                row.Value=row.Option.bSlider?row.Option.Default*.01f:float(row.Option.Default!=0);
                ApplyValue(row);
            }
            else if (row.Setting >= SubtitleFirst)
                row.Value = float(NativeSubtitles::Default(NativeSubtitles::Setting(row.Setting - SubtitleFirst)));
            else if (row.Setting==HudTiltSetting) row.Value=0;
            else if (row.Setting==BaseShipSetting) row.Value=0;
            else if (row.Setting==WeaponGroupsSetting) row.Value=1;
            else if (row.Setting==AutoselectSetting || row.Setting==WingCruiseSetting) row.Value=1;
            else if (row.Setting>=5 && row.Setting<=7) row.Value=float(NavigationSettings::Default(NavigationSettings::Setting(row.Setting-5)));
            else row.Value=row.Setting==4 ? float((std::max)(0,(std::min)(90,NomadConfigInt("AutoTurrets","reserve_percent",35)))/5*5) :
                float(row.Setting==1 || row.Setting==2);
        }
        RefreshMiscRows();return true;
    }
    for (int slot=0;slot<MiscVisibleRows;++slot)
    {
        int const visibleIndex=MiscTop+slot;
        if (visibleIndex>=int(MiscRowIndices.size())) break;
        int const index=MiscRowIndices[visibleIndex];
        if (index == PreviewRow) continue;
        auto const& cell=MiscCells[slot];auto& row=MiscRows[index];
        if (source==cell.Choice) {
            if (msg!=0x26 || !Available(*this,row) || !IsDropdown(row)) return true;
            CloseMiscDropdown();
            std::vector<std::wstring> choices;
            auto choice=row;
            for (int i=0;i<=CycleMaximum(row);++i) {choice.Value=float(i);choices.push_back(ValueText(choice));}
            if (MiscDropdown->Open(.18f,MiscRowY(slot),.23f,choices,int(row.Value))) MiscDropdownRow=index;
            return true;
        }
        if (source!=cell.Cycle && source!=cell.Toggle) continue;
        if (!Available(*this,row)) return true;
        if (source==cell.Toggle && IsToggle(row) && msg==0x30) row.Value=value==0?1.f:0.f;
        else if (source==cell.Cycle && !IsToggle(row) && !IsDropdown(row) && msg==0x3e) {
            float const selected=float((std::min)(unsigned(CycleMaximum(row)),unsigned(value)));
            if (SubtitleSize(row)) row.Value = (std::max)(float(NativeSubtitles::MinSize), selected);
            else if (SubtitleTransparency(row) || row.Setting == HudTiltSetting) row.Value = selected;
            else if (row.Setting == 4) row.Value = selected * 5;
            else row.Value = selected * .01f;
        } else return true;
        if (row.Setting < 0) ApplyValue(row);
        RefreshMiscRows();return true;
    }
    return false;
}

void NnPreferences::CloseMiscDropdown()
{
    if (MiscDropdown) MiscDropdown->Close();
    MiscDropdownRow=-1;
}

void NnPreferences::DrawSubtitlePreviews()
{
    if (CurPage != 7 || MiscTab != SubtitleTab || bConfirmMode || bFlipping ||
        !(MiscTabButtons[SubtitleTab]->Flags & kWin3DVisible)) return;

    // Read the pending edits, including the toggles. The active dialogue still
    // uses the saved settings until Apply succeeds.
    int values[NativeSubtitles::SettingCount] = {};
    for (auto const& row : MiscRows)
        if (row.Tab == SubtitleTab) values[row.Setting - SubtitleFirst] = int(row.Value);

    auto draw = [&](NativeSubtitles::Preview& sample, int slot, bool onHud, NativeSubtitles::Style style) {
        float const world[] = {Position[0] + Offset[0] - .11f,
                               Position[1] + Offset[1] + MiscRowY(slot) - .0135f,
                               Position[2] + Offset[2]};
        float x, y, width, height;
        TextWinProjectPoint(world, &x, &y);
        TextWinProjectExtent(.52f, .034f, world[2], &width, &height);
        sample.Draw(x, y, int(width), int(std::fabs(height)), onHud, style);
    };
    using namespace NativeSubtitles;
    int const language = StoryLanguage::Get();
    if (language != PreviewLanguage)
    {
        auto const& option = Languages[language];
        GetIdsStringWWithRawFallback(option.CutsceneSample, CutscenePreview.text, 96);
        GetIdsStringWWithRawFallback(option.SpaceSample, SpacePreview.text, 96);
        PreviewLanguage = language;
    }
    if (values[Cutscenes])
        draw(CutscenePreview, CutsceneTransparency + 1, false,
             {values[CutsceneSize], values[CutsceneFont], values[CutsceneColor], values[CutsceneTransparency], language});
    if (values[SpacePosition] != SpaceOff)
        draw(SpacePreview, SpaceTransparency + 2, true,
             {values[SpaceSize], values[SpaceFont], values[SpaceColor], values[SpaceTransparency], language});
}

void NnPreferences::DrawMiscDropdown()
{
    if (CurPage!=7 || bConfirmMode) return;
    for (auto const& cell:MiscCells)
        if (cell.Choice && (cell.Choice->Flags&kWin3DVisible) && (cell.Choice->ButtonState&4))
            DrawNnDropdownCaret(cell.Choice);
    if (MiscDropdown) MiscDropdown->Draw();
}
