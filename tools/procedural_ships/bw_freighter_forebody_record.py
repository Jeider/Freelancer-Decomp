"""Document this offline UV revision without registering or archiving a final."""
import json
import sys
from html import escape
import bw_freighter_forebody_uv as t


def main():
    manifest = t.read('manifest.json')
    manifest.pop('geometry_positions_unchanged', None)
    manifest.update(surface_unchanged=True, uv_only_cuts=True,
        source_blend_sha256=t.d.f.digest(t.SOURCE / 'bw_pir_freighter.blend'))
    t.dump('manifest.json', manifest)
    check = t.read('validation.json')
    folder = str(t.OUT)
    title = 'BF28 CMP/08 — цельные UV носа на новой светлой палитре'
    text = f'''# {title}

3 декабря 2026. По двум игровым снимкам исправлена светлая полоса по скосам
вокруг кабины, двойному носу и переднему подъёму горба. Это текущая **офлайн-ревизия
для просмотра**, ещё не художественно принятый и не установленный финал.

Основа: установленный CMP `{manifest['source_cmp_sha256']}` из lod_revision,
рабочий Blender `{manifest['source_blend_sha256']}`. Все 59 пользовательских HP,
включая Contrail03–06 и последние положения Engine/EngineGlow, взяты из этого CMP.
Cons, Animation, владельцы и байты HP проверены без изменений после экспорта.
Источник палитры — пользовательский `D:\\Games\\FL_MOD\\DATA\\ships\\border_world\\bw_pir_ships.mat`,
SHA256 `{manifest['shared_mat_sha256']}`. Во время чтения пользователь обновил MAT;
нестабильное чтение было отклонено и извлечение повторено. MAT не редактировался.

## Что изменено

У трёх носовых деталей вместо отдельных полос на каждой продольной фаске сделана
общая развёртка через ширину скоса. Длина идёт вдоль корпуса, поперечная координата
учитывает физические длины граней. Поля native panel128 размещены с одинаковым
масштабом; длинная поверхность разделена на небольшие целые панели по длине,
а не на узкие горизонтальные лоскуты. За краем усечённого верхнего возврата
продолжена направляющая: граница видимого треугольника больше не сжимает UV.

Передние участки шести деталей Upper shoulder сведены в общую плоскую проекцию
по наклону подъёма; рисунок проходит через внутренний скос, площадку и наружный
скос. Среднее искажение этих участков 1.03–1.12, максимум около 1.31.
Медиана на боковинах носа около 1.02–1.11; в переходах сложной формы остаётся
до 2.52. Это не заявление об идеально изометрической развёртке всего корабля.

Контур, объём, кабина, двигатели и крепления не переделаны. Добавлены только
разрезы треугольников для UV. Проверены площадь поверхности и границы изменённых
Root/crown на LOD0/1; другие части сохранены побайтно при декодировании.
Результат: **{check['lod_triangles'][0]} / {check['lod_triangles'][1]} / 794** треугольника.
LOD2 по геометрии и координатам проекционного атласа полностью прежний.

Новая UV перенесена на LOD1. Дальний атлас заново получен из свежих текстур:
54 проекции на OptiX / RTX 5080, DDS DXT1 2048², 12 mip. В ключ кеша проекций
добавлены свойства материалов и хеши изображений: изменения только MAT теперь
тоже требуют обновления проекций. Новый MAT не создан.

## Проверки и рабочие файлы

- Native EngBase самостоятельно прочитал CMP: crown и оба cargo_lift найдены;
  Sc_launch extend и Sc_open baydoor проходят. Игра не запускалась.
- CMP `{check['cmp_sha256']}`, новый salt `{check['salt']}` и согласованные private
  ресурсы; семантические имена и общие материалы сохранены.
- Новый Blender повторно открыт: редактируемые исходные детали, rig, base pose,
  три экспортных LOD и пять Survivor-сцен; текстуры упакованы. HP и ключи точны.
- Осмотрены крупные виды обоих бортов, верх носа и общий вид. Это офлайн-рендеры:
  освещение и стекло отличаются от игрового шейдера.

Рабочая папка: [{folder}]({t.OUT.as_posix()}).
`bw_pir_freighter.cmp`, `bw_pir_freighter.blend`, `index.html`, проверки JSON.
`bw_pir_freighter_projection_lod.dds` предназначен для ручной замены MIPS
существующей Texture library/bw_pir_freighter_projection_lod.tga в общем MAT.
Ни отдельной библиотеки, ни нового пути material_library не требуется.
SUR и все damage-модели подходят без изменений; их копии не плодились.

## Отклонённые промежуточные решения и опыт

Профили, построенные только по видимому концу подрезанной детали, стягивали
последнюю площадку. Экстраполяция полной внешней направляющей убрала сжатие.
Автоматическая касательная по очень частым сечениям оказалась чувствительной
к крошечным разрывам/округлению и дала сильный сдвиг UV: этот вариант отклонён.
Для практически плоского подъёма лучше одна согласованная проекция по его
реальному наклону. Для многогранной длинной скулы нужна общая поперечная длина;
раздельный unwrap каждой узкой грани как раз создаёт полосатый эффект.
Численные метрики проверяют масштаб, но не заменяют крупные снимки двух бортов.

Установленный CMP и исходный рабочий Blend сохранены. Pythonlancer, DATA, INI,
SUR, damage, общий MAT и архивный финал не менялись. Реестр финальных источников
не обновлялся; snapshot/packer не запускались. Следующая точка — пользовательское
ревью CMP08; развёртку и новую палитру рассматривать вместе. Установка и отдельное
сохранение финала требуют соответствующего запроса пользователя.
'''
    (t.OUT / 'README.md').write_text(text, encoding='utf8')
    journal = t.d.ROOT / 'docs/ru/ship_design/bw_freighter_forebody_uv.md'
    journal.write_text(text, encoding='utf8')
    for name in ('bw_freighter_final.md', 'model_work_experience.md'):
        path = t.d.ROOT / 'docs/ru/ship_design' / name
        old = path.read_text('utf8')
        marker = '\n\n## '+title+'\n'
        if marker not in old:
            path.write_text(old+marker+'\n'+text.split('\n',1)[1], encoding='utf8')
    source_index = t.d.ROOT / 'docs/ru/design_sources.md'
    old = source_index.read_text('utf8')
    line = f'**3 декабря: BF28 CMP/08 — офлайн-правка UV носа и новая палитра пользователя.** [Рабочий журнал: {journal}]({journal.as_posix()}). Архивный финал не заменён.\n\n'
    if line not in old:
        heading, body = old.split('\n',1)
        source_index.write_text(heading+'\n\n'+line+body.lstrip('\n'), encoding='utf8')
    figures = [('starboard_comparison.png', 'Справа: исправленная UV; слева: прежняя на тех же свежих текстурах'),
               ('port_comparison.png', 'Второй борт, до / после'),
               ('starboard_close.png', 'Правый борт: экспортированная модель'),
               ('port_close.png', 'Левый борт: экспортированная модель'),
               ('nose_top.png', 'Нос сверху'), ('overview.png', 'Общий вид')]
    gallery = ''.join(f'<figure><a href="{file}"><img src="{file}"></a><figcaption>{escape(label)}</figcaption></figure>' for file,label in figures)
    html = f'''<!doctype html><meta charset="utf-8"><title>{title}</title>
<style>body{{background:#171c24;color:#e8edf2;font:17px sans-serif;max-width:1450px;margin:32px auto}}a{{color:#99ceff}}img{{max-width:100%}}figure{{margin:30px 0}}figcaption{{margin-top:8px}}</style>
<h1>{title}</h1><p>Цельная обшивка через фаски носа и подъём переднего горба. Новые пользовательские текстуры.</p>
<p>Офлайн. 59 HP и анимация сохранены. LOD: {check['lod_triangles']}. Архивный финал и установленная игра не менялись.</p>
<p><a href="bw_pir_freighter.cmp">CMP</a> · <a href="bw_pir_freighter.blend">Blender</a> · <a href="bw_pir_freighter_projection_lod.dds">DDS для ручной замены существующего LOD-атласа</a> · <a href="README.md">Журнал и проверки</a></p>{gallery}'''
    (t.OUT / 'index.html').write_text(html, encoding='utf8')
    print(journal)


def installed():
    receipt = t.read('installation.json')
    assert receipt['installed_hashes_verified'] and receipt['installed_native_check_passed']
    title = 'BF28 CMP/08 — установка по прямому запросу пользователя'
    text = f'''\n\n## {title}

3 декабря 2026, {receipt['utc']}. После офлайн-ревью пользователь явно попросил
«установи». Исправленный CMP установлен в два места:

- [{receipt['game']}]({receipt['game'].replace(chr(92), '/')});
- [{receipt['source']}]({receipt['source'].replace(chr(92), '/')}).

Обе копии сверены: SHA256 `{receipt['sha256']}`. Самостоятельная проверка
установленного файла через EngBase нашла crown и оба cargo_lift; Sc_launch extend
и Sc_open baydoor проходят. LOD: 43189 / 15089 / 794, 59 HP сохранены.
Freelancer/FLServer не запускались.

Общий MAT, INI, код Pythonlancer, SUR и damage-файлы проверены без изменений.
В MAT пока прежний атлас `66011f64193d9b2369318b1608e0256482dcd1afec9ac844fa132ddfd4dcd139`.
Его координаты совместимы с новым CMP; обновлённая палитра и UV дальнего LOD
появятся после ручного переноса DDS пользователем:
[{receipt['replacement_dds']}]({receipt['replacement_dds'].replace(chr(92), '/')}).
Это замена существующего MIPS, не новая material_library.

Текущий рабочий Blender остаётся в bf28_cmp_08. Архивный финал и его реестр не
обновлялись: установка не означает просьбу архивировать исходник. Временные
rollback-копии существовали только в памяти; пакеты и компиляция не создавались.
Исходный out и ещё не перенесённый DDS сохранены. Отчёт — bf28_cmp_08/installation.json.
Следующая точка: ручное обновление LOD-атласа и игровое визуальное ревью пользователем.

Опыт: при явной просьбе установить UV-исправление достаточно заменить CMP,
если геометрия SUR/damage и все control bindings сохранены. Отдельно проверять
совместимость старого атласа и сообщать о ещё не перенесённых новых пикселях,
сохраняя пользовательский контроль над общим MAT.
'''
    paths = [t.OUT / 'README.md']+[t.d.ROOT / 'docs/ru/ship_design' / name for name in
        ('bw_freighter_forebody_uv.md', 'bw_freighter_final.md', 'model_work_experience.md')]
    for path in paths:
        old = path.read_text('utf8')
        if '## '+title not in old:
            path.write_text(old+text, encoding='utf8')
    path = t.d.ROOT / 'docs/ru/design_sources.md'
    old = path.read_text('utf8')
    line = '**3 декабря: CMP08 установлен по отдельной прямой просьбе.** Рабочий исходник — bf28_cmp_08; архив прежний. Новый DDS дальнего LOD ещё переносит пользователь.\n\n'
    if line not in old:
        heading, body = old.split('\n',1)
        path.write_text(heading+'\n\n'+line+body.lstrip('\n'), encoding='utf8')
    path = t.OUT / 'index.html'
    html = path.read_text('utf8')
    html = html.replace('Офлайн. 59 HP и анимация сохранены.', 'CMP установлен по прямой просьбе пользователя. 59 HP и анимация сохранены.')
    html = html.replace('Архивный финал и установленная игра не менялись.',
        'Архивный финал прежний. Общий MAT не менялся; новый DDS дальнего LOD переносится вручную.')
    path.write_text(html, encoding='utf8')
    print('Installation recorded; archive unchanged.')


if __name__=='__main__':
    installed() if '--installed' in sys.argv else main()
