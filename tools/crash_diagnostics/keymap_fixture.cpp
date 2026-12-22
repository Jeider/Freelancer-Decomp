// Standalone x86 fixture for check_keymap.py. No game window, real keyboard or player profile.
#include "bindings.inc"
#include <cstddef>

struct Win3D
{
    char Padding[0x38] = {};
    Win3D* CaptureNext = nullptr;
    void SetText(wchar_t const*) {}
    bool IsOpen() { return false; }
    bool KeyEvent(unsigned, unsigned char*) { return false; }
};
static_assert(offsetof(Win3D, CaptureNext) == 0x38);
Win3D* G_CaptureHead = nullptr;

struct WinControl : Win3D
{
    bool bCaptured = false;
    void CaptureMouse();
    void ReleaseMouse();
};

struct FWin3DMouseEvent { int Field0, Field1; };
std::vector<FKeyRow> G_NnPreferencesEmptyRows;
constexpr int VK_SHIFT = 16, VK_CONTROL = 17, VK_MENU = 18;
int Held = 0;
int GetKeyState(int Key) { return Key == Held ? -1 : 0; }
void OutputDebugStringA(char const*) {}
void KeyMapFormatBindingName(FKeyBindingLookup const*, wchar_t*, unsigned) {}
void SetTextIds(Win3D*, unsigned) {}
void ShowControl(Win3D*) {}
void HideControl(Win3D*) {}
void StopUiSoundSlot(int) {}
bool StatusEvent(unsigned) { return false; }

unsigned const Turret = ResolveNicknameId("USER_PLAYER_AUTO_TURRET");
unsigned const Cruise = ResolveNicknameId("USER_CRUISE");

struct NnPreferences : WinControl
{
    Win3D Text, Overwrite, Cancel;
    Win3D* OverwriteButton = &Overwrite;
    Win3D* DialogCancelButton = &Cancel;
    Win3D* DialogText[3] = {&Text};
    Win3D* DialogButtonText[2] = {};
    Win3D* KeyBtnRows[13] = {};
    Win3D* KeyAltBtnRows[13] = {};
    Win3D* StaticRows[13] = {};
    Win3D* SetKeyFrame = nullptr;
    Win3D* CustomizationWindow = nullptr;
    Win3D* TextLanguageDropdown = nullptr;
    Win3D* GraphicsDropdown = nullptr;
    Win3D* VideoModeDropdown = nullptr;
    Win3D* MiscDropdown = nullptr;
    std::vector<FKeyRow> KeyGroups[3];
    int CurGroup = 0, CurPage = 6, ReqPage = 0;
    bool bKeyCapture = false, bCapturedRowsHidden = false, bCaptureAlt = false;
    bool bConfirmMode = false, bDirty = false, bConflict = false, bConflictAlt = false;
    int ConflictRow = -1, ConflictCategory = -1;
    unsigned ConflictCommand = 0;
    FKeyRow CaptureRow = {};

    void AddKeyRow(int, int);
    std::vector<FKeyRow> GetCategoryRows(int) const;
    std::vector<FKeyRow> GetCurGroupRows() const;
    void BeginKeyCapture(int, bool);
    void CloseKeyDialogRestoreRows();
    bool MouseEvent(FWin3DMouseEvent const*);
    bool KeyEvent(unsigned, unsigned char*);
    bool TryBindKey(int, unsigned);
    int Click(int Msg, Win3D* Source);
    void CancelChanges() { assert(false); }
    void LeaveCurrentPage() { assert(false); }
    void GotoRequestedPage() { assert(false); }
    void SetRowsHidden(bool Hidden) { bCapturedRowsHidden = Hidden; }
    void ShowKeyDialog() {}
    void MarkKeyMapDirtyAndReload()
    {
        bDirty = true;
        for (auto& Rows : KeyGroups)
            Rows.clear();
        AddKeyRow(Turret, 0);
        AddKeyRow(Cruise, 1);
        AddKeyRow(kKeyCmdTractorMagnet, 2);
    }
};

#include "handlers.inc"

void CheckStack()
{
    Win3D First, Second, Third, Other;
    Win3DPushCapture(&First);
    Win3DPushCapture(&First);
    assert(Win3DGetCapture() == &First && !First.CaptureNext);
    Win3DPushCapture(&Second);
    Win3DPushCapture(&Third);
    Win3DPushCapture(&First);
    assert(Win3DGetCapture() == &First && First.CaptureNext == &Third);
    assert(Third.CaptureNext == &Second && !Second.CaptureNext);
    Win3DPushCapture(&Third);
    assert(Win3DGetCapture() == &Third && Third.CaptureNext == &First);
    assert(First.CaptureNext == &Second && !Second.CaptureNext);
    Win3DRemoveCapture(&Other);
    Win3DRemoveCapture(&First);
    assert(!First.CaptureNext && Third.CaptureNext == &Second);
    Win3DRemoveCapture(&Third);
    Win3DRemoveCapture(&Second);
    assert(!Win3DGetCapture());
    puts("PASS stack head, middle, tail, repeated push, remove missing");
}

void CheckDialog(bool Paused)
{
    assert(Turret == 0xcc && Cruise && kKeyCmdTractorMagnet == 0xd3);
    GKeyCmds.clear();
    GKeyCmds.push_back({Turret, 1, 1, 1, {}});
    GKeyCmds.push_back({Cruise, 2, 2, 1, {{'C', 0}}});
    GKeyCmds.push_back({kKeyCmdTractorMagnet, 3, 3, 1, {{'J', 0}}});
    auto& Auto = FindKeyCmdById(Turret)->Bindings;
    auto& Ordinary = FindKeyCmdById(Cruise)->Bindings;
    auto& Magnet = FindKeyCmdById(kKeyCmdTractorMagnet)->Bindings;
    NnPreferences Prefs;
    Prefs.MarkKeyMapDirtyAndReload();
    Prefs.bDirty = false;
    WinControl Row, Background;
    if (Paused)
        Prefs.CaptureMouse(); // NnPause::DoAction
    else
        Background.CaptureMouse();
    Win3D* Owner = Win3DGetCapture();
    auto Open = [&](int Group, bool Alt = false) {
        Prefs.CurGroup = Group;
        Row.CaptureMouse();
        Row.ReleaseMouse(); // the row releases before its 0x26 notification
        Prefs.BeginKeyCapture(0, Alt);
        assert(Prefs.bKeyCapture && Prefs.bCapturedRowsHidden && Win3DGetCapture() == &Prefs);
        if (Prefs.CaptureNext == &Prefs)
        {
            puts("FAIL preferences points to itself at +0x38, removal of another control would hang");
            std::exit(2);
        }
        Win3DRemoveCapture(&Row);
        assert(Prefs.CaptureNext == (Paused ? nullptr : &Background));
    };
    auto Closed = [&] {
        assert(!Prefs.bKeyCapture && !Prefs.bConflict && !Prefs.bCapturedRowsHidden);
        assert(Prefs.bCaptured == Paused && Win3DGetCapture() == Owner && !Owner->CaptureNext);
    };
    unsigned char Down = 2, Up = 0;
    Open(0);
    assert(!Prefs.KeyEvent('T', &Up) && Prefs.bKeyCapture);
    assert(Prefs.KeyEvent(VK_SHIFT, &Down) && Prefs.bKeyCapture);
    assert(Prefs.KeyEvent('T', &Down) && Prefs.bDirty);
    Closed();
    assert(Auto.size() == 1 && Auto[0].VirtualKey == 'T');
    Open(0, true);
    Held = VK_CONTROL;
    assert(Prefs.KeyEvent('X', &Down));
    Held = 0;
    Closed();
    assert(Auto.size() == 2 && Auto[1].VirtualKey == 'X' && Auto[1].Modifiers == kKeyModControl);
    Open(1);
    assert(Prefs.KeyEvent('T', &Down) && Prefs.bConflict);
    assert(Prefs.Click(0x26, Prefs.DialogCancelButton));
    Closed();
    assert(Ordinary[0].VirtualKey == 'C');
    Open(2);
    assert(Prefs.Click(0x26, Prefs.OverwriteButton));
    Closed();
    assert(Magnet.empty() && Auto.size() == 2 && Ordinary[0].VirtualKey == 'C');
    Open(1);
    assert(Prefs.KeyEvent('T', &Down) && Prefs.bConflict);
    assert(Prefs.KeyEvent(0x1b, &Down));
    Closed();
    Open(2);
    assert(Prefs.KeyEvent('C', &Down) && Prefs.bConflict);
    assert(Prefs.Click(0x26, Prefs.OverwriteButton));
    Closed();
    assert(Ordinary.empty() && Magnet.size() == 1 && Magnet[0].VirtualKey == 'C');
    Open(1);
    FWin3DMouseEvent Left{-1, 2}, Right{-2, 2};
    assert(Prefs.MouseEvent(&Left) && Prefs.bKeyCapture);
    assert(Prefs.MouseEvent(&Right));
    Closed();
    assert(Ordinary.size() == 1 && Ordinary[0].VirtualKey == -2);
    assert(SaveUserKeyMapIni("synthetic.ini"));
    Auto.clear();
    Ordinary.clear();
    Magnet.clear();
    assert(LoadUserKeyMapIni("synthetic.ini") == 3);
    assert(Auto.size() == 2 && Auto[0].VirtualKey == 'T' && Auto[1].VirtualKey == 'X');
    assert(Auto[1].Modifiers == kKeyModControl && Ordinary[0].VirtualKey == -2 && Magnet[0].VirtualKey == 'C');
    Prefs.BeginKeyCapture(-1, false);
    Prefs.BeginKeyCapture(1, true);
    Closed();
    for (int Index = 0; Index < 1000; ++Index)
    {
        Open(Index % 3);
        assert(Prefs.KeyEvent(0x1b, &Down));
        Closed();
    }
    Prefs.ReleaseMouse();
    Background.ReleaseMouse();
    assert(!Win3DGetCapture());
    puts(Paused ? "PASS pause menu: bind, conflict, cancel, overwrite, clear, mouse, save/reload, 1000 Esc"
                : "PASS main menu: bind, conflict, cancel, overwrite, clear, mouse, save/reload, 1000 Esc");
}

int main()
{
    CheckDialog(true);
    CheckDialog(false);
    CheckStack();
}
