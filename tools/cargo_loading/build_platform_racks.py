"""Roll the eight removable containers onto the ribs of the current cargo drum."""
import json
import re
import numpy as np

from build_platform_intake import (INSTALLED, DATA, SOURCE, HASH, SUR_HASH, MAT, PODS, OUT as PREVIOUS,
                                   DRUM, mesh, panels, parts)
from check_platform_intake import read


OUT = PREVIOUS.parent/'intake_03'
CMP = OUT/INSTALLED.name
SUR = CMP.with_suffix('.sur')
LOADOUTS = DATA/'SOLAR/loadout_gen.ini'
NAMES = [f'HpCargo{i:02}' for i in range(1,9)]
# The installed six pod types measure 9.935 to 10.020 m from the
# connector to their outer feet. Seat the feet just inside the rib.
HEIGHT = 9.93


def rack_geometry(level, point):
    # Work in the rolled pod's basis. Z runs parallel to the drum axis.
    rotation = np.array(point['rotation']) @ np.diag([-1,-1,1])
    faces = np.concatenate([g['corners'][:,:,:3] for g in level]) @ rotation
    x = point['position'][0]
    top = faces[(faces[:,:,2].min(1) < x) & (faces[:,:,2].max(1) > x)
                & (faces[:,:,1].min(1) > 33) & (abs(faces[:,:,0]).max(1) < 7)]
    assert len(top) == 2 and np.ptp(top[:,:,1]) < .001
    low, high = top.min((0,1)), top.max((0,1))
    seat = (low+high)*.5
    assert abs(seat[2]-x)<.005 and low[0] < -1.5 and high[0] > 1.5
    seat[2] = x
    seat[1] += HEIGHT
    return rotation @ seat, rotation, low, high


def check_feet(models, width, length):
    result = {}
    for name in sorted(models):
        path = PODS/(name+'.3db')
        _, tree = mesh.read_tree(path.read_bytes())
        connect, = [np.frombuffer(n.blob,'<f4') for p,n in mesh.walk(tree)
                    if p.lower().endswith('/hpconnect/position')]
        orientation, = [np.frombuffer(n.blob,'<f4') for p,n in mesh.walk(tree)
                        if p.lower().endswith('/hpconnect/orientation')]
        assert np.allclose(orientation.reshape(3,3), np.eye(3),atol=.00001)
        _, groups = panels.audit.read_model(path,{'aliases':{}},{})
        faces = np.concatenate([g['corners'][:,:,:3] for g in groups])-connect
        assert abs(faces[:,:,2]).max() < length/2-.01
        # Intersect the actual underside with the top strip. The middle of
        # the triangular frame spans the strip without any vertices inside it.
        a = faces.reshape(-1,3)
        b = np.roll(faces,1,axis=1).reshape(-1,3)
        samples = [a[abs(a[:,0]) < width/2]]
        for x in (-width/2, 0, width/2):
            cut = (a[:,0] < x) != (b[:,0] < x)
            delta = b[cut]-a[cut]
            samples.append(a[cut]+delta*((x-a[cut,0])/delta[:,0])[:,None])
        contact = np.vstack(samples)
        depth = float(-contact[:,1].min())-HEIGHT
        assert 0 < depth < .1, (name,depth)
        if name == 'pod_refinedmats':
            for z in (-14,0,14):
                band = contact[abs(contact[:,2]-z)<1.1]
                for x in (-width/2,0,width/2):
                    assert band[abs(band[:,0]-x)<.001,1].min() < -HEIGHT
        result[name] = dict(seat_overlap_m=depth,connect=connect.tolist(),sha256=panels.digest(path))
    return result


def build():
    previous = json.loads((PREVIOUS/'model.json').read_text())
    review = json.loads((PREVIOUS/'review/scene.json').read_text())
    assert panels.digest(INSTALLED) == previous['sha256'] == review['model']['sha256']
    assert panels.digest(SOURCE)==HASH and panels.digest(INSTALLED.with_suffix('.sur'))==SUR_HASH
    assert panels.digest(MAT) == json.loads((PREVIOUS/'checks.json').read_text())['shared_mat']
    assert not (OUT/'installation.json').exists()
    if CMP.exists():
        assert panels.digest(CMP) == json.loads((OUT/'model.json').read_text())['sha256']
    if SUR.exists():
        assert panels.digest(SUR) == SUR_HASH
    (OUT/'review').mkdir(parents=True,exist_ok=True)
    levels, hp, wires, controls, center = read(INSTALLED)
    header, nodes = mesh.read_tree(INSTALLED.read_bytes())
    fixed = mesh.child(mesh.child(parts(nodes)[DRUM],'Hardpoints'),'Fixed')
    points = review['points']
    changes = previous['moved']
    for name in NAMES:
        point = points[name]
        assert point['owner'] == DRUM and point['kind'] == 'Fixed'
        pos, rot, low, high = rack_geometry(levels[DRUM][0],point)
        changes[name] = dict(before=point['position'],after=pos.tolist(),rotation_before=point['rotation'],
                             rotation_after=rot.tolist(),rib_height=float(low[1]),rib_width=float(high[0]-low[0]))
        node = mesh.child(fixed,name)
        for key,data in [('Position',pos),('Orientation',rot)]:
            leaf = mesh.child(node,key)
            field = 'Fixed/'+name+'/'+key
            assert leaf.blob == hp[DRUM][field]
            leaf.blob = hp[DRUM][field] = data.astype('<f4').tobytes()
        point['position'] = np.frombuffer(mesh.child(node,'Position').blob,'<f4').tolist()
        point['rotation'] = rot.tolist()
    salt, mapping = panels.salt_resources(nodes,'mplatform')
    CMP.write_bytes(mesh.write_tree(header,nodes))
    SUR.write_bytes(INSTALLED.with_suffix('.sur').read_bytes())
    after, mounts, new_wires, rig, origin = read(CMP)
    assert hp == mounts and controls == rig and np.array_equal(origin,center)
    for part in levels:
        assert np.array_equal(wires[part],new_wires[part])
        for old,new in zip(levels[part],after[part],strict=True):
            for a,b in zip(old,new,strict=True):
                assert a['material']==b['material'] and np.array_equal(a['corners'],b['corners'])
    for name in NAMES:
        pose = np.array(points[name]['rotation'])
        assert np.allclose(pose.T@pose,np.eye(3),atol=1e-6) and np.linalg.det(pose)>.999999
        direction = np.array(points[name]['position'][1:])
        assert np.dot(direction/np.linalg.norm(direction),pose[1:,1])>.99998
        assert np.array_equal(pose[:,2], [1,0,0])

    loadouts = {}
    for section in LOADOUTS.read_text('latin1').split('[Loadout]'):
        match = re.search(r'(?im)^nickname\s*=\s*(mplatform_\w+)',section)
        if not match:
            continue
        racks = re.findall(r'(?im)^equip\s*=\s*cargo(pod_\w+),\s*(HpCargo\d+)',section)
        assert sorted(name for pod,name in racks)==NAMES
        loadouts[match.group(1)] = {name:pod for pod,name in racks}
    assert len(loadouts)==38
    models = {pod for rack in loadouts.values() for pod in rack.values()}
    feet = check_feet(models, min(changes[n]['rib_width'] for n in NAMES),high[2]-low[2])
    report = dict(sha256=panels.digest(CMP),sur=SUR_HASH,shared_mat=panels.digest(MAT),
                  hp=len(points),pods=feet,loadouts=loadouts,loadout_sha256=panels.digest(LOADOUTS))
    model = dict(source=str(INSTALLED),previous_sha256=previous['sha256'],sha256=report['sha256'],
                 sur_sha256=SUR_HASH,export_salt=salt,resource_mapping=mapping,moved=changes)
    for name,data in [('model',model),('checks',report),
                      ('review/scene',dict(model=model,points=points,center=center.tolist()))]:
        (OUT/(name+'.json')).write_text(json.dumps(data,indent=2))
    print(report['sha256'],len(loadouts),'loadouts, 8 rotated mounts, 56 unchanged, geometry and controls identical')
    for pod,metrics in feet.items():
        print(pod, round(metrics['seat_overlap_m']*1000,1),'mm seated')


if __name__ == '__main__':
    build()
