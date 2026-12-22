"""Sphere-only asset selection. No INI generation or ship installation. Run with -I -B."""
from datetime import datetime
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
import sphere_sur as shapes
import sphere_wire as wire
from sphere_sur import DATA, OUT, BOXES, SYSTEM, FIELD, MISSION, mesh, sha, digest
from sphere_passages import passages,lab_check
from sphere_power_install import GAME, load_tool, safe
from sphere_sur_native import native_check

BEFORE = OUT/'before.json'
RECEIPT = OUT/'installation.json'
MANIFEST = OUT/'manifest.json'
RULES = [SYSTEM,FIELD,MISSION,DATA/'SOLAR/solararch.ini',DATA/'SOLAR/asteroidarch.ini']
BASELINE = '224af4605e0364b9493913c8621bbd9235f55160815d87ea33a17041650c2e83'


def physics(raw,model):
    chk = shapes.inspect(raw)
    assert chk['convex_error']<=.002 and chk['box_error']<=.001 and not chk['degenerate'],chk
    nodes = mesh.read_tree(model)[1]
    objects = {mesh.crc(mesh.string(o.blob)) for k,o in mesh.walk(nodes) if k.lower().endswith('/object name')}
    mounts = {mesh.crc(k.split('/')[-2]) for k,_ in mesh.walk(nodes)
              if '/hardpoints/' in k.lower() and k.lower().endswith('/position')}
    expected = objects or {0}
    assert chk['root']==(mesh.crc('Root') if objects else 0)
    assert set(dict(shapes.sur_check.read_sur(raw)))<=expected
    assert set(chk['clients'])<=expected|mounts
    return chk


def verify_game(inv,report):
    models = {}
    paths = []
    line_count = 0
    for name,row in inv.items():
        path = safe(DATA/row['path'])
        if name=='sun':
            assert sha(path)==row['model']
            continue
        entry = report['models'][name]
        model = path.read_bytes()
        raw = safe(path.with_suffix('.sur')).read_bytes()
        assert digest(model)==entry['model'] and digest(raw)==entry['sur'],name
        assert physics(raw,model)==entry['checks'],name
        _,(root,) = mesh.read_tree(model)
        wires = wire.read_wires(root)
        assert sum(map(len,wires))==entry['wire']['segments']
        assert len(wires)==entry['wire']['parts']
        line_count += sum(map(len,wires))
        models[name] = raw
        paths.append(path.with_suffix('.sur'))
    assert passages(inv,models)==report['routes']
    assert lab_check(inv,models)==report['lab']
    assert all(sha(Path(file))==value for file,value in report['unchanged'].items())
    return dict(native=native_check(paths,'installed_native.log'),wire_segments=line_count)


def prepare():
    assert not RECEIPT.exists() and not MANIFEST.exists()
    assert sha(BEFORE)==BASELINE
    inv = json.loads(BEFORE.read_text())
    assert inv==shapes.inventory()
    folder = load_tool('data_folder',
        'eaacea77be9ef635ad7670b658d5cfcbb967678005d00bfead3b9772e0a02f7d').DataFolder(root=GAME)
    before,files,models,surfaces = {},{},{},{}
    changed_keys = set()
    seen = set()
    for name in list(BOXES)+[q for q in inv if q not in BOXES]:
        row = inv[name]
        path = safe(DATA/row['path'])
        if name=='sun':
            assert path.suffix=='.sph' and not path.with_suffix('.sur').exists()
            continue
        original = path.read_bytes()
        assert digest(original)==row['model']
        old = safe(path.with_suffix('.sur')).read_bytes() if row['sur'] else None
        assert (digest(old) if old else None)==row['sur']
        raw = old
        prev = shapes.inspect(old) if old else {}
        entry = dict(original_checks=prev)
        if shapes.needs_repair(name,row,prev):
            assert row['retail_sur'] is None
            tri = shapes.triangles(path)
            nodes = mesh.read_tree(original)[1]
            owners = {mesh.crc(mesh.string(v.blob)) for k,v in mesh.walk(nodes) if k.lower().endswith('/object name')}
            raw = shapes.repair(name,tri,old,owners)
            if name in BOXES:
                entry['box'] = shapes.check_box(name,tri,raw,old)
            if path.suffix=='.3db' and name not in BOXES and not name.startswith('sph_'):
                entry['fit'] = shapes.shape_fit(tri,raw)
                assert entry['fit']['outside']==0,name
            if name.startswith('m06_hacker_'):
                active = dict(shapes.sur_check.read_sur(raw))
                assert set(active)==owners
                assert all(dict(shapes.sur_check.read_sur(old))[i]==v for i,v in active.items())
        model,lines = wire.add_wires(name,original)
        if row['path'].startswith('ships/'):
            assert model==original and raw==old
        if model!=original:
            assert row['retail_model'] is None
        _,(root,) = mesh.read_tree(model)
        ids = set(wire.libraries(root))
        if 'salt' in lines:
            assert not seen.intersection(ids)
            changed_keys.update(ids)
        else:
            assert not changed_keys.intersection(ids)
        seen.update(ids)
        entry.update(model=digest(model),sur=digest(raw),checks=physics(raw,model),wire=lines)
        models[name] = entry
        surfaces[name] = raw
        for dest,content,prior in [(path.with_suffix('.sur'),raw,old),(path,model,original)]:
            if content==prior:
                continue
            rel = dest.relative_to(DATA)
            assert rel.suffix in ('.sur','.3db','.cmp') and rel.parts[0].lower()!='ships'
            assert folder.data_path(rel)==safe(dest)
            if prior is None:
                assert not dest.exists() and name=='hamburg_core'
            before[rel],files[rel] = prior,content

    routes = passages(inv,surfaces)
    assert routes['minimum']>45 and routes['counts']['dyson_medium_box_airlock']==18
    report = dict(baseline=BASELINE,models=models,routes=routes,lab=lab_check(inv,surfaces),
                  unchanged={str(p):sha(p) for p in RULES})
    with tempfile.TemporaryDirectory(dir=safe(OUT),prefix='probe_') as temp:
        probes = []
        for name,raw in surfaces.items():
            path = Path(temp)/(name+'.sur')
            path.write_bytes(raw)
            probes.append(path)
        report['native'] = native_check(probes,'preflight_native.log')
    print('Verified',len(models),'models,',len(files),'file changes,',
          sum(p.suffix=='.sur' for p in files),'SUR. Routes:',len(routes['passages']),routes['minimum'],flush=True)
    return folder,inv,before,files,report


def install(folder,inv,before,files,report):
    changed = []
    try:
        for rel,data in files.items():
            dest = safe(DATA/rel)
            assert (dest.read_bytes() if dest.exists() else None)==before[rel],dest
            changed.append(rel)
            folder.sync_data_file(rel,data)
            assert dest.read_bytes()==data,dest
        verification = verify_game(inv,report)
        receipt = dict(timestamp=datetime.now().astimezone().isoformat(),
                       verified=verification,files={str(DATA/p):dict(
                       before=digest(before[p]) if before[p] else None,after=digest(data))
                       for p,data in files.items()})
        MANIFEST.write_text(json.dumps(report,indent=2),encoding='utf8')
        receipt['manifest'] = sha(MANIFEST)
        RECEIPT.write_text(json.dumps(receipt,indent=2),encoding='utf8')
    except BaseException:
        for rel in reversed(changed):
            dest = safe(DATA/rel)
            if not dest.exists() or not files[rel].startswith(dest.read_bytes()):
                continue
            if before[rel] is None:
                folder.remove_data_file(rel)
                assert not dest.exists()
            else:
                folder.sync_data_file(rel,before[rel])
                assert dest.read_bytes()==before[rel]
        raise
    print('Installed',len(files),verification)


if __name__=='__main__':
    if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode):
        raise SystemExit('Run python -I -B with verification enabled')
    if sys.argv[1:]==['install']:
        install(*prepare())
    elif sys.argv[1:]==['check']:
        prepare()
    else:
        raise SystemExit('Expected check or install')
