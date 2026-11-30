"""Evidence-bound fighter gallery, delivery paths and existing elite dependencies."""
import html
import struct
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
import bw_fighter_final as d
f=d.f


def wire_preview(assets):
    _,nodes=d.tree(assets/'bw_pir_fighter.cmp');tr=d.runtime(nodes)
    libs={f.mesh.crc(p.split('/')[-2]):f.audit.decode(n.blob)[0] for p,n in f.mesh.walk(nodes) if p.lower().endswith('/vmeshdata')}
    parts={}
    for file,name in f.component_map(nodes).items():
        raw=f.mesh.child(f.mesh.child(f.mesh.child(nodes[0],file),'VMeshWire'),'VWireData').blob
        _,crc,start,nv,ni,total=struct.unpack_from('<II4H',raw);ids=np.frombuffer(raw,'<u2',offset=16)
        if not ni:continue
        p=libs[crc][ids+start,:3].reshape(-1,2,3);r,t=tr[name.lower()];parts[name]=p@r.T+t
    bitmap=Image.new('RGB',(1500,650),'#141c25');draw=ImageDraw.Draw(bitmap);font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',22)
    for i,(axes,title) in enumerate(zip(((0,2),(2,1),(0,1)),('TOP','SIDE','REAR'))):
        projected={k:v[:,:,axes].copy() for k,v in parts.items()}
        if title=='TOP':
            for p in projected.values():p[:,:,1]*=-1
        p=np.concatenate(list(projected.values())).reshape(-1,2);center=(p.min(0)+p.max(0))/2;span=np.ptp(p,axis=0);scale=min(450/span[0],550/span[1])
        draw.text((i*500+250,25),title,fill='#dbe9f4',font=font,anchor='mm')
        for name,lines in projected.items():
            q=(lines-center)*[scale,-scale]+[i*500+250,345]
            for a,b in q:draw.line([tuple(a),tuple(b)],fill='#a7dcfa' if name=='Root' else '#f6ce68',width=2)
    bitmap.save(d.OUT/'review/wire.png')
    d.dump(d.OUT/'wire_readback.json',dict(cmp_sha256=f.digest(assets/'bw_pir_fighter.cmp'),edges=sum(len(v) for v in parts.values()),parts=list(parts),actual_exported_vertices=True))


def main():
    build=d.read('build.json');check=d.read('validation.json');blend=d.read('blend_check.json');integration=d.read('pythonlancer_check.json')
    assert build['cmp_sha256']==check['cmp_sha256']==blend['cmp_sha256']
    assert f.digest(d.OUT/'bw_pir_fighter.blend')==blend['sha256']
    _,external_changes=d.verify_release_sources()
    installation=d.read('installation.json') if (d.OUT/'installation.json').exists() else None
    assets=Path(installation['source_assets_preserved']) if installation else d.ASSETS
    names=('bw_pir_fighter.cmp','bw_pir_fighter.sur')
    files={name:dict(sha256=f.digest(assets/name),bytes=(assets/name).stat().st_size,data_relative='ships/border_world/bw_pir_fighter/'+name) for name in names}
    assert files[names[0]]['sha256']==check['cmp_sha256']
    installed_fields=dict(installed=False,game_DATA_written=False)
    if installation:
        assert installation['hashes_verified']
        for entry in installation['files'].values():
            p=Path(entry['path'])
            assert f.digest(p)==entry['sha256']==files[p.name]['sha256']
        installed_fields.update(installed=True,game_DATA_written=True,installation='installation.json',installed_files=installation['files'])
    if not (d.OUT/'wire_readback.json').exists() or d.read('wire_readback.json')['cmp_sha256']!=check['cmp_sha256']:
        wire_preview(assets)
    dependencies=[]
    for z in build['damage']:
        for key,hashkey in [('source','sha256'),('sur_source','sur_sha256')]:
            source=Path(z[key]);installed=d.elite.GAME/'DATA/ships/border_world/bw_pir_elite'/source.name
            dependencies.append(dict(source=str(source),installed_path=str(installed),sha256=z[hashkey],
                                     installed_matches=installed.is_file() and f.digest(installed)==z[hashkey]))
    applied=(d.OUT/'source_applied.json').exists()
    d.dump(d.OUT/'release_manifest.json',dict(ship='bw_fighter_pir',model='bw_pir_fighter',files=files,
        shared_damage_dependencies=dependencies,materials=[str(d.MAT),str(d.ENV)],source_integration_applied=applied,
        **installed_fields,game_launched=False,cmp_sha256=build['cmp_sha256'],
        review_sha256=build['review_sha256'],blend_sha256=blend['sha256'],external_native_source_changes=external_changes))
    root=str(d.OUT)
    def link(name):
        p=d.OUT/name
        return '['+str(p)+']('+p.as_posix()+')'
    status='Применена в исходники Pythonlancer; рабочая DATA не изменялась.' if applied else 'Подготовлена и проверена; применение исходников ещё не выполнено.'
    if installation:
        status='Исходники Pythonlancer обновлены. По отдельному запросу пользователя CMP и SUR перенесены в DATA; хеши проверены. Активный shiparch.ini, MAT и разрушения elite не изменялись.'
    deployment=('Отчёт переноса: '+link('installation.json')+'. Временные копии комплекта удалены; исходные CMP/SUR сохранены в Pythonlancer.' if installation else
        'Установка CMP/SUR остаётся за пользователем.')
    rows=[];caps=d.elite.read('damage_geometry_check.json')
    for z in build['damage']:
        fraction=caps[z['zone']].get('retained_fraction_excluding_peeled_sheets')
        rows.append('| '+z['zone']+' | '+z['archetype']+' | '+' / '.join(map(str,z['lod_triangles']))+' | '+(f'{fraction:.1%}' if fraction else 'рваная оболочка сопла')+' |')
    md=f'''# BW pirate fighter B04 — финальная офлайн-сборка

27 ноября 2026. Пользователь принял первый fighter без нижнего яруса и запросил
интеграцию с максимальным переиспользованием разрушений принятого elite.

Галерея: {link('index.html')}
Редактирование HP: {link('bw_pir_fighter_review_open.cmp')}
Анимированный Blender: {link('bw_pir_fighter.blend')}
Исходные CMP/SUR: {link(assets)}
Только этот корабль, сгенерированный INI: {link('shiparch_review.ini')}
Строки разрушения для секции `[Player]` сейва: {link('save_damage.ini')}; 0 — разрушено, 1 — цело.

## Модель и анимация

LOD0 / LOD1 / LOD2: **7584 / 2518 / 356** треугольников; расстояния 0 / 180 / 550 / 10000.
Принятые ближняя геометрия, UV, материалы и нормали сохранены. Новое днище имеет
свою нативную фактуру в дальних LOD; неизменённые области используют уже существующий
общий атлас elite. Верхние крылья и двигатель в дальних LOD переиспользованы.

Крылья втягиваются внутрь на 0.85, без подъёма; отделяемый родитель уносит крыло
и его оборудование. Люк открывается на 70°. Проверены 93 позы против принятого
elite; ошибка движения нулевая. Blender: 61 — полёт, 1/121 — сложено, 201 — трюм.
Нативное окружение/прозрачность стекла в игре отличается от студийного рендера;
его материалы и UV в CMP сохранены.

43 HP прототипа сохранены по владельцам, ориентациям и ограничениям; максимальная
ошибка мировых координат менее 0.000004. Для fighter добавлены HpShield01 и HpCloak01
на низком днище и HpRunningLight08 на верхней поверхности взамен удалённого нижнего
яруса. HpEngine01 остаётся у принятого сопла, HpEngineGlow совпадает с ним.
Точные источники и SHA256: {link('source_manifest.json')}.

## Общие разрушения elite

Новых damage 3DB/SUR и Simple нет. Используются те же существующие три архетипа
elite; совпадение целых деталей и receiving HP проверено. Геометрия, UV, LOD и файлы
заглушек не изменялись. Нижние крылья и второй двигатель отсутствуют у fighter.

| Зона | Существующий Simple | Треугольники LOD0 / 1 / 2 | Остаток |
|---|---|---|---|
{chr(10).join(rows)}

Каждый damage LOD прочитан повторно: замкнутость, winding, материал и размещение
проверены. Повреждённая сборка просмотрена с отсечением обратных граней.
Обломочных group_dmg_* нет. Существующие зависимости и их игровые пути перечислены
в {link('release_manifest.json')}.

## SUR, HUD и материалы

SUR пересчитана: Root и три отделяемые части, 13 настоящих геометрических объёмов
оборудования из native fighter/elite, новый щит HpMount с запасом 6%.
Полётная форма статична в SUR; только Root имеет !fxd. Нижнего яруса в ней нет.
HUD-wire использует выбранные контуры, принадлежит отделяемым частям и остаётся
в полётной позе. Его вид получен из фактически экспортированных данных.

Библиотеки — только существующие `ships/border_world/bw_pir_ships.mat` и
`fx/envmapbasic.mat`. **Новых MAT нет, общий MAT не изменялся.**
Внутренние CMP/VMS/wire-идентификаторы имеют новую соль; семантические имена
сохранены. Карта ресурсов: {link('build.json')}.

## Интеграция и установка

{status}
Меняются только класс PirateDagger (выбор отдельного шаблона), шаблон
bw_pir_fighter.ini и исходные CMP/SUR. Баланс, классы оружия, 152 остальных корабля
и все Simple-определения неизменны. Проверочная генерация изолирована через DataFolder.
В исходники не добавлялся автоматический установщик. {deployment}
Пользователь запускает обычную генерацию Pythonlancer для конфигурации. Отдельные damage-файлы
уже принадлежат принятому elite и повторного экспорта не требуют.

Патч: {link('pythonlancer.patch')}
Проверка конфигурации: {link('pythonlancer_check.json')}
Экспорт: {link('validation.json')}; SUR: {link('sur_check.json')};
Blender открыт повторно: {link('blend_check.json')}. Игра не запускалась.
'''
    (d.OUT/'README.md').write_text(md,encoding='utf8')
    photos=[('flight_front','Полёт'),('flight_rear','Корма'),('flight_bottom','Днище'),('folded_front','Крылья убраны'),
        ('cargo_open','Трюм'),('lod1_front','LOD1'),('lod1_bottom','LOD1 снизу'),('lod2_front','LOD2'),('lod2_bottom','LOD2 снизу'),
        ('damage_lod0_rear','Общие разрушения elite'),('damage_bottom','Повреждённое днище'),('damage_close','Рваные края'),
        ('damage_lod1_rear','Разрушения LOD1'),('damage_lod2_rear','Разрушения LOD2'),('wire','HUD-wire')]
    cards=''.join('<figure><a href="'+(d.OUT/'review'/f'{name}.png').as_uri()+'"><img loading="lazy" src="'+(d.OUT/'review'/f'{name}.png').as_uri()+'"></a><figcaption>'+label+'</figcaption></figure>' for name,label in photos)
    for name,_ in photos:assert (d.OUT/'review'/f'{name}.png').is_file()
    links=' · '.join('<a href="'+(d.OUT/name).as_uri()+'">'+html.escape(label)+'</a>' for name,label in [
        ('bw_pir_fighter_review_open.cmp','Review CMP'),('bw_pir_fighter.blend','Blender'),(assets,'CMP + SUR'),('shiparch_review.ini','Конфигурация'),('save_damage.ini','Строки для сейва'),('README.md','Документация')])
    (d.OUT/'index.html').write_text('<!doctype html><meta charset="utf-8"><title>BW fighter B04</title><style>body{font:16px system-ui;background:#151b22;color:#e1e9ef;margin:28px}a{color:#9cdbff}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:18px}figure{margin:0}img{width:100%}figcaption{padding:8px}code{overflow-wrap:anywhere}</style><h1>BW pirate fighter B04</h1><p>7584 / 2518 / 356 треугольников · три общих разрушения elite · одна пара крыльев · один двигатель</p><p>'+links+'</p><p><code>'+html.escape(root)+'</code></p><p>'+status+'</p><main>'+cards+'</main>',encoding='utf8')
    print('HANDOFF READY; source applied:',applied,'; shared damage installed:',all(x['installed_matches'] for x in dependencies),flush=True)


if __name__=='__main__':main()
