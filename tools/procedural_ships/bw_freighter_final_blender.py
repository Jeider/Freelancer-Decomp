"""Native-texture LODs and wounds cut from accepted Bactrian geometry."""
import json
import math
import sys
from pathlib import Path
import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from blender_workspace import configure
configure('ship_design')
from rh_concept_b_final_blender import mesh_object, groups_from_mesh
import bw_elite_final_blender as work

OUT = HERE.parents[1] / 'out/ship_design/bw_family/freighter/bw_pir_freighter'
DATA = json.loads((OUT / 'input.json').read_text('utf8'))
C = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))
work.DATA = DATA
work.DM = DATA['damage_material']
DM = work.DM


def topology(obj):
    obj.data.validate(verbose=False, clean_customdata=False)
    bm=bmesh.new();bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=2e-6)
    for iteration in range(4000):
        boundary=[e for e in bm.edges if e.is_boundary]
        if not boundary:break
        verts=list({v for e in boundary for v in e.verts});kd=KDTree(len(verts))
        for i,v in enumerate(verts):kd.insert(v.co,i)
        kd.balance();found=None
        for e in boundary:
            a,b=e.verts;delta=b.co-a.co;length=delta.length_squared
            if length<1e-14:continue
            for _,index,_ in kd.find_range((a.co+b.co)*.5,math.sqrt(length)*.50001):
                v=verts[index]
                if v in e.verts or any(v in face.verts for face in e.link_faces):continue
                t=(v.co-a.co).dot(delta)/length
                if 1e-5<t<1-1e-5 and (a.co+delta*t-v.co).length<2e-6:
                    found=e,a,v,t;break
            if found:break
        if found is None:break
        e,a,v,t=found;_,new=bmesh.utils.edge_split(e,a,t);new.co=v.co.copy()
        bmesh.ops.weld_verts(bm,targetmap={new:v})
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bmesh.ops.dissolve_degenerate(bm,dist=1e-6,edges=list(bm.edges))
    report=dict(boundary_edges=sum(e.is_boundary for e in bm.edges),nonmanifold_edges=sum(not e.is_manifold for e in bm.edges),
                volume=abs(bm.calc_volume(signed=True)),conformed=iteration)
    bm.to_mesh(obj.data);bm.free();obj.data.update()
    assert report['nonmanifold_edges']==0 and report['volume']>1e-7,(obj.name,report)
    return report


work.topology=topology


def dump(name, data):
    (OUT / name).write_text(json.dumps(data, indent=2) + '\n', encoding='utf8')


def groups(obj):
    return groups_from_mesh(obj.data, [int(m.name) for m in obj.data.materials], area_epsilon=1e-14)


def simplify(entry, ratio):
    obj, slots = mesh_object(entry, entry['name'], position_decimals=7)
    bpy.context.view_layer.objects.active = obj
    mod = obj.modifiers.new('Native UV distance mesh', 'DECIMATE')
    mod.ratio = ratio; mod.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=mod.name)
    result = groups(obj)
    bpy.data.objects.remove(obj, do_unlink=True)
    return result


def lods():
    work.clear(); work.materials()
    levels = []; reports = []
    for level, ratio in ((1, .32), (2, .12)):
        objects = []; counts = {}
        for entry in DATA['objects']:
            count = sum(len(g['corners']) for g in entry['groups'])
            # Tiny fittings, glass, closed hold and slider contacts stay exact.
            keep = count <= 60 or 'Cargo |' in entry['name'] or 'closed underside' in entry['name']
            target=ratio
            if level==2 and (entry['name'].startswith('BF28 |') or entry['owner']=='main_engine' or
                            'Faceted lower engine' in entry['name']):target=.32
            if level==2 and 'Solid tapered wing' in entry['name']:target=.24
            gs = entry['groups'] if keep else simplify(entry, target)
            objects.append(dict(entry, groups=gs))
            counts[entry['name']] = sum(len(g['corners']) for g in gs)
        levels.append(objects)
        reports.append(dict(level=level, triangles=sum(counts.values()), objects=counts))
    dump('lod_objects.json', levels); dump('lod_check.json', reports)
    print('LODS', [r['triangles'] for r in reports], flush=True)


def finish_piece(obj):
    # Triangulate before exporting; never discard individual closure triangles.
    bm = bmesh.new(); bm.from_mesh(obj.data)
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=list(bm.edges))
    bm.to_mesh(obj.data); bm.free(); obj.data.update()
    return work.topology(obj)


def damage():
    work.clear(); work.materials(); result = {}; checks = {}; pieces = {}
    for side, label in ((-1, 'port'), (1, 'star')):
        zone = label + '_wing'
        wing = [o for o in DATA['objects'] if o['owner'] == 'bw_' + label + '_wing2_lod1' and 'weapon pad' not in o['name']]
        entry = dict(name=zone+' complete skin and recesses',groups=sum([o['groups'] for o in wing],[]))
        obj, _ = mesh_object(entry, zone, position_decimals=6)
        print('WING SOURCE', zone, work.topology(obj), flush=True)
        full = work.projected_area(groups(obj))
        # Jagged span cut leaves the inboard third and its actual recessed skin.
        zs = [0.8, 2.0, 2.7, 3.1, 3.9, 4.5, 5.2, 5.7, 6.4, 6.9, 7.5, 8.0, 8.9]
        xs = [5.0, 5.0, 5.3, 4.9, 5.35, 5.2, 4.85, 5.4, 5.15, 5.5, 4.9, 5.15, 5.2]
        poly = [[side*x, z] for x, z in zip(xs, zs)] + [[side*12, zs[-1]], [side*12, zs[0]]]
        work.boolean(obj, work.prism('Current wing ragged fracture', poly, 1, -2, 5, DM))
        stat = finish_piece(obj); work.burn(obj)
        body = groups(obj); retained = work.projected_area(body) / full
        assert .20 < retained < .65, (zone, retained)
        # Keep the original inboard slider, scorched after wing separation.
        rail = next(o for o in DATA['objects'] if o['owner'] == 'bw_' + label + '_wing_lod1')
        ro, _ = mesh_object(rail, zone + ' broken slider'); work.burn(ro)
        pp = [body, groups(ro)]; bpy.data.objects.remove(ro, do_unlink=True)
        strips = []
        for i, z in enumerate((3.7, 6.7)):
            x = float(np.interp(z, zs, xs)); y = 1.45
            rows = [[side*(x-.15), y, z, .24, 0], [side*(x+.13), y+.14, z+.04, .25, 20],
                    [side*(x+.43), y+.31, z+.14, .16, 45], [side*(x+.55), y+.22, z+.24, .04, 65]]
            rib, report = work.ribbon(zone + ' peeled skin ' + str(i), obj, rows, (0, 0, 1), .045)
            pp.append(groups(rib)); strips.append(report); bpy.data.objects.remove(rib, do_unlink=True)
        pieces[zone] = pp; result[zone] = sum(pp, [])
        checks[zone] = dict(core=stat, retained_plan_fraction=retained, source=entry['name'], peeled=strips)
        bpy.data.objects.remove(obj, do_unlink=True)
    for zone, owner in (('port_engine', 'bw_port_eng_lod1'), ('star_engine', 'bw_star_eng_lod1'), ('main_engine', 'main_engine')):
        entries = [o for o in DATA['objects'] if o['owner'] == owner]
        shell = [o for o in entries if 'bracket' not in o['name']]
        obj, _ = mesh_object(dict(groups=sum([o['groups'] for o in shell], [])), zone, position_decimals=6)
        print('ENGINE SOURCE', zone, work.topology(obj), flush=True)
        p = np.array([C.transposed() @ v.co for v in obj.data.vertices]); lo, hi = p.min(0), p.max(0)
        center = (lo + hi) / 2; span = hi-lo
        # Keep the receiving collar and a longitudinal lower shell. No floating cap.
        zs = np.linspace(lo[2] + span[2]*.16, hi[2]+.2, 10)
        ys = center[1] + span[1]*np.array([.10, -.04, .08, -.10, .02, -.07, .09, -.12, .04, 0])
        poly = [[y, z] for y, z in zip(ys, zs)] + [[hi[1]+4, zs[-1]], [hi[1]+4, zs[0]]]
        work.boolean(obj, work.prism('Longitudinal torn engine shell', poly, 0, lo[0]-3, hi[0]+3, DM))
        stat = finish_piece(obj); work.burn(obj)
        pp = [groups(obj)]
        for entry in entries:
            if 'bracket' not in entry['name']: continue
            bracket, _ = mesh_object(entry, zone + ' surviving mount'); work.burn(bracket)
            finish_piece(bracket)
            bpy.context.view_layer.objects.active=bracket
            mod=bracket.modifiers.new('Remove UV-only fracture slivers','DECIMATE')
            mod.ratio=.55;mod.use_collapse_triangulate=True
            bpy.ops.object.modifier_apply(modifier=mod.name)
            finish_piece(bracket)
            pp.append(groups(bracket)); bpy.data.objects.remove(bracket, do_unlink=True)
        strips = []
        for side in (-1, 1):
            z = zs[4]; x = center[0] + side*span[0]*.37; y = float(np.interp(z, zs, ys))-.06
            rows = [[x,y,z,.22,0],[x+side*.12,y+.19,z+.12,.23,20],
                    [x+side*.20,y+.35,z+.29,.15,50],[x+side*.15,y+.31,z+.41,.035,70]]
            rib, report = work.ribbon(zone + ' torn lip ' + str(side), obj, rows, (0,0,1), .045)
            pp.append(groups(rib)); strips.append(report); bpy.data.objects.remove(rib, do_unlink=True)
        pieces[zone] = pp; result[zone] = sum(pp, [])
        checks[zone] = dict(core=stat, sources=[o['name'] for o in entries], peeled=strips)
        bpy.data.objects.remove(obj, do_unlink=True)
    dump('damage_world.json', result); dump('damage_pieces.json', pieces); dump('damage_geometry_check.json', checks)
    print('FIVE SURVIVOR WOUNDS BUILT', flush=True)


def damage_lods():
    work.clear(); work.materials(); result = {}; checks = {}
    pieces = json.loads((OUT / 'damage_pieces.json').read_text('utf8'))
    for zone, pp in pieces.items():
        result[zone] = []; checks[zone] = []
        for level, ratio in ((1, .55), (2, .28)):
            gs = []; stats = []
            for i, piece in enumerate(pp):
                obj, _ = mesh_object(dict(groups=piece), zone + str(i), position_decimals=6)
                work.topology(obj)
                bpy.context.view_layer.objects.active = obj
                mod = obj.modifiers.new('Distant fracture', 'DECIMATE'); mod.ratio=ratio; mod.use_collapse_triangulate=True
                bpy.ops.object.modifier_apply(modifier=mod.name)
                stats.append(finish_piece(obj)); gs += groups(obj)
                bpy.data.objects.remove(obj, do_unlink=True)
            result[zone].append(gs); checks[zone].append(dict(level=level, pieces=stats))
    dump('damage_lods_world.json', result); dump('damage_lods_check.json', checks)


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if '--lods' in args: lods()
    if '--damage' in args: damage()
    if '--damage-lods' in args: damage_lods()
