"""Read nearby procedural placements and replicas, without stopping or writing the game."""
import datetime
import json
import math
import struct
from pathlib import Path


def capture(a, modules):
    read, u32, info = (a[k] for k in ('read', 'u32', 'info'))
    d, handle = a['d'], a['handle']
    cache = {}

    def fields(t):
        key = (a['base'], t)
        if key not in cache:
            cache[key] = a['fields'](t)
        return cache[key]

    def member(t, p, key):
        f = fields(t)[key]
        return f['type'], p + f['offset']

    def walk(t, p, *keys):
        for key in keys:
            t, p = member(t, p, key)
        return t, p

    def size(t):
        return info(t, 2, a['C'].c_ulonglong)

    def value(t, p, depth=0):
        tag = info(t, 0)
        if tag == 17:
            return value(info(t, 4), p, depth)
        if tag == 14:
            return hex(u32(p))
        if tag == 15:
            et = info(t, 4)
            return [value(et, p + i * size(et), depth + 1) for i in range(size(t) // size(et))]
        if tag == 11:
            if depth > 2 or size(t) > 1024:
                return {'type': a['name'](t), 'address': hex(p)}
            return {key: value(f['type'], p + f['offset'], depth + 1) for key, f in fields(t).items()}
        raw = read(p, size(t))
        if info(t, 5) == 8 and size(t) in (4, 8):
            return struct.unpack('<f' if size(t) == 4 else '<d', raw)[0]
        return int.from_bytes(raw, 'little', signed=info(t, 5) == 6)

    def get(t, p, key):
        return value(*member(t, p, key))

    def vector(t, p):
        t, p = walk(t, p, '_Mypair', '_Myval2')
        while '_Myfirst' not in fields(t):
            t, p = member(t, p, '_Myval2')
        pt, pp = member(t, p, '_Myfirst')
        et = info(pt, 4)
        first = u32(pp)
        end = u32(member(t, p, '_Mylast')[1])
        stride = size(et)
        assert stride and 0 <= end - first <= 32 * 1024 * 1024 and (end - first) % stride == 0
        return et, first, (end - first) // stride, stride

    def vector_values(t, p):
        et, first, count, stride = vector(t, p)
        assert count < 20000
        return [value(et, first + i * stride) for i in range(count)]

    def entries(t, p):
        is_hash = '_List' in fields(t)
        if is_hash:
            t, p = member(t, p, '_List')
        t, p = walk(t, p, '_Mypair', '_Myval2')
        while '_Myhead' not in fields(t):
            t, p = member(t, p, '_Myval2')
        pt, pp = member(t, p, '_Myhead')
        head = u32(pp)
        nt = info(pt, 4)
        nf = fields(nt)
        count = u32(member(t, p, '_Mysize')[1])
        assert count < 100000
        pending = [u32(head + nf['_Next' if is_hash else '_Parent']['offset'])]
        seen = set()
        while pending:
            node = pending.pop()
            if node == head:
                continue
            assert node not in seen and len(seen) <= count + 32
            seen.add(node)
            for key in (('_Next',) if is_hash else ('_Left', '_Right')):
                pending.append(u32(node + nf[key]['offset']))
            vt, vp = member(nt, node, '_Myval')
            yield member(vt, vp, 'first'), member(vt, vp, 'second')

    def symbols(mask):
        a['symbols'].clear()
        assert d.SymEnumSymbols(handle, a['base'], ('*' + mask + '*').encode(), a['visit'], None)
        return list(a['symbols'])

    def find(key, type_text=''):
        found = [s for s in symbols(key) if (s['name'] == key or s['name'].endswith('::' + key))
                 and type_text in a['name'](s['type'])]
        assert len(found) == 1, (key, [(s['name'], a['name'](s['type'])) for s in found])
        return found[0]['type'], found[0]['address']

    def distance(pos):
        return math.dist(pos, report['camera'])

    out = (a['args'].output or a['ROOT'] / 'out/graphics_settings/nebula_asteroid_mesh/lod/live/handoff.json').resolve()
    assert out.is_relative_to(a['ROOT'] / 'out')
    out.parent.mkdir(parents=True, exist_ok=True)
    report = {'pid': a['args'].pid, 'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'scope': 'Read-only non-atomic snapshot', 'modules': {}}

    def save():
        out.write_text(json.dumps(report, indent=2), encoding='utf-8')

    def attempt(key, fn):
        try:
            report[key] = fn()
        except (AssertionError, KeyError, OSError, ValueError, TypeError) as e:
            report[key] = {'error': repr(e)}
        save()

    for key in ('freelancer.exe', 'server.dll'):
        if key not in modules:
            continue
        addr, path = modules[key]
        disk = Path(path).read_bytes()
        pe = int.from_bytes(disk[0x3c:0x40], 'little')
        stamp = u32(addr + u32(addr + 0x3c) + 8)
        report['modules'][key] = {'path': path, 'loaded_timestamp': stamp,
                                'disk_timestamp': int.from_bytes(disk[pe+8:pe+12], 'little')}
        assert stamp == report['modules'][key]['disk_timestamp'], 'Loaded module differs from symbol image'

    def camera():
        pt, pp = member(*find('G_SpaceApp'), 'ActiveCamera')
        t, p = info(pt, 4), u32(pp)
        report['camera_orientation'] = get(t, p, 'World')
        return get(t, p, 'WorldPos')
    attempt('camera', camera)

    def local_fields():
        result = []
        for s in symbols('G_Fields'):
            if 'FFarField' not in a['name'](s['type']):
                continue
            for key, unique in entries(s['type'], s['address']):
                pt, pp = walk(*unique, '_Mypair', '_Myval2')
                while info(pt, 0) != 14:
                    pt, pp = member(pt, pp, '_Myval2')
                t, p = info(pt, 4), u32(pp)
                row = {k: get(t, p, k) for k in ('ZoneId', 'Anchor', 'StartDist', 'FarDist', 'NearReady', 'HasNear')}
                row['field'] = value(*key)
                row['local'] = get(*member(t, p, 'P'), 'bNebulaLocal')
                mt, mp = member(t, p, 'Meshes')
                mt = info(mt, 4)
                nearest = []
                for model in range(get(t, p, 'TexCount')):
                    at = mp + model * size(mt)
                    it, first, count, stride = vector(*member(mt, at, 'Instances'))
                    for i in range(count):
                        cr = struct.unpack('<4f', read(first + i * stride, 16))
                        if cr[3] <= 0:
                            continue
                        pos = [cr[k] + row['Anchor'][k] for k in range(3)]
                        dist = distance(pos)
                        if dist < 2500:
                            nearest.append({'model': model, 'index': i, 'position': pos, 'radius': cr[3], 'distance': dist})
                nearest.sort(key=lambda r: r['distance'] - r['radius'])
                row['nearest'] = nearest[:30]
                if row['local']:
                    by_slot = {(r['model'], r['index']): r for r in row['nearest']}
                    for kt, slot in entries(*member(t, p, 'LocalSlots')):
                        sv = value(*slot)
                        found = by_slot.get((sv['model'], sv['index']))
                        if found is not None:
                            found['key'] = value(*kt)
                            found['slot'] = sv
                result.append(row)
        return result

    attempt('fields', local_fields)

    def replicas():
        result = []
        for key, field in entries(*find('Fields', 'ClientField')):
            t, p = field
            st, sp = member(t, p, 'State')
            row = {'zone': value(*key), 'rendering': get(t, p, 'Rendering'),
                   'ready': get(st, sp, 'ready'), 'recipe': get(st, sp, 'recipe'),
                   'native': vector_values(*member(t, p, 'NativeVisuals')), 'entries': []}
            for kt, entry in entries(*member(st, sp, 'entries')):
                e = value(*entry)
                e['distance'] = distance(e['position'])
                row['entries'].append(e)
            result.append(row)
        return result

    attempt('replicas', replicas)
    attempt('bodies', lambda: [dict(object=value(*key), body=value(*val)) for key, val in entries(*find('Bodies', 'FClientGameobj'))])
    if 'server.dll' in modules:
        addr, path = modules['server.dll']
        a['base'] = d.SymLoadModuleExW(handle, None, path, 'server', addr, 0, None, 0)
        assert a['base']

        def server_fields():
            result = []
            for syskey, world in entries(*find('Worlds', 'FieldCache')):
                for zonekey, field in entries(*world):
                    t, p = field
                    row = {k: get(t, p, k) for k in ('system', 'zoneId', 'seed', 'decorationsOnly')}
                    row['anchors'] = vector_values(*member(t, p, 'anchors'))
                    row['states'] = []
                    for kt, state in entries(*member(t, p, 'states')):
                        st, sp = state
                        sv = {k: get(st, sp, k) for k in ('body', 'model', 'stamp', 'published')}
                        sv['key'] = value(*kt)
                        row['states'].append(sv)
                    result.append(row)
            return result
        attempt('server', server_fields)
    print(json.dumps({'output': str(out), 'camera': report.get('camera'),
                      'sections': {k: len(v) if isinstance(v, list) else v for k, v in report.items()
                                   if k in ('fields', 'replicas', 'server', 'bodies')}}, indent=2))
