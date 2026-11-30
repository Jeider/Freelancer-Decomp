"""BF28: author the broad forebody first, then fit only Dromedary glazing/frame."""
import copy
import hashlib
import json
import shutil
from pathlib import Path
from collections import defaultdict

import numpy as np

import bw_freighter_bf28_uv_06 as base

ROOT=base.ROOT
SOURCE=base.OUT
OUT=SOURCE.parent/'bf28_forebody_03'
PREVIOUS=SOURCE.parent/'bf28_forebody_02'
mesh,B,P=base.mesh,base.B,base.P
HULL='Continuous forebody | deeper cabin belly and lower chine'
JOIN=-8.2

# Right half sections, from the broad upper floor to the lower chine.
# z : floor, inner rim, outer rim, shoulder, upper belt, lower belt, underside.
# Front block and surrounding cabin body are designed independently of the
# original cockpit. Only the final aft station comes from the retained UV06 hull.
SECTIONS=[
    (-20.8125,[(.18,.20),(.24,.15),(.29,.15),(.34,.04),(.37,-.02),(.37,-.17),(.28,-.24)]),
    (-18.40,[(.66,.48),(.76,.42),(.88,.42),(.99,.13),(1.04,.02),(1.04,-.34),(.77,-.53)]),
    (-16.20,[(1.10,.73),(1.25,.61),(1.40,.61),(1.58,.22),(1.67,.12),(1.67,-.52),(1.26,-.82)]),
    (-15.15,[(1.70,1.06),(1.98,1.23),(2.18,1.23),(2.32,.73),(2.45,.40),(2.45,-.70),(1.80,-1.08)]),
    (-12.90,[(2.45,1.06),(2.68,1.35),(2.90,1.35),(3.08,.95),(3.18,.60),(3.18,-.76),(2.50,-1.18)]),
    (-10.40,[(2.52,1.06),(2.76,1.38),(2.98,1.38),(3.14,1.05),(3.28,.60),(3.28,-.74),(2.70,-1.15)]),
    (-9.40,[(2.42,1.40),(2.74,1.73),(2.95,1.73),(3.13,1.40),(3.32,.60),(3.32,-.70),(2.96,-1.00)]),
]
shoulder=np.array([3.0395,1.95]);top=np.array([1.75,2.55])
SECTIONS.append((JOIN,[top,top+(shoulder-top)*.35,top+(shoulder-top)*.70,
                        shoulder,(3.35,.60),(3.35,-.60),(3.15,-.85)]))

# Independent art-design envelope for the small canopy. The native window is
# fitted to this envelope afterward; it does not set the forebody width.
CANOPY=dict(width=2.92,bottom=1.05,top=2.18,front=-15.02,rear=-12.40)


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def triangles(o):return np.concatenate([np.asarray(g['corners'],float) for g in o['groups']])


def section(z,xy):
    right=[np.array([x,y,z],float) for x,y in xy]
    left=[p*[-1,1,1] for p in right]
    return np.array(left[:1]+right+left[:0:-1])


def face(builder,points,material=P):
    """Explicit consistent winding; provisional common-axis UV, no per-face crop."""
    p=np.asarray(points,float)
    for i in range(1,len(p)-1):
        t=p[[0,i,i+1]]
        n=np.cross(t[1]-t[0],t[2]-t[0])
        if np.linalg.norm(n)<1e-10:continue
        n/=np.linalg.norm(n)
        axes=(2,0) if abs(n[1])>=max(abs(n[0]),abs(n[2])) else ((2,1) if abs(n[0])>abs(n[2]) else (0,1))
        uv=t[:,axes]*.105+[.52,.28]
        builder.face(t,material,normal=n,uv=uv)


def skin(builder,rings,caps=False):
    for a,b in zip(rings,rings[1:]):
        for i in range(len(a)):
            j=(i+1)%len(a)
            face(builder,[a[j],a[i],b[i],b[j]])
    if caps:
        # These end sections are convex. Trough-bearing main skin is capped
        # only at its small convex front, and meets UV06 at the aft section.
        for ring in (rings[0],rings[-1][::-1]):
            center=np.mean(ring,axis=0)
            for a,b in zip(ring,np.roll(ring,-1,axis=0)):
                face(builder,[center,a,b])


def art_forebody():
    rings=[section(z,xy) for z,xy in SECTIONS]
    split=next(i for i,(z,xy) in enumerate(SECTIONS) if z==-15.15)
    nose=B();skin(nose,rings[:split+1]);face(nose,rings[0])
    shoulders=B();skin(shoulders,rings[split:])
    objects=[dict(name='BF28 | Broad flat prow with side bevels',category='BF28 art forebody',groups=nose.groups()),
             dict(name='BF28 | Wide cabin terraces and outer chines',category='BF28 art forebody',groups=shoulders.groups())]
    # Broad flat deck behind the canopy, with short chamfered corners. Its
    # concealed aft end enters the unchanged rising cargo ramp. There is no
    # elongated triangular rear fairing copied from Dromedary or /01-/02.
    rear=B()
    top_l=np.array([-.30,2.18,-12.40]);top_r=top_l*[-1,1,1]
    low_l=np.array([-1.46,1.04,-12.89]);low_r=low_l*[-1,1,1]
    front=np.array([top_l,top_r,top_r+.25*(low_r-top_r),low_r,
                    low_l,top_l+.25*(low_l-top_l)])
    # This cap is replaced after fitting by the measured tilted window border.
    deck_rings=[front]
    for z in (-11.98,-9.50,-8.53):
        deck_rings.append(np.array([[-1.12,1.78,z],[1.12,1.78,z],[1.38,1.55,z],
            [1.64,.99,z],[-1.64,.99,z],[-1.38,1.55,z]]))
    skin(rear,deck_rings,caps=True)
    objects.append(dict(name='BF28 | Short flat deck behind cabin',category='BF28 art forebody',groups=rear.groups()))
    # Independent solid canopy envelope for the shape-first clay view.
    front=np.array([[-1.40,1.05,-15.02],[1.40,1.05,-15.02]])
    back=np.array([[-.30,2.18,-12.40],[.30,2.18,-12.40],
                   [1.46,1.05,-12.89],[-1.46,1.05,-12.89]])
    form=B()
    face(form,[back[0],back[1],front[1],front[0]])
    face(form,[back[1],back[2],front[1]])
    face(form,[back[3],back[0],front[0]])
    face(form,[back[2],back[3],front[0],front[1]])
    face(form,back[::-1])
    dummy=dict(name='DESIGN | Canopy envelope before native glazing',category='Construction guide',groups=form.groups())
    return objects,dummy


def fit_window(source,objects):
    frame=next(o for o in source['objects'] if o['name'].startswith('Native window frame'))
    glass=next(o for o in source['objects'] if o['name'].startswith('Native window glass'))
    coords=triangles(frame)[:,:,:3].reshape(-1,3)
    lo,hi=coords.min(0),coords.max(0)
    scale=np.array([CANOPY['width']/(hi[0]-lo[0]),
        (CANOPY['top']-CANOPY['bottom'])/(hi[1]-lo[1]),
        (CANOPY['rear']-CANOPY['front'])/(hi[2]-lo[2])])
    shift=np.array([-(lo[0]+hi[0])*.5*scale[0],CANOPY['bottom']-lo[1]*scale[1],CANOPY['front']-lo[2]*scale[2]])
    fitted=[]
    for source_object in (frame,glass):
        entry=copy.deepcopy(source_object)
        entry['name']=source_object['name'].replace('Native window','Fitted Dromedary').replace(' | unchanged 54 triangles',' | native 54 triangles').replace(' | unchanged',' | native panes')
        entry['category']='Fitted native glazing and ribs only'
        for g in entry['groups']:
            a=np.asarray(g['corners'],float)
            a[:,:,:3]=a[:,:,:3]*scale+shift
            a[:,:,3:6]/=scale
            a[:,:,3:6]/=np.linalg.norm(a[:,:,3:6],axis=-1,keepdims=True)
            g['corners']=a
        fitted.append(entry)
    # Seat the new deck's very short frontal closure against the fitted rear
    # window contour. The broad art deck farther aft is unchanged by this fit.
    top_l=np.array([-.278161,2.486522,-11.946863])*scale+shift
    top_r=np.array([.270970,2.486522,-11.946863])*scale+shift
    low_l=np.array([-1.334412,1.373027,-12.436060])*scale+shift
    low_r=np.array([1.323233,1.366807,-12.432870])*scale+shift
    low_l[1]=low_r[1]=1.04
    b=B();rings=[np.array([top_l,top_r,top_r+.25*(low_r-top_r),low_r,
                           low_l,top_l+.25*(low_l-top_l)])]
    for z in (-11.98,-9.50,-8.53):
        rings.append(np.array([[-1.12,1.78,z],[1.12,1.78,z],[1.38,1.55,z],
            [1.64,.99,z],[-1.64,.99,z],[-1.38,1.55,z]]))
    skin(b,rings,caps=True)
    next(o for o in objects if o['name']=='BF28 | Short flat deck behind cabin')['groups']=b.groups()
    return fitted,dict(scale=scale.tolist(),translation=shift.tolist(),target=CANOPY,
                      native_topology_uv_materials_preserved=True,old_surrounding_cockpit_shell_not_used=True)


def main():
    assert shutil.disk_usage(ROOT).free>3*1024**3
    validation=json.loads((SOURCE/'validation.json').read_text('utf8'))
    assert digest(SOURCE/'geometry.json')==validation['geometry_sha256']
    assert digest(SOURCE/'bw_pir_freighter_bf28.blend')==validation['blend_sha256']
    reg=json.loads((ROOT/'assets/design/retained_models.json').read_text('utf8'))
    current=next(o for o in reg['models'] if o['model']=='bw_pir_freighter')['editable_scene']
    assert digest(ROOT/current['path'])==current['sha256'],'Inspect manual source edits first'
    OUT.mkdir(parents=True,exist_ok=True)
    source=json.loads((SOURCE/'geometry.json').read_text('utf8'))
    data=copy.deepcopy(source);objects=[];unchanged=[]
    for obj in data['objects']:
        if obj['name'].startswith('Native window'):continue
        if obj['name']!=HULL:
            objects.append(obj);unchanged.append(obj['name']);continue
        groups=defaultdict(list)
        for g in obj['groups']:
            for t in g['corners']:
                if min(v[2] for v in t)>=JOIN-1e-7:groups[g['material']].append(t)
        objects.append(dict(obj,groups=base.groups(groups)))
    new,dummy=art_forebody()
    art_objects=copy.deepcopy(objects+new+[dummy])
    fitted,fit=fit_window(source,new)
    objects+=new+fitted
    count=sum(len(g['corners']) for o in objects for g in o['groups'])
    data.update(objects=objects,triangles=count,scope='Broad BF28 forebody built first; only native panes and ribs fitted afterward.',unchanged_objects=unchanged)
    mesh.dump(OUT/'geometry.json',data)
    mesh.dump(OUT/'art_form.json',dict(objects=art_objects,canopy_envelope=CANOPY))
    mesh.dump(OUT/'cockpit_fit.json',fit)
    for name in ('materials.json','native_material_audit.json','authoring_controls.json'):
        shutil.copyfile(SOURCE/name,OUT/name)
    mesh.dump(OUT/'geometry_check.json',dict(triangles=count,sources=[dict(path=str(SOURCE),
        geometry_sha256=validation['geometry_sha256'],blend_sha256=validation['blend_sha256'])],
        art='BF28 all five source views; FRONT 3/4 and TOP establish cabin terraces',
        unchanged_objects=unchanged,old_neck_removed=True,shape_before_glazing=True,
        sections=[(z,np.asarray(s).tolist()) for z,s in SECTIONS],aft_join=JOIN,
        cockpit_fit=fit,uv_provisional=True))
    mesh.dump(OUT/'uv_recipes.json',dict(policy='UV06 elsewhere exact; broad new forebody charts provisional, clay is shape authority.'))
    base.native.OUT=OUT
    mesh.dump(OUT/'uv_distortion.json',base.native.uv_distortion(objects))
    if not (OUT/'README.md').exists():
        (OUT/'README.md').write_text('# BF28 forebody/03\n\nBroad art hull first, native glass/frame fit second.\n',encoding='utf8')
    print(json.dumps(dict(output=str(OUT),triangles=count,exact_objects=len(unchanged),canopy_fit=fit)))


if __name__=='__main__':main()
