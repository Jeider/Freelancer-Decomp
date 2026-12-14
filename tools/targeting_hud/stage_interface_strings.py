"""Stage port HUD/preference IDS in Pythonlancer and both DLLs; never modify the installed mod.

Once installed, translations live in Pythonlancer/text/static.py (managers.ids).
Only empty/new string slots are accepted. Every unrelated DLL resource is verified.
"""
import ast
import ctypes as c
from ctypes import wintypes as w
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct

REPO = Path(__file__).resolve().parents[2]
GAME = Path('D:/games/FL_MOD')
STAGE = REPO / 'src/obj/hud_saved_tooltips/install'
ROWS = [
    ('GraphicsTradeLane', 'Качество торговых путей', 'Trade lane quality'),
    ('GraphicsHyperspace', 'Качество гиперпрыжка', 'Hyperspace quality'),
    ('CutsceneSubtitles', 'Субтитры в катсценах', 'Cutscene subtitles'),
    ('SpaceSubtitles', 'Субтитры в космосе', 'Space subtitles'),
    ('SubtitlesBelowPortrait', 'Под портретом', 'Below portrait'),
    ('SubtitlesAboveRadar', 'Над радаром', 'Above radar'),
    ('GraphicsAllOff', 'Выкл всё', 'All off'),
    ('GraphicsStandard', 'Стандартное', 'Standard'),
    ('GraphicsAdditional', 'Дополнительно', 'Additional'),
    ('GraphicsImageTab', 'Улучшенная графика', 'Enhanced graphics'),
    ('GraphicsDisplayTab', 'Стандартная графика', 'Standard graphics'),
    ('GraphicsInteriors', 'Качество интерьеров', 'Interior quality'),
    ('GraphicsWeaponLights', 'Свет от оружия', 'Weapon lights'),
    ('GraphicsAnomalies', 'Качество аномалий', 'Anomaly quality'),
    ('TargetWindow', 'Показать/скрыть окно цели', 'Show/hide target window'),
    ('TargetLock', 'Зафиксировать состояние окна цели', 'Lock target window open/closed state'),
    ('TargetUnlock', 'Разрешить автоматическое открытие и скрытие окна цели', 'Enable automatic target window opening and hiding'),
    ('AutoselectEnable', 'Включить выбор деталей под курсором', 'Enable subsystem selection under the cursor'),
    ('AutoselectDisable', 'Отключить выбор деталей под курсором', 'Disable subsystem selection under the cursor'),
    ('TargetVanilla', 'Цель: стандартный вид', 'Target: standard view'),
    ('TargetFit', 'Цель: вписать в окно', 'Target: fit to window'),
    ('TargetTop', 'Цель: вид сверху', 'Target: top view'),
    ('TargetRight', 'Цель: вид справа', 'Target: right view'),
    ('TargetClose', 'Закрыть окно цели', 'Close target window'),
    ('HealthWindow', 'Показать/скрыть состояние корабля', 'Show/hide ship status'),
    ('HealthLock', 'Запретить открытие окна при повреждениях', 'Disable opening on ship damage'),
    ('HealthUnlock', 'Разрешить открытие окна при повреждениях', 'Enable opening on ship damage'),
    ('WingPlay', 'Сложить/разложить крылья', 'Fold/unfold wings'),
    ('WingResume', 'Продолжить движение крыльев', 'Resume wing animation'),
    ('WingPause', 'Приостановить движение крыльев', 'Pause wing animation'),
    ('WingLock', 'Отключить автоматическое движение крыльев на круизе', 'Disable automatic cruise wing animation'),
    ('WingUnlock', 'Включить автоматическое движение крыльев на круизе', 'Enable automatic cruise wing animation'),
    ('HealthTop', 'Корабль: вид сверху', 'Ship: top view'),
    ('HealthLeft', 'Корабль: вид слева', 'Ship: left view'),
    ('HealthClose', 'Закрыть окно состояния корабля', 'Close ship status window'),
    ('WeaponGroup1', 'Группа орудий 1', 'Weapon group 1'),
    ('WeaponGroup2', 'Группа орудий 2', 'Weapon group 2'),
    ('WeaponGroup3', 'Группа орудий 3', 'Weapon group 3'),
    ('WeaponList', 'Показать список орудий', 'Show weapon list'),
    ('TargetList', 'Список целей', 'Target list'),
    ('CutsceneSkipPrompt', 'Нажми Enter, чтобы пропустить катсцену', 'Press Enter to skip the cutscene'),
    ('Interface', 'Интерфейс', 'Interface'),
    ('GeneralTab', 'Общее', 'General'),
    ('NavigationTab', 'Навигация', 'Navigation'),
    ('RadarAuto', 'Автопоказ радара', 'Show radar automatically'),
    ('TargetAutoOpen', 'Автоматически открывать статус врага', 'Open enemy status automatically'),
    ('HealthAutoOpen', 'Автоматически показывать статус корабля', 'Show ship status automatically'),
    ('AutoTurrets', 'Включить автотурели', 'Enable auto turrets'),
    ('AutoTurretReserve', 'Резерв энергии автотурелей', 'Auto turret energy reserve'),
    ('RouteGenerator', 'Генератор маршрута', 'Route generator'),
    ('RouteFollowF2', 'Автопролёт маршрута по F2', 'Follow route with F2'),
    ('AutoDock', 'Автостыковка с базами', 'Auto-dock with bases'),
    ('HudTilt', 'Наклон HUD', 'HUD tilt'),
    ('ShipStatusButtons', 'Кнопки в статусе корабля', 'Ship status buttons'),
    ('CapshipAutoselect', 'Автовыбор элементов крупных кораблей', 'Capship subtarget autoselect'),
    ('CruiseWingAnimation', 'Анимация крыльев на круизе', 'Wing animation in cruise'),
    ('ShipAnimation', 'Анимация корабля', 'Ship animation'),
    ('WeaponGroups', 'Группы орудий', 'Weapon groups'),
    ('Standard', 'Стандартный', 'Standard'),
    ('AvoidObstacles', 'Обход препятствий', 'Avoid obstacles'),
    ('RadarNever', 'Нет', 'No'),
    ('RadarAnyContact', 'При появлении любой цели', 'When any contact appears'),
    ('RadarEnemy', 'При появлении противника', 'When an enemy appears'),
    ('SettingsSaveFailed', 'Не удалось сохранить настройки', 'Could not save settings'),
    ('Unavailable', 'Недоступно', 'Unavailable'),
    ('GraphicsShadows', 'Тени', 'Shadows'),
    ('GraphicsSurfaceRelief', 'Рельеф в космосе', 'Space surface relief'),
    ('GraphicsHighlights', 'Блики в космосе', 'Space highlights'),
    ('GraphicsReflections', 'Отражения в космосе', 'Space reflections'),
    ('GraphicsAnisotropy', 'Анизотропная фильтрация', 'Anisotropic filtering'),
    ('GraphicsAntialiasing', 'Сглаживание', 'Antialiasing'),
    ('GraphicsNebulae', 'Объёмные туманности', 'Volumetric nebulae'),
    ('GraphicsVsync', 'Вертикальная синхронизация', 'Vertical sync'),
    ('GraphicsFpsLimit', 'Лимит FPS', 'FPS limit'),
    ('GraphicsOff', 'Выкл', 'Off'),
    ('GraphicsOn', 'Вкл', 'On'),
    ('GraphicsLow', 'Низкое', 'Low'),
    ('GraphicsMedium', 'Среднее', 'Medium'),
    ('GraphicsHigh', 'Высокое', 'High'),
    ('GraphicsRestartPending', 'Изменения вступят в силу после перезапуска игры', 'Changes take effect after restarting the game'),
    ('GraphicsRestartHint', 'Эти настройки применяются после перезапуска игры', 'These settings apply after restarting the game'),
    ('NeuralStrength', 'Сила DLSS 5', 'DLSS 5 strength'),
    ('NeuralStrengthHint', 'DLSS 5 — сразу; прочие настройки — после перезапуска', 'DLSS 5 applies immediately; other settings require a restart'),
    ('ColorGradeLabel', 'Цветокоррекция', 'Color grading'),
    ('ColorGradeNatural', 'Естественный', 'Natural'),
    ('ColorGradeWarm', 'Тёплый', 'Warm'),
    ('ColorGradeCool', 'Холодный', 'Cool'),
    ('ColorGradeHint', 'Цвет и DLSS — сразу; прочие настройки — после перезапуска', 'Color and DLSS apply immediately; other settings require a restart'),
    ('NeuralEnabled', 'Включить DLSS 5', 'Enable DLSS 5'),
]

PREVIOUS = {
    'GraphicsSurfaceRelief': ('Рельеф поверхностей', 'Surface relief'),
    'GraphicsHighlights': ('Блики', 'Highlights'),
    'GraphicsReflections': ('Отражения', 'Reflections'),
    'GraphicsImageTab': ('Изображение', 'Image'),
    'GraphicsDisplayTab': ('Детализация', 'Detail'),
}

k = c.WinDLL('kernel32', use_last_error=True)
ptr = c.c_void_p
type_cb = c.WINFUNCTYPE(w.BOOL, ptr, ptr, ptr)
name_cb = c.WINFUNCTYPE(w.BOOL, ptr, ptr, ptr, ptr)
lang_cb = c.WINFUNCTYPE(w.BOOL, ptr, ptr, ptr, w.WORD, ptr)
def api(name, args, result):
    fn = getattr(k, name)
    fn.argtypes, fn.restype = args, result
    return fn
load = api('LoadLibraryExW', [w.LPCWSTR, ptr, w.DWORD], ptr)
free = api('FreeLibrary', [ptr], w.BOOL)
types = api('EnumResourceTypesW', [ptr, type_cb, ptr], w.BOOL)
names = api('EnumResourceNamesW', [ptr, ptr, name_cb, ptr], w.BOOL)
langs = api('EnumResourceLanguagesW', [ptr, ptr, ptr, lang_cb, ptr], w.BOOL)
find = api('FindResourceExW', [ptr, ptr, ptr, w.WORD], ptr)
size = api('SizeofResource', [ptr, ptr], w.DWORD)
load_res = api('LoadResource', [ptr, ptr], ptr)
lock = api('LockResource', [ptr], ptr)
begin = api('BeginUpdateResourceW', [w.LPCWSTR, w.BOOL], ptr)
update = api('UpdateResourceW', [ptr, ptr, ptr, w.WORD, ptr, w.DWORD], w.BOOL)
end = api('EndUpdateResourceW', [ptr, w.BOOL], w.BOOL)

def check(value):
    if not value:
        raise c.WinError(c.get_last_error())
    return value

def resource_key(value):
    return value if value <= 65535 else c.wstring_at(value)

def resources(path):
    handle = check(load(str(path), None, 2))
    result, errors = {}, []
    @lang_cb
    def on_lang(h, t, n, lang, _):
        try:
            r = check(find(h, t, n, lang))
            result[(resource_key(t), resource_key(n), lang)] = c.string_at(check(lock(check(load_res(h, r)))), size(h, r))
            return True
        except Exception as e:
            errors.append(e)
            return False
    @name_cb
    def on_name(h, t, n, _):
        return langs(h, t, n, on_lang, None)
    @type_cb
    def on_type(h, t, _):
        return names(h, t, on_name, None)
    try:
        ok = types(handle, on_type, None)
        if errors:
            raise errors[0]
        check(ok)
    finally:
        check(free(handle))
    return result

def decode_block(data):
    result, offset = [], 0
    for _ in range(16):
        length, = struct.unpack_from('<H', data, offset)
        offset += 2
        result.append(data[offset:offset + 2 * length].decode('utf-16-le'))
        offset += 2 * length
    assert not any(data[offset:]), 'Unexpected trailing string-table data'
    return result

def encode_block(strings):
    result = b''
    for s in strings:
        encoded = s.encode('utf-16-le')
        result += struct.pack('<H', len(encoded) // 2) + encoded
    return result

def row_ids():
    header=(REPO/'src/freelancer/Client/hud_interface_ids.h').read_text(encoding='utf-8')
    ids=dict(re.findall(r'constexpr int (\w+) = (\d+);',header))
    return [int(ids[name]) for name, _, _ in ROWS]


def stage_dll(relative, column):
    original = GAME / relative
    output = STAGE / relative
    output.parent.mkdir(parents=True, exist_ok=True)
    before = resources(original)
    blocks = {}
    for i, row in zip(row_ids(),ROWS):
        assert i >> 16 == 3, 'NameResources.dll index must match freelancer.ini'
        local = i & 65535
        block, slot = local // 16 + 1, local % 16
        keys = [key for key in before if key[0] == 6 and key[1] == block] or [(6, block, 1033)]
        for key in keys:
            strings = blocks.setdefault(key, decode_block(before.get(key, b'\0' * 32)))
            previous = PREVIOUS.get(row[0], ('', ''))[column-1]
            assert strings[slot] in ('', row[column], previous), f'IDS collision: {i} {strings[slot]!r}'
            strings[slot] = row[column]
    shutil.copy2(original, output)
    handle = check(begin(str(output), False))
    try:
        for (kind, block, lang), strings in blocks.items():
            payload = encode_block(strings)
            buffer = c.create_string_buffer(payload)
            check(update(handle, kind, block, lang, buffer, len(payload)))
    except Exception:
        end(handle, True)
        raise
    check(end(handle, False))
    after = resources(output)
    expected = dict(before)
    expected.update({key: encode_block(value) for key, value in blocks.items()})
    assert after == expected, 'Unexpected resource change'
    # Explicitly check that even neighbouring strings in the edited blocks survived.
    occupied = {i & 65535 for i in row_ids()}
    for key in blocks:
        old = decode_block(before.get(key, b'\0' * 32))
        new = decode_block(after[key])
        for slot in range(16):
            if (key[1] - 1) * 16 + slot not in occupied:
                assert old[slot] == new[slot]
    print(f'PASS: {relative}: {len(ROWS)} strings, all unrelated resources preserved ({len(before)} resources)')

def main():
    relative = 'Assets/Pythonlancer/text/static.py'
    original = (GAME / relative).read_text(encoding='utf-8')
    source = original
    tree = ast.parse(original)
    ids = {node.args[0].value: node for node in ast.walk(tree)
           if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'Static'
           and node.args and isinstance(node.args[0], ast.Constant)}
    first_id, last_id = min(row_ids()),max(row_ids())
    header = (REPO / 'src/freelancer/Client/hud_interface_ids.h').read_text()
    block = '    # Port UI: HUD and preferences. MS(Russian, English); keep numeric IDs stable.\n'
    for i, (name, ru, en) in zip(row_ids(),ROWS):
        assert re.search(rf'\b{name}\s*=\s*{i}\s*;', header), name
        assert max(len(ru), len(en)) < 128
        if i in ids:
            value = ids[i].args[1]
            assert (isinstance(value, ast.Call) and isinstance(value.func, ast.Name) and
                    value.func.id == 'MS' and len(value.args) == 2 and
                    tuple(arg.value for arg in value.args) in ((ru, en), PREVIOUS.get(name))), f'Pythonlancer text mismatch: {i}'
            old = ast.get_source_segment(source, value)
            if tuple(arg.value for arg in value.args) != (ru, en):
                original = original.replace(old, f'MS({ru!r}, {en!r})', 1)
        else:
            block += f'    Static({i}, MS({ru!r}, {en!r})),  # {name}\n'
    patched = (original.replace('STATIC_NAMES = [\n', 'STATIC_NAMES = [\n' + block + '\n', 1)
               if '    Static(' in block else original)
    ast.parse(patched)
    output = STAGE / relative
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(patched, encoding='utf-8')
    # Exercise the real Pythonlancer MultiString / IDsDatabase compiler without
    # importing its world generators or producing unrelated game data.
    namespace = {}
    exec(compile((GAME / 'Assets/Pythonlancer/text/strings.py').read_text(encoding='utf-8'), 'strings.py', 'exec'), namespace)
    db = namespace['IDsDatabase']('hud', 238199)
    for i, (_, ru, en) in zip(row_ids(),ROWS):
        db.add_force(i, namespace['MultiString'](ru, en))
    for language in ('ru', 'en'):
        text = getattr(db, 'compile_' + language)()
        (STAGE.parent / f'hud_strings_{language}.ini').write_text(text, encoding='utf-8')
        assert text.count('\nNAME\n') == len(ROWS)
    stage_dll('EXE/NameResources.dll', 1)
    stage_dll('RESOURCES_ENG/NameResources.dll', 2)
    print(f'PASS: IDs {first_id}..{last_id} match the C++ header and compile with Pythonlancer in RU/EN')
    sources = [relative, 'EXE/NameResources.dll', 'RESOURCES_ENG/NameResources.dll']
    manifest = [{'relative': f, 'original': hashlib.sha256((GAME/f).read_bytes()).hexdigest().upper(),
                 'prepared': hashlib.sha256((STAGE/f).read_bytes()).hexdigest().upper()} for f in sources]
    (STAGE.parent / 'strings_manifest.json').write_text(json.dumps(manifest, indent=2))

if __name__ == '__main__':
    main()
