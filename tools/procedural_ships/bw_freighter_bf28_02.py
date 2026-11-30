"""BF28/02: rebuild the rejected box as swept shoulders and a stepped hull.

This is a new offline shape revision. Native cabin/HP/keys and serializers are
reused; every large cargo-hull surface, wing and engine housing is reauthored.
"""
import json
import struct
from pathlib import Path

import numpy as np

import bw_freighter_bf28 as base

B, P, D, PANEL, ACCENT, GRILL = base.B, base.P, base.D, base.PANEL, base.ACCENT, base.GRILL
OUT = base.TOPIC/'prototypes/bf28_02'
ZBREAKS = [-11.15, -8.60, -5.80, 1.80, 4.60, 7.45]
WIDTHS = [1.99, 3.35, 4.25, 4.25, 3.80, 2.90]
YBREAKS = [-.50, .20]
# Outer shoulder, waist, lower wedge. Unlike /01 the side changes direction in
# plan, in section and along its lower perimeter; it is not an extruded panel.
SIDE = np.array([[-11.15,1.05],[-6.40,5.05],[2.25,5.05],[4.55,2.05],
                 [7.45,1.75],[7.45,-1.40],[4.95,-3.45],[-6.30,-3.45],
                 [-9.50,-.85],[-11.15,-.35]])
CROWN = np.array([[.33346,3.03818,-9.18573],[2.08,5.80,-6.10],[1.98,5.80,1.70],
                  [2.03,2.85,4.85],[2.03,2.65,7.45],[1.85,-1.65,7.45],
                  [.90,-3.90,4.95],[.90,-3.90,-6.30],[1.52,-1.12,-9.50],
                  [1.55,-.68,-11.15]])
CHEVRON = np.array([[-10.01,1.22],[-6.00,4.43],[1.93,4.43],[4.14,1.75],
                     [2.15,1.75],[.68,1.22],[-.49,1.22],[-2.06,1.71],[-7.70,.85]])
SLOT = np.array([[-.90,.10],[7.12,.10],[7.12,.92],[-.90,.92]])
LOWER_FRONT = np.array([[-8.98,-1.03],[-6.01,-.82],[-4.48,-2.96],[-6.16,-2.96]])
LOWER_AFT = np.array([[-5.55,-.82],[6.50,-.82],[6.65,-1.40],[4.71,-2.95],[-4.02,-2.95]])


def clip(poly, axis, boundary, positive):
    result=[]
    for a,b in zip(poly,poly[1:]+poly[:1]):
        da,db=a[axis]-boundary,b[axis]-boundary
        ia=da>=-1e-9 if positive else da<=1e-9
        ib=db>=-1e-9 if positive else db<=1e-9
        if ia:result.append(a)
        if ia!=ib:result.append(a+(b-a)*da/(da-db))
    return result


def refine(loop):
    """Keep every common boundary on exactly the same piecewise-linear skin."""
    result=[]
    for a,c in zip(loop,np.roll(loop,-1,axis=0)):
        ts=[0.]
        for axis,values in [(0,ZBREAKS),(1,YBREAKS)]:
            if abs(c[axis]-a[axis])<1e-9:continue
            ts += [(v-a[axis])/(c[axis]-a[axis]) for v in values
                   if 1e-8<(v-a[axis])/(c[axis]-a[axis])<1-1e-8]
        result += [a+(c-a)*t for t in sorted(set(ts))]
    return np.array(result)


def skin(q, offset=0):
    q=np.asarray(q);z,y=q[:,0],q[:,1]
    x=np.interp(z,ZBREAKS,WIDTHS)-.16*np.maximum(y-.20,0)-.32*np.maximum(-.50-y,0)+offset
    return np.c_[x,y,z]


def mapped(b, outline, holes=(), offset=0, material=P, normal=(1,0,0)):
    """Triangulate true bends, not an arbitrary nonplanar polygon fan."""
    outline=refine(np.asarray(outline,float));holes=[refine(np.asarray(h,float)) for h in holes]
    pts,tris,loops=base.planar_mesh(outline,holes)
    for ids in tris:
        fragments=[list(pts[ids])]
        for axis,breaks in [(0,ZBREAKS[1:-1]),(1,YBREAKS)]:
            for value in breaks:
                next_fragments=[]
                for poly in fragments:
                    lo=min(p[axis] for p in poly);hi=max(p[axis] for p in poly)
                    if lo+1e-8<value<hi-1e-8:
                        next_fragments.extend([clip(poly,axis,value,True),clip(poly,axis,value,False)])
                    else:next_fragments.append(poly)
                fragments=[p for p in next_fragments if len(p)>=3]
        for poly in fragments:b.face(skin(np.array(poly),offset),material,normal=normal)
    return loops


def well(b, loop, depth, material=D):
    front=skin(loop);back=skin(loop,-depth)
    base.bridge(b,front,back,D,True)
    mapped(b,loop,offset=-depth,material=material)


def field(b, outline, offset, depth=.16, material=P):
    ls=mapped(b,outline,offset=offset,material=material)
    base.bridge(b,skin(ls[0],offset),skin(ls[0],offset-depth),material)
    mapped(b,ls[0],offset=offset-depth,material=material,normal=(-1,0,0))


def hull_side(side):
    prefix='Port' if side<0 else 'Starboard'
    b=B();loops=mapped(b,SIDE,[CHEVRON,LOWER_FRONT,LOWER_AFT,SLOT])
    well(b,loops[1],.72)
    well(b,loops[2],.27)
    well(b,loops[3],.27)
    front=skin(loops[4]);back=front.copy();back[:,0]=.015
    base.bridge(b,front,back,D,True)
    # Simple planar back wall is behind the full native wing sweep.
    b.face(back,D,normal=(1,0,0))
    base.add(prefix+' swept chevron shell and closed receiver',base.mirror(b.groups(),side))

    # Wide forward cheek has an angular heel and a raked termination. Its skin
    # crosses the actual plan-view bends, making broad facets rather than a box.
    b=B()
    field(b,[[-9.59,1.33],[-5.82,4.12],[.43,4.12],[-1.74,1.99],[-7.29,1.12]],-.22,.34)
    base.add(prefix+' compound-angle donor cheek',base.mirror(b.groups(),side))
    b=B()
    # Louvers have a sloping blade face and an undercut; their lengths follow
    # both diagonal sides of the chevron instead of one rectangular grille.
    for y,z0,z1 in [(1.91,-.97,3.79),(2.53,-.38,3.28),(3.15,.21,2.76),(3.77,.79,2.25)]:
        poly=refine(np.array([[z0,y-.10],[z1,y-.10],[z1-.14,y+.17],[z0+.17,y+.17]]))
        a=skin(poly,-.55);c=a.copy();c[:,0]=skin(poly,-.19)[:,0]
        c[:,1]+=.06
        base.bridge(b,a,c,PANEL)
        b.face(a,D,normal=(-1,0,0));b.face(c,PANEL,normal=(1,.4,0))
    base.add(prefix+' broad sloping ventilation vanes',base.mirror(b.groups(),side))

    b=B()
    field(b,[[-8.48,-1.18],[-6.15,-1.06],[-4.91,-2.73],[-6.04,-2.73]],-.14,.12)
    field(b,[[-5.12,-1.05],[6.15,-1.05],[6.27,-1.38],[4.59,-2.72],[-3.89,-2.72]],-.14,.12)
    base.add(prefix+' broken lower wedge armor',base.mirror(b.groups(),side))

    # A shallow, wide ledge forms the lower boundary of the chevron. It steps
    # upward into the aft engine saddle. It is embedded in the shell throughout.
    b=B()
    belt=[[-2.80,.33],[-.90,.97],[4.70,.97],[5.45,1.35],[1.30,1.35],
          [-.60,1.16],[-2.80,.64]]
    field(b,belt,.21,.26,P)
    base.add(prefix+' connected dogleg waist ledge',base.mirror(b.groups(),side))


def body():
    b=B()
    # The front, crown, diagonal corner belts and tapered belly share vertices.
    # No uniform bevel around an extruded block: each station has its own width.
    for side in [-1,1]:
        for i,(a,c) in enumerate(zip(SIDE,np.roll(SIDE,-1,axis=0))):
            ts=[0.,1.]
            for axis,breaks in [(0,ZBREAKS),(1,YBREAKS)]:
                if abs(c[axis]-a[axis])>1e-9:
                    ts += [(v-a[axis])/(c[axis]-a[axis]) for v in breaks
                           if 1e-8<(v-a[axis])/(c[axis]-a[axis])<1-1e-8]
            ts=sorted(set(ts));j=(i+1)%len(SIDE)
            for t0,t1 in zip(ts,ts[1:]):
                out0,out1=skin(np.array([a+(c-a)*t0,a+(c-a)*t1]))
                in0=CROWN[i]+(CROWN[j]-CROWN[i])*t0
                in1=CROWN[i]+(CROWN[j]-CROWN[i])*t1
                q=np.array([out0,out1,in1,in0]);q[:,0]*=side
                normal=np.array([side,.20 if i<4 else -.30,0.])
                # These are broad authored shoulders. Ochre only on fore/aft
                # diagonal corner faces, not a uniform strip around the hull.
                b.face(q,ACCENT if i in (0,2) else P,normal=normal)
    for i,(a,c) in enumerate(zip(CROWN,np.roll(CROWN,-1,axis=0))):
        if i==1:continue
        p=np.array([[-a[0],a[1],a[2]],a,c,[-c[0],c[1],c[2]]])
        normal=np.cross([0,c[1]-a[1],c[2]-a[2]],[1,0,0])
        b.face(p,P,normal=normal)
    # Shoulders begin beside the rear native fairing, behind the actual glass.
    # The center hood meets its measured rear instead of adding another neck.
    # The crown narrows towards the rear. Keep the two native roof leaves in
    # the calm central plateau, clear of the wider diagonal side shoulders.
    roof=[[-2.08,-6.10],[2.08,-6.10],[1.98,1.70],[-1.98,1.70]]
    aperture=[[-1.86,-5.82],[1.86,-5.82],[1.86,1.42],[-1.86,1.42]]
    mapping=lambda q:np.c_[q[:,0],np.full(len(q),5.80),q[:,1]]
    ls=base.surface(b,roof,mapping,(0,1,0),[aperture])
    base.well(b,ls[1],mapping,(0,1,0),4.63,D)
    base.add('Swept roof shoulders tapered keel and complete hold',b)
    for sign,name in [(1,'baydoor01_lod1'),(-1,'baydoor02_lod1')]:
        b=B();xa,xb=(.012,1.72) if sign>0 else (-1.72,-.012)
        base.slab(b,[[xa,-5.81],[xb,-5.81],[xb,1.41],[xa,1.41]],
            lambda q:np.c_[q[:,0],np.full(len(q),5.79),q[:,1]],(0,1,0),.10,P)
        base.add(name+' fitted flat cargo leaf',b,name,'Moving cargo roof')


def wing(side):
    b=B()
    outline=np.array([[2.57,-.72],[4.02,-.72],[8.77,1.66],[9.08,4.42],
                      [8.35,4.92],[5.60,4.72],[4.70,5.44],[2.57,5.44]])
    inset=np.array([[3.15,-.22],[3.93,-.22],[8.26,1.97],[8.51,4.13],
                    [8.20,4.40],[5.44,4.16],[4.50,4.93],[3.15,4.93]])
    mapping=lambda q:np.c_[q[:,0],.63-.035*(q[:,0]-2.57),q[:,1]]
    n=(.035,1,0);ls=base.surface(b,outline,mapping,n,[inset])
    base.bridge(b,mapping(ls[0]),mapping(ls[0])-[0,.27,0],P)
    base.well(b,ls[1],mapping,n,.085,D)
    under=lambda q:mapping(q)-[0,.27,0]
    ls2=base.surface(b,outline,under,(-.035,-1,0),[inset])
    base.well(b,ls2[1],under,(-.035,-1,0),.065,D)
    for poly in [ [[3.41,.12],[3.86,.12],[5.84,1.17],[4.93,2.11],[3.41,2.11]],
                  [[3.41,2.40],[5.10,2.40],[6.10,1.40],[7.97,2.19],
                   [8.14,3.89],[5.31,3.65],[4.33,4.58],[3.41,4.58]] ]:
        base.slab(b,poly,lambda q:mapping(q)-[0,.031,0],n,.045,P)
    name='Port' if side<0 else 'Starboard'
    base.add(name+' swept trapezoid wing with angular fields',base.mirror(b.groups(),side),
        f'bw_{"port" if side<0 else "star"}_wing2_lod1','Sliding wings')


def support(side):
    b=B()
    # Substantial raked saddle ties the pod to the lower waist; it has its own
    # slope in both plan and profile, not a thin triangle under a floating box.
    a=np.array([[3.10,-.38,1.10],[4.33,-.38,1.10],[5.68,-1.23,3.64],
                [5.68,-2.02,6.87],[3.08,-2.02,6.87],[3.08,-.38,5.80]])
    c=a.copy();c[:,1]-=.43
    base.bridge(b,a,c,P);b.face(a,P,normal=(0,1,0));b.face(c,P,normal=(0,-1,0))
    base.add(('Port' if side<0 else 'Starboard')+' raked integrated pod saddle',base.mirror(b.groups(),side))


def ring(z,x,y,w,h,cut):
    q=base.octagon(z,w,y-h,y+h,cut);q[:,0]+=x;return q


def engine(side=0):
    b=B()
    if side==0:
        x,y=0,.38
        stations=[(6.65,2.13,2.05,.52),(7.27,2.52,2.48,.68),(8.10,2.52,2.48,.68),
                  (8.42,2.35,2.26,.62),(8.73,2.35,2.26,.62),
                  (9.56,1.98,1.98,.58),(9.87,1.98,1.98,.58),(10.40,1.77,1.80,.51)]
        owner='Root';title='Central stepped octagonal exhaust'
    else:
        x,y=5.18*side,-2.24
        stations=[(3.22,1.04,1.13,.30),(3.84,1.34,1.38,.36),(5.10,1.34,1.38,.36),
                  (5.61,1.34,1.38,.36),(7.58,1.34,1.38,.36),
                  (8.06,1.19,1.23,.32),(8.31,1.19,1.23,.32),(8.64,1.10,1.12,.30)]
        owner=f'bw_{"port" if side<0 else "star"}_eng_lod1';title=('Port' if side<0 else 'Starboard')+' chamfered side pod'
    rings=[ring(z,x,y,w,h,cut) for z,w,h,cut in stations]
    for i,(a,c) in enumerate(zip(rings,rings[1:])):
        base.loft(b,[a,c],ACCENT if side and i==2 else (PANEL if not side and i in (2,4,6) else P),caps=False)
    b.face(rings[0],P,normal=(0,0,-1))
    end=rings[-1];center=end.mean(0);mouth=center+(end-center)*.82
    base.bridge(b,end,mouth,P,normal=(0,0,1))
    back=mouth-[0,0,.75 if not side else .52]
    base.bridge(b,mouth,back,D,True);b.face(back,GRILL,(0,0,1,1),(0,0,1))
    if not side:
        for dx in np.linspace(-1.20,1.20,7):
            a=np.array([[dx-.035,y-1.17,back[0,2]+.04],[dx+.035,y-1.17,back[0,2]+.04],
                        [dx+.035,y+1.17,back[0,2]+.04],[dx-.035,y+1.17,back[0,2]+.04]])
            base.loft(b,[a,a+[0,0,.33]],PANEL)
    else:
        for dy in np.linspace(-.68,.68,5):
            a=np.array([[x-.83,y+dy-.045,back[0,2]+.03],[x+.83,y+dy-.045,back[0,2]+.03],
                        [x+.83,y+dy+.045,back[0,2]+.03],[x-.83,y+dy+.045,back[0,2]+.03]])
            base.loft(b,[a,a+[0,0,.25]],PANEL)
    base.add(title,b,owner,'Three engine assembly')


def hinges(nodes):
    cons=base.f.mesh.child(base.f.mesh.child(nodes[0],'Cmpnd'),'Cons')
    rev=base.f.mesh.child(cons,'Rev');raw=bytearray(rev.blob);changes=[]
    for off in range(0,len(raw),208):
        name=base.f.mesh.string(raw[off+64:off+128])
        if name not in ('baydoor01_lod1','baydoor02_lod1'):continue
        old=struct.unpack_from('<3f',raw,off+128)
        new=(1.72 if old[0]>0 else -1.72,5.75,old[2])
        struct.pack_into('<3f',raw,off+128,*new)
        changes.append(dict(object=name,old_origin=old,new_origin=new,
            reason='BF28/02 narrower roof plateau; native joint axes and motion keys retained'))
    rev.blob=bytes(raw);return changes


def main():
    base.OUT=OUT;base.BODY_WIDTH_SCALE=1.0
    old_forebody=base.forebody
    def fitted_prow():
        old_forebody()
        # The native lower shell leaves a short former-fin socket behind the
        # new prow. Carry the belly to the actual prow end, rather than leaving
        # a background-visible triangular opening in the side/bottom view.
        for e in base.OBJECTS:
            if e['name']=='Closed belly beneath immutable cabin':
                b=B()
                base.loft(b,[base.octagon(-15.68,.868,-.36,.30,.12),
                    base.octagon(-14.55,.97,-.49,.30,.12),
                    base.octagon(-12.43,1.07,-.68,.22,.14),
                    base.octagon(-9.186,1.70,-.68,.16,.18)])
                e['groups']=b.groups()
        for e in base.OBJECTS:
            if e['category']!='New BF28 forebody':continue
            for g in e['groups']:
                q=g['corners'];mask=q[...,2]<-15.656
                q[...,2][mask]=-15.656+(q[...,2][mask]+15.656)*((21.80-15.656)/(23.20-15.656))
                for tri in q:
                    n=base.f.mesh.unit(np.cross(tri[1,:3]-tri[0,:3],tri[2,:3]-tri[0,:3]))
                    tri[:,3:6]=n
    base.forebody=fitted_prow
    base.main_body_and_hold=body;base.hull_side=hull_side;base.wing=wing
    base.support=support;base.engine=engine;base.adapt_roof_hinges=hinges
    original_uv=base.native_patch_uv
    def exportable_uv(groups):
        result=original_uv(groups)
        for g in result:
            p=g['corners'][...,:3].astype('float32').astype(float)
            keep=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)>1e-7
            g['corners']=g['corners'][keep]
        return [g for g in result if len(g['corners'])]
    base.native_patch_uv=exportable_uv
    base.main()
    manifest=json.loads((OUT/'manifest.json').read_text('utf8'))
    manifest['stage']='Offline BF28/02 shape correction after explicit rejection of the box-like BF28/01'
    manifest['rejected_predecessor']=(OUT.parent/'bf28_01').as_posix()
    manifest['user_review']='Lost the interesting angularity; the result is a box.'
    manifest['implementation_notes']=[
        'Rebuilt all cargo skin with varying plan width, strongly inclined shoulders, narrower roof and keel.',
        'Deep bent chevron cavity, compound-angle front cheek and four sloping louvers integrated into the hull.',
        'Dogleg waist ledge and fixed raked engine saddles connect the main volumes.',
        'Wings are short trapezoids with swept clipped corners, distinct from the earlier triangular blades.',
        'Stepped central exhaust and block-shaped chamfered side pods follow the BF28 engine triangle.',
        'Original cabin/UV/normals, 55 HP and animation payloads unchanged. HP remain provisional.',
        'New belly continues to the prow end, closing the former fin socket below the unchanged cabin.',
        'Artistic acceptance pending; no production LOD/SUR/damage or installation.']
    base.dump(OUT/'manifest.json',manifest)


if __name__=='__main__':main()
