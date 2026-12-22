"""Read the two ASF structures and M12 loadouts. Mesh groups are not draw counters."""
from collections import Counter
import csv
from functools import lru_cache
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from audit_station_components import DATA, crc, leaves, rel, sections, val

OUT = ROOT / 'out/global_exclusion/shell/asf_hq/timing'


@lru_cache(maxsize=None)
def near_mesh(model, level=0):
    """Count authored references only. The renderer selects a level per part."""
    refs = groups = triangles = repeated = adjacent = 0
    nodes = leaves((DATA / model).read_bytes())[1]
    meshes = {crc(name.split('/')[-2]): data for name, _, data in nodes if name.lower().endswith('/vmeshdata')}
    for name, _, data in nodes:
        name = name.lower()
        if not name.endswith('/vmeshref'):
            continue
        if '/multilevel/' in name and f'/level{level}/' not in name:
            continue
        assert len(data) == 60, (model, name)
        key, first, vertices, offset, indices, base, count = struct.unpack_from('<I6H', data, 4)
        mesh = meshes[key]
        assert base + count <= struct.unpack_from('<H', mesh, 8)[0]
        materials = [struct.unpack_from('<I', mesh, 16+12*i)[0] for i in range(base, base+count)]
        repeated += count - len(set(materials))
        adjacent += sum(a == b for a,b in zip(materials,materials[1:]))
        refs += 1
        groups += count
        triangles += indices // 3
    return refs, groups, triangles, repeated, adjacent


def main():
    config = sections(DATA.parent / 'bin/Freelancer.ini')
    tables = {}
    for kind in ('equipment', 'loadouts', 'solar', 'ships'):
        entries = {}
        for block in config:
            if block['section'] != 'data':
                continue
            for source in block['values'][kind]:
                path = (DATA / rel(source)).resolve()
                assert path.is_relative_to(DATA.resolve()) and path.suffix.lower() == '.ini'
                for item in sections(path):
                    nick = val(item, 'nickname').lower()
                    if nick:
                        entries[nick] = item
        tables[kind] = entries

    models = Counter()
    unknown = set()

    def add(scene, kind, nick, loadout='', depth=0):
        assert depth < 8
        item = tables[kind].get(nick.lower())
        if not item:
            unknown.add((kind, nick))
            return
        model = rel(val(item, 'da_archetype'))
        if model.endswith(('.3db', '.cmp')):
            assert (DATA / model).resolve().is_relative_to(DATA.resolve())
            models[scene, kind, nick, model] += 1
        name = loadout or val(item, 'loadout')
        if not name:
            return
        entries = tables['loadouts'].get(name.lower())
        if not entries:
            unknown.add(('loadouts', name))
            return
        for line in entries['values']['equip']:
            add(scene, 'equipment', line.split(',')[0].strip(), depth=depth+1)

    for system, file, parent in [('asf_hq', 'ASF_HQ/asf_hq.ini', 'm13_asf_hq_01'),
                                 ('asf_prom', 'ASF_PROMETHEUS/asf_prom.ini', 'asf_prom_01')]:
        for obj in sections(DATA / 'UNIVERSE/SPECIAL' / file):
            if obj['section'] == 'object' and parent in (val(obj, 'nickname'), val(obj, 'parent')):
                add(system, 'solar', val(obj, 'archetype'), val(obj, 'loadout'))
    for npc in sections(DATA / 'MISSIONS/M12/npcships.ini'):
        name = val(npc, 'nickname')
        if name in ('ms12_ku_battleship_assault', 'ms12_osiris', 'ms12_logos', 'ms12_ku_battleship'):
            add(name, 'ships', val(npc, 'ship_archetype'), val(npc, 'loadout'))

    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / 'm12_hull_lods.csv').open('w', newline='', encoding='utf8') as f:
        writer = csv.writer(f)
        writer.writerow(['ship', 'level', 'refs', 'groups', 'triangles', 'repeated_in_ref',
                         'adjacent_in_ref', 'raw_lodranges', 'model'])
        for nick in ('or_osiris', 'or_logos', 'li_dreadnought', 'ku_battleship_m13_assault'):
            ship = tables['ships'][nick]
            model = rel(val(ship, 'da_archetype'))
            assert (DATA / model).resolve().is_relative_to(DATA.resolve())
            for level in range(8):
                counts = near_mesh(model, level)
                if not counts[0]:
                    break
                writer.writerow([nick, level, *counts, val(ship, 'lodranges'), model])

    by_scene = Counter()
    with (OUT / 'near_geometry.csv').open('w', newline='', encoding='utf8') as f:
        writer = csv.writer(f)
        writer.writerow(['scene','kind','nickname','instances','refs_each','groups_each',
                         'triangles_each','groups_total','repeated_in_ref','adjacent_in_ref','model'])
        for (scene, kind, nick, model), n in sorted(models.items()):
            refs, groups, tris, repeated, adjacent = near_mesh(model)
            writer.writerow([scene, kind, nick, n, refs, groups, tris, groups*n, repeated*n, adjacent*n, model])
            by_scene[scene, kind] += groups*n
    print('Near mesh groups by owner', by_scene)
    assert not unknown, sorted(unknown)


if __name__ == '__main__':
    main()
