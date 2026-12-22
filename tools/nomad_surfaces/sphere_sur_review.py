"""Read the installed geometry again. Keep the display independent of the installer."""
from itertools import permutations
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
from sphere_sur import *
from sphere_wire import parts, read_wires
from sphere_passages import passages, lab_check
from sphere_power_install import safe

SCENE = OUT/'sphere_collision.blend'


def placement(path):
    _,(root,) = mesh.read_tree(path.read_bytes())
    flat = {k.lower():node.blob for k,node in mesh.walk([root])}
    objects = {mesh.string(blob).lower():mesh.string(flat[k.rsplit('/',1)[0]+'/object name'])
               for k,blob in flat.items() if k.endswith('/file name') and '/cmpnd/' in k}
    transforms,warnings = audit.transforms([root])
    world = {0:(np.eye(3),np.zeros(3))}
    wire = []
    for ob,lines in zip(parts(root),read_wires(root),strict=True):
        key = ob.name.lower()
        if key in objects:
            rotation,offset = transforms[key]
            world[mesh.crc(objects[key])] = rotation,offset
            lines = lines@rotation.T+offset
        wire.append(lines)
    return world,np.vstack(wire),warnings


def geometry(path,data):
    world,wire,warnings = placement(path)
    solids = []
    covered = set()
    for pid,items in sur_check.read_sur(data):
        if pid in covered:
            continue
        r,t = world[pid]
        for wrap,owner,pts,idx,_ in ledges(dict(items)[b'surf']):
            if not wrap:
                if owner in world:
                    covered.add(owner)
                solids.append(pts[idx[:1] if len(pts)==3 else idx]@r.T+t)
    return wire,np.concatenate(solids),warnings


def crossings(name,raw):
    hulls = [ConvexHull(pts) for wrap,owner,pts,f,_ in ledges(surface_data(raw)) if not wrap]
    if name=='dyson_medium_box_airlock':
        return dict(open_radius=float(min(ConvexHull(h.points[:,:2]).equations[:,2].max() for h in hulls)))
    h, = hulls
    # Intersect 4096 long chords through the solid by solving both half-spaces
    # along each line. This also covers a segment with both endpoints outside.
    rng = np.random.default_rng(42)
    dirs = rng.normal(size=(4096,3))
    dirs /= np.linalg.norm(dirs,axis=1)[:,None]
    planes = h.equations
    dot = dirs@planes[:,:3].T
    dist = -planes[:,3]/dot
    low = np.where(dot<0,dist,-np.inf).max(1)
    high = np.where(dot>0,dist,np.inf).min(1)
    assert np.all((-5000<low)&(low<0)&(high>0)&(high<5000))
    check = dict(chords=len(dirs),min_length_m=float((high-low).min()))
    if name=='dyson_medium_box_fixed2':
        corners = box_points([-827]*3,[827]*3)
        matrices = []
        for perm in permutations(np.eye(3)):
            for signs in product([-1,1],repeat=3):
                mat = np.array(perm)*signs
                if np.linalg.det(mat)>0:
                    matrices.append(mat)
        for turn in matrices:
            assert np.max(corners@turn@planes[:,:3].T+planes[:,3])<.001
        # The complete overlapping slab is inside both cells since all its
        # vertices are inside both convex guards. Common step is 1650 m.
        tests = 0
        for axis in range(3):
            offset = np.eye(3)[axis]*1650
            slab = box_points(np.full(3,-827)+offset,np.full(3,827))
            for a,b in product(matrices,repeat=2):
                assert np.max(slab@a@planes[:,:3].T+planes[:,3])<.001
                assert np.max((slab-offset)@b@planes[:,:3].T+planes[:,3])<.001
                tests += 1
        check.update(rotations=len(matrices),seams=tests,overlap_m=4)
    return check


def edges(t):
    pts,idx = np.unique(t.reshape(-1,3),axis=0,return_inverse=True)
    f = idx.reshape(-1,3)
    pairs = np.vstack([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]])
    return pts[np.unique(np.sort(pairs,axis=1),axis=0)]


def main():
    inv = json.loads((OUT/'before.json').read_text())
    manifest = json.loads((OUT/'manifest.json').read_text())
    receipt = json.loads((OUT/'installation.json').read_text())
    assert sha(OUT/'manifest.json')==receipt['manifest']
    assert all(sha(Path(file))==row['after'] for file,row in receipt['files'].items())
    assert all(sha(Path(file))==d for file,d in manifest['unchanged'].items())
    actual = inventory()
    visuals = {}
    surfaces = {}
    review = {}
    records = {}
    tests = {}
    for name,row in manifest['models'].items():
        item = actual[name]
        assert item['model']==row['model'] and item['sur']==row['sur']
        assert item['objects']==inv[name]['objects'] and item['systems']==inv[name]['systems']
        path = DATA/item['path']
        data = path.with_suffix('.sur').read_bytes()
        surfaces[name] = data
        assert inspect(data)==row['checks']
        if name in BOXES:
            tests[name] = crossings(name,data)
        wire,surfaces3d,warnings = geometry(path,data)
        assert len(wire)==row['wire']['segments']
        updated = item['model']!=inv[name]['model'] or item['sur']!=inv[name]['sur']
        if updated:
            assert not warnings
            visuals[name+'_mesh'] = triangles(path)
            visuals[name+'_wire'] = wire
            visuals[name+'_sur'] = surfaces3d
            records[name] = dict(source=str(path),model=item['model'],sur=item['sur'])
        hulls = row['checks'].get('solid',0)+row['checks'].get('sheet',0)
        review[name] = dict(file=str(path),arch=list(item['objects']),parts=row['wire']['parts'],
            wire=wire.reshape(-1,3).round(5).tolist(),collision=edges(surfaces3d).reshape(-1,3).round(5).tolist(),
            hulls=hulls,changed=updated,warnings=warnings,systems=item['systems'])
    assert passages(actual,surfaces)==manifest['routes']
    # LOD numbers are integer keys in memory and string keys in JSON.
    assert json.loads(json.dumps(lab_check(actual,surfaces)))==manifest['lab']
    html = Path(__file__).with_name('sphere_sur_review.html').read_text(encoding='utf8')
    (OUT/'review.html').write_text(html.replace('__CONTENT__',json.dumps(review,separators=(',',':'))),encoding='utf8')
    if not SCENE.exists():
        with tempfile.TemporaryDirectory(dir=safe(OUT),prefix='geometry_') as folder:
            temp = Path(folder)
            np.savez(temp/'view.npz',**visuals)
            (temp/'records.json').write_text(json.dumps(records))
            tools = Path(__file__).resolve().parents[1]
            subprocess.run([sys.executable,str(tools/'blender_workspace.py'),'--topic','stations',
                            '--script',str(tools/'nomad_surfaces/sphere_sur_blender.py'),'--',str(temp)],check=True)
    checks = dict(tested=tests,models=len(review),updates=len(records),native=receipt['verified'],
                  wire_objects=sum(r['parts'] for r in review.values()),gallery=sha(OUT/'review.html'),
                  scene=sha(SCENE),installation=sha(OUT/'installation.json'))
    (OUT/'verification.json').write_text(json.dumps(checks,indent=2),encoding='utf8')
    print(checks)


if __name__=='__main__':
    main()
