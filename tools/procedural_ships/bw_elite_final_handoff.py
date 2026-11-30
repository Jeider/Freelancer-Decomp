"""Evidence-bound offline release index and user-controlled installation map."""
import json,struct,html
import numpy as np
import bw_elite_final as d
f=d.f


def wire_preview(asset_root,model_name='bw_pir_elite'):
    from PIL import Image,ImageDraw,ImageFont
    bitmap=Image.new('RGB',(1500,650),'#141c25');draw=ImageDraw.Draw(bitmap);font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',22)
    _,ns=d.tree(asset_root/(model_name+'.cmp'));tr=d.runtime(ns)
    libs={f.mesh.crc(p.split('/')[-2]):f.audit.decode(n.blob)[0] for p,n in f.mesh.walk(ns) if p.lower().endswith('/vmeshdata')}
    parts={}
    for file,name in f.component_map(ns).items():
        raw=f.mesh.child(f.mesh.child(f.mesh.child(ns[0],file),'VMeshWire'),'VWireData').blob
        _,crc,start,nv,ni,total=struct.unpack_from('<II4H',raw);ids=np.frombuffer(raw,'<u2',offset=16)
        if not ni:continue
        p=libs[crc][ids+start,:3].reshape(-1,2,3);r,t=tr[name.lower()];parts[name]=p@r.T+t
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1500" height="650" viewBox="0 0 1500 650"><rect width="1500" height="650" fill="#141c25"/>']
    for i,(axis,title) in enumerate(zip(((0,2),(2,1),(0,1)),('TOP','SIDE','REAR'))):
        projected={k:v[:,:,axis].copy() for k,v in parts.items()}
        if title=='TOP':
            for q in projected.values():q[:,:,1]*=-1
        p=np.concatenate(list(projected.values())).reshape(-1,2);center=(p.min(0)+p.max(0))/2;span=np.ptp(p,axis=0);scale=min(450/span[0],550/span[1])
        svg.append(f'<text x="{i*500+250}" y="35" text-anchor="middle" fill="#dbe9f4" font-family="sans-serif" font-size="22">{title}</text>')
        draw.text((i*500+250,25),title,fill='#dbe9f4',font=font,anchor='mm')
        for name,lines in projected.items():
            q=(lines-center)*[scale,-scale]+[i*500+250,345];colour='#a7dcfa' if name=='Root' else '#f6ce68'
            for a,b in q:
                svg.append(f'<path d="M {a[0]:.2f},{a[1]:.2f} L {b[0]:.2f},{b[1]:.2f}" stroke="{colour}" stroke-width="1.4" fill="none"/>')
                draw.line([tuple(a),tuple(b)],fill=colour,width=2)
    svg.append('</svg>');(d.OUT/'review/wire.svg').write_text(''.join(svg),encoding='utf8')
    bitmap.save(d.OUT/'review/wire.png')
    d.dump(d.OUT/'wire_readback.json',dict(cmp_sha256=f.digest(asset_root/(model_name+'.cmp')),edges=sum(len(v) for v in parts.values()),parts=list(parts),actual_exported_vertices=True))


def main():
    build=d.read('build.json');check=d.read('validation.json');blend=d.read('blend_check.json');py=d.read('pythonlancer_check.json');caps=d.read('damage_geometry_check.json')
    assert build['cmp_sha256']==check['cmp_sha256']==blend['cmp_sha256']
    assert f.digest(d.OUT/'bw_pir_elite.blend')==blend['sha256']
    asset_root=d.ASSETS if (d.ASSETS/'bw_pir_elite.cmp').is_file() else d.GAME/'Assets/Pythonlancer/assets/ships/border_world/bw_pir_elite'
    assert f.digest(asset_root/'bw_pir_elite.cmp')==build['cmp_sha256']
    assert not list(asset_root.glob('*.mat')), 'Per-ship MAT files are prohibited'
    wire_preview(asset_root);files={p.name:dict(sha256=f.digest(p),bytes=p.stat().st_size,data_relative='ships/border_world/bw_pir_elite/'+p.name) for p in sorted(asset_root.iterdir()) if p.suffix.lower() in ('.cmp','.sur','.3db')}
    assert len(files)==14
    installation=d.read('installation.json') if (d.OUT/'installation.json').exists() else None
    exhaust=d.read('exhaust_alignment/manifest.json') if (d.OUT/'exhaust_alignment/manifest.json').exists() else None
    installed_files=dict(installation['files']) if installation else {}
    if exhaust and exhaust.get('installed'):
        installed_files['ships/border_world/bw_pir_elite/bw_pir_elite.cmp']=dict(sha256=exhaust['files']['bw_pir_elite.cmp']['sha256'])
    installed=bool(installation and installation['hashes_verified'] and all((d.GAME/'DATA'/v['data_relative']).is_file() and f.digest(d.GAME/'DATA'/v['data_relative'])==v['sha256']==installed_files[v['data_relative']]['sha256'] for v in files.values()))
    applied=(d.OUT/'source_applied.json').exists()
    external=[dict(path=str(d.MAT),sha256=f.digest(d.MAT)),dict(path=str(d.ENV),sha256=f.digest(d.ENV))]
    d.dump(d.OUT/'release_manifest.json',dict(ship='bw_elite_pir',model='bw_pir_elite',accepted_source='B04 UV16',files=files,existing_external_materials=external,source_integration_applied=applied,live_DATA_written=installed,installed=installed,game_launched=False,cmp_sha256=build['cmp_sha256'],review_cmp_sha256=build['review_sha256'],blend_sha256=blend['sha256']))
    rows=[]
    for z in build['damage']:
        frac=caps[z['zone']].get('retained_fraction_excluding_peeled_sheets')
        rows.append('| '+z['zone']+' | '+ ' / '.join(map(str,z['lod_triangles']))+' | '+(f'{frac:.1%}' if frac else 'разорванная оболочка сопла')+' |')
    status='Применена в исходники Pythonlancer; игровые DATA не изменялись.' if applied else 'Подготовлена и проверена в staging; применение исходников ожидается.'
    root=d.OUT.as_posix();assets=(d.GAME/'DATA/ships/border_world/bw_pir_elite' if installed else asset_root).as_posix()
    md=f'''# BW pirate elite B04 — финальная офлайн-сборка

27 ноября 2026. Пользователь принял UV/16 и запросил интеграцию, разрушаемость и LOD.

Основной результат: [галерея]({root}/index.html), [CMP для редактирования HP]({root}/bw_pir_elite_review_open.cmp),
[анимированный Blender]({root}/bw_pir_elite.blend), [игровые файлы]({assets}/).
Полный каталог: `{root}`.

## Модель и анимация

- LOD0 / LOD1 / LOD2: **10728 / 3510 / 370** треугольников. Дистанции: 0 / 180 / 550 / 10000.
- Принятые LOD0, нормали и UV сохранены; все **57 пользовательских HP** сохранены по владельцам, положениям, ориентациям и ограничениям.
- Верхние крылья втягиваются на 0.85 без подъёма; нижние поднимаются на 90°. Движущиеся части теперь дочерние для соответствующих отделяемых крыльев.
- Возвращены родные Rev и `Sc_open baydoor`: две створки открываются на 70°. Внутри остаётся принятая `pir_bw_panel_256D`.
- В Blender кадр 61 — полёт, 1/121 — сложено, 201 — открытый трюм. Файл сохранён и повторно открыт; ошибки матриц меньше 0.000002.
- 60 проекций на GPU OptiX RTX 5080 образуют отдельный LOD-атлас 2048² / DXT1 / 12 mip. Нос, стойка и нижний блок фотографируются отдельно. Кабина на LOD1 сохраняет родные UV.

## Разрушения и столкновения

Шесть независимых групп: четыре крыла и два двигателя. Повреждения построены из текущих целых деталей: обугленная оболочка, неровные срезы, открытая толщина обшивки и прикреплённые загнутые полосы.
Отдельные модели только на уцелевшей стороне (`dmg_hp` / `dmg_obj`); обломочных `group_dmg_*` нет. 3DB используют существующий общий MAT, без встроенных копий текстур.

| Деталь | Треугольники LOD0 / 1 / 2 | Сохранившаяся площадь без добавленных полос |
|---|---|---|
'''+ '\n'.join(rows)+f'''

SUR хранит 7 семантических частей, реальную геометрию 15 креплений оборудования и оболочку щита `HpMount`. Корпус считается в полётной позе; только Root имеет `!fxd`. Координаты дочерних SUR переведены в их локальные системы, оборудование крыльев принадлежит отделяемым родителям.
HUD-wire содержит специально выбранные контуры корпуса, носа, стойки, крыльев и сопел. Он статичен в полётном положении и принадлежит тем же отделяемым узлам.

## Материалы и исходники

Существующие библиотеки: `ships/border_world/bw_pir_ships.mat` и `fx/envmapbasic.mat` — читаются, не перезаписываются.
Все материалы, включая палитру и LOD-атлас, находятся в общем `bw_pir_ships.mat`. Отдельные MAT для корабля запрещены: их нельзя создавать, включать в комплект или добавлять в шаблон.
Все экспортные `.3db` / `.vms` / ресурсы wire получают свежую соль; семантические имена частей, HP и общие материалы остаются стабильны. Соответствия — [build.json]({root}/build.json).

Интеграция: {status}
Меняется только `PirateStiletto` и его отдельный шаблон `bw_pir_elite.ini`; 152 остальных корабля, баланс, классы пушек и оборудования неизменны.
Источник ассетов: `D:/Games/FL_MOD/Assets/Pythonlancer/assets/ships/border_world/bw_pir_elite/`.
Синхронизация с DATA автоматически не запускается. Установку выполняет пользователь.

## Карта установки пользователем

Файлы из `{assets}` соответствуют `DATA/ships/border_world/bw_pir_elite/`; точные пути и SHA256 перечислены в [release_manifest.json]({root}/release_manifest.json).
Конфигурация только этого корабля и шести damage Simple: [shiparch_review.ini]({root}/shiparch_review.ini).
Полный staged shiparch — исключительно проверка генератора; он не заменяет активный INI автоматически.
В редакторе CMP нужно подключить только существующие BW/envmap MAT.

## Источники и проверки

Принятый review CMP: SHA256 `{d.read('source_manifest.json')['files']['user_review.cmp']['sha256']}`.
Результат CMP: SHA256 `{build['cmp_sha256']}`.
Исходники закреплены в source; путь/хэши исходного BW CMP, SUR, родных повреждений и MAT — [source_manifest.json]({root}/source_manifest.json).

[validation.json]({root}/validation.json) — реальные экспортные данные, индексы/CRC/материалы, неизменность near-model и HP.
[rig_check.json]({root}/rig_check.json) — 130 положений, сохранение траекторий после перепривязки.
[sur_check.json]({root}/sur_check.json) — покрытие деталей, оборудование и щит.
[damage_export_check.json]({root}/damage_export_check.json) — замкнутость всех 18 экспортированных damage LOD и размещение по Dp.
[blend_check.json]({root}/blend_check.json) — повторное открытие, матрицы и явное отсечение обратных граней в проверочных рендерах Cycles.
[pythonlancer_check.json]({root}/pythonlancer_check.json) — генерация в изолированный каталог, отсутствие изменений остальных кораблей.
[source_readback.json]({root}/source_readback.json) — повторная генерация из применённых исходников, проверка 16 файлов и неизменности игровых DATA.

Это офлайн-проверки. Freelancer/FLServer не запускались; игровой результат пользователь проверяет после своей установки.

## Воспроизведение

Скрипты: `{d.ROOT.as_posix()}/tools/procedural_ships/bw_elite_final*.py`.
Последовательность: final → Blender `--audit --lods --damage --damage-lods` → build `--atlas-png` → lod_dds → пользователь размещает изменённый атлас в общем MAT → build `--verify-shared-atlas` → build → sur → check → Blender review → Pythonlancer prepare/baseline/staged/check → handoff.
Blender запускается только через `tools/blender_workspace.py --topic ship_design --script ...`.
Перед повторной сборкой проверить новые ручные правки в `bw_pir_elite_review_open.cmp`; не перезаписывать отредактированные HP старой копией.
'''
    (d.OUT/'README.md').write_text(md,encoding='utf8')
    views=[('flight_front','Полёт — LOD0'),('flight_rear','Сзади — LOD0'),('flight_bottom','Днище'),('flight_side','Профиль'),('folded_front','Крылья сложены'),('folded_rear','Сложено сзади'),('cargo_open','Трюм открыт'),('lod1_front','LOD1 — 3510'),('lod1_rear','LOD1 сзади'),('lod2_front','LOD2 — 370'),('lod2_rear','LOD2 сзади'),('damage_lod0_rear','Все повреждения — LOD0'),('damage_upper','Верхние повреждения'),('damage_lower','Нижние повреждения'),('damage_lod0_bottom','Повреждения снизу'),('damage_lod1_rear','Повреждения — LOD1'),('damage_lod2_rear','Повреждения — LOD2'),('caps_only','Шесть уцелевших повреждённых деталей'),('wire','HUD-wire: экспортированные линии')]
    links=''.join(f'<p><a href="{(d.OUT/n).as_uri()}">{html.escape((d.OUT/n).as_posix())}</a></p>' for n in ('README.md','bw_pir_elite_review_open.cmp','bw_pir_elite.blend','assets','shiparch_review.ini','pythonlancer.patch','validation.json','release_manifest.json'))
    cards=''.join(f'<figure><a href="review/{n}.{ext}"><img loading="lazy" src="review/{n}.{ext}"></a><figcaption>{title}</figcaption></figure>' for n,title in views for ext in [('svg' if n=='wire' else 'png')])
    page='''<!doctype html><html lang="ru"><meta charset="utf-8"><title>BW pirate elite B04 — сборка</title><style>body{background:#171e26;color:#dce6ef;font:16px system-ui;max-width:1500px;margin:25px auto;padding:20px}a{color:#8ec9f2;overflow-wrap:anywhere}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(480px,1fr));gap:16px}figure{margin:0;background:#25303b;border-radius:8px;overflow:hidden}img{width:100%;display:block}figcaption{padding:12px}p{line-height:1.5}</style><h1>BW pirate elite B04 — финальная офлайн-сборка</h1><p>Принятая UV/16. 10728 / 3510 / 370 треугольников · 57 HP · 6 повреждений × 3 LOD · SUR и HUD-wire.</p><p>Верхние крылья втягиваются, нижние поднимаются на 90°, трюм открывается. Сборка подготовлена для установки пользователем.</p>'''+links+'<main>'+cards+'</main></html>'
    (d.OUT/'index.html').write_text(page,encoding='utf8')
    if installed:
        from bw_elite_final_install import update_documents
        update_documents(installation)
    if exhaust and exhaust.get('installed'):
        note='\n## Последняя правка: выхлоп и collision groups\n\nHpEngine01/02 стоят по центрам решёток с минимальным зазором 0,005; HpEngineGlow находится между ними. Изменены только три Position и экспортные приватные идентификаторы; остальные 54 HP, геометрия, UV, LOD, wire и анимации сохранены. CMP обновлён в DATA и источнике Pythonlancer; review_open и Blender согласованы. INI и общий MAT не менялись при этой правке.\n\nДампы: ['+root+'/collision_groups/index.html]('+root+'/collision_groups/index.html).\nОтчёт: ['+root+'/exhaust_alignment/manifest.json]('+root+'/exhaust_alignment/manifest.json).\n\nТекущий комплект содержит 14 CMP/SUR/3DB, без отдельных MAT. В шаблоне Pythonlancer удалены обе лишние material_library; изменение INI выпускает обычный билд пользователя. Общий MAT и текстура проверены после переноса пользователем.\n'
        path=d.OUT/'README.md';path.write_text(path.read_text(encoding='utf8')+note,encoding='utf8')
        path=d.OUT/'index.html';path.write_text(path.read_text(encoding='utf8').replace('<main>','<p><a href="'+(d.OUT/'collision_groups/index.html').as_uri()+'">Collision groups: отдельные детали, разрушения и SUR</a></p><p>Точки выхлопа исправлены в DATA и источнике. Используется только общий BW MAT; отдельные MAT исключены.</p><main>'),encoding='utf8')
    print('HANDOFF',d.OUT/'index.html','source_applied',applied,flush=True)


if __name__=='__main__':main()
