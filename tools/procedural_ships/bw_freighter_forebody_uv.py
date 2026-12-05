"""Continuous forebody shoulder charts using the user's current BW materials."""
import copy
import json
import shutil
import sys
import secrets
import struct
import os
import subprocess
from collections import defaultdict

import numpy as np
from PIL import Image, ImageDraw
import bw_freighter_final as d
import bw_freighter_final_build as build
import bw_freighter_bactrian_03_uv as uv
from bw_freighter_bactrian_04 import section_points
from bw_freighter_bactrian_cmp_07 import anisotropy
from preview import render
from rh_pir_elite_build import salt_tree

OUT = d.OUT.parent / 'prototypes/bf28_cmp_08'
SOURCE = d.OUT / 'lod_revision'
NAMES = ['BF28 | Broad flat prow with side bevels',
         'BF28 | Wide cabin terraces and outer chines']
PROW = 'BF28 | Short upper prow over lower blade'
PANEL = 517756900
DENSITY = .18
CROPS = [(.025, .25, .52, .98), (.57, .46, .98, .98), (.04, .25, .52, .78)]


def read(name):
    return json.loads((OUT / name).read_text('utf8'))


def dump(name, data):
    d.prototype.native.dump(OUT / name, data)


def selected(tri, side):
    n = uv.u.normal(tri)
    return n[1] > .08 and n[0]*side > .035


def profile(tris, side, extend_return=False):
    rows = []
    for z in np.unique(np.round(tris[:, :, 2], 7)):
        points = section_points(tris, z)
        if len(points) < 2:
            continue
        points = np.unique(np.round(points, 6), axis=0)
        points = points[np.argsort(side*points[:, 0])]
        # The small return above the cabin deck ends diagonally. Continue the
        # outer guide past that trim; a shrinking visible section is not a
        # shrinking texture chart.
        if extend_return and rows and z > -4.49249:
            guide = [r for r in rows if r['z'] <= -4.49249][-2:]
            a, b = guide
            outer = b['points'][-1] + (z-b['z'])/(b['z']-a['z'])*(b['points'][-1]-a['points'][-1])
            if side*outer[0] > side*points[-1, 0]+.1:
                points = np.vstack((points, outer))
        lengths = np.r_[0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
        if lengths[-1] < 1e-5:
            continue
        rows.append(dict(z=float(z), points=points, width=lengths))
    distinct = []
    for row in rows:
        if not distinct or row['z']-distinct[-1]['z'] > 2e-6:
            distinct.append(row)
    rows = distinct
    centers = np.array([(row['points'][0]+row['points'][-1])/2 for row in rows])
    distance = np.r_[0, np.cumsum(np.linalg.norm(np.diff(centers, axis=0), axis=1))]
    for row, value in zip(rows, distance):
        row['length'] = float(value)
    return dict(side=side, rows=rows)


def coordinates(tris, strip):
    side, rows = strip['side'], strip['rows']
    zs = np.array([row['z'] for row in rows])
    points = tris[:, :, :3].reshape(-1, 3)
    result = np.empty((len(points), 2))
    for i, p in enumerate(points):
        hi = min(len(zs)-1, max(1, int(np.searchsorted(zs, p[2]))))
        lo = hi-1
        weight = np.clip((p[2]-zs[lo])/(zs[hi]-zs[lo]), 0, 1)
        width = []
        for k in (lo, hi):
            xs = side*np.array(rows[k]['points'])[:, 0]
            arc = np.array(rows[k]['width'])
            # Decimation can move a middle-LOD corner slightly beyond the
            # near-model guide. Continue the end segment instead of clamping.
            j = min(len(xs)-1, max(1, int(np.searchsorted(xs, side*p[0]))))
            w = (side*p[0]-xs[j-1])/max(xs[j]-xs[j-1], 1e-8)
            width.append(arc[j-1]+w*(arc[j]-arc[j-1]))
        result[i] = [(1-weight)*rows[lo]['length']+weight*rows[hi]['length'],
                     (1-weight)*width[0]+weight*width[1]]
    return result.reshape(-1, 3, 2)


def map_strip(tris, strip, output):
    xy = coordinates(tris, strip)
    maximum_width = max(max(row['width']) for row in strip['rows'])
    map_coordinates(tris, xy, maximum_width, output)


def map_coordinates(tris, xy, maximum_width, output):
    cell = .40/DENSITY
    assert maximum_width*DENSITY < min(c[3]-c[1] for c in CROPS), maximum_width
    for index in range(int(np.floor(xy[:, :, 0].min()/cell)), int(np.floor(xy[:, :, 0].max()/cell))+1):
        start, end = index*cell, (index+1)*cell
        crop = CROPS[index % len(CROPS)]
        center = (np.array(crop[:2])+crop[2:])/2
        for tri, q in zip(tris, xy):
            if q[:, 0].max() < start or q[:, 0].min() > end:
                continue
            poly = uv.u.clip_half(np.c_[q, tri], 0, start, True)
            if len(poly):
                poly = uv.u.clip_half(poly, 0, end, False)
            for part in uv.u.fan(poly):
                mapped = part[:, 2:].copy()
                mapped[:, 6:] = center+(part[:, :2]-[(start+end)/2, maximum_width/2])*DENSITY
                output[PANEL].append(mapped)


def remap(objects, profiles=None, report='uv_check.json'):
    supplied = profiles is not None
    profiles = profiles or {}
    reports = []
    for label, names in [('shoulder', NAMES), ('upper_prow', [PROW])]:
        entries = [ob for ob in objects if ob['name'] in names]
        for side in (-1, 1):
            all_triangles = np.array([tri for ob in entries for g in ob['groups']
                                      for tri in g['corners'] if selected(np.array(tri), side)])
            strip = profiles[label+str(side)] if supplied else profile(all_triangles, side, label=='shoulder')
            profiles[label+str(side)] = strip
            for ob in entries:
                output = defaultdict(list)
                chosen = []
                for g in ob['groups']:
                    for tri in np.array(g['corners']):
                        if selected(tri, side):
                            chosen.append(tri)
                        else:
                            output[g['material']].append(tri)
                if not chosen:
                    continue
                start = len(output[PANEL])
                map_strip(np.array(chosen), strip, output)
                changed = np.array(output[PANEL][start:])
                before, after = anisotropy(np.array(chosen)), anisotropy(changed)
                reports.append(dict(object=ob['name'], side=side, triangles_before=len(chosen),
                    triangles_after=len(changed), before_median=float(np.median(before)),
                    after_median=float(np.median(after)), after_p99=float(np.quantile(after, .99)),
                    after_max=float(after.max())))
                ob['groups'] = uv.u.groups(output)
    if not supplied:
        dump('profiles.json', profiles)
    dump(report, reports)
    return profiles


def front_ramp(objects, profiles=None, report='ramp_uv_check.json'):
    supplied = profiles is not None
    profiles = profiles or {}
    reports = []
    for label, side in [('Port', -1), ('Starboard', 1)]:
        entries = [ob for ob in objects if ob['name'].startswith(label+' | Upper shoulder |')]
        selected_parts = []
        for ob in entries:
            front, rest = [], defaultdict(list)
            for g in ob['groups']:
                for tri in np.array(g['corners']):
                    for part in uv.u.split.split_triangle(tri, [0, 0, 1, 1.1725]):
                        if part[:, 2].mean() < -1.1725:
                            front.append(part)
                        else:
                            rest[g['material']].append(part)
            selected_parts.append((ob, np.array(front), rest))
        if supplied:
            chart = profiles[label]
        else:
            tris = np.concatenate([t for _, t, _ in selected_parts])
            normals = np.cross(tris[:, 1, :3]-tris[:, 0, :3], tris[:, 2, :3]-tris[:, 0, :3])
            normal = uv.u.normalize(normals.sum(0))
            along = np.array([0., .72, 1.])
            along = uv.u.normalize(along-normal*(along@normal))
            across = uv.u.normalize(np.cross(normal, along))
            xy = np.stack((tris[:, :, :3]@along, tris[:, :, :3]@across), -1)
            chart = dict(along=along, across=across, origin=xy.min((0, 1)), width=float(np.ptp(xy[:, :, 1])))
        profiles[label] = chart
        for ob, tris, rest in selected_parts:
            start = len(rest[PANEL])
            xy = np.stack((tris[:, :, :3]@chart['along'], tris[:, :, :3]@chart['across']), -1)-chart['origin']
            map_coordinates(tris, xy, chart['width'], rest)
            changed = np.array(rest[PANEL][start:])
            distortion = anisotropy(changed)
            reports.append(dict(object=ob['name'], triangles_before=len(tris), triangles_after=len(changed),
                median=float(np.median(distortion)), maximum=float(distortion.max())))
            ob['groups'] = uv.u.groups(rest)
    dump(report, reports)
    return profiles


def prepare():
    OUT.mkdir(exist_ok=True, parents=True)
    assert shutil.disk_usage(OUT).free > 5*1024**3
    source = d.GAME / 'DATA/ships/border_world/bw_pir_freighter/bw_pir_freighter.cmp'
    installed = json.loads((SOURCE / 'installation.json').read_text('utf8'))
    assert d.f.digest(source) == installed['sha256']
    data = d.read('input.json')
    material_hash = d.f.digest(d.MAT)
    materials = d.f.audit.material_table([d.MAT, d.ENV])
    textures = OUT / 'textures'
    textures.mkdir(exist_ok=True)
    for key in data['materials']:
        mat = materials[int(key)]
        row = {k: v for k, v in mat.items() if k != 'image'}
        if mat['image'] is not None:
            path = textures / (mat['texture'].rsplit('.', 1)[0]+'.png')
            mat['image'].save(path)
            row['image_path'] = str(path)
        data['materials'][key] = row
    profiles = remap(data['objects'])
    ramp = front_ramp(data['objects'])
    dump('input.json', data)
    lod1 = d.read('lod_objects.json')[0]
    remap(lod1, profiles, 'lod1_uv_check.json')
    front_ramp(lod1, ramp, 'lod1_ramp_uv_check.json')
    dump('lod1_objects.json', lod1)
    dump('authoring_controls.json', d.prototype.old.controls.extract(source))
    dump('manifest.json', dict(source_cmp=str(source), source_cmp_sha256=d.f.digest(source),
        source_blend=str(SOURCE / 'bw_pir_freighter.blend'), source_blend_sha256=d.f.digest(SOURCE / 'bw_pir_freighter.blend'), shared_mat=str(d.MAT),
        shared_mat_sha256=material_hash, surface_unchanged=True, uv_only_cuts=True, installed=False,
        scope='Continuous forebody upper shoulder and double prow UV; latest user textures'))
    assert d.f.digest(d.MAT) == material_hash
    print(json.dumps(read('uv_check.json'), indent=2))


def preview():
    before, after = d.read('input.json'), read('input.json')
    materials = {int(k):dict(v, image=Image.open(v['image_path']).convert('RGB') if 'image_path' in v else None)
                 for k, v in after['materials'].items()}
    for label, side in [('starboard', 1), ('port', -1)]:
        sheet = Image.new('RGB', (1800, 900))
        for i, data in enumerate((before, after)):
            groups = [dict(g, corners=np.array(g['corners'])) for ob in data['objects'] for g in ob['groups']]
            image = render(groups, materials, np.array([side*1.2, 1.8, -8]), 7.5,
                           (side, .6, -.35), 900, 'texture')
            sheet.paste(image, (i*900, 0))
        ImageDraw.Draw(sheet).text((15, 15), 'BEFORE / current user textures', fill='white')
        ImageDraw.Draw(sheet).text((915, 15), 'AFTER / continuous shoulder UV', fill='white')
        sheet.save(OUT / (label+'_comparison.png'))


def atlas():
    import bw_freighter_lod_revision as lod
    lod.OUT = OUT
    lod.atlas()


def export():
    source = SOURCE / 'bw_pir_freighter.cmp'
    assert d.f.digest(source) == read('manifest.json')['source_cmp_sha256']
    header, nodes = d.tree(source)
    before = copy.deepcopy(nodes)
    names = d.f.component_map(nodes)
    transforms = d.runtime(nodes)
    library = d.f.mesh.child(nodes[0], 'VMeshLibrary')
    owners = ('Root', 'bf28_crown_lod1')
    originals = [d.read('input.json')['objects'], d.read('lod_objects.json')[0]]
    revised = [read('input.json')['objects'], read('lod1_objects.json')]
    surface_checks = []
    for level, objects in enumerate(revised):
        for owner in owners:
            old = [g for o in originals[level] if o['owner']==owner for g in o['groups']]
            groups = d.packed([g for o in objects if o['owner']==owner for g in o['groups']])
            a, b = [np.concatenate([np.array(g['corners']) for g in gs]) for gs in (old, groups)]
            area = lambda t: float(np.linalg.norm(np.cross(t[:,1,:3]-t[:,0,:3], t[:,2,:3]-t[:,0,:3]),axis=1).sum()/2)
            assert abs(area(a)-area(b)) < 1e-5, (owner, level, area(a), area(b))
            assert np.max(abs(a[:,:,:3].min((0,1))-b[:,:,:3].min((0,1)))) < 1e-7
            assert np.max(abs(a[:,:,:3].max((0,1))-b[:,:,:3].max((0,1)))) < 1e-7
            assert np.isfinite(b).all()
            surface_checks.append(dict(owner=owner, level=level, area_before=area(a), area_after=area(b),
                triangles_before=len(a), triangles_after=len(b)))
            r, t = transforms[owner.lower()]
            inv = np.linalg.inv(r)
            local = d.f.base.world(groups, inv, -inv@t)
            blob, vertices = d.f.mesh.pack(d.f.merge(local))
            resource = 'bf28_forebody_lod'+str(level)+'_'+owner+'.vms'
            library.children.append(d.f.folder(resource, d.f.mesh.Node('VMeshData', blob)))
            filename = next(k for k, v in names.items() if v==owner)
            part = d.f.mesh.child(d.f.mesh.child(d.f.mesh.child(nodes[0], filename), 'MultiLevel'), 'Level'+str(level))
            ref = d.f.mesh.child(d.f.mesh.child(part, 'VMeshPart'), 'VMeshRef')
            ref.blob = d.f.fresh_ref(resource, blob, vertices)
    used = {struct.unpack_from('<I', n.blob, 4)[0] for p, n in d.f.mesh.walk(nodes)
            if p.lower().endswith(('/vmeshref', '/vwiredata'))}
    library.children = [n for n in library.children if d.f.mesh.crc(n.name) in used]
    salt = secrets.token_hex(6)
    mapping = salt_tree(nodes, salt)
    path = OUT / 'bw_pir_freighter.cmp'
    path.write_bytes(d.f.mesh.write_tree(header, nodes))
    _, reopened = d.tree(path)
    controls = lambda ns: {p:n.blob for p,n in d.f.mesh.walk(ns) if '/Cmpnd/Cons/' in p or '/Animation/' in p}
    assert controls(before) == controls(reopened)
    hp0, hp1 = d.hardpoints(before), d.hardpoints(reopened)
    assert hp0.keys()==hp1.keys() and len(hp1)==59
    for k in hp0:
        assert hp0[k]['leaves']==hp1[k]['leaves'] and hp0[k]['owner']==hp1[k]['owner']
        assert np.array_equal(hp0[k]['position'], hp1[k]['position'])
    counts = []
    worlds = []
    for level in range(3):
        a, b = build.world(before, level), build.world(reopened, level)
        for owner in a:
            if level < 2 and owner in owners:
                continue
            assert [(g['material'], g['corners'].tobytes()) for g in a[owner]] == [(g['material'], g['corners'].tobytes()) for g in b[owner]], (level, owner)
        counts.append(sum(len(g['corners']) for gs in b.values() for g in gs))
        worlds.append(b)
    assert counts[2]==794
    for p,n in d.f.mesh.walk(reopened):
        assert n.name.lower() not in ('material library','texture library')
    dump('exported_world.json', worlds)
    dump('authoring_controls.json', d.prototype.old.controls.extract(path))
    dump('validation.json', dict(cmp_sha256=d.f.digest(path), salt=salt, resources=mapping,
        hardpoints=59, native_controls_exact=True, lod_triangles=counts, surface_checks=surface_checks,
        other_parts_exact=True, lod2_geometry_exact=True, sur_damage_unchanged=True, external_materials=True,
        installed=False, shared_mat_modified=False, archived=False))
    print('EXPORTED', counts, flush=True)


def check():
    cache = d.ROOT / 'out/ship_design/tool_cache/bw_freighter_native'
    env = dict(os.environ)
    env['PATH'] = str(d.GAME / 'bin')+';'+env['PATH']
    model = OUT / 'bw_pir_freighter.cmp'
    result = subprocess.run([str(cache / 'check.exe'), str(cache / 'dacom.ini'), str(model), '0'],
        cwd=cache, env=env, capture_output=True, timeout=45)
    (OUT / 'native_loader.log').write_bytes(result.stdout+result.stderr)
    result.check_returncode()
    old = json.loads((SOURCE / 'minimum_world.json').read_text('utf8'))
    new = read('minimum_world.json')
    for owner in old:
        for a,b in zip(old[owner], new[owner]):
            assert a['material']==b['material']
            assert np.allclose(a['corners'], b['corners'], atol=1e-7, rtol=0), owner
    name = 'bw_pir_freighter_projection_lod'
    info = json.loads((SOURCE / 'atlas.json').read_text('utf8'))
    info.update(png_sha256=d.f.digest(OUT / (name+'.png')), dds_sha256=d.f.digest(OUT / (name+'.dds')),
        shared_mat_at_capture=read('manifest.json')['shared_mat_sha256'],
        source_cmp_sha256=d.f.digest(model), user_merge_required=True, replaces_existing_texture=True)
    dump('atlas.json', info)
    source = d.GAME / 'DATA/ships/border_world/bw_pir_freighter/bw_pir_freighter.cmp'
    assert d.f.digest(source)==read('manifest.json')['source_cmp_sha256']
    assert d.f.digest(SOURCE / 'bw_pir_freighter.blend')=='70c0dc8b6764d1860aff2f6efc26da105498edfa782fb3155a382c898ff8aba5'
    dump('native_loader_check.json', dict(cmp_sha256=d.f.digest(model), passed=True,
        engine_dll_sha256=d.f.digest(d.GAME / 'bin/EngBase.dll'), game_launched=False,
        old_lod2_projection_coordinates_match=True, installed_cmp_unchanged=True,
        shared_mat_current_sha256=d.f.digest(d.MAT), working_source_unchanged=True))
    print(result.stdout.decode(errors='replace'), flush=True)


if __name__ == '__main__':
    {'prepare': prepare, 'preview': preview, 'atlas': atlas, 'export': export, 'check': check}[sys.argv[1]]()
