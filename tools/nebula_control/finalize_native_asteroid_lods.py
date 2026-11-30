"""Finish the offline review package and stage a narrowly scoped solararch edit.

No installation. Native switches use the 12-view silhouette measurements;
existing INI far cutoffs remain unchanged, even if some tiny LODs fall beyond them.
"""
import difflib
import html
import json
from pathlib import Path
import re
import struct as S
import native_asteroid_lods as a
from check_native_asteroid_lods import load_levels

def main():
    manifest=json.loads((a.OUT/'manifest.json').read_text());checks=json.loads((a.OUT/'checks.json').read_text())
    current,_=a.inventory()
    assert set(current)==set(manifest['models']), 'Model registry changed'
    (a.OUT/'inventory.json').write_text(json.dumps(current,indent=2),encoding='utf-8')
    stage=a.data_folder();cfg={};changes=[];stats={};preferred=[180,100,55,30,13,6]
    for rel,r in manifest['models'].items():
        assert current[rel]['sha256']==r['source_sha256']
        r['config_entries']=current[rel].get('config_entries',[])
        c=checks['models'][rel];path=Path(r['path'])
        assert a.digest(path.read_bytes())==r['sha256']==c['sha256']
        assert a.digest(Path(r['source']).read_bytes())==r['source_sha256']
        for p,h in c['material_hashes'].items():assert a.digest(Path(p).read_bytes())==h
        distances=[0.];projection=[]
        for level,row in enumerate(c['contours'][1:],1):
            error=row['worst_px_at_68px_radius']
            # One pixel contour target, conservatively measured at 160px tile
            # resolution. Do not pull an ugly minimum mesh close to use every LOD.
            pixels=min(preferred[r['candidate_levels'][level]-1],68/max(error,1.e-8))
            distance=round(max(r['radius']*935.307/pixels,distances[-1]*1.08),2)
            distances.append(distance);projection.append(dict(level=level,radius_px=pixels,distance=distance,
                contour_error_px=error*pixels/68))
        distances.append(r['switch2'][-1]);r['switch2']=distances;r['projection_reference']=dict(height=1080,vertical_fov=60,switches=projection)
        header,roots,parts=load_levels(path)
        vertex_counts=[0]*len(r['levels'])
        for p,n in a.walk(roots):
            if p.lower().endswith('/vmeshref'):
                level=int(re.search(r'/Level(\d+)/',p,re.I)[1])
                vertex_counts[level]+=S.unpack_from('<H',n.blob,10)[0]
        r['vertices']=vertex_counts
        assert all(b<a for a,b in zip(vertex_counts,vertex_counts[1:])), 'A later LOD increases vertices: '+rel
        prior_geometry={p:n.blob for p,n in a.walk(roots) if n.blob is not None and not p.lower().endswith('/switch2')}
        for p,n in a.walk(roots):
            if p.lower().endswith('/switch2'):n.blob=S.pack('<'+'f'*len(distances),*distances)
        blob=a.write_tree(header,roots);stage.sync_data_file(rel,blob)
        actual={p:n.blob for p,n in a.walk(a.read_tree(path.read_bytes())[1]) if n.blob is not None and not p.lower().endswith('/switch2')}
        assert prior_geometry==actual
        r.setdefault('gpu_geometry_sha256',r['sha256']);r['sha256']=a.digest(blob)
        c.setdefault('gpu_geometry_file_sha256',c['sha256']);c['sha256']=r['sha256'];c['only_switch2_changed_after_render']=True
        for entry in r['config_entries']:
            if entry['kind']!='solar' or not entry['ranges']:continue
            source=entry['file'];name=entry['nickname'];old=[float(v.strip()) for v in entry['ranges'][0].split(',')]
            assert len(old)==2 and old[0]==0, (name,old)
            cutoff=old[-1]
            # ApplyArchLodRanges scales INI boundaries by 0.700208. Keep the
            # terminal INI value exact; zero-width late levels are intentional.
            values=[0.]+[min(cutoff,round(d/.700208,2)) for d in distances[1:-1]]+[cutoff]
            assert len(values)<=8 and values==sorted(values)
            new=', '.join(format(x,'.8g') for x in values)
            if source not in cfg:cfg[source]=(a.GAME/'DATA'/source).read_bytes()
            text=cfg[source].decode('cp1251');found=False
            for kind,v,m in a.sections(text):
                if kind!='solar' or v.get('nickname',[''])[0]!=name:continue
                assert v.get('lodranges')==entry['ranges'], 'LOD config changed during generation: '+name
                assert v.get('da_archetype',[''])[0].replace('\\','/').lower()==rel
                body=m[0]
                rewritten,n=re.subn(r'(?im)^(LODranges\s*=\s*)[^\r\n;]+',lambda m:m[1]+new,body)
                assert n==1
                if 'minspeclod' not in v:
                    rewritten=re.sub(r'(?im)^(LODranges[^\r\n]*)(\r?\n)',lambda m:m[1]+m[2]+'MinSpecLOD = 0'+m[2],rewritten,count=1)
                text=text[:m.start()]+rewritten+text[m.end():];found=True;break
            assert found,name
            cfg[source]=text.encode('cp1251')
            changes.append(dict(file=source,nickname=name,model=rel,old=entry['ranges'][0],new=new,
                original_far_cutoff_retained=True,active_levels=sum(values[i+1]>values[i] for i in range(len(values)-1))))
        stats[rel]=dict(levels=r['levels'],vertices=vertex_counts,parts=len(r['parts']),internal_candidates=sum(len(p['audit']['nested_bounds_candidates']) for p in r['parts']))
    config_manifest={}
    for rel,content in cfg.items():
        source=a.GAME/'DATA'/rel;before=source.read_bytes();stage.sync_data_file(rel,content)
        diff=''.join(difflib.unified_diff(before.decode('cp1251').replace('\r\n','\n').splitlines(True),content.decode('cp1251').replace('\r\n','\n').splitlines(True),fromfile=str(source),tofile=str(stage.data_path(rel))))
        (a.OUT/(Path(rel).name+'.patch')).write_bytes(diff.encode('utf-8'))
        # Everything except the deliberate LOD keys remains byte-equivalent.
        def strip_lod(b):return re.sub(rb'(?im)^(?:LODranges|MinSpecLOD)\s*=.*\r?\n',b'',b)
        assert strip_lod(before)==strip_lod(content)
        config_manifest[rel]=dict(source=str(source),source_sha256=a.digest(before),path=str(stage.data_path(rel)),sha256=a.digest(content))
    manifest['configs']=config_manifest;manifest['configuration_changes']=changes
    manifest['source_tools']={str(p.relative_to(a.ROOT)):a.digest(p.read_bytes()) for p in Path(__file__).parent.glob('*native_asteroid*') if p.is_file()}
    manifest['runtime_scope']={
        'solar_and_server_models':'Native per-part MultiLevel plus staged solararch LODranges. No shipping binary changes required.',
        'legacy_local_dynamic':'CliDynamicAsteroidLoad copies LOD0 once. New file levels are prepared but this legacy CPU draw path needs separate runtime integration.',
        'procedural_decorations':'Existing embedded OM15 3-tier proxy and its shader remain unchanged. Native Level0 fingerprint is preserved.',
        'pythonlancer':'Templates place named archetypes; this package updates their shared model resources, not asteroid placement/density.',
        'far_cutoff':'Retained exactly. Some minimum tiers intentionally lie beyond the current cutoff; their assets are available without forcing poor silhouettes closer.'}
    manifest['installed']=False
    manifest['simplifier']={
        'compiled_sources_sha256':(a.OUT/'tool_cache/source.sha256').read_text(),
        'dll_sha256':a.digest((a.OUT/'tool_cache/asteroid_simplify.dll').read_bytes()),
        'vendor_revision':(a.ROOT/'tools/vendor/meshoptimizer/REVISION.txt').read_text()}
    (a.OUT/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    (a.OUT/'checks.json').write_text(json.dumps(checks,indent=2),encoding='utf-8')
    rows=['Native asteroid LOD package — 26 November 2026','',
        'OFFLINE / NOT INSTALLED. The user starts the game. Package DATA was written only through Pythonlancer DataFolder.',
        f'Models: {len(stats)}; solar archetype range edits: {len(changes)}.',
        'LOD0 geometry, both UV channels, native normals, material references, hardpoints, Cons and semantic fracture owners are preserved.',
        'New export salt per model; VMesh/private part names, VMeshRef and wire CRC references are updated together.',
        'Natural tile textures: intermediate LODs keep source corners and UV islands; very distant stone/ice proxies transfer a local source texture projection.',
        f'Debris atlas patches remain under strict UV checks. {sum(len(r["levels"])==1 for r in stats.values())} models cannot be reduced safely in this pass; no fake duplicate LODs were added.',
        'Hidden ice Root material is Type=none: its 12 triangles are retained at every LOD, and excluded only from preview drawing.',
        'Internal geometry: component/duplicate/nested-bounds audit is in manifest.json. Stone super Root has an isolated 1-triangle component, ast05_lod1 a 6-triangle component, both inside the main bounds. Seven faces are under 0.1% of 7255. They remain in this pass: bounding-box containment alone does not prove invisibility after fracture. No source faces were deleted.',
        'No new fracture pattern, UV repair, SUR/physics/damage/loot changes, fog changes, density changes or shader/binary installation.',
        '', 'Validation:',
        'All files reopened; every VMeshRef resolves including cumulative-end partial source ranges; exact native LOD0 and gameplay/material leaves checked.',
        'All levels retain connected components and do not increase open/wrong-wound boundaries; valid native index/vertex limits and finite attributes.',
        'Twelve GPU-rendered directions per model; individual piece removals and multiple removals for OM15 and ice. Rendered diffuse texture, colour and normals, not the complete game bump/environment/fog shaders.',
        'GPU fixture uses actual vertex buffers with identical materials and 256 objects. Timings exclude preparation; draw counts remain unchanged. This is not an in-game FPS prediction or a diagnosis of KU_TGK.',
        'Switch distances use conservative 1px silhouette bounds at 1080p/60deg vertical FOV. A fixed 160px review tile limits precision; final tuning can use the game view.',
        'Solar INI far cutoffs are preserved, including the engine 0.700208 factor. The most aggressive far meshes are not forced into an earlier visible interval.',
        '', 'Runtime boundaries:',*manifest['runtime_scope'].values(),'',
        'Review: '+str(a.OUT/'review/index.html'),
        'Package: '+str(a.OUT/'package/DATA'),
        'Manifest: '+str(a.OUT/'manifest.json'),
        'Checks: '+str(a.OUT/'checks.json'),'', 'Models (triangles; native referenced vertex counts):']
    for rel,r in stats.items():rows.append(rel+' : triangles '+' -> '.join(map(str,r['levels']))+'; vertices '+' -> '.join(map(str,r['vertices'])))
    rows+=['','GPU medians (ms), 256 identical objects, near -> final:']
    for rel,c in checks['models'].items():
        if c.get('gpu_ms'):rows.append(rel+' : '+str(c['gpu_ms']['0']['median'])+' -> '+str(c['gpu_ms'][str(len(c['gpu_ms'])-1)]['median']))
    (a.OUT/'README.txt').write_text('\n'.join(rows)+'\n',encoding='utf-8')
    # Refresh the review index after measuring the actual exported vertex counts.
    cards=[]
    for rel,r in manifest['models'].items():
        render=Path(checks['models'][rel]['render']);strip=render.stem+'_strip.png'
        cards.append(f'<section><h2>{html.escape(rel)}</h2><p>Вершины: {" → ".join(map(str,r["vertices"]))}<br>Треугольники: {" → ".join(map(str,r["levels"]))}</p><a href="{render.name}"><img loading="lazy" src="{strip}"></a></section>')
    (a.OUT/'review/index.html').write_text('<!doctype html><meta charset="utf-8"><title>LOD астероидов</title><style>body{background:#111a23;color:#dce7ef;font:16px sans-serif;margin:24px}section{padding:12px;border-bottom:1px solid #456}h2{font-size:16px}img{max-width:100%}a{color:#9cf}</style><h1>LOD астероидов — офлайн-пакет</h1><p>В игру не установлен. Все уровни показаны в одинаковом масштабе для сравнения; последние предназначены для маленьких дальних объектов. Нажмите на ряд, чтобы открыть 12 ракурсов.</p><p>Ближние модели сохранены. Проверка использует родные диффузные текстуры и нормали, без игровых эффектов тумана, рельефа и отражений. Дальности учитывают ошибку силуэта и исходный предел показа.</p>'+''.join(cards),encoding='utf-8')
    example=manifest['models']['solar/asteroids_mod/om15/om15_ast_super.cmp']
    ordinary=manifest['models']['solar/asteroids_mod/om15/ast_o15_nrml_a.3db']
    russian=[
        'LOD астероидов. 26 ноября 2026. Офлайн-пакет, в игру не установлен.',
        f'Проверено {len(stats)} моделей, новые LOD получены для {sum(len(r["levels"])>1 for r in stats.values())}. Подготовлены границы для {len(changes)} Solar-архетипов.',
        'Основные каменные super, вершины: '+' → '.join(map(str,example['vertices'])),
        'Основные каменные super, треугольники: '+' → '.join(map(str,example['levels'])),
        'Пример обычного камня OM15, вершины: '+' → '.join(map(str,ordinary['vertices'])),
        'Каждый следующий экспортированный LOD имеет меньше вершин. Разрушаемые части остаются отдельными.',
        'У последних LOD камней текстура переносится непрерывными проекциями по направлениям, чтобы не размножать вершины отдельным UV-швом на каждом треугольнике.',
        'LOD0, материалы, имена частей, крепления, SUR, физика и параметры разрушения сохранены. Новые разрезы льда и исправление старых UV в этот проход не входят.',
        'Три модели обломков оставлены без упрощения: строгая проверка UV/отдельных деталей отвергла кандидаты. Пустых дублирующих LOD нет.',
        'Внутри каменного super обнаружены компоненты на 1 и 6 треугольников. Это менее 0,1% модели; они пока сохранены, поскольку одних границ вложенности недостаточно для доказательства невидимости после разрушения.',
        'Все файлы повторно прочитаны; проверены исходные вершины, ссылки, границы, компоненты, материалы и 12 GPU-ракурсов. Для OM15 и льда отрендерены поочерёдное и групповое удаление частей.',
        'Минимальные LOD не принудительно приближены: при текущей максимальной дальности часть наиболее грубых уровней может не включаться. Максимальная дальность из исходного INI сохранена.',
        'Это пакет моделей и конфигурации Solar. Старый отдельный рендер локальных динамических камней копирует только LOD0; его подключение к новой цепочке — отдельная доработка. Встроенные три LOD клиентских декораций OM15 также пока прежние.',
        'GPU-стенд использует 256 объектов и одинаковые материалы. Обычный камень стал дешевле; super в этом тесте ограничен неизменным числом отдельных отрисовок. Экономия вершин есть, прирост игрового FPS этим тестом не обещается.',
        'Установка — следующий шаг после просмотра по исходному плану. DATA записана через Pythonlancer DataFolder, живые файлы игры не менялись.',
        '', 'Галерея: '+str(a.OUT/'review/index.html'), 'Пакет: '+str(a.OUT/'package/DATA'),
        'Подробные числа и проверки: '+str(a.OUT/'manifest.json'), str(a.OUT/'checks.json'),
        'Воспроизведение: native_asteroid_lods.py → check_native_asteroid_lods.py → finalize_native_asteroid_lods.py (tools/nebula_control).']
    (a.OUT/'README_RU.txt').write_text('\n'.join(russian)+'\n',encoding='utf-8')
    print('FINALIZED',len(stats),'models',len(changes),'solar archetypes; NOT INSTALLED')

if __name__=='__main__':main()
