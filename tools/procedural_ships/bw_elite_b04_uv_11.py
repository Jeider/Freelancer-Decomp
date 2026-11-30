"""Local UV/11 review: tapered arches, cockpit fillets and a new lower blade."""
import copy,json,shutil
from collections import defaultdict
import numpy as np
import bw_elite_b04_uv_10 as prev
import bw_elite_b04_uv_11_reference as ref
import uv_mesh_seams
b=prev.b;f=prev.f;P,D,W,A,WP=prev.P,prev.D,prev.W,prev.A,prev.WP
shape=prev.prev.shape
OUT=prev.OUT.parent/'b04_uv_11'
intersections=prev.intersections
recalc=prev.prev.prev.prev.recalc


def arches(data):
    for o in data['objects']:
        if 'Short_B04_arch' in o['name']:
            for g in o['groups']:
                a=np.array(g['corners']);x,y=a[:,:,0].copy(),a[:,:,1]
                # Reduce the upper outside edge in front profile while preserving
                # inner wall position and the existing complete recessed arch.
                scale=1-.30*np.clip((y-.27)/1.09,0,1)
                a[:,:,0]=np.sign(x)*(1.67+(abs(x)-1.67)*scale)
                for t in a:recalc(t)
                g['corners']=a
        if 'Wing_receiver_local_land' in o['name']:
            for g in o['groups']:
                a=np.array(g['corners']);a[:,:,2][np.isclose(a[:,:,2],-2.94,atol=1e-8)]= -2.86
                for t in a:recalc(t)
                g['corners']=a
            prev.metric(o)
    # Replace the shallow floor with a rising lower transition. It overlaps
    # both cabin seat and the arch's inside wall, leaving the glazing free.
    stations=[(-3.14,1.12,1.76,.08,.14),(-2.94,1.10,1.77,.15,.32),
              (-2.38,1.06,1.77,.24,.57),(-1.55,1.00,1.77,.28,.68),
              (-.25,1.01,1.77,.30,.62),(.65,1.15,1.77,.33,.49),(1.41,1.29,1.80,.25,.32)]
    rings=[np.array([[i,yi,z],[o,yo,z],[o+.07,-.26,z],[o-.03,-.52,z],[i+.06,-.52,z]]) for z,i,o,yi,yo in stations]
    m=b.B();b.loft(m,rings,P)
    for side,label in [(-1,'Port'),(1,'Starboard')]:
        b.add(label+'_Lower_arch_to_core_blend',b.mirror(m.groups(),side))
        prev.metric(b.OBJECTS[-1])


def lower_wings():
    # Original compact kite envelope, with only the outer stepped spar idea.
    # There is no copied rectangular inboard duct/section from the upper wing.
    outline=np.array([[1.47,-1.95],[1.88,-2.38],[4.72,-.98],[5.17,-.495],
        [5.08,-.13],[4.44,.18],[4.44,.51],[3.27,.98],[3.27,1.30],[1.85,1.68],[1.47,1.32]])
    field=np.array([[2.05,-1.90],[4.45,-.77],[4.55,-.37],[4.08,-.08],
                    [4.08,.25],[3.00,.68],[3.00,.99],[2.05,1.23]])
    spar=np.array([[2.08,1.38],[3.08,1.09],[3.08,.80],[4.23,.38],
                   [4.23,.04],[4.79,-.23],[4.82,-.12],[4.35,.13],
                   [4.35,.47],[3.19,.90],[3.19,1.20],[2.08,1.51]])
    top=lambda q:np.c_[q[:,0],-4.99-.040*(q[:,0]-1.47),q[:,1]]
    bottom=lambda q:np.c_[q[:,0],-5.29-.025*(q[:,0]-1.47),q[:,1]]
    m=b.B();normal=np.array([.04,1,0]);normal/=np.linalg.norm(normal)
    loops=b.panel(m,outline,top,normal,[field,spar],P)
    b.recess(m,loops[1],top,normal,.035,D,W);b.recess(m,loops[2],top,normal,.085,D,W)
    low=field.copy();low[:,0]=1.9+(low[:,0]-1.9)*.97
    loops2=b.panel(m,outline,bottom,[0,-1,0],[low],P)
    b.recess(m,loops2[1],bottom,[0,-1,0],.045,D,W)
    b.ribbon(m,top(loops[0]),bottom(loops[0]),W)
    for side,label in [(-1,'Port'),(1,'Starboard')]:
        b.add(label+'_Lower_compact_stepped_blade',b.mirror(m.groups(),side),
              'bw_'+('port' if side<0 else 'star')+'_wingX02_lod1','Lower wings / compact old plan with outer B04 spar')
        o=b.OBJECTS[-1];groups=defaultdict(list)
        for g in o['groups']:
            for t in np.array(g['corners']):
                n=recalc(t);x,y,z=t[:,:3].T;ax=abs(x);mid=g['material']
                if abs(n[1])>.75:
                    # Native chord/span direction; preserve a separate recessed bed.
                    t[:,6:8]=np.c_[.04+(z+2.38)*.145,.06+(5.17-ax)*.145]
                else:
                    along=z if abs(n[0])>abs(n[2]) else ax
                    t[:,6:8]=np.c_[.42+along*.13,.90+(y+5.25)*.15]
                groups[mid].append(t)
        o['groups']=[dict(material=k,corners=np.array(v)) for k,v in groups.items()]
        # A deliberate complete honeycomb motif on each tip, rather than the
        # accidental partial vent in the old whole-atlas projection.
        patch_tip(o)


def patch_tip(obj):
    # UV-only cut at the leading outer field; no geometric decal or overlap.
    groups=defaultdict(list)
    for g in obj['groups']:
        for t in np.array(g['corners']):
            if abs(t[0,4])<.75 or g['material'] in (D,b.D):
                groups[g['material']].append(t);continue
            def cut(poly,side):
                result=[]
                for a,c in zip(poly,poly[1:]+poly[:1]):
                    va=(abs(a[0])-4.61)*side;vc=(abs(c[0])-4.61)*side
                    if va>=-1e-10:result.append(a.copy())
                    if va*vc<0:result.append(a+(c-a)*va/(va-vc))
                return result
            for side in (-1,1):
                poly=cut(list(t),side)
                for i in range(1,len(poly)-1):
                    q=np.array([poly[0],poly[i],poly[i+1]])
                    if np.linalg.norm(np.cross(q[1,:3]-q[0,:3],q[2,:3]-q[0,:3]))<1e-10:continue
                    if side>0:q[:,6:8]=np.c_[.038+(abs(q[:,0])-4.61)/.56*.178,.142+(q[:,2]+1.04)/1.12*.219]
                    groups[P if side>0 else g['material']].append(q)
    obj['groups']=uv_mesh_seams.canonical([dict(material=k,corners=np.array(v)) for k,v in groups.items()])
    obj['groups'],_=uv_mesh_seams.conform(obj['groups']);obj['groups']=uv_mesh_seams.canonical(obj['groups'])


def lower_prow(obj):
    # Lengthen only forward of the unchanged engine/wing structure.
    for g in obj['groups']:
        a=np.array(g['corners']);z=a[:,:,2];a[:,:,2]=np.where(z<-2.5,-2.5+(z+2.5)*2.0,z)
        for t in a:recalc(t)
        g['corners']=a
    groups=defaultdict(list)
    for g in obj['groups']:
        for t in g['corners']:
            mid=g['material'];x,y,z=t[:,:3].T
            if z.max()<=-2.89+1e-5:
                if mid==D:
                    # Keep the nose pocket dark; honeycomb accents belong to the
                    # broad wing tips where the complete motif can fit cleanly.
                    t[:,6:8]=np.c_[.05+(z+4.14)*.14,.24+(-y-4.70)*.14]
                elif np.argmax(abs(t[0,3:6]))==2:t[:,6:8]=np.c_[.57+x*.18,.91+(y+5.13)*.13];mid=P
                elif abs(t[0,4])>.65:t[:,6:8]=np.c_[.10+(z+4.14)*.18,.91+x*.075];mid=P
                elif mid!=W:t[:,6:8]=np.c_[.10+(z+4.14)*.18,.91+(y+5.13)*.10];mid=P
            groups[mid].append(t)
    obj['groups']=[dict(material=k,corners=np.array(v)) for k,v in groups.items()]


def nose_uv(obj):
    """Retail BW elite: continuous longitudinal strip in V=.81..1.0."""
    groups=defaultdict(list)
    for g in obj['groups']:
        for t in np.array(g['corners']):
            mid=g['material'];n=recalc(t);x,y,z=t[:,:3].T;axis=np.argmax(abs(n))
            if mid in (P,A) and axis==0:
                lo=np.interp(z,[-11.8,-10,-7.67,-5.461],[-.20,-.38,-.74,-.74])
                hi=np.interp(z,[-11.8,-10,-7.67,-5.461],[-.025,.13,.34,.535])
                height=(y-lo)/np.maximum(.1,hi-lo)
                t[:,6:8]=np.c_[.055+(z+11.8)*.14,.975-height*.145];mid=P
            elif mid in (P,A) and axis==1 and z.mean()<-7.67:
                t[:,6:8]=np.c_[.055+(z+11.8)*.14,.915+x*.07];mid=P
            elif mid in (P,A) and axis==2 and z.max()<-11.7:
                t[:,6:8]=np.c_[.57+x*.20,.91+y*.20];mid=P
            groups[mid].append(t)
    obj['groups']=[dict(material=k,corners=np.array(v)) for k,v in groups.items()]


def main():
    assert shutil.disk_usage(b.ROOT).free>2*1024**3
    OUT.mkdir(exist_ok=True);data=json.loads((prev.OUT/'geometry.json').read_text(encoding='utf8'))
    manifest=json.loads((prev.OUT/'manifest.json').read_text(encoding='utf8'))
    remove=('Lower_stepped_B04_blade','Lower_arch_to_core_blend','Square_pylon_HpWeapon05','Square_pylon_HpWeapon06')
    data['objects']=[o for o in data['objects'] if not any(k in o['name'] for k in remove)]
    b.OBJECTS.clear();arches(data);lower_wings();data['objects']+=copy.deepcopy(b.OBJECTS)
    for o in data['objects']:
        if 'Compact_lower_gondola' in o['name']:lower_prow(o)
        if 'Spear_nose' in o['name']:nose_uv(o)
    prev.prev.PROOF.clear();b.OBJECTS.clear()
    for side,label,num in [(-1,'port','05'),(1,'star','06')]:
        prev.prev.pad(data,'HpWeapon'+num,'bw_'+label+'_wingX02_lod1',1,1,[side*3.45,-.50],.25)
    for o in b.OBJECTS:prev.prev.map_local(o)
    data['objects']+=copy.deepcopy(b.OBJECTS)
    world={}
    for o in data['objects']:
        for g in o['groups']:world.setdefault(o['owner'],[]).append(dict(g,corners=np.array(g['corners'])))
    world={k:f.merge(v) for k,v in world.items()};header,nodes=f.mesh.read_tree(prev.oldrig.old.shape.PINNED.read_bytes())
    data['sources'][str(prev.OUT/'geometry.json')]=f.digest(prev.OUT/'geometry.json')
    data['sources'][str(ref.OUT/'original_nose_uv.json')]=f.digest(ref.OUT/'original_nose_uv.json')
    # The rig itself is unchanged from UV/10, including the exact 90 degree fold.
    old_out=prev.OUT;prev.OUT=OUT
    animated=prev.rig(header,nodes,world);prev.OUT=old_out
    manifest.update(revision='B04 UV/11',sources=data['sources'],total_triangles=sum(len(g['corners']) for gs in world.values() for g in gs),
        export=b.export(header,nodes,world,('Sc_extend wing',0),OUT/'bw_pir_elite_b04_review_open.cmp'),animated_export=animated,
        authored_changes=['Separated formerly coplanar arch/receiver faces','Tapered outer arch crowns','Rising inner arch/cabin fillets','Longer aggressive lower prow','Compact old lower wing envelope with only outer stepped spar','Native nose strip UV and intentional honeycomb edge motifs'])
    shutil.copyfile(prev.OUT/'b04_review_palette.mat',OUT/'b04_review_palette.mat');manifest['external_prototype_palette']['path']=str(OUT/'b04_review_palette.mat')
    fit=json.loads((prev.OUT/'pylon_fit.json').read_text());fit=[r for r in fit if r['name'] not in ('HpWeapon05','HpWeapon06')]+prev.prev.PROOF
    manifest['square_mounts']=fit
    overlaps=ref.coplanar(data['objects']);assert not any('Short_B04_arch' in str(row['parts']) for row in overlaps),overlaps
    b.dump(OUT/'after_coplanar.json',overlaps)
    b.dump(OUT/'geometry.json',data);b.dump(OUT/'manifest.json',manifest);b.dump(OUT/'pylon_fit.json',fit)
    print('UV11',manifest['total_triangles'])

if __name__=='__main__':main()
