"""Accepted BW B04 UV16: pinned offline production sources and correct ownership."""
import copy, json, math, shutil, struct, secrets
from pathlib import Path
import numpy as np
import bw_elite_b04_uv_16 as proto
import rh_freighter_final as shared
import full_ship_audit as aa

f=proto.f
ROOT=Path(__file__).resolve().parents[2]
TOPIC=ROOT/'out/ship_design/bw_family/elite'
PREVIOUS=TOPIC/'prototypes/b04_uv_16'
OUT=TOPIC/'bw_pir_elite'
SOURCE=OUT/'source'
ASSETS=OUT/'assets'
GAME=Path('D:/Games/FL_MOD')
NATIVE=TOPIC/'source/bw_pir_elite_original.cmp'
MAT=GAME/'DATA/ships/border_world/bw_pir_ships.mat'
ENV=GAME/'DATA/fx/envmapbasic.mat'
ATLAS='bw_pir_elite_b04_projection_lod'
SWITCHES=[0,180,550,10000]
PARTS={f'{side}_wing{num}':f'bw_{side}_wing{num}_lod1' for side in ('port','star') for num in ('01','02')}
PARTS.update(engine01='bw_eng01_lod1',engine02='bw_eng02_lod1')
ANCHORS={z:('Dp'+z.replace('_wing','_wing').capitalize()) for z in PARTS}
ANCHORS={**{f'{side}_wing{num}':f'Dp{side.title()}_wing{num}' for side in ('port','star') for num in ('01','02')},'engine01':'DpEng01','engine02':'DpEng02'}
DM=f.mesh.crc('debris');EQ=f.mesh.crc('pir_bw_panel_256D')
dump,tree,packed,points,world,hardpoints,set_hardpoints=(getattr(shared,n) for n in ('dump','tree','packed','points','world','hardpoints','set_hardpoints'))
def read(name):return json.loads((OUT/name).read_text(encoding='utf8'))
def s64(s):return s.encode().ljust(64,b'\0')
def visual(zone):return PARTS[zone].replace('_wing','_wingX') if 'wing' in zone else PARTS[zone]
def physical(name):return name.replace('_wingX','_wing') if '_wingX' in name else name if name in PARTS.values() else 'Root'

def runtime(nodes,time=0,script='Sc_extend wing'):
    flat={p.lower():n.blob for p,n in f.mesh.walk(nodes)}
    joints=aa.constructs(flat);channels=aa.channels(flat,joints)
    vals={c['child'].lower():[float(np.interp(time,c['times'],np.array(c['values'])[:,0]))]
          for c in channels if c['script']==script.lower()}
    return aa.matrices(joints,vals)

def records(cons):
    out={}
    for node in cons.children:
        size={'Fix':176,'Rev':208,'Pris':208}.get(node.name)
        assert size and len(node.blob)%size==0,node.name
        for start in range(0,len(node.blob),size):
            raw=node.blob[start:start+size];name=raw[64:128].split(b'\0',1)[0].decode()
            out[name]=(node.name,raw)
    return out

def pin():
    assert shutil.disk_usage(ROOT).free>6*1024**3
    SOURCE.mkdir(parents=True,exist_ok=True);ASSETS.mkdir(exist_ok=True)
    m=json.loads((PREVIOUS/'manifest.json').read_text(encoding='utf8'))
    assert f.digest(Path(m['animated_export']['path']))==m['animated_export']['sha256']
    source_paths={'user_review.cmp':Path(m['export']['path']),
                  'accepted_animated.cmp':Path(m['animated_export']['path']),
                  'original.cmp':NATIVE,
                  'original.sur':GAME/'DATA/ships/border_world/bw_pir_elite/bw_pir_elite.sur'}
    for z in PARTS:
        for ext in ('.3db','.sur'):
            name='bw_pir_dmg_'+z+ext;source_paths[name]=GAME/'DATA/ships/border_world/bw_pir_elite'/name
    pinned={};historical=read('source_manifest.json')['files'] if (OUT/'source_manifest.json').exists() else {}
    for name,path in source_paths.items():
        dst=SOURCE/name
        if name not in ('user_review.cmp','accepted_animated.cmp') and dst.exists() and name in historical:
            assert f.digest(dst)==historical[name]['sha256'],('Pinned native source modified',dst)
            pinned[name]=historical[name];continue
        sha=f.digest(path)
        if dst.exists():assert f.digest(dst)==sha,('Pinned source changed',path)
        else:shutil.copy2(path,dst)
        pinned[name]=dict(path=str(path),sha256=sha)
    # Palette and LOD materials belong to the user's shared BW MAT only.
    # Never create or package a per-ship MAT, including an authoring palette.
    hp_authority=OUT/'bw_pir_elite_review_open.cmp'
    if not hp_authority.exists():hp_authority=SOURCE/'user_review.cmp'
    header,ns=tree(SOURCE/'accepted_animated.cmp');_,original=tree(SOURCE/'original.cmp');_,edited=tree(hp_authority)
    before=copy.deepcopy(ns)
    # A later user edit is authoritative; only transfer if it differs from UV16.
    hp_before=proto.prev.hp_leaves(ns)
    if hp_authority!=SOURCE/'user_review.cmp' or f.digest(hp_authority)!=m['export']['sha256']:
        proto.prev.transfer_hardpoints(edited,ns)
    cons=f.mesh.child(f.mesh.child(ns[0],'Cmpnd'),'Cons')
    rec=records(cons);oldrec=records(f.mesh.child(f.mesh.child(original[0],'Cmpnd'),'Cons'))
    flight=runtime(ns);changes=[]
    for zone in PARTS:
        if 'wing' not in zone:continue
        child=visual(zone);parent=PARTS[zone];kind,raw=rec[child]
        values=np.frombuffer(raw[128:],'<f4').astype(float)
        r,p=flight[parent.lower()];inv=np.linalg.inv(r)
        values[:3]=inv@(values[:3]-p)
        values[6:15]=(inv@values[6:15].reshape(3,3)).ravel()
        values[15:18]=inv@values[15:18]
        rec[child]=(kind,s64(parent)+s64(child)+values.astype('<f4').tobytes())
        changes.append(dict(child=child,parent=parent,reason='detach moving visual and equipment with its collision group'))
    for name in ('baydoor01_lod1','baydoor02_lod1'):rec[name]=oldrec[name]
    cons.children=[f.mesh.Node(kind,b''.join(raw for k,raw in rec.values() if k==kind)) for kind in ('Fix','Pris','Rev')]
    scripts=f.mesh.child(f.mesh.child(ns[0],'Animation'),'Script')
    for script in scripts.children:
        for joint in script.children:
            child=f.mesh.child(joint,'Child name').blob.rstrip(b'\0').decode()
            if '_wingX' in child:f.mesh.child(joint,'Parent name').blob=s64(child.replace('_wingX','_wing')).rstrip(b'\0')+b'\0'
    native_scripts=f.mesh.child(f.mesh.child(original[0],'Animation'),'Script')
    for script in native_scripts.children:
        if script.name.lower() in ('sc_open baydoor','sc_end anim'):
            script=copy.deepcopy(script)
            for joint in script.children:
                ch=f.mesh.child(joint,'Channel');h=f.mesh.child(ch,'Header');frames=f.mesh.child(ch,'Frames')
                n,interval,kind=struct.unpack('<IfI',h.blob)
                expected=n*(8 if interval<0 else 4)
                if len(frames.blob)!=expected:
                    assert len(frames.blob)>expected;frames.blob=frames.blob[:expected]
            scripts.children.append(script)
    maxerr=0
    for script,end in [('Sc_extend wing',1.5),('Sc_launch extend',6.5)]:
        for t in np.linspace(0,end,65):
            a,c=runtime(before,t,script),runtime(ns,t,script)
            for name in a:
                maxerr=max(maxerr,float(np.max(abs(a[name][0]-c[name][0]))),float(np.max(abs(a[name][1]-c[name][1]))))
    assert maxerr<3e-6,maxerr
    hp=hardpoints(ns,('Sc_extend wing',0));user=hardpoints(edited)
    assert len(hp)==len(user)==57
    for key,h in hp.items():
        assert h['owner']==user[key]['owner']
        assert np.max(abs(h['position']-user[key]['position']))<3e-6,key
        assert np.max(abs(h['orientation']-user[key]['orientation']))<3e-6,key
    (OUT/'authoring_animated.cmp').write_bytes(f.mesh.write_tree(header,ns))
    data=json.loads((PREVIOUS/'geometry.json').read_text(encoding='utf8'))
    mats=f.audit.material_table([MAT,ENV]);td=OUT/'textures';td.mkdir(exist_ok=True)
    images=data['materials'].copy()
    for mid in (DM,EQ):
        mat=mats[mid];entry={k:v for k,v in mat.items() if k!='image'}
        path=td/(mat['texture'].rsplit('.',1)[0]+'.png');mat['image'].save(path);entry['image_path']=str(path);images[str(mid)]=entry
    w=world(ns,('Sc_extend wing',0))
    dump(OUT/'input.json',dict(objects=data['objects'],parts={name:gs for name,gs in w.items()},materials=images,
         damage_material=DM,equipment_material=EQ,geometry_sha256=f.digest(PREVIOUS/'geometry.json'),
         source_cmp_sha256=f.digest(SOURCE/'accepted_animated.cmp'),damage_zones=PARTS,damage_anchors=ANCHORS))
    dump(OUT/'source_manifest.json',dict(files=pinned,mat=dict(path=str(MAT),sha256=f.digest(MAT)),
         accepted_geometry=str(PREVIOUS/'geometry.json'),accepted_geometry_sha256=f.digest(PREVIOUS/'geometry.json'),
         material_policy='shared BW MAT only; no per-ship MAT',hardpoint_authority=dict(path=str(hp_authority),sha256=f.digest(hp_authority)),live_DATA_written=False))
    dump(OUT/'rig_check.json',dict(maximum_wing_motion_error=maxerr,sampled_poses=130,
         reparenting=changes,baydoor='native BW Rev and open script restored; malformed end constant payload trimmed',
         hardpoints=57,user_source_sha256=f.digest(SOURCE/'user_review.cmp'),
         original_hp_subtrees_exact=hp_before==proto.prev.hp_leaves(ns),authoring_sha256=f.digest(OUT/'authoring_animated.cmp')))
    print('PINNED; 57 HP; wing ownership fixed; native cargo motion restored; motion error',maxerr,flush=True)

if __name__=='__main__':pin()
