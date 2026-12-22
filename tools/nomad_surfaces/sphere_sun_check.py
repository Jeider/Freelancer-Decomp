"""Check the micro-sun design envelopes against the laboratory play space."""
import json
import sys
from scipy.spatial import ConvexHull
import numpy as np

from sphere_power_site import DATA, TOPIC, SYSTEM, SOLAR, sections, vec, angles, sha, play_space, mesh, sur_check

def check(round_id):
    out = TOPIC.parent/'sun'/round_id
    if round_id=='round_02':
        blend,art = 'wall_sun_03.blend','wall_sun.png'
    else:
        blend,art = 'sun_obelisks_02.blend','obelisks.png'
    source = SYSTEM.with_name('sphere_dev.ini')
    objects = {row['nickname']:row for k,row in sections(source) if k=='object'}
    catalog = {row['nickname']:row for k,row in sections(SOLAR) if k=='solar'}
    zone = next(row for k,row in sections(source) if k=='zone' and row['nickname']=='zone_sphere_shield_sun_death')
    center = vec(zone['pos'])
    assert list(center)==[-21500,0,2000] and float(zone['size'])==180.
    core = objects['sphere_core_d07']
    base = objects['sphere_core_box_b17']
    assert core['loadout']=='nomad_sphere_sun'
    corefile = DATA/catalog[core['archetype']]['da_archetype']
    boxfile = DATA/catalog[base['archetype']]['da_archetype']
    points = {}
    for key,node in mesh.walk(mesh.read_tree(corefile.read_bytes())[1]):
        if '/Hardpoints/' in key and key.endswith('/Position'):
            pts = np.frombuffer(node.blob,'<f4')
            points[key.split('/')[-2]] = (angles(core)@pts+vec(core['pos'])).round(4).tolist()
    assert points['HpFx02']==center.tolist()
    results = dict(sources={str(path):sha(path) for path in [source,corefile,boxfile,out/blend,out/art]},
                   hp=points,variants={})
    geo = json.loads((out/'geometry.json').read_text(encoding='utf8'))
    manifest = json.loads((TOPIC/'gk_04/manifest.json').read_text())
    adjacent = []
    for row in manifest['sections']:
        path = DATA/catalog[row['name']]['da_archetype']
        assert sha(path)==row['sha256'] and sha(path.with_suffix('.sur'))==row['sur']['sha256']
        pos = vec(objects['sphere_power_'+row['name'][4:]]['pos'])
        assert list(pos)==row['position']
        (_,chunks), = sur_check.read_sur(path.with_suffix('.sur').read_bytes())
        for _,hull in sur_check.leaf_hulls(dict(chunks)[b'surf']):
            adjacent.append((row['name'],hull.points[hull.vertices]+pos))
    for code,parts in geo.items():
        clouds = [(name,np.array(vertices)) for name,vertices in parts.items()]
        report = play_space(clouds)
        gaps = {key:v['min_m'] for key,v in report.items()}
        closest = min(ConvexHull(v-center).equations[:,3].max() for name,v in clouds)
        gaps['sun_180'] = round(float(closest)-180,1)
        nearest = np.inf
        for name,v in clouds:
            for other,w in adjacent:
                bound = np.maximum(v.min(0)-w.max(0),w.min(0)-v.max(0))
                if bound.max()>nearest:
                    continue
                diff = (v[:,None,:]-w).reshape(-1,3)
                nearest = min(nearest,ConvexHull(diff).equations[:,3].max())
        gaps['KMB'] = round(float(nearest),1)
        if code=='D':
            # A support plane separates each convex part from the cone swept
            # by the sightline from the camera to the luminous sphere.
            cameras = {'gate':[900,0,-6500], 'approach':[-685,418,-4970],
                       'front':[-4720,0,0], 'side':[-138,163,3620],
                       'lab':[-3170,-300,2190], 'room':[-3070,938,3150],
                       'three_quarter':[-1730,360,3300]}
            results['sightline'] = {}
            for camera,offset in cameras.items():
                target = np.array([center,center+offset])
                best = np.inf
                for name,cloud in clouds:
                    diff = (cloud[:,None,:]-target).reshape(-1,3)
                    planes = ConvexHull(diff).equations
                    # For a given plane use the appropriate end of the sight
                    # cone. The light end has radius 157 m, camera end zero.
                    limits = (cloud-center)@planes[:,:3].T
                    gap = -limits.max(axis=0)+np.minimum(-157,planes[:,:3]@offset)
                    best = min(best,gap.max())
                results['sightline'][camera] = round(float(best),1)
            print('Sun visibility',results['sightline'])
            assert min(results['sightline'].values())>0
        if code!='0':
            assert min(gaps.values())>0,(code,gaps)
        results['variants'][code] = gaps
        print(code,gaps)
    (out/'clearance.json').write_text(json.dumps(results,indent=2),encoding='utf8')


if __name__=='__main__':
    check(sys.argv[1] if len(sys.argv)>1 else 'round_01')
