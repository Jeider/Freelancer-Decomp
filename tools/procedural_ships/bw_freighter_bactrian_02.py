"""BF28: shallow twin crowns, terminated panel wells and a framed belly recess."""
import copy
import json
import shutil
from collections import defaultdict

import numpy as np
import bw_freighter_bactrian_01 as old

u = old.u
ROOT = old.ROOT
SOURCE = old.OUT
OUT = SOURCE.parent / 'bf28_bactrian_02'
BASE = old.SOURCE
LEFT, LOW_FRONT, LOW_REAR, RIGHT = -2.55, -1.80, -.32, 1.05
DEPTH, FLOOR, COMPRESSION = .80, 4.10, .50


def roof_depth(z):
    return np.maximum(0, np.minimum.reduce([
        DEPTH*(z-LEFT)/(LOW_FRONT-LEFT), np.full_like(z, DEPTH),
        DEPTH*(RIGHT-z)/(RIGHT-LOW_REAR)]))


def deformation(points):
    p = np.asarray(points, float)
    result = p.copy()
    result[:, 1] -= np.minimum(roof_depth(p[:, 2]), COMPRESSION*np.maximum(0, p[:, 1]-FLOOR))
    result[:, 2] += np.maximum(0, np.minimum.reduce([
        .45*(p[:, 2]+8.8), .28*(-7.32-p[:, 2]), 1.5*(p[:, 1]-2.38)]))
    return result


def deformation_planes():
    a = DEPTH/(LOW_FRONT-LEFT)
    b = -DEPTH/(RIGHT-LOW_REAR)
    planes = [[0, 0, 1, -z] for z in (LEFT, LOW_FRONT, LOW_REAR, RIGHT)]
    planes += [[0, 1, 0, -FLOOR],
               [0, COMPRESSION, -a, a*LEFT-COMPRESSION*FLOOR],
               [0, COMPRESSION, 0, -DEPTH-COMPRESSION*FLOOR],
               [0, COMPRESSION, -b, b*RIGHT-COMPRESSION*FLOOR]]
    trim = np.array([[0, 0, .45, .45*8.8], [0, 0, -.28, -.28*7.32],
                     [0, 1.5, 0, -1.5*2.38]])
    planes.extend(trim)
    planes.extend(trim[i]-trim[j] for i in range(3) for j in range(i))
    return planes


def solid_field(obj, predicate):
    """Restore one planar skin field before drawing its replacement openings."""
    n, d, a, b, polygon = old.previous.plane_field(obj, predicate)
    rows = defaultdict(list)
    for group in obj['groups']:
        for tri in np.asarray(group['corners']):
            if u.normal(tri)@n < .99999 or max(abs(tri[:, :3]@n-d)) > 2e-4:
                rows[group['material']].append(tri)
    points = polygon[:, 0, None]*a + polygon[:, 1, None]*b + n*d
    builder = u.B()
    builder.face(points, u.P, (0, 0, 1, 1), normal=n,
                 uv=u.physical_uv(polygon, (.025, .24, .52, .48)))
    for group in builder.groups():
        rows[group['material']].extend(group['corners'])
    obj['groups'] = u.groups(rows)


def prepare_roof(objects):
    # Remove all eight old shoulder wells. They crossed the new slopes and
    # became bent channels in /01. Their host skins are restored below.
    objects[:] = [o for o in objects if ' | hump ' not in o['name']]
    for obj in objects:
        name = obj['name']
        if name == 'Lid | Clipped roof leaves':
            # The old roof recess covered the full length. Retain its exact
            # outer rim, but replace both bed and walls along with its holes.
            n, d, a, b, polygon = old.previous.plane_field(obj, lambda n,d,t:n[1]>.999 and d>5.79)
            points = polygon[:,0,None]*a+polygon[:,1,None]*b+n*d
            builder = u.B()
            builder.face(points, u.P, (0,0,1,1), normal=n,
                         uv=u.physical_uv(polygon, (.025,.24,.52,.48)))
            obj['groups'] = builder.groups()
        elif 'Upper shoulder' in name and ('Inner bevel' in name or 'Outer bevel' in name):
            solid_field(obj, lambda n,d,t:abs(n[2])<1e-5 and n[1]>.2)


def sculpt_roof(objects):
    changed = []
    planes = deformation_planes()
    for obj in objects:
        rows = defaultdict(list)
        moved = False
        for group in obj['groups']:
            for tri in np.asarray(group['corners'], float):
                roof = tri[:,1].max()>FLOOR and tri[:,2].max()>LEFT and tri[:,2].min()<RIGHT
                foot = tri[:,1].max()>2.38 and tri[:,2].max()>-8.8 and tri[:,2].min()<-7.32
                if not (roof or foot):
                    rows[group['material']].append(tri)
                    continue
                pieces = [tri.copy()]
                for plane in planes:
                    pieces = [t for piece in pieces for t in u.split.split_triangle(piece, plane)]
                for t in pieces:
                    xyz = deformation(t[:,:3])
                    if np.max(abs(xyz-t[:,:3]))>1e-8:
                        moved = True
                        t[:,:3] = xyz
                        t[:,3:6] = u.normal(t)
                    rows[group['material']].append(t)
        if moved:
            obj['groups'] = u.groups(rows)
            changed.append(obj['name'])
    return changed


def roof_panels(objects):
    lookup = {o['name']:o for o in objects}
    extra = []
    roof = lookup['Lid | Clipped roof leaves']
    for label, z0, z1 in [('front', -4.58, LEFT-.18), ('rear', RIGHT+.18, 3.55)]:
        for side, sign in [('Port',-1),('Starboard',1)]:
            q = np.array([[.12,z0+.12],[.24,z0],[1.08,z0],[1.08,z1-.12],
                          [.96,z1],[.12,z1]])
            q[:,0] *= sign
            extra.append(old.previous.explicit(roof,lambda n,d,t:n[1]>.999 and d>5.79,
                q,[0,2],side+' | '+label+' crown inset',depth=.11,bevel=.055,
                art=u.PIPES if label=='front' else u.HONEY,rotate=False))
            for band in ('Inner bevel','Outer bevel into flank'):
                obj = lookup[side+' | Upper shoulder | '+band]
                n,d,a,b,poly = old.previous.plane_field(obj,
                    lambda n,d,t:abs(n[2])<1e-5 and n[1]>.2 and t[:,2].max()<LEFT+.001)
                # Identical longitudinal terminations in both shoulder bands
                # match the roof panels and stop before its descending edges.
                ts = [t for t in u.triangles(obj) if u.normal(t)@n>.99999 and max(abs(t[:,:3]@n-d))<2e-4]
                ys = np.asarray(ts)[:,:,1]
                y0,y1 = ys.min()+.065,ys.max()-.065
                q = [[z0,y0],[z1-.08,y0],[z1,y0+.05],
                     [z1,y1],[z0+.08,y1],[z0,y1-.05]]
                extra.append(old.previous.explicit(obj,
                    lambda nn,dd,t,n=n,d=d:nn@n>.99999 and abs(dd-d)<2e-4,
                    q,[2,1],side+' | '+label+' crown '+band,depth=.085,bevel=.035,
                    art=u.PIPES if band=='Inner bevel' else u.VENT,rotate=True))
    objects.extend(extra)


def outer_shoulder_uv(objects):
    # This steep band is best read in longitudinal/vertical coordinates.
    # Inferring its cross-section from min/max X after clipping can select two
    # points on the same side of a tiny triangle, collapsing the old loft UV.
    for obj in objects:
        if 'Upper shoulder | Outer bevel' not in obj['name']:
            continue
        rows = defaultdict(list)
        fields = []
        for group in obj['groups']:
            for tri in np.asarray(group['corners']):
                if tri[:,2].min()>=-4.88001 and tri[:,2].max()<=3.87001:
                    fields.append(tri)
                else:
                    rows[group['material']].append(tri)
        for z0,z1 in [(-4.88,LEFT),(LEFT,RIGHT),(RIGHT,3.87)]:
            pieces = []
            for tri in fields:
                poly = u.clip_half(tri,2,z0,True)
                if len(poly):
                    poly = u.clip_half(poly,2,z1,False)
                # The clipped polygon is convex in this plane.
                for i in range(1,len(poly)-1):
                    t = poly[[0,i,i+1]].copy()
                    if u.native.area(t[None,:,:3])[0]>1e-12:
                        pieces.append(t)
            ts = np.asarray(pieces)
            ts[:,:,6:] = u.physical_uv(ts[:,:,[2,1]],(.317,.244,.537,.468))
            rows[u.P].extend(ts)
        obj['groups'] = u.groups(rows)


def replace_triangle(objects):
    for side, sign in [('Port',-1),('Starboard',1)]:
        obj = next(o for o in objects if o['name']==side+' | Tapered lower hull with triangular field')
        rows = defaultdict(list)
        patch = []
        n,d = u.find_plane(obj, lambda n,d,t:n[0]*sign>.78 and n[1]<-.60 and abs(n[2])<1e-5 and d>3.45)
        # Delete only the old triangular well's walls and backing. Its mouth
        # is refilled on the exact surrounding plane; the aft machinery bay
        # authored in /01 remains untouched.
        for group in obj['groups']:
            for tri in np.asarray(group['corners']):
                p = tri[:,:3]
                in_triangle = p[:,2].min()>-4.641 and p[:,2].max()<-1.279 and p[:,1].min()>-3.521 and p[:,1].max()<-1.299
                on_skin = max(abs(p@n-d))<2e-4
                if in_triangle and not on_skin:
                    if u.normal(tri)@n>.99999:
                        t = tri.copy()
                        # The original recess was pushed along X, not along
                        # its normal. Lift its exact triangulation back along
                        # X so its kinked boundary meets the surrounding skin.
                        t[:,0] += (d-t[:,:3]@n)/n[0]
                        t[:,3:6] = n
                        patch.append(t)
                else:
                    rows[group['material']].append(tri)
        assert patch, side
        a,b = u.frame(n)
        patch = np.asarray(patch)
        coords = np.stack([patch[:,:,:3]@a,patch[:,:,:3]@b],-1)
        patch[:,:,6:] = u.physical_uv(coords,(.025,.24,.52,.48))
        rows[u.P].extend(patch)
        obj['groups'] = u.groups(rows)
        # Broad, flat-bottomed service field follows the lower chine. A
        # slanted forward end echoes the hull; no isolated triangle remains.
        q = [[-4.38,-1.14],[-1.16,-1.14],[-.92,-1.40],[-.92,-3.18],
             [-1.22,-3.48],[-3.38,-3.48],[-4.38,-2.32]]
        well = old.previous.explicit(obj,
            lambda nn,dd,t:nn@n>.99999 and abs(dd-d)<2e-4,
            q,[2,1],side+' | lower chine framed service bay',depth=.20,bevel=.12,
            art=(.035,.13,.43,.66),rotate=False)
        objects.append(well)
        obj['name'] = side+' | Tapered lower hull with framed service field'


def main():
    assert shutil.disk_usage(ROOT).free>8*1024**3
    validation = json.loads((SOURCE/'validation.json').read_text('utf8'))
    for filename,key in [('geometry.json','geometry_sha256'),('bw_pir_freighter_bf28.blend','blend_sha256')]:
        assert u.digest(SOURCE/filename)==validation[key], 'Review changed source first'
    registry = json.loads((ROOT/'assets/design/retained_models.json').read_text('utf8'))
    record = next(m for m in registry['models'] if m['model']=='bw_pir_freighter')['editable_scene']
    assert u.digest(ROOT/record['path'])==record['sha256']
    data = json.loads((BASE/'geometry.json').read_text('utf8'))
    objects = data['objects']
    prepare_roof(objects)
    changed = sculpt_roof(objects)
    # Retain /01's eight lower wells, aft deck fix and slight front-foot trim.
    old.lower_relief(objects)
    replace_triangle(objects)
    # Common physical charts on the rebuilt surfaces; dark beds get their
    # own deliberate atlas crops after the structural cuts.
    roof_objects = [o for o in objects if o['name']=='Lid | Clipped roof leaves' or 'Upper shoulder' in o['name']]
    u.coherent_bands(roof_objects)
    outer_shoulder_uv(objects)
    roof_panels(objects)
    data['triangles'] = sum(len(g['corners']) for o in objects for g in o['groups'])
    data['scope'] = 'Shallow flat-bottomed twin crowns with terminated wells; framed lower chine bays replace triangles.'
    OUT.mkdir(parents=True,exist_ok=True)
    old.mesh.dump(OUT/'geometry.json',data)
    for name in ('materials.json','native_material_audit.json','authoring_controls.json','cockpit_fit.json','user_flank_reference.png'):
        shutil.copyfile(SOURCE/name,OUT/name)
    refs = SOURCE.parent.parent/'references'
    for origin,target in [('C:/Users/Freel/AppData/Local/Temp/codex-clipboard-p3R0gR.png','user_bactrian_shallow_profile.png'),
                          ('C:/Users/Freel/AppData/Local/Temp/codex-clipboard-EabMA9.png','user_bactrian_lower_triangle.png')]:
        if not (refs/target).exists():
            shutil.copyfile(origin,refs/target)
        shutil.copyfile(refs/target,OUT/target)
    old.mesh.dump(OUT/'geometry_check.json',dict(triangles=data['triangles'],new_wells=u.CUTS,
        source_geometry_sha256=validation['geometry_sha256'],source_blend_sha256=validation['blend_sha256'],
        changed_roof_objects=changed,roof_profile=dict(z=[LEFT,LOW_FRONT,LOW_REAR,RIGHT],y=[5.8,5.,5.,5.8]),
        old_triangular_wells_removed=True,old_crossing_shoulder_wells_removed=True))
    old.mesh.dump(OUT/'uv_recipes.json',dict(charts=u.CHARTS,cuts=u.CUTS,policy=data['scope']))
    u.native.OUT = OUT
    old.mesh.dump(OUT/'uv_distortion.json',u.native.uv_distortion(objects))
    print(json.dumps(dict(output=str(OUT),triangles=data['triangles'],wells=len(u.CUTS))))


if __name__=='__main__':
    main()
