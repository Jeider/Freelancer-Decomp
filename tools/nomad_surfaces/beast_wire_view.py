"""Local wire viewer. Evaluate the original six revolute joints at Sc_door open1 keys."""
from pathlib import Path
import json
import sys
import numpy as np
from scipy.spatial.transform import Rotation

sys.path.insert(0,str(Path(__file__).resolve().parent))
from beast_wire import WORK, MODEL, DATA, mesh, sha, world_lines


def main():
    report = json.loads((WORK/'installation.json').read_text())
    path = DATA/MODEL
    assert sha(path)==report['verified']
    _,(root,) = mesh.read_tree(path.read_bytes())
    closed = world_lines(root)
    opened = world_lines(root,('Sc_door open1',1))
    body = np.vstack([closed[name] for name in ('Root','Front','Ring','Back')])
    script = mesh.child(mesh.child(mesh.child(root,'Animation'),'Script'),'Sc_door open1')
    rev = mesh.child(mesh.child(mesh.child(root,'Cmpnd'),'Cons'),'Rev').blob
    frames = []
    for channel in script.children:
        name = mesh.string(mesh.child(channel,'Child name').blob)
        keys = mesh.child(mesh.child(channel,'Channel'),'Frames').blob
        times,angles = np.frombuffer(keys,'<f4').reshape(-1,2).T
        assert np.allclose(times,np.arange(101)/30)
        record, = [rev[i:i+208] for i in range(0,len(rev),208) if mesh.string(rev[i+64:i+128])==name]
        joint = np.frombuffer(record,'<f4',offset=128)
        pivot,axis = joint[:3],joint[15:18]
        rotation = Rotation.from_rotvec(angles[:,None]*axis/np.linalg.norm(axis))
        blade = (closed[name]-pivot)@rotation.as_matrix().transpose(0,2,1)[:,None]+pivot
        np.testing.assert_allclose(blade[0],closed[name],atol=.0002,rtol=0)
        np.testing.assert_allclose(blade[-1],opened[name],atol=.0002,rtol=0)
        frames.append(blade)
    doors = np.concatenate(frames,axis=1)
    assert doors.shape==(101,84,2,3) and len(body)==160
    payload = dict(body=body.reshape(-1,3).round(3).tolist(),
                   doors=doors.reshape(101,-1,3).round(3).tolist())
    template = Path(__file__).with_suffix('.html').read_text(encoding='utf8')
    (WORK/'view.html').write_text(template.replace('__DATA__',json.dumps(payload,separators=(',',':'))),
                                  encoding='utf8')
    print('Checked 101 poses for 6 shutters, 160 fixed and 84 moving edges')


if __name__=='__main__':
    main()
