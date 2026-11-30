"""Read existing space-shadow state through local PDBs; no pause or process writes."""
import datetime
import hashlib
import json
from pathlib import Path
import struct
import time


def capture(a, modules):
    C, W, d, h = (a[k] for k in ('C', 'W', 'd', 'handle'))
    def load(key):
        address, path = modules[key]
        disk = Path(path).read_bytes()
        pe = struct.unpack_from('<I', disk, 0x3c)[0]
        assert a['u32'](address+a['u32'](address+0x3c)+8) == struct.unpack_from('<I', disk, pe+8)[0]
        if a['base'] != address:
            a['base'] = d.SymLoadModuleExW(h, None, path, None, address, 0, None, 0)
            assert a['base']
        return hashlib.sha256(disk).hexdigest()
    def find(pattern, optional=False):
        a['symbols'].clear()
        assert d.SymEnumSymbols(h, a['base'], pattern.encode(), a['visit'], None)
        rows = list(a['symbols'])
        if optional and not rows: return None
        assert len(rows) == 1, (pattern, rows)
        return rows[0]
    hashes = {'freelancer.exe': load('freelancer.exe')}
    frame = find('*G_FrameCount')
    motion = find('*G_ShadowMotionFrame', optional=True)
    system = find('*G_ShadowMotionSystem', optional=True)
    revision = find('*G_ShadowSceneRevision', optional=True)
    prepares = find('*G_ShadowSolarPrepares', optional=True)
    load('dalib.dll')
    pipeline = a['u32'](find('*DALib::Pipeline')['address'])
    hashes['RP9.dll'] = load('rp9.dll')
    raw = C.create_string_buffer(C.sizeof(a['Symbol'])+2048)
    sym = C.cast(raw, C.POINTER(a['Symbol']))
    sym.contents.SizeOfStruct = C.sizeof(a['Symbol'])
    sym.contents.MaxNameLen = 2048
    d.SymGetTypeFromName.argtypes = [W.HANDLE, C.c_ulonglong, C.c_char_p, C.POINTER(a['Symbol'])]
    assert d.SymGetTypeFromName(h, a['base'], b'FDirectX9', sym)
    et, ep = a['member'](sym.contents.TypeIndex, pipeline, 'Ex_')
    ex = a['u32'](ep)
    et = a['info'](et, 4)
    fields = a['fields'](et)
    floats = ('ShadowNearRadius', 'ShadowFarRadius', 'ShadowMaxLength', 'ShadowShortReach',
              'ShadowStaticAnchor', 'ShadowCameraPosition', 'ShadowStaticRay')
    arrays = ('ShadowResolution', 'ShadowMaps', 'ShadowStaticReasons', 'ShadowStaticKey')
    keys = ('bShadowFrameValid', 'bShadowDrawing', 'bShadowFailed', 'bShadowStaticFailed',
            'bShadowStaticCache', 'bShadowStaticValid', 'bShadowStaticPrepared',
            'ShadowStaticHits', 'ShadowStaticBuilds', 'ShadowStaticMaxAge',
            'ShadowReadyMask', 'ShadowCascade', 'ShadowStaticMap', 'ShadowDepth',
            'ShadowSearchSamples', 'ShadowFilterSamples', 'ShadowWorldSearchSamples',
            'ShadowWorldFilterSamples', 'bRoomFrame', 'bRenderStats') + floats + arrays
    first = min(fields[k]['offset'] for k in keys)
    last = max(fields[k]['offset']+fields[k]['size'] for k in keys)
    assert last-first <= 65536
    gt, gp = a['member'](et, ex, 'GpuTimers')
    gf = a['fields'](gt)
    gs = a['info'](gt, 2, C.c_ulonglong)
    rows = []
    start = time.monotonic()
    while time.monotonic()-start < 12:
        b = a['read'](ex+first, last-first)
        row = {'seconds': time.monotonic()-start, 'frame': a['u32'](frame['address'])}
        for key, symbol in (('shadow_frame', motion), ('system', system),
                            ('scene_revision', revision), ('solar_prepares', prepares)):
            if symbol: row[key] = a['u32'](symbol['address'])
        for key in keys:
            f = fields[key]
            value = b[f['offset']-first:f['offset']-first+f['size']]
            if key in floats or key in arrays:
                value = list(struct.unpack('<'+('f' if key in floats else 'I')*(len(value)//4), value))
                row[key] = value[0] if len(value) == 1 else value
            else:
                row[key] = int.from_bytes(value, 'little')
        if row['bRenderStats']:
            gb = a['read'](gp, gs)
            for key in ('Sum', 'Collected', 'bFailed'):
                f = gf[key]
                value = gb[f['offset']:f['offset']+f['size']]
                row['gpu_'+key] = list(struct.unpack('<4d', value)) if key == 'Sum' else int.from_bytes(value, 'little')
        rows.append(row)
        time.sleep(.02)
    begin, end = rows[0], rows[-1]
    seconds = end['seconds']-begin['seconds']
    report = {'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'pid': a['args'].pid,
              'scope': 'Read-only non-atomic snapshots. Cache counts are measured; flags are not GPU timings.',
              'binary_hashes': hashes, 'seconds': seconds,
              'frames': end['frame']-begin['frame'],
              'cache_builds': end['ShadowStaticBuilds']-begin['ShadowStaticBuilds'],
              'cache_hits': end['ShadowStaticHits']-begin['ShadowStaticHits'],
              'rebuild_reasons': [x-y for x,y in zip(end['ShadowStaticReasons'],begin['ShadowStaticReasons'])],
              'first': begin, 'last': end, 'samples': rows}
    for key in ('shadow_frame', 'scene_revision', 'solar_prepares'):
        if key in end: report[key+'_delta'] = end[key]-begin[key]
    out = (a['args'].output or a['ROOT']/'out/graphics_settings/space_depth/shadows/live.json').resolve()
    assert out.is_relative_to(a['ROOT']/'out/graphics_settings')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('first', 'samples')}, indent=2))

