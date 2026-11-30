"""Publish the requested exhaust correction for the already installed BW ship.

Only CMP/source manifests and editable review files change. DATA writes use
DataFolder; shiparch, shared MAT, SUR, damage models and other HPs are protected.
"""
import argparse,copy,datetime,json
from pathlib import Path
import sys
sys.dont_write_bytecode=True
import numpy as np
import bw_elite_final as d
import rh_engine_exhaust_alignment as alignment
from bw_elite_final_install import checked,data_api

OUT=d.OUT/'exhaust_alignment'
PY=d.GAME/'Assets/Pythonlancer'
SOURCE=PY/'assets/ships/border_world/bw_pir_elite'
REL='ships/border_world/bw_pir_elite/bw_pir_elite.cmp'
def read(name):return json.loads((OUT/name).read_text(encoding='utf8'))
def plan():
    m=read('manifest.json');staged=OUT/'bw_pir_elite.cmp';info=m['files'][staged.name]
    assert d.f.digest(staged)==info['sha256']
    live=checked(d.GAME/'DATA',REL);source=checked(SOURCE,live.name)
    assert d.f.digest(live)==d.f.digest(source)==info['source_sha256']
    targets={k:np.array(v['after']) for k,v in m['changes'].items()}
    alignment.check_exact(d.tree(live)[1],d.tree(staged)[1],info['private_resources'],targets,('Sc_extend wing',0))
    review=d.OUT/'bw_pir_elite_review_open.cmp';ri=m['files'][review.name]
    assert d.f.digest(review)==ri['source_sha256'] and d.f.digest(OUT/review.name)==ri['sha256']
    alignment.check_exact(d.tree(review)[1],d.tree(OUT/review.name)[1],ri['private_resources'],targets,None)
    blend=read('blend_check.json');assert d.f.digest(d.OUT/'bw_pir_elite.blend')==blend['source_sha256']
    assert d.f.digest(OUT/'bw_pir_elite.blend')==blend['sha256'] and blend['saved_reopened']
    protected={p:d.f.digest(p) for p in (d.MAT,d.ENV,d.GAME/'DATA/SHIPS/shiparch.ini')}
    protected.update({p:d.f.digest(p) for p in live.parent.iterdir() if p.is_file() and p!=live})
    sm=json.loads((SOURCE/'manifest.json').read_text(encoding='utf8'))
    assert len(sm['files'])==14 and all(Path(n).suffix!='.mat' for n in sm['files'])
    for n,v in sm['files'].items():assert d.f.digest(SOURCE/n)==v['sha256']
    sm['files'][live.name]=dict(sha256=info['sha256'],bytes=staged.stat().st_size)
    sm['revision']='exhaust_alignment'
    d.dump(OUT/'installation_plan.json',dict(cmp_before=info['source_sha256'],cmp_after=info['sha256'],
        protected={str(p):h for p,h in protected.items()},source_files=[str(source),str(SOURCE/'manifest.json')],
        active_ini_written=False,shared_mat_written=False,unchanged_hp=54))
    print('PLAN: same installed BW ship, only exhaust CMP and matching source/review/Blender; 54 other HP exact.',flush=True)
    return m,staged,live,source,review,sm,protected
def apply():
    m,staged,live,source,review,sm,protected=plan()
    data=data_api()(root=d.GAME)
    payload=staged.read_bytes();source_manifest=SOURCE/'manifest.json'
    before={p:p.read_bytes() for p in (live,source,source_manifest)}
    try:
        source.write_bytes(payload);source_manifest.write_text(json.dumps(sm,indent=2)+'\n',encoding='utf8')
        data.sync_data_file(REL,payload)
        assert live.read_bytes()==source.read_bytes()==payload
        assert all(d.f.digest(p)==h for p,h in protected.items())
    except BaseException:
        data.sync_data_file(REL,before[live]);source.write_bytes(before[source]);source_manifest.write_bytes(before[source_manifest]);raise
    review.write_bytes((OUT/review.name).read_bytes())
    (d.OUT/'bw_pir_elite.blend').write_bytes((OUT/'bw_pir_elite.blend').read_bytes())
    cmp_hash=d.f.digest(live);review_hash=d.f.digest(review)
    # Keep the original construction evidence and add the proved local HP revision.
    build=d.read('build.json');d.dump(OUT/'previous_build.json',build)
    ci=m['files'][live.name];ri=m['files'][review.name]
    build.update(cmp_sha256=cmp_hash,review_sha256=review_hash,salt=ci['export_salt'],review_salt=ri['export_salt'],
        resources={k:ci['private_resources'].get(v,v) for k,v in build['resources'].items()},
        review_resources={k:ri['private_resources'].get(v,v) for k,v in build['review_resources'].items()},hardpoint_revision=str(OUT/'manifest.json'))
    d.dump(d.OUT/'build.json',build)
    validation=d.read('validation.json');validation.update(cmp_sha256=cmp_hash,hp_subtrees_byte_exact=False,
        unchanged_hardpoints_byte_exact=54,requested_exhaust_positions_changed=3,hardpoint_revision=str(OUT/'manifest.json'))
    d.dump(d.OUT/'validation.json',validation)
    preview=d.read('review.json');preview['cmp_sha256']=cmp_hash;preview['hardpoints']=d.hardpoints(d.tree(live)[1],('Sc_extend wing',0));d.dump(d.OUT/'review.json',preview)
    bc=d.read('blend_check.json');latest=read('blend_check.json');bc.update(sha256=latest['sha256'],cmp_sha256=cmp_hash,max_hp_error=latest['max_hp_error'],hardpoint_revision=str(OUT/'manifest.json'));d.dump(d.OUT/'blend_check.json',bc)
    for filename in ('source_assets.json','release_manifest.json'):
        report=d.read(filename);report['files'][live.name].update(sha256=cmp_hash,bytes=len(payload))
        report.update(hardpoint_revision=str(OUT/'manifest.json'))
        if filename=='release_manifest.json':report.update(cmp_sha256=cmp_hash,review_cmp_sha256=review_hash,blend_sha256=latest['sha256'])
        d.dump(d.OUT/filename,report)
    m.update(installed=True,canonical_source_updated=True,review_updated=True,blend_updated=True,
        active_ini_written=False,shared_mat_written=False,game_launched=False,
        installed_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),protected={str(p):h for p,h in protected.items()})
    for name,info in m['files'].items():info['path']=str(live if name==live.name else review)
    d.dump(OUT/'manifest.json',m)
    for name in (live.name,review.name,'bw_pir_elite.blend'):
        path=checked(OUT,name);assert d.f.digest(path)==d.f.digest(live if name==live.name else review if name==review.name else d.OUT/name);path.unlink()
    page=d.OUT/'collision_groups/index.html';page.write_text(page.read_text(encoding='utf8').replace(staged.as_uri(),live.as_uri()),encoding='utf8')
    d.dump(OUT/'installation.json',dict(cmp_sha256=cmp_hash,review_sha256=review_hash,hashes_verified=True,
        temporary_binaries_removed=True,game_launched=False,active_ini_written=False,shared_mat_written=False))
    print('EXHAUST CMP INSTALLED AND VERIFIED; source, review and Blender updated. No INI/MAT/SUR changes.',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');a=p.parse_args();apply() if a.apply else plan()
