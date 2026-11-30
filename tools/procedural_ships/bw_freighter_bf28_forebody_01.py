"""BF28 local art-form correction: flat separate prow, cabin chines and neck.

Read UV/06 verbatim behind the neck. No new recesses and no whole-ship UV pass.
The native window is immutable. Work remains an offline shape review.
"""
import copy
import hashlib
import json
import shutil
from collections import defaultdict

import numpy as np

import bw_freighter_bf28_uv_06 as prior

ROOT=prior.ROOT
SOURCE=prior.OUT
OUT=SOURCE.parent/'bf28_forebody_01'
mesh,B,P=prior.mesh,prior.B,prior.P
JOIN=-8.2
HULL='Continuous forebody | deeper cabin belly and lower chine'
REAR_CABIN='Native window to low neck transition'


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def ring(z,top_width,top_y,shoulder_width,shoulder_y,width,belt_y,belt_lower,bottom_width,bottom_y):
    xy=[[-top_width,top_y],[top_width,top_y],
        [shoulder_width,shoulder_y],[width,belt_y],[width,belt_lower],
        [bottom_width,bottom_y],[-bottom_width,bottom_y],
        [-width,belt_lower],[-width,belt_y],[-shoulder_width,shoulder_y]]
    return np.c_[xy,np.full(10,z)]


# Primary front module has its own shallow upper slope and clipped lower chine.
# The last ring mates exactly with the cabin receiver, without a cosmetic slot.
PROW=[
    (-20.8125,.13,.18,.18,.11,.20,.035,-.10,.14,-.18),
    (-19.00,.39,.34,.47,.22,.54,.06,-.18,.42,-.29),
    (-18.90,.45,.56,.56,.38,.64,.10,-.24,.48,-.34),
    (-16.35,.96,.88,1.06,.62,1.14,.17,-.44,.94,-.60),
    (-15.85,1.07,.91,1.18,.65,1.26,.20,-.51,1.03,-.65),
    (-15.25,1.16,.74,1.27,.52,1.35,.19,-.55,1.14,-.70),
]

# Distinct shoulder breaks around the window; not a monotonic cone from the tip.
# The low broad cheeks flank a narrower raised center deck aft of the glazing.
CHEEKS=[
    PROW[-1],
    (-14.95,1.25,.96,1.40,.66,1.49,.24,-.58,1.23,-.77),
    (-14.58,1.30,1.38,1.56,1.00,1.71,.35,-.65,1.28,-.93),
    (-13.35,1.32,1.38,1.80,.97,1.98,.22,-.73,1.48,-1.12),
    (-12.03,1.34,1.38,2.05,1.08,2.28,.60,-.76,1.69,-1.18),
    (-10.40,1.56,1.40,2.38,1.10,2.62,.60,-.74,2.13,-1.15),
    (-9.40,1.65,1.83,2.73,1.53,2.98,.60,-.68,2.66,-1.01),
    # Exact UV/06 hull station; do not reshape the accepted cargo flank.
    (-8.20,1.75,2.55,3.0395,1.95,3.35,.60,-.60,3.15,-.85),
]


def quiet_native_uv(entry):
    """Provisional native mapping on the changed surfaces, not an atlas redo."""
    for g in entry['groups']:
        a=np.asarray(g['corners'])
        for t in a:
            n=prior.normal(t)
            # One longitudinal direction across neighbouring facets; no
            # arbitrary tangent rotation when the normal changes slightly.
            u=np.array([0.,0.,1.]);u-=n*(n@u)
            if np.linalg.norm(u)<1e-5:u=np.array([1.,0.,0.])
            else:u/=np.linalg.norm(u)
            v=np.cross(n,u)
            # Source paint follows the whole forebody direction. The clay views
            # are the authority for this pass; detail mapping remains deferred.
            q=np.c_[t[:,:3]@u,t[:,:3]@v]
            t[:,6:]=q*.064+[.77,.39]
        g['corners']=a


def forebody():
    nose=B();nr=[ring(*r) for r in PROW]
    mesh.loft(nose,nr,caps=False)
    nose.face(nr[0],P,normal=(0,0,-1))
    nose_entry=dict(name='BF28 | Flat prow module with clipped shoulder',category='Art-corrected forebody',groups=nose.groups())
    cheek=B();cr=[ring(*r) for r in CHEEKS]
    mesh.loft(cheek,cr,caps=False)
    cheek_entry=dict(name='BF28 | Cabin cheeks and broken side chines',category='Art-corrected forebody',groups=cheek.groups())
    # Keep the actual front outline of the previous rear-window cover. Its
    # back used to widen immediately to 3.04, erasing the narrow center deck.
    neck=B()
    profiles=[]
    # The native frame's aft edge is tilted in Z, not a vertical station.
    # Follow its measured upper/outer corners; extend only the buried feet
    # below the 1.38 cabin bed. The old planar cover left triangular side holes.
    top_l=np.array([-.278161,2.486522,-11.946863])
    top_r=np.array([.270970,2.486522,-11.946863])
    end_l=np.array([-1.334412,1.373027,-12.436060])
    end_r=np.array([1.323233,1.366807,-12.432870])
    lip_l=top_l+.11*(end_l-top_l);lip_r=top_r+.11*(end_r-top_r)
    foot_l=top_l+(end_l-top_l)*((top_l[1]-1.30)/(top_l[1]-end_l[1]))
    foot_r=top_r+(end_r-top_r)*((top_r[1]-1.30)/(top_r[1]-end_r[1]))
    profiles.append(np.array([top_l,top_r,lip_r,foot_r,foot_l,lip_l]))
    for z,top,ty,lip,lpy,foot,fy in [
        (-11.25,.72,2.47,.82,2.35,1.44,1.31),
        (-10.40,1.05,2.45,1.16,2.32,1.53,1.35),
        (-9.40,1.34,2.50,1.43,2.37,1.62,1.78),
        (-8.20,1.75,2.55,1.80,2.52,1.89,2.49),
    ]:
        profiles.append(np.array([[-top,ty,z],[top,ty,z],[lip,lpy,z],[foot,fy,z],[-foot,fy,z],[-lip,lpy,z]]))
    mesh.loft(neck,profiles,caps=True)
    deck=dict(name='BF28 | Narrow raised deck behind native window',category='Art-corrected forebody',groups=neck.groups())
    for e in [nose_entry,cheek_entry,deck]:quiet_native_uv(e)
    return [nose_entry,cheek_entry,deck]


def main():
    assert shutil.disk_usage(ROOT).free>3*1024**3
    validation=json.loads((SOURCE/'validation.json').read_text('utf8'))
    assert digest(SOURCE/'geometry.json')==validation['geometry_sha256']
    assert digest(SOURCE/'bw_pir_freighter_bf28.blend')==validation['blend_sha256']
    assert validation['blend_sha256']=='6c7138a0b6fd7d7bb296749e451e1acef8b86f12c6a8351d42f5a99b5b6e73c1'
    OUT.mkdir(parents=True,exist_ok=True)
    data=json.loads((SOURCE/'geometry.json').read_text('utf8'));old=copy.deepcopy(data['objects'])
    objects=[];unchanged=[];aft_area=0
    for o in data['objects']:
        if o['name']==REAR_CABIN:continue
        if o['name']!=HULL:
            objects.append(o);unchanged.append(o['name']);continue
        rows=defaultdict(list)
        for g in o['groups']:
            for t in np.asarray(g['corners']):
                if t[:,2].min()>=JOIN-1e-7:rows[g['material']].append(t)
                elif t[:,2].max()>JOIN+1e-7:
                    poly=prior.native.clip(t,2,JOIN,True)
                    for i in range(1,len(poly)-1):
                        tri=poly[[0,i,i+1]]
                        if prior.native.area(tri[None,:,:3])[0]>1e-9:rows[g['material']].append(tri)
        e=dict(o,groups=prior.groups(rows));objects.append(e)
        aft_area=sum(prior.native.area(np.asarray(g['corners'])[:,:,:3]).sum() for g in e['groups'])
    added=forebody();objects.extend(added)
    before={o['name']:o for o in old}
    assert all(before[o['name']]==o for o in objects if o['name'] in unchanged)
    # Open ends of the new primary shell meet exact shared loops. Its front is
    # capped; the original aft shell closes it through the existing hull parts.
    assert np.array_equal(ring(*PROW[-1]),ring(*CHEEKS[0]))
    aft=next(o for o in objects if o['name']==HULL)
    added_names={o['name'] for o in added}
    ap=np.concatenate([prior.triangles(o)[:,:,:3].reshape(-1,3) for o in objects if o['name'] not in added_names])
    for p in ring(*CHEEKS[-1]):assert np.linalg.norm(ap-p,axis=1).min()<1e-6
    allp=np.concatenate([prior.triangles(o)[:,:,:3] for o in objects])
    assert prior.native.area(allp).min()>1e-9 and np.isfinite(allp).all()
    data.update(objects=objects,triangles=len(allp),source_geometry_sha256=digest(SOURCE/'geometry.json'),
        scope='BF28 art nose/cabin volume correction only. No new cuts, no full UV pass.',unchanged_objects=unchanged)
    mesh.dump(OUT/'geometry.json',data)
    for name in ['materials.json','native_material_audit.json','authoring_controls.json',
                 'user_rear_contour.png','user_engine_taper.png','user_lid_shoulders.png',
                 'rejected_flattened_roof.png','size_comparison.json','native_comparison_geometry.json']:
        shutil.copyfile(SOURCE/name,OUT/name)
    mesh.dump(OUT/'geometry_check.json',dict(source=str(SOURCE),source_geometry_sha256=digest(SOURCE/'geometry.json'),
        source_blend_sha256=validation['blend_sha256'],unchanged_objects=unchanged,
        changed_source_objects=[HULL,REAR_CABIN],new_objects=[o['name'] for o in added],
        triangles=len(allp),aft_hull_area_preserved=float(aft_area),join_z=JOIN,
        native_window_exact=True,cargo_flanks_roof_wings_engines_exact=True,
        prow_receiver_shared_ring=True,body_join_exact=True,
        prow_stations=PROW,cheek_stations=CHEEKS,no_new_recesses=True))
    mesh.dump(OUT/'uv_recipes.json',dict(policy='UV06 retained everywhere except new forebody; provisional native mapping, clay shape review.'))
    prior.native.OUT=OUT
    mesh.dump(OUT/'uv_distortion.json',prior.native.uv_distortion(objects))
    (OUT/'README.md').write_text('BF28 forebody /01 — art-form review, no new recesses.\n',encoding='utf8')
    print(json.dumps(dict(output=str(OUT),triangles=len(allp),exact_objects=len(unchanged),changed_source_objects=2)))


if __name__=='__main__':main()
