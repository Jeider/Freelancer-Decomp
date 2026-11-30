"""Publish three reviewed CMP-only yaw patches after explicit user approval."""
import datetime
import importlib.util
import json
from pathlib import Path
import sys
sys.dont_write_bytecode=True
import bw_wing_weapon_arcs as a
from bw_elite_final_install import checked

OUT=a.OUT;GAME=a.d.GAME;PY=a.PY;ROOT=a.ROOT
sha=a.f.digest

def read(name):return json.loads((OUT/name).read_text('utf8'))

def prepare():
    manifest=read('manifest.json');assert len(manifest['models'])==3
    plan=[];protected={}
    for path in (GAME/'DATA/SHIPS/shiparch.ini',GAME/'DATA/ships/border_world/bw_pir_ships.mat'):
        protected[str(path)]=sha(path)
    for row in manifest['models']:
        model=row['model'];name=model+'.cmp';exp=row['files'][name]
        src=checked(OUT,model+'/'+name);assert sha(src)==exp['sha256']
        live=checked(GAME/'DATA','ships/border_world/'+model+'/'+name)
        source=checked(PY/'assets/ships', 'border_world/'+model+'/'+name)
        assert sha(live)==sha(source)==exp['source_sha256'],('Concurrent model edit',model)
        mp=source.parent/'manifest.json';old=mp.read_bytes();meta=json.loads(old)
        assert meta['files'][name]['sha256']==exp['source_sha256']
        meta['files'][name].update(sha256=exp['sha256'],bytes=src.stat().st_size)
        meta['hardpoint_limits_revision']=dict(source=str(OUT),inward_degrees=15,outward_degrees=60,
            selected_hardpoints=[h['name'] for h in row['changes'].values()],geometry_unchanged=True)
        staged=OUT/model/'pythonlancer_manifest.json';a.save(staged,meta)
        review=Path(row['source_review']);review_export=row['files'][review.name]
        assert sha(review)==review_export['source_sha256']
        for directory in (source.parent,live.parent):
            for p in directory.iterdir():
                if p.is_file() and p.name not in (name,'manifest.json'):protected[str(p)]=sha(p)
        plan.append(dict(model=model,cmp=str(src),sha256=exp['sha256'],before=exp['source_sha256'],
            live=str(live),source=str(source),manifest=str(mp),manifest_before=a.sha_bytes(old),
            manifest_staged=str(staged),manifest_after=sha(staged),review=str(review),
            review_before=review_export['source_sha256'],review_staged=review_export['path'],
            review_after=review_export['sha256']))
    a.save(OUT/'publication_plan.json',dict(models=plan,protected=protected,
        authorization='User: все верно. ставь в DATA. Only CMP copies and their source metadata change.'))
    print('PLAN: three DATA CMPs, matching source CMPs; no INI/code/MAT/SUR changes',flush=True)

def apply():
    plan=read('publication_plan.json');before={}
    assert len(plan['models'])==3 and all(sha(Path(p))==h for p,h in plan['protected'].items())
    backup=checked(OUT,'publication_transaction');assert not backup.exists();backup.mkdir()
    for row in plan['models']:
        for key,oldkey in (('live','before'),('source','before'),('manifest','manifest_before'),('review','review_before')):
            p=Path(row[key]);assert sha(p)==row[oldkey];before[str(p)]=p.read_bytes()
        for key,newkey in (('cmp','sha256'),('manifest_staged','manifest_after'),('review_staged','review_after')):
            assert sha(Path(row[key]))==row[newkey]
        # DATA/source CMP bytes are identical; keep one transient binary backup.
        checked(backup,row['model']+'.cmp').write_bytes(before[row['live']])
        checked(backup,row['model']+'_review.cmp').write_bytes(before[row['review']])
        checked(backup,row['model']+'_manifest.json').write_bytes(before[row['manifest']])
    spec=importlib.util.spec_from_file_location('bw_arc_data_folder',PY/'tools/data_folder.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);data=module.DataFolder(root=GAME)
    touched=[]
    try:
        for row in plan['models']:
            cmp=Path(row['cmp']).read_bytes()
            operations=[('source',cmp),('manifest',Path(row['manifest_staged']).read_bytes()),
                        ('review',Path(row['review_staged']).read_bytes()),('live',cmp)]
            for key,raw in operations:
                p=Path(row[key]);assert p.read_bytes()==before[str(p)]
                touched.append((key,p,a.sha_bytes(raw)))
                if key=='live':data.sync_data_file(p.relative_to(GAME/'DATA'),raw)
                else:p.write_bytes(raw)
                assert sha(p)==a.sha_bytes(raw)
        assert all(sha(Path(p))==h for p,h in plan['protected'].items())
    except Exception:
        for key,p,newhash in reversed(touched):
            assert sha(p) in (newhash,a.sha_bytes(before[str(p)])),('Concurrent edit during transaction',p)
            if key=='live':data.sync_data_file(p.relative_to(GAME/'DATA'),before[str(p)])
            else:p.write_bytes(before[str(p)])
        raise
    report=dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),models=plan['models'],
        authorization=plan['authorization'],installed=True,pythonlancer_updated='CMP copies and manifest metadata only',
        no_code_or_ini_changes=True,no_mat_sur_damage_changes=True,game_launched=False,hashes_verified=True)
    a.save(OUT/'installation.json',report)
    for row in plan['models']:
        for suffix in ('.cmp','_review.cmp','_manifest.json'):checked(backup,row['model']+suffix).unlink()
    backup.rmdir()
    report['transaction_backups_removed']=True
    # Installed model copies live in DATA/source assets; retain review/authoring sources.
    removed=[]
    for row in plan['models']:
        p=checked(OUT,Path(row['cmp']).relative_to(OUT))
        assert sha(p)==sha(Path(row['live']))==row['sha256'];p.unlink();removed.append(str(p))
    report['staging_cmp_removed']=removed;a.save(OUT/'installation.json',report)
    manifest=read('manifest.json');manifest.update(installed=True,game_DATA_written=True,pythonlancer_written=True,
        installed_cmp_paths={r['model']:r['live'] for r in plan['models']},installation_report='installation.json')
    a.save(OUT/'manifest.json',manifest)
    print('PUBLISHED: three CMPs in DATA and source assets; ten mirrored 15/60 degree gun arcs',flush=True)

def register():
    sys.path.insert(0,str(ROOT/'tools'))
    from design_archive import atomic_json,digest
    installed=(OUT/'installation.json').exists()
    registry_path=ROOT/'assets/design/retained_models.json';registry=json.loads(registry_path.read_text('utf8'))
    def rec(p):return dict(path=p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else str(p),sha256=digest(p),bytes=p.stat().st_size)
    for row in read('manifest.json')['models']:
        key='bw_pir_elite2' if row['model']=='bw_pir_vheavy_fighter' else row['model']
        m=next(m for m in registry['models'] if m['model']==key)
        m['hardpoint_source']=rec(Path(row['controls']))
        source=Path(row['source_game']) if installed else Path(row['files'][row['model']+'.cmp']['path'])
        m['hardpoint_provenance']=rec(source)
        m['hardpoint_update_evidence']=rec(OUT/'manifest.json')
        m['status']='installed_verified_read_only' if installed else 'installed_previous_pending_weapon_arc_update'
        if installed:
            m['installed_cmp']=rec(source);m['installation_evidence']=rec(OUT/'installation.json')
            m['release_evidence']=rec(OUT/'manifest.json')
            for asset in m['external_release_assets']:
                if Path(asset['path'])==source:asset.update(rec(source))
        m['notes']='Current wing-gun limits: 15 degrees inward / 60 outward. Mount transforms, geometry, UVs, LOD, rig and SUR unchanged. Latest native Min/Max are in embedded ARCHIVE_authoring_controls.json; preserve them on export.'
    atomic_json(registry_path,registry)
    print('Registered current HP control data for all three Blender archive scenes',flush=True)

if __name__=='__main__':
    {'--plan':prepare,'--apply':apply,'--register':register}[sys.argv[1]]()
