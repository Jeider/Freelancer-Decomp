"""Whitelist design results: generated ship art, ship Blends, Hassler; all experience.

Only updates selection and indexes. Deletion requires a separately reviewed
design_archive compact plan and never touches original working directories.
"""
import collections
import json
from pathlib import Path

from design_archive import Archive, atomic_json, digest


def main():
    a=Archive(); root=a.root; store=a.store
    latest,current=a.latest()
    prompt=json.loads((root/'docs/ru/ship_design/prompt_archive/manifest.json').read_text('utf8'))
    generated=set()
    for item in prompt['assets'].values():
        sources=[p.lower().replace('\\','/') for p in item.get('original_paths',[])]
        if any('/generated_images/' in p or ('/concepts/' in p and '/references/' not in p) for p in sources):
            generated.add(item['archived_path'])

    def original_art(rel):
        p=rel.casefold()
        if Path(p).suffix not in ('.png','.jpg','.jpeg','.webp'): return False
        if '/references/' in p or '/reference/' in p: return False
        if '/concepts/' in p: return True
        if p.startswith('out/ship_design/prompt_archive/assets/'): return rel in generated
        return p.startswith('out/ship_design/prompt_archive/')

    art=collections.defaultdict(dict)
    for mf in a.active_snapshots():
        for rel,r in json.loads(mf.read_text('utf8'))['files'].items():
            if original_art(rel): art[r['sha256']][rel]=r
    for path in a.walk(root/'out/ship_design'):
        rel=path.relative_to(root).as_posix()
        if original_art(rel):
            sha=digest(path); art[sha][rel]=dict(sha256=sha,bytes=path.stat().st_size)
    index=[]
    for sha,paths in sorted(art.items()):
        order=sorted(paths,key=lambda p:(current.get(p,{}).get('sha256')!=sha,'/concepts/' not in p,len(p),p))
        rel=order[0]
        index.append(dict(path=rel,sha256=sha,bytes=paths[rel]['bytes'],aliases=order,
                          historical=current.get(rel,{}).get('sha256')!=sha))
    packed=json.loads((store/'packed_ship_sources.json').read_text('utf8'))
    models=json.loads((store/'retained_models.json').read_text('utf8'))
    expected={m['editable_scene']['path'] for m in models['models']}
    expected.update(s['path'] for m in models['models'] for s in m.get('auxiliary_scenes',[]))
    assert {s['source'] for s in packed['scenes']}==expected, 'Pack all registered ship sources first'
    for scene in packed['scenes']:
        assert digest(root/scene['path'])==scene['sha256'], scene['path']
        assert digest(root/scene['source'])==scene['source_sha256'], 'Review changed source: '+scene['source']
        assert scene['external_image_dependencies']==0
    hassler=json.loads((store/'hassler_minimal_source.json').read_text('utf8'))
    assert digest(root/hassler['path'])==hassler['sha256']
    blends=[s['path'] for s in packed['scenes']]+[hassler['path']]
    art_paths=sorted({r['path'] for r in index})
    notes=['*.md','*README.txt','*lessons.txt','*PLAN.txt']
    recipes=['docs/ru/ship_design/prompt_archive/*.json','out/ship_design/*/concepts/*.json',
             'out/ship_design/prompt_archive/*.json']
    metadata=['assets/design/archive_config.json','assets/design/retained_models.json',
              'assets/design/packed_ship_sources.json','assets/design/hassler_minimal_source.json']
    config=a.config
    config.update(schema=5,policy_mode='whitelist',discover_editable_out_topics=False,
        source_whitelist=sorted(set(blends+art_paths+notes+recipes+metadata)),
        retention_policy='ALL experience and exact prompt recipes; ONLY generated ship_design art, editable ship Blender scenes and packed Hassler. No other result categories. Original out is never pruned.')
    config.pop('retention_scopes',None)
    config.pop('source_only_excluded_patterns',None)
    config.pop('experience_only_topics',None)
    config['permanent_history_patterns']=['*PLAN.txt']
    config['sources']=[
        dict(path='docs',topic='shared',include=notes+recipes),
        dict(path='out',topic='shared',include=notes),
        dict(path='tools',topic='shared',include=notes),
        dict(path='AGENTS.md',topic='shared'),
        dict(path='assets/design/README.md',topic='shared'),
        dict(path='out/ship_design',topic='ship_design'),
        dict(path=hassler['path'],topic='character_rounding'),
    ]+[dict(path=p,topic='shared') for p in metadata]
    atomic_json(store/'archive_config.json',config)
    atomic_json(root/'docs/ru/ship_design/art_archive_index.json',dict(schema=1,
        purpose='Unique generated concept artwork; SHA256 resolves previous aliases.',source_snapshot=latest,art=index))
    atomic_json(store/'whitelist_selection.json',dict(policy='whitelist',blend_paths=blends,
        art=[dict(path=r['path'],sha256=r['sha256'],bytes=r['bytes']) for r in index],
        experience_patterns=notes,prompt_recipe_patterns=recipes,archive_metadata=metadata,
        standalone_textures=0,original_working_files_untouched=True))
    lines=['# Blender-исходники в сфокусированном архиве','',
        '28 ноября 2026. Результаты: только корабли ship_design, Хасслер и оригинальные сгенерированные арты.',
        'Текстуры упакованы. Внутри корабельных сцен Text-блок ARCHIVE_authoring_controls.json хранит',
        'поздние ручные HP, Cmpnd и Animation; ARCHIVE_provenance.json — источник и статус.',
        'Поздние HP могут быть новее объектов сцены: перед игровым экспортом их надо согласовать.',
        'Все выбранные копии повторно открыты: геометрия, UV, нормали, веса и rig сохранены;',
        'внешних текстурных зависимостей нет. Для корабельных сцен также сверены',
        'ключи анимации и пиксели используемых текстур. Проверка Хасслера отдельно охватывает',
        'геометрию, UV, веса и rig.','',
        '| Модель | Архивная копия | SHA256 |','|---|---|---|']
    for row in packed['scenes']+[dict(model='hassler_body',role='main',path=hassler['path'],sha256=hassler['sha256'])]:
        path=a.current_path(row['path'])
        lines.append(f"| {row['model']} / {row['role']} | [{path}]({path.as_posix()}) | `{row['sha256']}` |")
    lines += ['', 'Рабочие оригиналы и их хеши остаются в retained_models.json и Text-блоках Blender.',
        'У RH freighter дополнительная damage_lods сцена хранит геометрию разрушений/LOD, которой нет',
        'в последней сцене целого корпуса hold_repair. BW ELITE2 сохранён как финальный исходник',
        'bw_pir_vheavy_fighter с тремя LOD и разрушениями; установлен в DATA по отдельному запросу пользователя.',
        'BW freighter BF28 CMP/07 принят и установлен 3 декабря: финальный Blender содержит три LOD',
        'и пять повреждённых сборок. Все 59 пользовательских HP сохранены. Для новых LODranges и',
        'CollisionGroup нужен обычный билд Pythonlancer; исходники уже обновлены, активный INI не менялся.',
        'Higa — неудачный эксперимент; результаты исключены, опыт сохранён.', '']
    (root/'docs/ru/ship_design/archive_blender_index.md').write_text('\n'.join(lines),encoding='utf8')
    print(f'Whitelist: {len(blends)} Blender files, {len(index)} unique generated artworks; all experience and prompt recipes.')


if __name__=='__main__': main()
