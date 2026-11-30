"""Accepted ELITE2 B04/06 -> offline bw_pir_vheavy_fighter release."""
import copy, json, secrets, shutil, struct, sys
from pathlib import Path
import numpy as np
import bw_elite_final as elite
import bw_elite_final_build as eb
import bw_elite2_b04_06 as prototype
from rh_pir_elite_build import salt_tree

f=elite.f
ROOT=elite.ROOT
NAME='bw_pir_vheavy_fighter'
OUT=ROOT/'out/ship_design/bw_family/vheavy_fighter'/NAME
SOURCE=OUT/'source'
ASSETS=OUT/'assets'
PY=elite.GAME/'Assets/Pythonlancer'
ELITE_ASSETS=PY/'assets/ships/border_world/bw_pir_elite'
MAT,ENV,ATLAS,SWITCHES=elite.MAT,elite.ENV,elite.ATLAS,elite.SWITCHES
PARTS,ANCHORS=elite.PARTS,elite.ANCHORS
NEW_ZONES=('port_wing02','star_wing02')
REUSED_ZONES=tuple(z for z in PARTS if z not in NEW_ZONES)
dump,tree,packed,points,world,hardpoints,runtime,visual,s64=(getattr(elite,k) for k in
 ('dump','tree','packed','points','world','hardpoints','runtime','visual','s64'))

def read(name):return json.loads((OUT/name).read_text('utf8'))
def count(parts):return sum(len(g['corners']) for gs in parts.values() for g in gs)
def physical(name):
    if 'sidebar' in name:return name.replace('_sidebar','_wing01')
    return elite.physical(name)

def protect():
    paths=[prototype.OUT/prototype.REVIEW,prototype.OUT/prototype.ANIMATED,
      prototype.OUT/'geometry.json',prototype.OUT/'bw_pir_elite2_b04.blend',MAT,ENV,
      elite.GAME/'DATA/SHIPS/shiparch.ini',elite.SOURCE/'original.cmp',elite.SOURCE/'original.sur',
      elite.OUT/'input.json',elite.OUT/'medium_world.json',elite.OUT/'minimum_world.json',
      elite.OUT/'projectors.json',ELITE_ASSETS/'bw_pir_elite.cmp']
    paths += [ELITE_ASSETS/('bw_pir_elite_dmg_'+z+ext) for z in REUSED_ZONES for ext in ('.3db','.sur')]
    return {str(p):f.digest(p) for p in paths}

def prepare():
    assert shutil.disk_usage(ROOT).free>3*1024**3
    OUT.mkdir(parents=True,exist_ok=True);SOURCE.mkdir(exist_ok=True);ASSETS.mkdir(exist_ok=True)
    before=protect()
    if (OUT/'source_manifest.json').exists():assert read('source_manifest.json')['protected']==before,'Source changed; inspect edits'
    for name,path in [('user_review.cmp',prototype.OUT/prototype.REVIEW),('accepted_animated.cmp',prototype.OUT/prototype.ANIMATED),
                      ('original.cmp',elite.SOURCE/'original.cmp'),('original.sur',elite.SOURCE/'original.sur')]:
        target=SOURCE/name
        if target.exists():assert f.digest(target)==f.digest(path)
        else:shutil.copyfile(path,target)
    header,nodes=tree(SOURCE/'accepted_animated.cmp');_,edited=tree(SOURCE/'user_review.cmp')
    # Latest static review is authoritative for manually edited hardpoints.
    hps=hardpoints(edited);assert len(hps)==57
    elite.set_hardpoints(nodes,hps)
    (OUT/'authoring_animated.cmp').write_bytes(f.mesh.write_tree(header,nodes))
    data=json.loads((prototype.OUT/'geometry.json').read_text('utf8'))
    old={o['name']:o for o in elite.read('input.json')['objects']}
    unchanged=[o['name'] for o in data['objects'] if o['name'] in old and o['groups']==old[o['name']]['groups']]
    near=world(nodes,('Sc_extend wing',0));reference=world(edited)
    from bw_elite_final_check import same
    for owner in near:same(near[owner],reference[owner])
    _,en=tree(ELITE_ASSETS/'bw_pir_elite.cmp');ew=world(en,('Sc_extend wing',0));eh=hardpoints(en,('Sc_extend wing',0))
    for z in REUSED_ZONES:
        same(near[visual(z)],ew[visual(z)])
        for k in ('position','orientation'):assert np.allclose(hps[ANCHORS[z].lower()][k],eh[ANCHORS[z].lower()][k],atol=2e-6)
    materials=f.audit.material_table([MAT,ENV]);images={};td=OUT/'textures';td.mkdir(exist_ok=True)
    used={g['material'] for gs in near.values() for g in gs}|{f.mesh.crc(ATLAS),elite.DM,elite.EQ}
    for mid in used:
        mat=materials[mid];entry={k:v for k,v in mat.items() if k!='image'}
        if mat['image'] is not None:
            path=td/(mat['texture'].rsplit('.',1)[0]+'.png');mat['image'].save(path);entry['image_path']=str(path)
        images[str(mid)]=entry
    dump(OUT/'input.json',dict(objects=data['objects'],parts=near,materials=images,hardpoints=hps,
        unchanged_objects=unchanged,damage_material=elite.DM,equipment_material=elite.EQ))
    # SciPy runs in the project Python, not in Blender's isolated Python.
    obs={o['name']:o for o in data['objects']};proxies={}
    selections=[('Native_cockpit_shell_and_frame',12),('Canopy_seat_and_forward_belly',10),
        ('Spear_nose_paired_intakes',12),('Octagonal_upper_fuselage_oblique_cheek_grilles',18),
        ('Detailed_native_profile_keel',9),('Compact_lower_gondola_without_oversized_base',14)]
    selections += [(label+suffix,limit) for label in ('Port','Starboard') for suffix,limit in
        [('_Short_B04_arch',9),('_Wing_receiver_local_land',8),('_Lower_local_wing_land',10)]]
    selections += [(o['name'],15) for o in data['objects'] if 'Lower_wide_ribbed_wing' in o['name']]
    for name,limit in selections:proxies[name]=eb.convex(obs[name]['groups'],limit)
    dump(OUT/'far_proxies.json',proxies)
    dump(OUT/'source_manifest.json',dict(protected=before,hp_authority=str(prototype.OUT/prototype.REVIEW),
        source_revision='B04/06',unchanged_elite_objects=len(unchanged),reused_damage_zones=REUSED_ZONES,
        shared_material=str(MAT),live_DATA_written=False))
    assert protect()==before
    print('PREPARED',count(near),'triangles;',len(hps),'HP;',len(unchanged),'unchanged elite objects',flush=True)

def wire_lines():
    # Reuse the established hull lines; replace lower contours and add the full
    # bent sidebar profile to its static detachable upper-wing owner.
    lines={k:v['world'] for k,v in elite.read('wire.json')['parts'].items()}
    objects=read('input.json')['objects']
    from scipy.spatial import ConvexHull
    for side,label in ((-1,'port'),(1,'star')):
        zone=label+'_wing02';owner=PARTS[zone]
        wing=next(o for o in objects if o['owner']==visual(zone) and 'pylon' not in o['name'])
        p=points(wing['groups']);q=p[ConvexHull(p[:,[0,2]]).vertices];q[:,1]=np.median(p[:,1])
        lines[owner]=[[a,b] for a,b in zip(q,np.roll(q,-1,axis=0))]
        bar=next(o for o in objects if o['owner']=='bw_'+label+'_sidebar_lod1');p=points(bar['groups'])
        # Cross sections at actual authored profile changes, preserving the elbow.
        ys=sorted(set(p[:,1].round(3)));sections=[]
        for y in ys:
            row=p[abs(p[:,1]-y)<.0006]
            if len(row)<4:continue
            sections.append(np.array([(row[:,0].min()+row[:,0].max())/2,y,(row[:,2].min()+row[:,2].max())/2]))
        target=PARTS[label+'_wing01']
        for a,b in zip(sections,sections[1:]):lines[target].append([a,b])
        for y in (-.3,-1.94,-2.26,-4.95,-5.48):
            yy=min(ys,key=lambda v:abs(v-y));row=p[abs(p[:,1]-yy)<.0006];x=np.mean(row[:,0])
            lines[target].append([[x,yy,row[:,2].min()],[x,yy,row[:,2].max()]])
    return lines

def build():
    assert protect()==read('source_manifest.json')['protected']
    review=OUT/(NAME+'_review_open.cmp')
    if review.exists():assert f.digest(review)==read('build.json')['review_sha256'],'Preserve manual HP edits'
    header,nodes=tree(OUT/'authoring_animated.cmp');tr=runtime(nodes);levels=[f.local_geometry(nodes)]
    for level in ('medium_world.json','minimum_world.json'):
        local={};data=read(level)
        for file,name in f.component_map(nodes).items():
            r,t=tr[name.lower()];inv=np.linalg.inv(r)
            gs=[dict(g,material=g['material'] or f.mesh.crc(ATLAS),corners=np.array(g['corners'],float)) for g in data[name]]
            local[file]=f.base.world(gs,inv,-inv@t)
        levels.append(local)
    f.write_geometry(nodes,levels)
    for file in f.component_map(nodes):f.mesh.child(f.mesh.child(f.mesh.child(nodes[0],file),'MultiLevel'),'Switch2').blob=np.array(SWITCHES,'<f4').tobytes()
    hp=hardpoints(nodes,('Sc_extend wing',0));caps=[];eb.d=sys.modules[__name__]
    for z in elite.read('build.json')['damage']:
        zone=z['zone']
        if zone in REUSED_ZONES:
            path=ELITE_ASSETS/z['file'];assert f.digest(path)==z['sha256']
            caps.append(dict(z,source=str(path),sur_source=str(path.with_suffix('.sur')),sur_sha256=f.digest(path.with_suffix('.sur')),reused=True))
        else:
            h=hp[ANCHORS[zone].lower()];r=np.array(h['orientation']);t=np.array(h['position']);inv=np.linalg.inv(r)
            gs=[read('damage_world.json')[zone],*read('damage_lods_world.json')[zone]]
            local=[f.base.world(packed(g),inv,-inv@t) for g in gs]
            result=eb.simple(zone,local,NAME)
            caps.append(dict(result,zone=zone,part=PARTS[zone],hardpoint=h['name'],position=t,
                archetype=NAME+'_dmg_'+zone+'_cap',source=str(ASSETS/result['file']),
                sur_source=str((ASSETS/result['file']).with_suffix('.sur')),reused=False))
    eb.wire_lines=wire_lines;eb.wire(nodes)
    salt=secrets.token_hex(6);mapping=salt_tree(nodes,salt);path=ASSETS/(NAME+'.cmp');path.write_bytes(f.mesh.write_tree(header,nodes))
    opened=copy.deepcopy(nodes);fix=[]
    for name in f.component_map(opened).values():
        if name!='Root':
            r,t=tr[name.lower()];fix.append(s64('Root')+s64(name)+np.r_[t,r.ravel()].astype('<f4').tobytes())
    f.mesh.child(f.mesh.child(opened[0],'Cmpnd'),'Cons').children=[f.mesh.Node('Fix',b''.join(fix))]
    opened[0].children=[n for n in opened[0].children if n.name!='Animation']
    rsalt=secrets.token_hex(6);rmap=salt_tree(opened,rsalt);review.write_bytes(f.mesh.write_tree(header,opened))
    dump(OUT/'build.json',dict(cmp_sha256=f.digest(path),review_sha256=f.digest(review),salt=salt,resources=mapping,
        review_salt=rsalt,review_resources=rmap,lod_triangles=[count(lv) for lv in levels],switches=SWITCHES,
        damage=caps,hardpoints=len(hp),new_materials=0,shared_mat_only=True,installed=False))
    print('BUILT',read('build.json')['lod_triangles'],'4 reused + 2 new damage models',flush=True)

def collision():
    import bw_elite_final_sur as s
    s.d=sys.modules[__name__];s.main(NAME)

if __name__=='__main__':{'prepare':prepare,'build':build,'sur':collision}[sys.argv[1]]()
