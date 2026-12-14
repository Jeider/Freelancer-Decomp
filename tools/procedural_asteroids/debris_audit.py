"""Read the installed field graph and model data. Writes offline review files only."""
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import permutations
import hashlib
import json
from pathlib import Path
import re
import struct
import sys

import numpy as np

from batch import ini_sections

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/procedural_ships'))
import style_audit as native
from ship_collision_audit import sur_parts, surface

DATA = Path('D:/Games/FL_MOD/DATA')
OUT = ROOT / 'out/asteroid_debris'
# space_arch_chunk and arch_ast are planetary fragments with rock textures.
KEYWORDS = re.compile('debris|junk|scrap|trash|rubbish|garbage|wreck|salvage|_debr')
SECTIONS = ('dynamicasteroids', 'serverdynamicasteroids', 'farrocks', 'asteroidbillboards',
            'fielddust', 'band', 'cube', 'texturepanels', 'lootablezone')


def sections(path):
    for kind, entries in ini_sections(path):
        item = {}
        for key, raw in entries:
            value = raw.lower().replace('\\', '/')
            if key in ('material_library', 'innards_debris_object') or (kind == 'cube' and key == 'asteroid'):
                item.setdefault(key, []).append(value)
            else:
                item[key] = value
        yield kind, item


def collect():
    files = defaultdict(list)
    for section, entries in ini_sections(DATA.parent / 'bin/freelancer.ini'):
        if section == 'data':
            for key, value in entries:
                files[key].append(DATA / value)

    render = dict(sections(DATA.parent / 'bin/nomad_legacy_engine.ini'))['render']
    far_names = [s.strip() for s in render['far_rocks_debris_models'].split(',') if s.strip()]
    manifest = (ROOT / 'src/include/pythonlancer_asteroid_fields.inl').read_text().lower()
    enabled = set(re.findall(r'id\("([^"]+)"\),id\("([^"]+)"\)', manifest))
    by_path = defaultdict(list)
    definitions = {}
    fx = {}
    for family in ('asteroids', 'solar', 'debris', 'ships', 'equipment'):
        for path in files[family]:
            if not path.is_file():
                raise FileNotFoundError(path)
            for kind, row in sections(path):
                name = row.get('nickname', '')
                if kind == 'explosion':
                    fx[name] = row
                model = row.get('da_archetype', '')
                if not model or not name:
                    continue
                if kind in ('asteroid', 'dynamicasteroid', 'solar'):
                    definitions[name] = model
                if KEYWORDS.search(model) or ('dmg' in model and (model.startswith('solar/') or kind == 'solar')):
                    by_path[model].append(dict(source=str(path), kind=kind, **row))

    uses = defaultdict(Counter)
    placements = defaultdict(Counter)
    distinct = set()
    systems = {}
    fields = []
    total = 0
    for universe in files['universe']:
        for kind, system in sections(universe):
            if kind != 'system':
                continue
            name = system['nickname']
            path = universe.parent / system['file']
            systems[name] = str(path)
            blocks = list(sections(path))
            zones = {r['nickname'] for t, r in blocks if t == 'zone' and 'nickname' in r}
            for section, row in blocks:
                if section == 'object':
                    nick = row.get('archetype', '')
                    model = definitions.get(nick)
                    if model in by_path:
                        uses[model]['Object / ' + nick] += 1
                        placements[model][name] += 1
                if section != 'asteroids':
                    continue
                field = DATA / row['file']
                distinct.add(field)
                total += 1
                recipe = defaultdict(list)
                for key, values in sections(field):
                    if key in SECTIONS:
                        recipe[key].append(values)
                relevant = 'debris' in row['file']
                for key in ('serverdynamicasteroids', 'dynamicasteroids'):
                    for block in recipe[key]:
                        nick = block['asteroid']
                        model = definitions.get(nick)
                        if model in by_path:
                            relevant = True
                            if float(block.get('count', 10)) > 0:
                                uses[model][key] += 1
                for cube in recipe['cube']:
                    for entry in cube.get('asteroid', []):
                        model = definitions.get(entry.split(',')[0].strip())
                        if model in by_path:
                            relevant = True
                            uses[model]['cube'] += 1
                for far in recipe['farrocks']:
                    if far.get('type') == 'debris':
                        relevant = True
                        for nick in far_names[:4]:
                            uses[definitions[nick]]['farrocks'] += 1
                if relevant:
                    zone = row['zone']
                    assert zone in zones, (name, zone)
                    fields.append(dict(system=name, zone=zone, path=str(field),
                                       procedural=(name, zone) in enabled, sections=recipe))

    for path in DATA.rglob('*'):
        if path.suffix.lower() not in ('.3db', '.cmp'):
            continue
        model = path.relative_to(DATA).as_posix().lower()
        if KEYWORDS.search(model) or (model.startswith('solar/') and 'dmg' in path.stem.lower()):
            by_path.setdefault(model, [])
    models = []
    for model, records in sorted(by_path.items()):
        names = {r['nickname'] for r in records if r['kind'] == 'simple'}
        effects = [k for k, r in fx.items() if names.intersection(r.get('innards_debris_object', []))]
        models.append(dict(path=str(DATA / model), records=records, uses=uses[model],
                           placements=placements[model], effects=effects))
    return dict(systems=systems, field_links=total, field_files=len(distinct), fields=fields,
                far_names=far_names, far_scale=render['far_rocks_debris_scale'],
                far_enabled=render['far_rocks'], models=models,
                explosions={n: r for n, r in fx.items() if 'debr' in n})


@lru_cache(maxsize=6)
def materials(path):
    _, nodes = native.mesh.read_tree(path.read_bytes())
    properties = defaultdict(dict)
    textures = {}
    for name, node in native.mesh.walk(nodes):
        parts = name.lower().split('/')
        if 'material library' in parts:
            properties[parts[-2]][parts[-1]] = node.blob
        if 'texture library' in parts and parts[-1] in ('mips', 'mip0'):
            textures[parts[-2]] = node.blob
    result = {}
    for name, props in properties.items():
        texture = native.mesh.string(props.get('dt_name', b'')).lower()
        kind = native.mesh.string(props.get('type', b''))
        result[native.mesh.crc(name)] = dict(name=name, texture=texture, kind=kind,
                                             blob=textures.get(texture), library=str(path))
    return result


def lod_mesh(path, selected_level=0):
    data = path.read_bytes()
    _, nodes = native.mesh.read_tree(data)
    flat = list(native.mesh.walk(nodes))
    transforms, warnings = native.transforms(nodes)
    blobs = {native.mesh.crc(k.split('/')[-2]): n.blob for k,n in flat if k.lower().endswith('/vmeshdata')}
    libraries = {}
    lods = Counter()
    scene = []
    for key, node in flat:
        if not key.lower().endswith('/vmeshref'):
            continue
        level = re.search(r'/level(\d+)/', key.lower())
        number = int(level.group(1)) if level else 0
        mid = struct.unpack_from('<I', node.blob, 4)[0]
        if mid not in libraries:
            libraries[mid] = native.decode(blobs[mid])
        part = key.split('/')[2].lower()
        for group in native.extract(node.blob, libraries):
            mesh = group['corners']
            lods[number] += len(mesh)
            if number != selected_level:
                continue
            if part in transforms:
                rot, offset = transforms[part]
                mesh[..., :3] = mesh[..., :3] @ rot.T + offset
                mesh[..., 3:6] = mesh[..., 3:6] @ rot.T
            group['part'] = part
            scene.append(group)
    return scene, dict(sorted(lods.items())), warnings


def signature(xyz):
    # Independent of triangle order, UV seams, winding and per-material batching.
    unique, ids = np.unique(xyz.reshape(-1, 3), axis=0, return_inverse=True)
    faces = np.sort(ids.reshape(-1, 3), axis=1)
    faces = faces[np.lexsort(faces.T)]
    result = hashlib.sha256(unique.astype('<i4').tobytes() + faces.astype('<i4').tobytes())
    return result.hexdigest()


def collision(path):
    data = path.read_bytes()
    parts = sur_parts(data)
    hulls = []
    for part, chunks in parts:
        for tag, blob in chunks:
            if tag == b'surf':
                hulls.extend(surface(blob)['hulls'])
    result = dict(path=str(path), sha256=hashlib.sha256(data).hexdigest(),
                  parts=len(parts), hulls=len(hulls), faces=sum(h['triangles'] for h in hulls))
    if len(parts) == 1 and hulls:
        bounds = np.concatenate([h['bounds'] for h in hulls])
        result['dimensions'] = np.ptp(bounds, axis=0).round(3).tolist()
    return result


def describe(row, scene, lods, warnings):
    path = Path(row['path'])
    row.update(lods=lods, warnings=warnings, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
               sur=path.with_suffix('.sur').is_file(), materials=[], parts=[])
    if row['sur']:
        row['collision'] = collision(path.with_suffix('.sur'))
    if not scene:
        return {}
    xyz = np.concatenate([g['corners'][..., :3] for g in scene])
    low = xyz.min(axis=(0, 1))
    high = xyz.max(axis=(0, 1))
    extent = high - low
    row['dimensions'] = extent.round(3).tolist()
    row['shape_mm'] = signature(np.rint(xyz * 1000))
    if extent.max() > 0:
        row['shape_scaled'] = signature(np.rint((xyz - low) / extent.max() * 10000))
    parts = Counter()
    for group in scene:
        parts[group['part']] += len(group['corners'])
    row['parts'] = dict(parts)
    used = {g['material'] for g in scene}
    libs = []
    for record in row['records']:
        for lib in record.get('material_library', []):
            if DATA / lib not in libs:
                libs.append(DATA / lib)
    if path.name.startswith('dyn_debris_') and not libs:
        libs.append(path.parent / 'dyn_debris.mat')
    if 'debris_box' in path.name and not libs:
        libs.append(DATA / 'solar/ast_debris.mat')
    if 'dyson_debris' in path.name:
        libs.append(DATA / 'solar/solar_mat_dyson.mat')
    if 'gas_miner_dmga' in path.name:
        libs.append(DATA / 'solar/solar_mat_dockable02.mat')
    if 'space_port_dmg' in path.name:
        libs.append(DATA / 'solar/solar_mat_space_dmg.mat')
    if 'utility_dmgf' in path.name:
        libs.append(DATA / 'ships/utility/utility_transport.mat')
    if 'freeport7' in path.name and not libs:
        libs.append(DATA / 'solar/freeport7.mat')
    libs.append(path)
    matched = {}
    for lib in libs:
        if not lib.is_file():
            continue
        table = materials(lib)
        for key in used:
            if key in table and key not in matched:
                matched[key] = table[key]
        if matched.keys() == used:
            break
    for key in sorted(used):
        m = matched.get(key, {})
        row['materials'].append(dict(id=hex(key), name=m.get('name', ''), texture=m.get('texture', ''),
                                     library=m.get('library', ''), kind=m.get('kind', ''),
                                     textured=bool(m.get('blob'))))
    for record in row['records']:
        if record['kind'] not in ('dynamicasteroid', 'solar'):
            continue
        available = set()
        for item in record.get('material_library', []):
            if (DATA / item).is_file():
                available.update(materials(DATA / item))
        record['absent_from_declared_mat'] = [hex(key) for key in sorted(used - available)]
    return matched


def compare_shells():
    folder = DATA / 'solar/asteroids_mod/debris'
    shells = []
    for path in (folder / 'dyn_debris_4.3db', folder / 'debris_box_2025.cmp'):
        scene, _, _ = lod_mesh(path)
        root = [g['corners'][..., :3] for g in scene if g['part'] == scene[0]['part']]
        xyz = np.concatenate(root)
        shells.append(xyz - xyz.min(axis=(0, 1)))
    dynamic, reward = shells
    # Match the three corners in any order, including reversed back faces.
    match = np.zeros(len(reward), dtype=bool)
    for order in permutations(range(3)):
        dist = np.linalg.norm(reward[:, None] - dynamic[None, :, order, :], axis=-1)
        match |= dist.max(axis=2).min(axis=1) < 0.001
    return dict(reward_triangles=len(reward), dynamic_triangles=len(dynamic),
                matching_triangles=int(match.sum()))


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    result = collect()
    result['reward_root'] = compare_shells()
    print(len(result['systems']), result['field_links'], result['field_files'], len(result['fields']))
    for row in result['models']:
        path = Path(row['path'])
        scene, lods, warnings = lod_mesh(path)
        describe(row, scene, lods, warnings)
        if path.stem == 'debris_box_lod':
            level1, _, _ = lod_mesh(path, selected_level=1)
            xyz = np.concatenate([g['corners'][..., :3] for g in level1])
            row['level1_dimensions'] = np.ptp(xyz, axis=(0, 1)).round(3).tolist()
        if scene and not all(m['textured'] for m in row['materials']):
            print('Partial texture coverage', path.name, [m['id'] for m in row['materials'] if not m['textured']][:4])
    (OUT / 'inventory.json').write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')
    print(len(result['models']), 'files')


if __name__ == '__main__':
    main()
