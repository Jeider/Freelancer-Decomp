"""Retail model/field census and proposed triangle budgets. Read-only game inputs."""
from collections import Counter, defaultdict
from pathlib import Path
import csv
import hashlib
import json
import os
import re
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/physics/field_surfaces'))
from fields import sections, values
from study import GAME, RETAIL, nodes, utf

OUT = ROOT / 'out/physics/retail_asteroid_fields/redesign'
SOURCE = RETAIL / 'DATA'
CURRENT = GAME / 'DATA'
MODELS = Path('SOLAR/ASTEROIDS/MODELS')
INDEX_CAP = 16384
VERTEX_CAP = 65535
PLAN = 4352  # Working allowance per intact cube, below the scratch index buffer limit.

# Per-mesh ceilings in triangles, before any culling. The four standard suffixes
# are 10,30,60,90. Nonstandard series are listed below. No automatic subdivision.
TARGETS = {
    'ast_rock':           (144, 336, 576, 784),
    'ast_ice':            (208, 336, 560, 768),
    'ast_lava01':         (176, 368, 624, 848),
    'ast_lava02':         (176, 352, 592, 832),
    'ast_beryl':          (192, 416, 704, 912),
    'ast_mineable_plain': (160, 336, 592, 800),
    'ast_mineable':       (192, 416, 672, 896),
    'ast_mineable02':     (192, 416, 672, 896),
    'ast_minedout':       (176, 432, 656, 896),
    'ast_planet_frag':    (144, 336, 576, 784),
    'ast_uranium':        (128, 416, 688, 896),
    'ast_ice_carbon':     (128, 400, 656, 848),
    'ast_nomad01':        (176, 368, 576, 672, 1152),
    'ast_nomad02':        (192, 368, 624, 752, 1120),
    'ast_ice_block':      (128, 208, 320, 512, 1104),
    'ast_ice_spike':      (464, 800, 1120),
    'ast_icecrystal':     (384, 640, 928),
}

SIZES = {
    'ast_icecrystal': (40, 80, 120),
    'ast_ice_block': (10, 15, 30, 60, 200),
    'ast_ice_spike': (50, 125, 200),
    'ast_nomad01': (10, 30, 60, 90, 200),
    'ast_nomad02': (10, 30, 60, 90, 200),
}

SPECIAL = {
    'ast_rock_3': 112, 'pumice': 96, 'ast_rock02_10': 144,
    'badlands_small': 496, 'badlands_medium02': 720,
    'badlands_medium01': 864, 'badlands_large': 1024, 'badlands_dynamic': 144,
    'asteroid_ice_r04': 144, 'asteroid_ice_r75': 960,
    'asteroid_ice_r150': 1440, 'asteroid_ice_r340': 2304, 'asteroid_rock_r04': 144,
}

# Artistic direction is intentionally independent of material changes and of HP.
BRIEFS = {
    'ast_rock': 'Тяжёлый скол на одном плече, крупная плоская грань, рыхлый торец. Увести контур от шара.',
    'ast_rock02': 'Скошенный клин с боковым разломом. Сохранить короткую ось оригинала.',
    'ast_ice': 'Массивный матовый лёд. На освещённой стороне ступени раскола, на теневой широкий излом.',
    'ast_ice_block': 'Белая глыба. Сохранить плоские стенки и свес. Развести две плоскости сдвига, снять фаску выборочно. Старая ice_block.tga.',
    'ast_icecrystal': 'Одна длинная призма и две короткие. Линии роста, сбитая вершина, чистые грани без каменной крошки.',
    'ast_ice_spike': 'Копьё с редкими боковыми иглами. Сохранить длину, направления кончиков и пустоты между ними.',
    'ast_ice_carbon': 'Тёмный слоистый излом под льдом. Сдвинуть две плиты, подчеркнуть тонкую светлую кромку.',
    'ast_lava01': 'Чёрные базальтовые плиты. Одна глубокая ветвящаяся щель с наплывом, свечение в основании.',
    'ast_lava02': 'Пористая остывшая корка. Широкое окно расплава, уступы и нависающая тёмная губа.',
    'ast_beryl': 'Друза коротких шестигранных призм в породе. Один выступ меняет контур, мелкие грани остаются на текстуре.',
    'ast_mineable_plain': 'Плотная пустая порода. Крупный уступ, сухой излом и почти цельная обратная сторона.',
    'ast_mineable': 'Открытый рудный пласт в выщербине, ступени слоя расходятся к краю.',
    'ast_mineable02': 'Два косых среза, между ними жила. Новый ломаный край отличает семейство даже в сером материале.',
    'ast_minedout': 'Выработанная полость с толстой кромкой и двумя уступами в глубине. Не открывать проход через сплошную SUR.',
    'ast_uranium': 'Разошедшиеся тяжёлые пластины, тёмная трещина поперёк слоёв. Не превращать руду в светящийся шар.',
    'ast_planet_frag': 'Кусок коры с пологой внешней дугой и тремя видимыми слоями на обрыве. Сохранить цвет вершин.',
    'ast_nomad01': 'Обтекаемая чужеродная оболочка с крупным ребром и глубокой бороздой. Сохранить направленность формы.',
    'ast_nomad02': 'Надломленная панцирная пластина и асимметричные отростки. Разрыв силуэта читается сбоку.',
    'badlands': 'Угловатый вулканический осколок с бритвенным изломом. Геометрия ловит блик на гранях без самосвечения.',
    'pumice': 'Пористый сгусток с одним крупным надломом. Микропоры оставить материалу. Проверить точки крепления.',
    'ast_toxic': 'Малый обломок с контрастным выеденным торцом. Поры передать рисунком.',
}


def group(name):
    if name.startswith(('mine_', 'dummy_')):
        return 'Мины'
    if name.startswith('debris'):
        return 'Мусор'
    if name.startswith('ast_loot'):
        return 'Добыча'
    if name.startswith('ast_belt'):
        return 'Пояса'
    if name.endswith('_platform'):
        return 'Платформы'
    if name.startswith('badlands'):
        return 'badlands'
    if name.startswith('asteroid_'):
        return 'ast_ice' if 'ice' in name else 'ast_rock'
    return re.sub(r'_(large[ab]|dynamic|\d+)$', '', name)


def allowance(name, family, current):
    if family not in BRIEFS:
        return current
    if name in SPECIAL:
        return SPECIAL[name]
    if name.endswith('_dynamic'):
        return 112
    if name.endswith(('largea', 'largeb')):
        return 1920
    size = int(name.split('_')[-1])
    sizes = SIZES.get(family, (10,30,60,90))
    return TARGETS[family][sizes.index(size)]


def mesh(path):
    tree = nodes(path)
    refs = [n.blob for n in tree if n.name == 'VMeshRef']
    if len(refs)>1:
        level = next(n for n in tree if n.name=='Level0')
        part = next(n for n in level.children if n.name=='VMeshPart')
        assert any(n.name=='VMeshRef' and n.blob==refs[0] for n in part.children), path
    mesh_id, start, vertices, first, count, group_start, groups = struct.unpack_from('<I6H', refs[0], 4)
    library = next(n for n in tree if n.name.lower().endswith('.vms') and utf.crc(n.name) == mesh_id)
    data = next(n.blob for n in library.children if n.name == 'VMeshData')
    flags, primitive, ng, ni, fvf, nv = struct.unpack_from('<II4H', data)
    assert flags == 1 and primitive == 4, path
    assert (start, vertices, first, count, group_start, groups) == (0,nv,0,ni,0,ng), path
    stride = {0x112:32, 0x212:40, 0x252:44, 0x12:24}[fvf]
    index_start = 16 + 12*ng
    vertex_start = index_start + 2*ni
    xyz = np.ndarray((nv,3), '<f4', buffer=data, offset=vertex_start, strides=(stride,4)).astype(float)
    indices = np.frombuffer(data, '<u2', ni, index_start).astype(int)
    materials = []
    cursor = 0
    for i in range(ng):
        crc, first, last, size, _ = struct.unpack_from('<I4H', data, 16+12*i)
        materials.append('%08x' % crc)
        assert size%3==0 and first<=last<nv, path
        indices[cursor:cursor+size] += first
        assert indices[cursor:cursor+size].max()<=last, path
        cursor += size
    assert cursor == ni and ni % 3 == 0 and indices.max() < nv and np.isfinite(xyz).all(), path
    # Weld exact coincident XYZ for the clay view only. Keep the true vertex count for budgets.
    points, inverse = np.unique(xyz[indices], axis=0, return_inverse=True)
    faces = inverse.reshape(-1,3)
    hp = [child.name for n in tree if n.name in ('Fixed','Revolute') for child in n.children]
    edges = Counter(tuple(sorted((i,j))) for tri in faces for i,j in zip(tri,np.roll(tri,-1)))
    stats = dict(tri=ni//3, v=nv, fvf=hex(fvf), materials=materials, lods=len(refs),
                 open_edges=sum(v==1 for v in edges.values()),
                 repeated=len(faces)-len({tuple(sorted(f)) for f in faces}),
                 wire=any(n.name=='VMeshWire' for n in tree),
                 hp=hp, dimensions=np.ptp(points,axis=0).round(2).tolist(),
                 radius=round(float(np.linalg.norm(points,axis=1).max()),2))
    return points, faces, stats


def same_shape(points, faces):
    # Compare triangle soup, independent of vertex splits, draw order or winding.
    rounded = np.rint(points*10000).astype(np.int64)
    keys = sorted(tuple(sorted(tuple(rounded[i]) for i in f)) for f in faces)
    return hashlib.sha256(np.array(keys, dtype='<i8').tobytes()).hexdigest()


def silhouette(a, b):
    # Match the debris LOD audit. Same pivot and scale on both sides, no fitting.
    size = 384
    scale = (size/2-3) / max(np.linalg.norm(m[0],axis=1).max() for m in (a,b))
    results = []
    for direction in [(0,0,1),(1,0,0),(0,1,0),(.51,.54,1),(-.83,.65,1)]:
        forward = np.array(direction, dtype=float)
        forward /= np.linalg.norm(forward)
        up = (0,0,1) if forward[1]==1 else (0,1,0)
        right = np.cross(up,forward)
        right /= np.linalg.norm(right)
        plane = np.array([right,np.cross(forward,right)])
        masks = []
        for points,faces,_ in (a,b):
            xy = np.rint((points @ plane.T)*scale+size/2).astype(int)
            mask = Image.new('1',(size,size))
            draw = ImageDraw.Draw(mask)
            for coords in xy[faces].reshape(-1,6).tolist():
                draw.polygon(coords,fill=1)
            masks.append(np.asarray(mask))
        x,y = masks
        results.append(round(float((x & y).sum()/(x | y).sum()),4))
    return results


def mod_sections(path):
    source = path.read_bytes().decode('cp1251', errors='replace').lower()
    for block in re.split(r'(?m)^\s*\[',source)[1:]:
        header, sep, body = block.partition(']')
        if not sep:
            continue
        pairs = []
        for line in body.splitlines():
            key, eq, value = line.split(';',1)[0].partition('=')
            if eq:
                pairs.append((key.strip(),value.strip()))
        yield header,pairs


def fields():
    systems = list(values(SOURCE/'UNIVERSE/universe.ini','system','file'))
    bindings = Counter()
    for system in systems:
        bindings.update(values(SOURCE/'UNIVERSE'/system,'asteroids','file'))
    aliases, solar = defaultdict(list), defaultdict(list)
    catalog = {}
    for kind, body in sections(SOURCE/'SOLAR/asteroidarch.ini'):
        a = dict(body)
        name = Path(a['da_archetype']).stem
        aliases[name].append(kind+' '+a['nickname'])
        catalog[a['nickname']] = name
    for kind, body in sections(SOURCE/'SOLAR/solararch.ini'):
        a = dict(body)
        path = Path(a.get('da_archetype',''))
        if kind == 'solar' and path.parent == MODELS:
            solar[path.stem].append(a['nickname'])
    cubes = []
    for path in sorted(bindings):
        slots = [catalog[n] for n in values(SOURCE/path,'cube','asteroid')]
        cubes.append(dict(set='Retail', file=path, bindings=bindings[path], slots=slots))
    # A safety check against the mod files reusing the same natural models.
    # This is an on-disk inventory, not a claim that every file is live.
    mappings = {}
    for kind, body in mod_sections(CURRENT/'SOLAR/asteroidarch.ini'):
        a = dict(body)
        if kind in ('asteroid','asteroidmine') and 'da_archetype' in a:
            path = Path(a['da_archetype'])
            if path.parent == MODELS:
                mappings[a['nickname']] = path.stem
    for folder in ('ASTEROIDS','ASTEROIDS_MOD'):
        for path in sorted((CURRENT/'SOLAR'/folder).rglob('*.ini')):
            slots = [mappings.get(v.split(',')[0].strip()) for section,body in mod_sections(path)
                     if section=='cube' for k,v in body if k=='asteroid']
            if any(n and group(n) in BRIEFS for n in slots):
                assert None not in slots, (path, slots)
                cubes.append(dict(set='FL_MOD',file=str(path.relative_to(CURRENT)),bindings='',slots=slots))
    print(len(systems),'systems,',len(bindings),'retail fields,',sum(bindings.values()),'bindings')
    return cubes,aliases,solar


def write_csv(name, rows):
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as target:
        writer = csv.DictWriter(target,fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def main():
    os.chdir(ROOT)
    OUT.mkdir(parents=True,exist_ok=True)
    cubes,aliases,solar = fields()
    used = Counter(n for row in cubes if row['set']=='Retail' for n in row['slots'])
    zone_slots = Counter()
    for row in cubes:
        if row['set']=='Retail':
            for name in row['slots']:
                zone_slots[name] += row['bindings']
    mod_used = Counter(n for row in cubes if row['set']=='FL_MOD' for n in row['slots'])
    records, geometry, shapes = {},{},defaultdict(list)
    for path in sorted((SOURCE/MODELS).glob('*.3db')):
        name = path.stem.lower()
        family = group(name)
        source = mesh(path)
        current_path = CURRENT / MODELS / path.name
        current = mesh(current_path)
        r, m = source[2],current[2]
        proposed = allowance(name,family,m['tri'])
        if family not in BRIEFS:
            role = family
        elif used[name]:
            role = 'Кубы retail'
        elif mod_used[name]:
            role = 'Кубы FL_MOD'
        elif name.endswith('_dynamic') or name=='ast_rock_3':
            role = 'Динамика'
        elif name.endswith(('largea','largeb')):
            role = 'Крупные A/B'
        else:
            role = 'Резерв и другие роли'
        sur = path.with_suffix('.sur')
        collision = 'нет SUR' if not sur.exists() else 'совпадает' if sur.read_bytes()==current_path.with_suffix('.sur').read_bytes() else 'отличается'
        record = dict(model=name, role=role, family=family, slots=used[name], zone_slots=zone_slots[name],
                      mod_slots=mod_used[name],
                      retail=r['tri'], current=m['tri'], target=proposed, vertices=m['v'], retail_vertices=r['v'],
                      size_m=' × '.join(map(str,r['dimensions'])), radius_m=r['radius'], fvf=r['fvf'],
                      mod_fvf=m['fvf'], levels=m['lods'], materials=' '.join(r['materials']),
                      wire=r['wire'], open_edges=r['open_edges'], repeated=r['repeated'],
                      mod_materials=' '.join(m['materials']), sur=collision, hp=' '.join(r['hp']),
                      archetypes=' | '.join(aliases[name]), solar=' | '.join(solar[name]))
        records[name] = record
        if family in BRIEFS:
            shapes[same_shape(*source[:2])].append(name)
            scores = silhouette(source,current)
            record['iou_min'] = min(scores)
            record['iou_views'] = ' '.join(map(str,scores))
            geometry[name] = [[points.round(5).ravel().tolist(),faces.ravel().tolist()]
                              for points,faces,_ in (source,current)]
    for models in shapes.values():
        for name in models:
            records[name]['same_retail'] = ' '.join(n for n in models if n!=name)
    rows = []
    for field in cubes:
        items = [records[n] for n in field['slots']]
        totals = {key:sum(m[key] for m in items) for key in ('retail','current','target','vertices')}
        planned = totals['target']
        field.update(totals)
        field['materials'] = len(set(c for m in items for c in m['mod_materials'].split()))
        field['indices'] = planned*3
        field['spare_tri'] = INDEX_CAP//3-planned
        field['partial_tri'] = sum(max(m['current'],m['target']) for m in items)
        assert planned <= PLAN and planned*3 <= INDEX_CAP, field
        assert field['partial_tri']*3 <= INDEX_CAP, field
        assert all(m['target']*3 <= 65535 for m in items)
        assert sum(max(m['target']*3, m['vertices']) for m in items)<=VERTEX_CAP
        rows.append(dict(field, slots=' '.join(field['slots'])))
    for name,row in records.items():
        relevant = [f for f in cubes if name in f['slots']]
        row['peak_cube'] = max((f['target'] for f in relevant),default=0)
        # One model at a time with all the other proposed ceilings held fixed.
        row['max_single'] = min((row['target'] + f['spare_tri']//f['slots'].count(name)
                                 for f in relevant),default='')
        row.setdefault('iou_min','')
        row.setdefault('iou_views','')
        row.setdefault('same_retail','')
        row['brief'] = BRIEFS.get(row['family'],'')
    write_csv('models.csv',list(records.values()))
    write_csv('cubes.csv',rows)
    main_shapes = {key for key,ns in shapes.items() if any(used[n] for n in ns)}
    active = [r for r in records.values() if r['role']=='Кубы retail']
    package = dict(records=records, geometry=geometry, cubes=cubes, active=len(active),
                   shapes=len(main_shapes), ceiling=INDEX_CAP//3, plan=PLAN)
    template = Path(__file__).with_suffix('.html')
    if template.exists():
        html = template.read_text(encoding='utf-8')
        data = json.dumps(package,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
        (OUT/'index.html').write_text(html.replace('__DATA__',data),encoding='utf-8')
    print(Counter(r['role'] for r in records.values()))
    print('Distinct triangle sets',len(shapes),'in retail cubes',len(main_shapes))
    print('Active IoU min median and worst', np.median([r['iou_min'] for r in active]),
          min((r['iou_min'],r['model']) for r in active))
    for folder in ('Retail','FL_MOD'):
        fs = [f for f in cubes if f['set']==folder]
        print(folder,len(fs),'max',max((f['target'],f['file']) for f in fs),
              'sums', [sum(f[k] for f in fs) for k in ('retail','current','target')],
              'mixed', sum(f['materials']>1 for f in fs))


if __name__ == '__main__':
    main()
