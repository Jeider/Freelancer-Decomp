"""Measured terminal layout using actual depot and rawmats geometry; offline only."""
import hashlib
import json
import shutil
from pathlib import Path

import numpy as np
from PIL import Image

import style_audit as source
import full_ship_audit as audit
import bw_family_audit as layout
from depot_terminal_audit import placed


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/ship_design/depot_terminal/layout/round_02'
TURN = np.array([[0., 0., 1.], [0., 1., 0.], [-1., 0., 0.]])


def load_model(relative, libraries=()):
    path = source.DATA / relative
    mats = source.material_table([source.DATA / p for p in libraries] + [path])
    record, scene = audit.read_model(path, {'aliases': {}}, {})
    return record, scene, mats


def panel(points, material, name):
    points = np.array(points, float)
    normal = np.cross(points[1] - points[0], points[2] - points[0])
    normal /= np.linalg.norm(normal)
    corners = []
    for i in range(1, len(points) - 1):
        corners.append([list(points[j]) + list(normal) + [0., 0.] for j in (0, i, i+1)])
    return dict(part=name, material=material, corners=np.array(corners))


def floor(x0, x1, z0, z1, y, material, name):
    return panel([(x0,y,z0), (x0,y,z1), (x1,y,z1), (x1,y,z0)], material, name)


def terminal(side, x0, x1, z0, z1, top, bottom, opening, centers):
    # A thin solid deck is subdivided around exact container-sized openings.
    # Broad cells with oversized free space were explicitly rejected.
    ix0, ix1, half_length, depth = opening
    cuts = [(z-half_length, z+half_length) for z in centers]
    pieces = [floor(x0,ix0,z0,z1,top,-1,'deck_inner'),
              floor(ix1,x1,z0,z1,top,-1,'deck_outer'),
              floor(x0,x1,z0,z1,bottom,-2,'deck_bottom')]
    cursor = z0
    for low, high in cuts:
        pieces.append(floor(ix0,ix1,cursor,low,top,-1,'deck_between_slots'))
        pieces.append(floor(ix0,ix1,low,high,top-depth,-2,'slot_floor'))
        pieces += [panel([(ix0,top,low),(ix0,top-depth,low),(ix0,top-depth,high),(ix0,top,high)],-2,'slot_inner'),
                   panel([(ix1,top,high),(ix1,top-depth,high),(ix1,top-depth,low),(ix1,top,low)],-2,'slot_outer'),
                   panel([(ix0,top,low),(ix1,top,low),(ix1,top-depth,low),(ix0,top-depth,low)],-2,'slot_front'),
                   panel([(ix1,top,high),(ix0,top,high),(ix0,top-depth,high),(ix1,top-depth,high)],-2,'slot_back')]
        cursor = high
    pieces.append(floor(ix0,ix1,cursor,z1,top,-1,'deck_between_slots'))
    corners = [(x0,z0),(x1,z0),(x1,z1),(x0,z1)]
    for (a,b),(c,d) in zip(corners,corners[1:]+corners[:1]):
        pieces.append(panel([(a,top,b),(a,bottom,b),(c,bottom,d),(c,top,d)],-3,'deck_side'))
    if side < 0:
        pieces = placed(pieces, np.diag([-1.,1.,1.]), np.zeros(3))
        for g in pieces:
            g['corners'] = g['corners'][:,[0,2,1],:]
    return pieces


def ring(radius, z):
    a = np.arange(8)*np.pi/4 + np.pi/8
    return np.column_stack((radius*np.sin(a)+.16, radius*np.cos(a)+.16, np.full(8,z)))


def main():
    assert shutil.disk_usage(ROOT).free > 2*1024**3
    OUT.mkdir(parents=True, exist_ok=True)
    depot, original, mats = load_model('solar/dockable/depot_lod.cmp',
        ('solar/solar_mat_dockable02.mat','fx/envmapbasic.mat'))
    cargo, pod, pod_mats = load_model('equipment/models/commodities/crates_old/pod_rawmats.3db')
    assert depot['sha256'] == '6052657333c2823e2d420980a4d73ec7fbc5238cc0dcdb8ee64e2156fb2973fd'
    assert cargo['sha256'] == '245cb19698cd06fc6d989f9092e22948182db2eeecd9b82c33a313ac7e628cb7'
    mats.update(pod_mats)
    # In-memory preview colours only, not a new game material/texture library.
    for key, name, colour in [(-1,'layout_deck',(137,143,134)),
                              (-2,'layout_recess',(64,70,69)),
                              (-3,'layout_edge',(107,113,106))]:
        mats[key] = dict(name=name,texture='',image=Image.new('RGB',(1,1),colour),colour=np.ones(3),kind='preview')

    root = [g for g in original if g['part'].startswith('depot_lod')]
    assert sum(len(g['corners']) for g in root) == 2370
    core = placed(root, TURN, np.zeros(3))
    # Preserve the rounded barrel geometry, native tower, lower body, UVs and scale.
    # Remove old doors and fixed interior back faces, not the circular hull itself.
    base = list(core)
    front, back = ring(22.5,-77), ring(20.,-64)
    for i in range(8):
        j=(i+1)%8
        base.append(panel([front[i],front[j],back[j],back[i]],-2,'front_dock_throat'))
    base.append(panel(list(back[::-1]),-3,'single_dock_closed_bulkhead'))
    base.append(panel(list(ring(25.,79.)[::-1]),-3,'closed_aft_hull'))

    rotated_pod = placed(pod, TURN, np.zeros(3))
    bounds = layout.bounds(rotated_pod)
    low, high = np.array(bounds['min']), np.array(bounds['max'])
    dimensions = high-low
    pod_center = (low+high)/2
    normalized_pod = placed(rotated_pod, np.eye(3), -pod_center)
    length, height, width = dimensions
    top=1.
    slot_inner=31.6
    slot_outer=slot_inner+length
    centers=[-54.,-36.,36.,54.]
    opening=(slot_inner,slot_outer,width/2,height)
    deck = terminal(1,25.,slot_outer+2.4,-65.,65.,top,top-height-2.,opening,centers)
    deck += terminal(-1,25.,slot_outer+2.4,-65.,65.,top,top-height-2.,opening,centers)
    empty=base+deck
    full=list(empty)
    pod_positions=[]
    for side, occupied in ((-1,[centers[0]]),(1,centers[:3])):
        for z in occupied:
            position=np.array([side*(slot_inner+slot_outer)/2,top-height/2,z])
            full.extend(placed(normalized_pod,np.eye(3),position))
            pod_positions.append(position.tolist())
    frame_center, frame_radius=layout.frame(full)
    cameras=[((1.,.8,-1.3),'FRONT / native depot core'),
             ((-1.,.7,1.3),'REAR / closed aft end'),
             ((0.,1.,.000001),'TOP / exact cargo slots')]
    rows=[]
    for scene,caption in [(empty,'EMPTY'),(full,'REAL CONTAINERS')]:
        rows.append([(caption+' / '+name,source.render(scene,mats,frame_center,frame_radius,cam,720,'texture'))
                     for cam,name in cameras])
    layout.sheet(OUT/'layout_views.jpg',rows,3,'LAYOUT 02 / actual depot geometry + measured cargo openings',
        'Offline composition study; original curves and UV preserved / no final materials, export or collision',size=720)
    for cam,name in cameras:
        source.render(full,mats,frame_center,frame_radius,cam,1100,'texture').save(OUT/(name.split(' / ')[0].lower()+'.png'))

    # A single measured cavity shown empty and occupied by an unscaled native pod.
    detail_center=np.array([(slot_inner+slot_outer)/2,top-height/2,centers[0]])
    detail_radius=length*.62
    detail=[]
    for caption,scene in [('EMPTY / exact opening',empty),('OCCUPIED / original rawmats',full)]:
        detail.append((caption,source.render(scene,mats,detail_center,detail_radius,(0.,1.,.000001),650,'texture')))
    layout.sheet(OUT/'slot_size.jpg',[detail],2,
        f'Exact opening: {length:.5f} x {width:.5f} m / depth {height:.5f} m',
        'No nominal oversize; no container scaling. Cargo travel channels are not modeled in this layout.',size=650)

    # Transform-only check of every source corner and normal, preserving UV exactly.
    for before,after in zip(root,core):
        restored=after['corners'][...,:3]@TURN
        assert np.max(np.abs(restored-before['corners'][...,:3])) < 1e-10
        assert np.array_equal(before['corners'][...,6:8],after['corners'][...,6:8])
    assert abs((slot_outer-slot_inner)-length) < 1e-10
    native_triangles=np.concatenate([g['corners'][...,:3] for g in core])
    native_min,native_max=native_triangles.min(1),native_triangles.max(1)
    overlaps=[]
    for side in (-1,1):
        xx=sorted((side*slot_inner,side*slot_outer))
        for z in centers:
            low=np.array([xx[0],top-height,z-width/2])
            high=np.array([xx[1],top,z+width/2])
            overlaps.append(int(np.sum(np.all(native_max>low,axis=1)&np.all(native_min<high,axis=1))))
    assert not any(overlaps), 'Native hull enters a cargo opening'
    report=dict(stage='layout_02_not_final_model',source_depot_sha256=depot['sha256'],
        source_container_sha256=cargo['sha256'],rotation_matrix=TURN.tolist(),
        preserved_native_root_triangles=2370,root_positions_rotated_only=True,native_uv_unchanged=True,
        container_dimensions_after_rotation=dimensions.tolist(),
        exact_opening_plan=[float(length),float(width)],opening_depth=float(height),
        nominal_opening_oversize_m=0,terminal_thickness=float(height+2),
        native_triangle_aabb_candidates_in_each_opening=overlaps,
        slot_centers_z=centers,slots_per_side=4,count_is_layout_assumption=True,
        pod_positions=pod_positions,container_scale=1,
        caveats=['Schematic deck material, not authored native UV.',
                 'Native tower and lower stalk preserved for source recognition; not an approved silhouette.',
                 'Cargo channels through the inner rim are not yet modeled; this is a footprint/scale check.',
                 'Dock throat is a dimensional placeholder, not a finished outpost interior.',
                 'No animation, collision, LOD, CMP export, game launch or installation.'])
    (OUT/'layout_validation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    for record in (depot,cargo):
        assert hashlib.sha256((source.DATA/record['path']).read_bytes()).hexdigest()==record['sha256']
    print(json.dumps(dict(output=str(OUT),slot_plan=report['exact_opening_plan'],native_core_triangles=2370)))


if __name__ == '__main__':
    main()
