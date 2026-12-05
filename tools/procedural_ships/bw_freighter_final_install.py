"""One authorized BF28 release: source patch + 12 assets; no INI/MAT generation."""
import datetime
import importlib.util
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
import bw_freighter_final as d
import bw_freighter_final_pythonlancer as integration


def checked(path, root):
    path=path.resolve();root=root.resolve()
    assert path.is_relative_to(root) and path!=root
    for p in (path,*path.parents):assert not p.is_symlink() and not p.is_junction(),p
    return path


def plan():
    model=d.ASSETS/(d.NAME+'.cmp');digest=d.f.digest(model)
    assert digest==d.read('validation.json')['cmp_sha256']==d.read('blend_check.json')['cmp_sha256']
    assert d.read('pythonlancer_check.json')['all_references_resolve']
    assert d.read('blend_check.json')['sha256']==d.f.digest(d.OUT/(d.NAME+'.blend'))
    expected={d.NAME+'.cmp',d.NAME+'.sur'} | {d.NAME+'_dmg_'+z+ext for z in d.PARTS for ext in ('.3db','.sur')}
    assert {p.name for p in d.ASSETS.iterdir()}==expected
    files={}
    for name in sorted(expected):
        path=d.ASSETS/name;relative='ships/border_world/'+d.NAME+'/'+name
        target=checked(d.GAME/'DATA'/relative,d.GAME/'DATA')
        source=checked(d.PY/'assets'/relative,d.PY/'assets')
        files[name]=dict(sha256=d.f.digest(path),bytes=path.stat().st_size,data_relative=relative,
            game_before=d.f.digest(target) if target.exists() else None,
            source_before=d.f.digest(source) if source.exists() else None)
    changes=d.read('source_changes.json')
    assert set(changes)=={'world/ship.py',integration.TPL+d.NAME+'.ini'}
    for rel,row in changes.items():
        path=checked(d.PY/rel,d.PY)
        assert (d.f.digest(path) if path.exists() else None)==row['before'],('Concurrent source edit',path)
        assert d.f.digest(integration.STAGE/rel)==row['after']
    protected={str(p):d.f.digest(p) for p in (d.MAT,d.ENV,d.GAME/'DATA/SHIPS/shiparch.ini')}
    data=dict(model=d.NAME,files=files,source_files=changes,protected=protected,
        source_directory=str(d.PY/'assets/ships/border_world'/d.NAME),game_directory=str(d.GAME/'DATA/ships/border_world'/d.NAME),
        authorization='2026-12-03: user explicitly authorizes game file installation and Pythonlancer upgrade',
        generated_shiparch_not_installed=True,new_material_libraries=0)
    d.dump('installation_plan.json',data)
    return data


def apply():
    planned=d.read('installation_plan.json');assert plan()==planned,'Installation plan changed'
    spec=importlib.util.spec_from_file_location('bf28_data_folder',d.PY/'tools/data_folder.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    folder=module.DataFolder(root=d.GAME)
    rollback=[]
    try:
        for rel,row in planned['source_files'].items():
            path=d.PY/rel;before=path.read_bytes() if path.exists() else None
            rollback.append(('source',path,before));path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes((integration.STAGE/rel).read_bytes());assert d.f.digest(path)==row['after']
        for name,row in planned['files'].items():
            data=(d.ASSETS/name).read_bytes();relative=row['data_relative'];source=d.PY/'assets'/relative
            rollback.append(('source',source,source.read_bytes() if source.exists() else None))
            source.parent.mkdir(parents=True,exist_ok=True);source.write_bytes(data);assert d.f.digest(source)==row['sha256']
            target=folder.data_path(relative)
            rollback.append(('data',relative,target.read_bytes() if target.exists() else None))
            folder.sync_data_file(relative,data);assert d.f.digest(target)==row['sha256']
        assert all(d.f.digest(Path(p))==h for p,h in planned['protected'].items())
    except Exception:
        for kind,path,before in reversed(rollback):
            if kind=='data':
                if before is None:folder.remove_data_file(path)
                else:folder.sync_data_file(path,before)
            elif before is None:path.unlink(missing_ok=True)
            else:path.write_bytes(before)
        raise
    result=dict(planned,utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),installed=True,
        installed_hashes_verified=True,pythonlancer_sources_applied=True,live_ini_unchanged=True,shared_mat_unchanged=True,
        game_launched=False,rollback_copies_retained=False)
    d.dump('installation.json',result)
    d.dump('release_manifest.json',dict(result,blend_sha256=d.f.digest(d.OUT/(d.NAME+'.blend'))))
    print('INSTALLED 12 assets in DATA and Pythonlancer; two source files updated. INI/MAT unchanged.',flush=True)


def cleanup():
    receipt=d.read('installation.json');assert receipt['installed_hashes_verified']
    removed=[]
    for name,row in receipt['files'].items():
        assert d.f.digest(d.GAME/'DATA'/row['data_relative'])==row['sha256']
        assert d.f.digest(d.PY/'assets'/row['data_relative'])==row['sha256']
        path=checked(d.ASSETS/name,d.ASSETS)
        if path.exists():assert d.f.digest(path)==row['sha256'];path.unlink();removed.append(str(path))
    receipt['staging_binaries_removed']=removed;d.dump('installation.json',receipt)
    print('Verified new release staging binaries removed; all working prototypes and Blender sources preserved.',flush=True)


def lod_plan():
    revision = d.OUT / 'lod_revision'
    model = revision / (d.NAME + '.cmp')
    validation = json.loads((revision / 'validation.json').read_text('utf8'))
    native = json.loads((revision / 'native_loader_check.json').read_text('utf8'))
    atlas = json.loads((revision / 'atlas.json').read_text('utf8'))
    digest = d.f.digest(model)
    assert digest == validation['sha256']
    assert validation['lod_triangles'] == [42585, 14629, 794]
    assert any(row['sha256'] == digest and row['expected_missing'] == 0 for row in native['models'])

    _, nodes = d.tree(d.MAT)
    leaves = {path.lower(): node.blob for path, node in d.f.mesh.walk(nodes)}
    for name, value in atlas['fields_hex'].items():
        suffix = '/material library/' + atlas['material'] + '/' + name.lower()
        matches = [blob for path, blob in leaves.items() if path.endswith(suffix)]
        assert matches == [bytes.fromhex(value)], ('Shared MAT field mismatch', name)
    suffix = '/texture library/' + atlas['texture'] + '/mips'
    matches = [blob for path, blob in leaves.items() if path.endswith(suffix)]
    assert len(matches) == 1 and hashlib.sha256(matches[0]).hexdigest() == atlas['dds_sha256']

    relative = 'ships/border_world/' + d.NAME + '/' + model.name
    target = checked(d.GAME / 'DATA' / relative, d.GAME / 'DATA')
    source = checked(d.PY / 'assets' / relative, d.PY / 'assets')
    previous = '42c632850c65e4eaeae49da9e45a01cf2fae3dcfacd654d4c932f37eebb25673'
    assert d.f.digest(target) == d.f.digest(source) == previous, 'Reconcile current CMP edits before installing'
    protected_paths = [d.MAT, d.ENV, d.GAME / 'DATA/SHIPS/shiparch.ini',
                       d.PY / 'world/ship.py', d.PY / integration.TPL / (d.NAME + '.ini')]
    for directory in (target.parent, source.parent):
        protected_paths.extend(path for path in directory.iterdir() if path.is_file() and path.name != model.name)
    return dict(model=str(model), sha256=digest, previous_sha256=previous,
                game=str(target), source=str(source), data_relative=relative,
                protected={str(path): d.f.digest(path) for path in protected_paths},
                lod_triangles=validation['lod_triangles'], shared_atlas_verified=True,
                authorization='2026-12-03: user says shared MAT is updated; install CMP')


def lod_prepare():
    data = lod_plan()
    d.prototype.native.dump(d.OUT / 'lod_revision/installation_plan.json', data)
    print('READY: one CMP in DATA and Pythonlancer assets; user MAT/atlas verified.', flush=True)


def lod_apply():
    revision = d.OUT / 'lod_revision'
    planned = json.loads((revision / 'installation_plan.json').read_text('utf8'))
    assert lod_plan() == planned, 'Installation inputs changed'
    spec = importlib.util.spec_from_file_location('bf28_data_folder', d.PY / 'tools/data_folder.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    folder = module.DataFolder(root=d.GAME)
    target, source = Path(planned['game']), Path(planned['source'])
    old_target, old_source = target.read_bytes(), source.read_bytes()
    data = Path(planned['model']).read_bytes()
    try:
        source.write_bytes(data)
        folder.sync_data_file(planned['data_relative'], data)
        assert d.f.digest(source) == d.f.digest(target) == planned['sha256']
    except Exception:
        source.write_bytes(old_source)
        folder.sync_data_file(planned['data_relative'], old_target)
        raise
    assert all(d.f.digest(Path(path)) == digest for path, digest in planned['protected'].items())
    result = dict(planned, utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  installed=True, installed_hashes_verified=True, shared_mat_unchanged=True,
                  live_ini_unchanged=True, sur_damage_unchanged=True, pythonlancer_code_unchanged=True,
                  new_material_libraries_installed=0, game_launched=False, rollback_copies_retained=False)
    d.prototype.native.dump(revision / 'installation.json', result)
    print('INSTALLED CMP: crown fix and 794-triangle LOD2; both SHA256 verified. MAT/INI/SUR/damage unchanged.', flush=True)


def uv_plan():
    revision = d.OUT.parent / 'prototypes/bf28_cmp_08'
    model = revision / (d.NAME + '.cmp')
    read = lambda name: json.loads((revision / name).read_text('utf8'))
    validation, blend, native = [read(name) for name in ('validation.json', 'blend_check.json', 'native_loader_check.json')]
    digest = d.f.digest(model)
    assert digest == validation['cmp_sha256'] == blend['cmp_sha256'] == native['cmp_sha256']
    assert blend['sha256'] == d.f.digest(revision / (d.NAME + '.blend'))
    assert native['passed'] and native['old_lod2_projection_coordinates_match']
    assert validation['hardpoints'] == 59 and validation['native_controls_exact']
    assert validation['lod_triangles'] == [43189, 15089, 794]

    atlas = read('atlas.json')
    _, nodes = d.tree(d.MAT)
    leaves = {path.lower(): node.blob for path, node in d.f.mesh.walk(nodes)}
    for name, value in atlas['fields_hex'].items():
        suffix = '/material library/' + atlas['material'] + '/' + name.lower()
        assert [blob for path, blob in leaves.items() if path.endswith(suffix)] == [bytes.fromhex(value)]
    suffix = '/texture library/' + atlas['texture'] + '/mips'
    payloads = [blob for path, blob in leaves.items() if path.endswith(suffix)]
    assert len(payloads) == 1 and payloads[0].startswith(b'DDS ')
    installed_atlas = hashlib.sha256(payloads[0]).hexdigest()
    previous_atlas = json.loads((d.OUT / 'lod_revision/atlas.json').read_text('utf8'))['dds_sha256']
    assert installed_atlas in (previous_atlas, atlas['dds_sha256']), 'Reconcile user LOD atlas edits'

    relative = 'ships/border_world/' + d.NAME + '/' + model.name
    target = checked(d.GAME / 'DATA' / relative, d.GAME / 'DATA')
    source = checked(d.PY / 'assets' / relative, d.PY / 'assets')
    previous = read('manifest.json')['source_cmp_sha256']
    assert d.f.digest(target) == d.f.digest(source) == previous, 'Reconcile current CMP edits before installing'
    protected = [d.MAT, d.ENV, d.GAME / 'DATA/SHIPS/shiparch.ini',
                 d.PY / 'world/ship.py', d.PY / integration.TPL / (d.NAME + '.ini')]
    for directory in (target.parent, source.parent):
        protected.extend(p for p in directory.iterdir() if p.is_file() and p.name != model.name)
    return dict(model=str(model), sha256=digest, previous_sha256=previous,
        game=str(target), source=str(source), data_relative=relative,
        protected={str(p): d.f.digest(p) for p in protected}, lod_triangles=validation['lod_triangles'],
        shared_atlas_sha256=installed_atlas, atlas_manual_update_pending=installed_atlas != atlas['dds_sha256'],
        replacement_dds=str(revision / (atlas['material'] + '.dds')),
        authorization='2026-12-03: user explicitly requests installation of CMP08 UV revision; MAT stays user-maintained')


def uv_prepare():
    data = uv_plan()
    d.prototype.native.dump(d.OUT.parent / 'prototypes/bf28_cmp_08/installation_plan.json', data)
    print('READY: one CMP in DATA and Pythonlancer assets. Manual LOD atlas pending:', data['atlas_manual_update_pending'], flush=True)


def uv_apply():
    revision = d.OUT.parent / 'prototypes/bf28_cmp_08'
    planned = json.loads((revision / 'installation_plan.json').read_text('utf8'))
    assert uv_plan() == planned, 'Installation inputs changed'
    spec = importlib.util.spec_from_file_location('bf28_data_folder', d.PY / 'tools/data_folder.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    folder = module.DataFolder(root=d.GAME)
    target, source = Path(planned['game']), Path(planned['source'])
    old_target, old_source = target.read_bytes(), source.read_bytes()
    data = Path(planned['model']).read_bytes()
    try:
        source.write_bytes(data)
        folder.sync_data_file(planned['data_relative'], data)
        assert d.f.digest(source) == d.f.digest(target) == planned['sha256']
        cache = d.ROOT / 'out/ship_design/tool_cache/bw_freighter_native'
        env = dict(os.environ)
        env['PATH'] = str(d.GAME / 'bin') + ';' + env['PATH']
        native = subprocess.run([str(cache / 'check.exe'), str(cache / 'dacom.ini'), str(target), '0'],
            cwd=cache, env=env, capture_output=True, timeout=45)
        (revision / 'installed_native.log').write_bytes(native.stdout + native.stderr)
        native.check_returncode()
    except Exception:
        source.write_bytes(old_source)
        folder.sync_data_file(planned['data_relative'], old_target)
        raise
    assert all(d.f.digest(Path(path)) == digest for path, digest in planned['protected'].items())
    result = dict(planned, utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), installed=True,
        installed_hashes_verified=True, installed_native_check_passed=True,
        shared_mat_unchanged=True, live_ini_unchanged=True, sur_damage_unchanged=True,
        pythonlancer_code_unchanged=True, game_launched=False, rollback_copies_retained=False,
        archive_unchanged=True)
    d.prototype.native.dump(revision / 'installation.json', result)
    print('INSTALLED CMP08 in DATA and Pythonlancer assets; hashes and native loading verified. MAT unchanged.', flush=True)


if __name__=='__main__':
    {'--plan':plan,'--apply':apply,'--cleanup':cleanup,
     '--lod-plan':lod_prepare,'--lod-apply':lod_apply,
     '--uv-plan':uv_prepare,'--uv-apply':uv_apply}[sys.argv[1]]()
