"""BF28: paired lower notches, smaller stern, fitted elite-style equipment pads."""
import copy
import json
import shutil
from collections import defaultdict

import numpy as np
import bw_freighter_bactrian_02 as previous
import bw_elite_b04_uv_09 as elite

u = previous.u
ROOT, SOURCE = previous.ROOT, previous.OUT
OUT = SOURCE.parent / 'bf28_bactrian_03'
WP = 4067015673
LOWER_Z = [-8.2, -3.1, -2.35, -1.02, -.36, 1.65, 2.12, 3.40, 4.02, 5.85, 7.72, 8.17]
LOWER_Y = [-4.15, -4.15, -3.43, -3.43, -4.15, -4.15, -3.43, -3.43, -4.15, -3.94, -1.50, -1.32]
STERN_Z = [4.22, 5.72, 6.62, 8.17, 9.62, 10.22, 12.32]
STERN_SCALE = [1., .94, .88, .80, .76, .74, .69]
PYLONS = []


def lower_offset(z):
    return np.interp(z, LOWER_Z, LOWER_Y) + 4.15


def shape(points):
    p = np.asarray(points, float)
    result = p.copy()
    # One common deformation for skin and all existing inset walls/backings.
    # Blend upwards before reaching the untouched waist, not a loose bottom cap.
    result[:, 1] += np.minimum(lower_offset(p[:, 2]), .80*np.maximum(-.60-p[:, 1],0))
    scale = np.interp(p[:, 2], STERN_Z, STERN_SCALE)
    result[:, 0] *= scale
    result[:, 1] = 1.05 + (result[:, 1]-1.05)*scale
    return result


def reshape(objects):
    changed = []
    for obj in objects:
        name = obj['name']
        if ('engine' in name.lower() or 'wing' in name.lower() or 'pod saddle' in name
                or name.startswith(('BF28 |', 'Fitted Dromedary', 'Forebody keel'))):
            continue
        if name == 'Lower aft deck above engine collar':
            continue
        rows = defaultdict(list)
        for g in obj['groups']:
            for tri in np.asarray(g['corners']):
                pieces = [tri.copy()]
                if tri[:, 1].min() < -.6 or tri[:, 2].max() > STERN_Z[0]:
                    # Intersect the actual mesh with every profile break first.
                    # Short interpolation spans keep the tapered inset beds planar.
                    breaks = sorted(set(LOWER_Z + STERN_Z))
                    for z in breaks:
                        if tri[:, 2].min()+1e-7 < z < tri[:, 2].max()-1e-7:
                            pieces = [t for a in pieces for t in u.split.split_triangle(a, [0,0,1,-z])]
                    if tri[:, 1].min() < -.6 < tri[:, 1].max():
                        pieces = [t for a in pieces for t in u.split.split_triangle(a, [0,1,0,.6])]
                for t in pieces:
                    # The lower blend is piecewise affine. Split its meeting
                    # plane too, so different UV tessellations cannot leave
                    # cracks when they cross the same sculpted boundary.
                    z=float(t[:,2].mean())
                    k=int(np.clip(np.searchsorted(LOWER_Z,z)-1,0,len(LOWER_Z)-2))
                    a=(LOWER_Y[k+1]-LOWER_Y[k])/(LOWER_Z[k+1]-LOWER_Z[k])
                    b=LOWER_Y[k]+4.15-a*LOWER_Z[k]
                    sections=u.split.split_triangle(t,[0,-.8,-a,-.48-b])
                    for part in sections:
                        part[:,:3]=shape(part[:,:3])
                        part[:,3:6]=u.normal(part)
                        rows[g['material']].append(part)
        obj['groups'] = u.groups(rows)
        changed.append(name)
    engine = next(o for o in objects if o['name'].startswith('Central engine'))
    for g in engine['groups']:
        t = np.asarray(g['corners'], float)
        # Symmetric radial reduction includes the existing inner throat/rim.
        s = np.interp(t[:,:,2], STERN_Z, STERN_SCALE)
        t[:,:,0] *= s
        t[:,:,1] = 1.05+(t[:,:,1]-1.05)*s
        for tri in t:
            tri[:,3:6] = u.normal(tri)
        g['corners'] = t
    changed.append(engine['name'])
    deck = next(o for o in objects if o['name']=='Lower aft deck above engine collar')
    # Retain the projecting shelf as a distinct thick platform, moved down to
    # the new stern. A mild pitch follows the slope without bending its hatch.
    for g in deck['groups']:
        t = np.asarray(g['corners'], float)
        t[:,:,0] *= .86
        t[:,:,1] -= .30 + .14*(t[:,:,2]-5.90)
        for tri in t:
            tri[:,3:6] = u.normal(tri)
        g['corners'] = t
    changed.append(deck['name'])
    return changed


def pylon(objects, name, host_names, axis, sign, center, half):
    hosts = [o for o in objects if o['name'] in host_names]
    axes = [i for i in range(3) if i != axis]
    foot = np.array([[-1,-1],[1,-1],[1,1],[-1,1]])*half+center
    ends = [elite.intersections(hosts, axis, p) for p in foot]
    skin = np.array([v[1] if sign>0 else v[0] for v in ends])
    samples = [elite.intersections(hosts, axis, [a,b])
               for a in np.linspace(center[0]-half, center[0]+half, 13)
               for b in np.linspace(center[1]-half, center[1]+half, 13)]
    root = min(v[1] for v in samples)-.012 if sign>0 else max(v[0] for v in samples)+.012
    cap = (skin.max() if sign>0 else skin.min())+sign*.13
    assert all(sign*(root-(v[0] if sign>0 else v[1]))>.015 for v in ends), name
    base = np.zeros((4,3));base[:,axes] = foot;base[:,axis] = root
    top = base.copy();top[:,axes] = center+(foot-center)*.76;top[:,axis] = cap
    builder = u.B();n = np.eye(3)[axis]*sign
    for i in range(4):
        j = (i+1)%4
        q = np.array([base[i],base[j],top[j],top[i]])
        nn = q.mean(0)-base.mean(0);nn[axis] = 0
        a = u.normalize(q[1]-q[0]);b = u.normalize(q[3]-q[0])
        uv = np.c_[q@a,q@b]*.20+[.54,.76]
        builder.face(q,u.P,(0,0,1,1),normal=nn,uv=uv)
    builder.face(base,u.P,(0,0,1,1),normal=-n,uv=foot*.15+[.5,.5])
    builder.face(top,WP,(0,0,1,1),normal=n,uv=[[0,0],[1,0],[1,1],[0,1]])
    objects.append(dict(name=name,category='Elite square surface-fitted pylon',groups=builder.groups()))
    PYLONS.append(dict(name=name,hosts=host_names,axis=axis,sign=sign,base=root,cap=cap,
                       center=center,half=half,square_cap=2*half*.76,skin=skin,
                       reference='bw_elite_b04_uv_09.pad',footprint_samples=len(samples)))


def add_pylons(objects):
    for sign, side in [(-1,'Port'),(1,'Starboard')]:
        pylon(objects,side+' | wing weapon pad',
              [side+' | Solid tapered wing with broad root bevels'],1,1,[sign*6.15,.88],.29)
        pylon(objects,side+' | cabin side weapon pad',
              ['BF28 | Wide cabin terraces and outer chines'],0,sign,[-.10,-11.65],.25)
        pylon(objects,side+' | aft shelf equipment pad',
              ['Lower aft deck above engine collar'],1,1,[sign*1.43,7.18],.24)
    pylon(objects,'Bactrian | forward deck equipment pad',
          ['BF28 | Short flat deck behind cabin','BF28 | Wide cabin terraces and outer chines'],
          1,1,[0,-10.65],.27)


def main():
    assert shutil.disk_usage(ROOT).free>8*1024**3
    validation = json.loads((SOURCE/'validation.json').read_text('utf8'))
    for filename,key in [('geometry.json','geometry_sha256'),('bw_pir_freighter_bf28.blend','blend_sha256')]:
        assert u.digest(SOURCE/filename)==validation[key], 'Source changed: inspect manual edits'
    data = json.loads((SOURCE/'geometry.json').read_text('utf8'))
    objects = data['objects']
    changed = reshape(objects)
    # UV changes have their own explicit material/atlas recipes.
    import bw_freighter_bactrian_03_uv as uv
    uv.remap(objects)
    add_pylons(objects)
    data.update(triangles=sum(len(g['corners']) for o in objects for g in o['groups']),
                scope='Lower twin notches; symmetric smaller main engine; fitted elite pads; coherent native UV and textured throats.')
    OUT.mkdir(parents=True,exist_ok=True)
    previous.old.mesh.dump(OUT/'geometry.json',data)
    for name in ('materials.json','native_material_audit.json','authoring_controls.json','cockpit_fit.json',
                 'user_flank_reference.png','user_bactrian_shallow_profile.png','user_bactrian_lower_triangle.png'):
        shutil.copyfile(SOURCE/name,OUT/name)
    refs = SOURCE.parent.parent/'references'
    for origin,target in [('tLYzTi','user_bactrian_lower_profile'),('YpzuQL','user_bactrian_uv_repetition'),
                          ('jr2hoC','user_bactrian_uv_shoulder'),('TmcUoL','user_bactrian_uv_side'),('PA5c3b','user_bactrian_uv_cabin')]:
        src = ROOT.__class__('C:/Users/Freel/AppData/Local/Temp')/('codex-clipboard-'+origin+'.png')
        dst = refs/(target+'.png')
        if not dst.exists():shutil.copyfile(src,dst)
        shutil.copyfile(dst,OUT/dst.name)
    previous.old.mesh.dump(OUT/'geometry_check.json',dict(source_geometry_sha256=validation['geometry_sha256'],
        source_blend_sha256=validation['blend_sha256'],changed_geometry=changed,pylons=PYLONS,
        lower_profile=dict(z=LOWER_Z,y=LOWER_Y),stern=dict(z=STERN_Z,radial_scale=STERN_SCALE),
        new_wells=[],side_engine_geometry_preserved=True))
    previous.old.mesh.dump(OUT/'uv_recipes.json',dict(charts=uv.CHARTS,engines=uv.ENGINES,
        policy='Native 128/256 and their darker variants. Actual-length bands; varied atlas fields; no material additions.'))
    u.native.OUT = OUT
    previous.old.mesh.dump(OUT/'uv_distortion.json',u.native.uv_distortion(objects))
    print(json.dumps(dict(output=str(OUT),triangles=data['triangles'],pylons=len(PYLONS))))


if __name__=='__main__':
    main()
