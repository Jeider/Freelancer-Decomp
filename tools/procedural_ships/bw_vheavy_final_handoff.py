"""Evidence-bound source release and authoring archive registration."""
import html,json,sys
from pathlib import Path
import bw_vheavy_final as d
import bw_elite_final_handoff as old

def link(path):
    p=Path(path).resolve();return '['+str(p)+']('+p.as_posix()+')'

def main():
    build=d.read('build.json');check=d.read('validation.json');blend=d.read('blend_check.json');py=d.read('pythonlancer_check.json')
    assert build['cmp_sha256']==check['cmp_sha256']==blend['cmp_sha256']==d.f.digest(d.ASSETS/(d.NAME+'.cmp'))
    assert d.f.digest(d.OUT/(d.NAME+'.blend'))==blend['sha256']
    old.d=d;old.wire_preview(d.ASSETS,d.NAME)
    files={p.name:dict(sha256=d.f.digest(p),bytes=p.stat().st_size,data_relative='ships/border_world/'+d.NAME+'/'+p.name)
        for p in d.ASSETS.iterdir() if p.suffix in ('.cmp','.sur','.3db')}
    assert len(files)==6 and not list(d.ASSETS.glob('*.mat'))
    applied=(d.OUT/'source_applied.json').exists();source=d.PY/'assets/ships/border_world'/d.NAME
    dependencies=[dict(zone=z['zone'],file=z['file'],archetype=z['archetype'],source=z['source'],sha256=z['sha256'],
        sur_source=z['sur_source'],sur_sha256=z['sur_sha256']) for z in build['damage'] if z['reused']]
    d.dump(d.OUT/'release_manifest.json',dict(ship='bw_elite2_pir',model=d.NAME,accepted_source='B04/06',files=files,
        shared_damage=dependencies,source_asset_directory=str(source),source_integration_applied=applied,
        existing_materials=[dict(path=str(p),sha256=d.f.digest(p)) for p in (d.MAT,d.ENV)],
        installed=False,live_DATA_written=False,game_launched=False,blend_sha256=blend['sha256']))
    damage=d.read('damage_geometry_check.json')
    fraction={z:round(r['retained_fraction_excluding_peeled_sheets']*100,1) for z,r in damage.items()}
    text=f'''# BW pirate vheavy fighter — ELITE2 B04/06, выпуск для Pythonlancer

28 ноября 2026. Принятые форма и ускоренная анимация B04/06 выпущены как `{d.NAME}`.
Игровой nickname — `bw_elite2_pir`, класс Pythonlancer — `PirateSabre`.

## Файлы

- Источник CMP/SUR и двух новых повреждений: {link(source)}.
- Офлайн-комплект для переноса пользователем: {link(d.ASSETS)}.
- Анимированный редактируемый Blender: {link(d.OUT/(d.NAME+'.blend'))}.
- Статический CMP для последующих ручных HP: {link(d.OUT/(d.NAME+'_review_open.cmp'))}.
- Конфигурация корабля и двух новых Simple: {link(d.OUT/'shiparch_review.ini')}.
- Строки collision_group для секции Player сейва: {link(d.OUT/'save_damage.ini')}.
- Галерея: {link(d.OUT/'index.html')}.

Исходники Pythonlancer {'применены и прочитаны обратно' if applied else 'подготовлены и проверены, размещение ещё не выполнено'}.
Рабочая DATA, активный shiparch.ini и общий MAT не менялись. Игра не запускалась.
Пользователь выпускает INI своим обычным билдом и устанавливает модели самостоятельно.
Никакого автоматического синхронизатора DATA не добавлено.

## Модель, движение и детализация

Треугольники LOD0 / LOD1 / LOD2: **12632 / 4298 / 526**, дистанции 0 / 180 / 550 / 10000.
Ближняя геометрия, нормали, UV и все **57 HP** принятых B04/06 сохранены.
Две нижние консоли поднимаются на 90°; боковые балки следуют за ними по принятой
кривой с коротким начальным освобождением стыка. Верхние крылья уходят внутрь на 0.85.
Полный ход 2 секунды, балка поворачивается на 24°. Launch и трюм сохранены.
Балки привязаны к верхним крыльям и отделяются вместе с ними. Снизу крепления нет.
Никакого повторного дизайна принятой модели не выполнялось.

На неизменённых участках дальних LOD использован существующий общий атлас elite.
Новые нижние крылья, их опоры и балки сохраняют нативные материалы/UV; новых MAT
и атласов нет. Для низкого LOD балка упрощается по действительной ломаной форме,
а не превращается в выпуклую заглушку пустоты. Родная кабина на LOD1 сохранена.

## Разрушения, SUR, HUD

Шесть групп разрушения: четыре крыла и два сопла. Четыре уже существующих damage
Simple elite переиспользуются: оба верхних крыла и оба двигателя. Их целая геометрия
и принимающие Dp совпадают с текущим кораблём; байты моделей не менялись.
Два нижних остатка заново получены из текущих нижних крыльев: рваная обшивка,
обугленные вырезы, загнутые прикреплённые полосы. Сохранившаяся площадь без полос:
port {fraction['port_wing02']}%, star {fraction['star_wing02']}%. Каждый имеет три LOD и SUR.
Заглушки только на уцелевшем корабле; group_dmg_* отсутствуют.

SUR статична в полётной позе: Root, четыре отделяемых крыла, два двигателя,
15 настоящих объёмов оборудования и оболочка щита HpMount. Балки принадлежат
верхним отделяемым родителям и разрезаны по высоте на малые выпуклые участки,
чтобы не перекрывать внутренние углы. Единственный !fxd — Root.
HUD-wire хранит отдельные контуры с тем же владением, независимо от треугольников LOD.

## Проверки и ограничения

Экспорт прочитан обратно: native индексы/CRC/материалы, точные HP-листья и анимационные
каналы, геометрия/UV/нормали LOD0. Движение сравнено в 243 положениях. Замкнутость,
winding и объём всех damage LOD проверены. Новые ресурсные имена имеют свежую соль.
Blender сохранён и открыт повторно; проверены HP и матрицы. Кадр 61 — полёт,
121 — сложено, 201 — трюм. GPU рендер: OptiX / NVIDIA GeForce RTX 5080.
Осмотрены ближняя/дальняя модель, сложенный вид и повреждённая сборка с отсечением
обратных граней. Студийный шейдер стекла не воспроизводит игровой envmap/alpha.
Игровую проверку выполняет пользователь; технические проверки её не заменяют.

В генерации изменён только bw_elite2_pir: 152 других корабля, все прежние Simple,
баланс и классы оборудования сохранены. Добавлены только два новых Simple.
Хэши и подробные проверки: source_manifest.json, build.json, validation.json,
sur_check.json, damage_export_check.json, blend_check.json, pythonlancer_check.json,
release_manifest.json. Перед повторным экспортом сверить новые ручные HP в review CMP.

## Опыт этого выпуска

Python Blender не содержит SciPy: выпуклые прокси рассчитываются проектным Python,
а Blender выполняет упрощение, нативные UV и авторинг повреждений. Не переносить
в Blender всю цепочку импортов старых генераторов только ради нескольких функций.
Байтовое сравнение секций INI захватывает комментарий следующего шаблона; для
проверки неизменности определения сравнивать значимые строки, сохраняя сами файлы.
Переиспользовать damage можно после сверки целых деталей и receiving HP; сходства
внешнего вида недостаточно. Новые нижние крылья требуют новых остатков.
Контроль полной иерархии нужен и для анимации, и для SUR, и для отрыва боковых балок.
'''
    (d.OUT/'README.md').write_text(text,encoding='utf8')
    views=[('flight_front','Полёт'),('flight_rear','Сзади'),('flight_bottom','Снизу'),('folded_front','Сложено'),
       ('cargo_open','Трюм'),('lod1_front','LOD1'),('lod2_rear','LOD2'),('damage_lower','Новые нижние повреждения'),
       ('damage_lod0_rear','Разрушенная сборка'),('damage_lod1_rear','Разрушения LOD1'),('damage_lod2_rear','Разрушения LOD2'),('wire','HUD wire')]
    body=''.join('<figure><figcaption>'+title+'</figcaption><a href="review/'+name+'.png"><img loading="lazy" src="review/'+name+'.png"></a></figure>' for name,title in views)
    (d.OUT/'index.html').write_text('<!doctype html><meta charset="utf-8"><title>BW ELITE2 B04/06</title><style>body{background:#141c25;color:#dce4ee;font:18px sans-serif;margin:25px}main{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px}figure{margin:0}img{width:100%}a{color:#addefa}</style><h1>bw_pir_vheavy_fighter — B04/06</h1><p>12632 / 4298 / 526 · 57 HP · 6 damage groups · shared MAT</p><p>'+html.escape(str(d.OUT))+'</p><p><a href="README.md">README</a> · <a href="'+d.NAME+'.blend">Blender</a> · <a href="assets/">CMP / SUR / damage</a></p><main>'+body+'</main>',encoding='utf8')
    print('HANDOFF',d.OUT,'source applied:',applied,flush=True)

def register():
    sys.path.insert(0,str(d.ROOT/'tools'))
    from design_archive import atomic_json,digest
    from archive_authoring_controls import extract
    registry_path=d.ROOT/'assets/design/retained_models.json';registry=json.loads(registry_path.read_text('utf8'))
    record=next(m for m in registry['models'] if m['model']=='bw_pir_elite2')
    def file_record(path):return dict(path=path.relative_to(d.ROOT).as_posix(),sha256=digest(path),bytes=path.stat().st_size)
    controls=d.OUT/'authoring_controls.json';atomic_json(controls,extract(d.ASSETS/(d.NAME+'.cmp')))
    record.update(status='final_source_release_uninstalled',game_model=d.NAME,
        previous_editable_scene=record.get('previous_editable_scene',record['editable_scene']),
        editable_scene=file_record(d.OUT/(d.NAME+'.blend')),hardpoint_source=file_record(controls),
        hardpoint_provenance=file_record(d.ASSETS/(d.NAME+'.cmp')),
        release_evidence=file_record(d.OUT/'release_manifest.json'),
        notes='Final B04/06 source release: animated ship, three LODs and six survivor damage assemblies inside Blender. Exact native HP/Cons/Animation are embedded; user controls game installation.')
    atomic_json(registry_path,registry)
    print('REGISTERED final ELITE2 Blender; original B04/06 remains intact',flush=True)

if __name__=='__main__':register() if '--register' in sys.argv else main()
