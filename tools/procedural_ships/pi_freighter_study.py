"""Native references for a Titan-family freighter brief; no new art or model."""
import hashlib
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image

import pi_family_audit as p

a, b, layout = p.a, p.b, p.layout
OUT = p.OUT / 'freighter'
REFS = p.OUT / 'references' / 'freighter'
CAMERAS = [b.CAMS[i] for i in (0, 1, 2, 3)]


def main():
    free = shutil.disk_usage(p.OUT).free
    if free < 512*1024**2:
        raise OSError('Insufficient space for native reference sheets')
    OUT.mkdir(parents=True, exist_ok=True)
    REFS.mkdir(parents=True, exist_ok=True)
    active, sources = p.active_ships()
    assets, loaded, records = {}, {}, {}

    def pin(path):
        path = Path(path).resolve()
        assets[path.as_posix()] = dict(path=path.as_posix(), sha256=a.sha(path))

    for path in [a.source.GAME/'bin/freelancer.ini']+sources:
        pin(path)
    for alias in ['co_elite2', 'bw_freighter', 'ku_fighter', 'ku_freighter']:
        row = active[alias]
        spec = dict(model=row['da_archetype'][0].replace('\\','/'),
                    materials=[s.replace('\\','/') for s in row['material_library']])
        for path in [a.source.DATA/spec['model'], a.source.DATA/row['cockpit'][0]] + [a.source.DATA/s for s in spec['materials']]:
            pin(path)
        scene, mats, stats = a.source.load(spec)
        scene = [dict(g, part=g['part'].lower()) for g in scene]
        _, nodes = a.source.mesh.read_tree((a.source.DATA/spec['model']).read_bytes())
        flat = {s.lower(): n.blob for s,n in a.source.mesh.walk(nodes)}
        constructs = a.full.constructs(flat)
        channels = a.full.channels(flat, constructs)
        wing = [c for c in channels if c['script']==a.SCRIPT]
        invalid = [c for c in wing if not c['native_size_valid'] or not c['bound_joint'] or c.get('parent_mismatch')]
        assert not invalid, (alias, invalid)
        record = dict(path=spec['model'],constructs=constructs,channels=channels)
        flight = a.motion.scene_at(record,scene,0,a.SCRIPT) if wing else scene
        center,radius = layout.frame(flight)
        glass = [g for g in flight if 'glass' in mats[g['material']]['name'].lower()]
        cc,cr = layout.frame(glass)
        used = {g['material'] for g in flight}
        loaded[alias] = dict(scene=flight,mats=mats,center=center,radius=radius,glass=glass,cc=cc,cr=cr)
        records[alias] = dict(alias=alias,spec=spec,archetype=row,source_sha256=stats['sha256'],
            source_stats=stats,flight_bounds=layout.bounds(flight),glass_bounds=layout.bounds(glass),
            constructs=constructs,channels=channels,
            used_materials=[dict(name=mats[mid]['name'],texture=mats[mid]['texture']) for mid in sorted(used)])
        if alias!='co_elite2':
            layout.sheet(REFS/(alias+'_flight.jpg'), [[(name,a.source.render(flight,mats,center,radius,cam,430,'texture'))
                for cam,name in CAMERAS[i:i+2]] for i in (0,2)], 2,alias+' / EXISTING MODEL / EXTENDED FLIGHT',
                'Source study only / no geometry edits / software shading',size=430)
        print(alias,'flight',np.round(records[alias]['flight_bounds']['dimensions'],3).tolist(),flush=True)
    roles=[('co_elite2','PRIMARY STYLE: TITAN'),('bw_freighter','SECONDARY: FREIGHTER PROPORTIONS'),
           ('ku_freighter','SECONDARY: HULL INTEGRATION ONLY')]
    layout.sheet(REFS/'reference_roles.jpg', [[(label+' / '+view,a.source.render(loaded[k]['scene'],loaded[k]['mats'],
        loaded[k]['center'],loaded[k]['radius'],cam,440,'clay')) for k,label in roles]
        for cam,view in [CAMERAS[0],CAMERAS[2],CAMERAS[3]]],3,
        'REFERENCE ROLES / PRIMARY = EXTENDED TITAN FAMILY / NOT A NEW DESIGN',
        'Each model framed individually; compare proportions, not absolute scale.',size=440)
    cc_radius=max(loaded[k]['cr'] for k in ['co_elite2','ku_fighter','ku_freighter'])*1.6
    layout.sheet(REFS/'cockpit_donors.jpg', [[(k+' / '+view,a.source.render(loaded[k]['scene'],loaded[k]['mats'],
        loaded[k]['cc'],cc_radius,cam,430,'texture')) for cam,view in [CAMERAS[0],CAMERAS[2]]]
        for k in ['co_elite2','ku_fighter','ku_freighter']],2,
        'NATIVE COCKPITS / SAME UNIT SCALE / WHOLE MODELS CROPPED',
        'Cabin boundary has not been extracted; user specifies KU fighter origin.',size=430)
    base=b.points(loaded['co_elite2']['glass'])
    for k,item in loaded.items():
        other=b.points(item['glass'])
        dist=np.linalg.norm(base[:,None,:]-other[None,:,:],axis=2)
        records[k]['glass_symmetric_vertex_distance_vs_titan']=max(float(dist.min(0).max()),float(dist.min(1).max()))
    cap_path=a.source.DATA/'ships/kusari/ku_capships.mat'
    pin(cap_path)
    cap_mats=a.source.material_table([cap_path])
    b.texture_sheet(cap_mats,REFS/'ku_capships_textures.jpg','KU_CAPSHIPS / USER-REQUESTED MATERIAL SOURCE')
    cap_rows=[dict(name=m['name'],texture=m['texture'],size=list(m['image'].size) if m['image'] else None,
                  image_pixels_sha256=hashlib.sha256(m['image'].tobytes()).hexdigest() if m['image'] else None)
              for m in cap_mats.values()]
    b.write(OUT/'source_audit.json',dict(ships=records,ku_capships=cap_rows))
    manifest=dict(date='2026-11-26',purpose='Design brief and native reference study only',
        hierarchy=['Extended Titan family: primary identity and shape language',
                   'BW freighter: secondary longitudinal cargo massing and proportions',
                   'KU fighter: specified cockpit donor, retain Titan-family native appearance',
                   'KU freighter: selective hull/cockpit/cargo study, no thin Japanese wings',
                   'KU capships: requested exterior material source'],
        sources=list(assets.values()),sources_unchanged=all(a.sha(Path(v['path']))==v['sha256'] for v in assets.values()),
        images=[dict(path=q.as_posix(),sha256=a.sha(q)) for q in sorted(REFS.glob('*.jpg'))],
        disk_free_before=free,concept_images_generated=0,models_authored=0,installed=False)
    assert manifest['sources_unchanged']
    b.write(OUT/'manifest.json',manifest)
    print('glass distances:',{k:r['glass_symmetric_vertex_distance_vs_titan'] for k,r in records.items()})
    print('capship textures:',[(r['texture'],r['size']) for r in cap_rows])


def materials():
    caps=a.source.material_table([a.source.DATA/'ships/kusari/ku_capships.mat'])
    play=a.source.material_table([a.source.DATA/'ships/kusari/ku_playerships.mat'])
    chosen={'k_panel01_256.tga','k_panel02.tga','k_panel03.tga','k_panel_trim.tga','engine_grill01.tga'}
    used={mid for mid,m in caps.items() if m['texture'] in chosen}
    b.texture_sheet(caps,REFS/'ku_capships_hull_textures.jpg','KU_CAPSHIPS / HULL PANELS, TRIM AND ENGINE GRILLE',used)
    def digests(mats):
        return {m['texture']:hashlib.sha256(m['image'].tobytes()).hexdigest()
                for m in mats.values() if m['image'] is not None}
    cd,pd=digests(caps),digests(play)
    comparison={t:dict(present_in_capships=t in cd,present_in_playerships=t in pd,
                       same_decoded_pixels=t in cd and t in pd and cd[t]==pd[t]) for t in sorted(chosen)}
    b.write(OUT/'material_comparison.json',comparison)
    manifest=json.loads((OUT/'manifest.json').read_text(encoding='utf8'))
    manifest['sources_unchanged']=all(a.sha(Path(v['path']))==v['sha256'] for v in manifest['sources'])
    assert manifest['sources_unchanged']
    manifest['images']=[dict(path=q.as_posix(),sha256=a.sha(q)) for q in sorted(REFS.glob('*.jpg'))]
    b.write(OUT/'manifest.json',manifest)
    print(json.dumps(comparison))


def cockpits():
    """Current donor cabins for the user's explicitly authorized cockpit alternatives."""
    target=REFS/'cockpit_choices'
    target.mkdir(parents=True,exist_ok=True)
    active,_=p.active_ships()
    reports=[]
    for alias in ['ku_freighter','ku_elite']:
        row=active[alias]
        spec=dict(model=row['da_archetype'][0].replace('\\','/'),
                  materials=[s.replace('\\','/') for s in row['material_library']])
        scene,mats,stats=a.source.load(spec)
        scene=[dict(g,part=g['part'].lower()) for g in scene]
        _,nodes=a.source.mesh.read_tree((a.source.DATA/spec['model']).read_bytes())
        flat={s.lower():n.blob for s,n in a.source.mesh.walk(nodes)}
        joints=a.full.constructs(flat)
        channels=a.full.channels(flat,joints)
        scene=a.motion.scene_at(dict(path=spec['model'],constructs=joints,channels=channels),scene,0,a.SCRIPT)
        glass=[g for g in scene if 'glass' in mats[g['material']]['name'].lower()]
        center,radius=layout.frame(glass)
        layout.sheet(target/(alias+'.jpg'),[[(name,a.source.render(scene,mats,center,radius*1.55,cam,520,'texture'))
            for cam,name in [b.CAMS[0],b.CAMS[2],b.CAMS[4]]]],3,
            alias.upper()+' / ACTUAL NATIVE COCKPIT / FRONT 3-4, SIDE, FRONT',
            'Camera crop only. Glazing/frame and nearby shell unchanged. This is a cockpit donor, not a whole-ship style donor.',size=520)
        paths=[a.source.DATA/spec['model'],a.source.DATA/row['cockpit'][0]]+[a.source.DATA/s for s in spec['materials']]
        reports.append(dict(alias=alias,spec=spec,source_sha256=stats['sha256'],glass_bounds=layout.bounds(glass),
            glass_triangles=sum(len(g['corners']) for g in glass),
            sources=[dict(path=q.as_posix(),sha256=a.sha(q)) for q in paths],
            reference=(target/(alias+'.jpg')).as_posix()))
    b.write(target/'sources.json',dict(date='2026-11-26',reason='User permits ku_freighter and ku_elite cockpit experiments',
        references=reports,model_authored=False,installed=False))
    print(json.dumps([dict(alias=r['alias'],reference=r['reference']) for r in reports]))


if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1] in ('materials','cockpits'):
        globals()[sys.argv[1]]()
    else:
        main()
        materials()
