"""Compare the active 1A collision and window to the saved working meshes."""
import hashlib
import json
import numpy as np
from scipy.ndimage import binary_fill_holes, distance_transform_edt, label

from layered_1a import BASE, VIEWS, MAT, SOURCE_SHA, coverage, project, source
from debris_audit import sur_parts
from debris_release import read_hulls


def window(mask):
    labels, count = label(binary_fill_holes(mask) & ~mask)
    if not count:
        return np.zeros_like(mask)
    biggest = np.argmax(np.bincount(labels.ravel())[1:])+1
    return labels==biggest


def compare(model):
    [(root,chunks)] = sur_parts(source.SOURCE.with_suffix('.sur').read_bytes())
    assert root==0
    hulls = read_hulls(dict(chunks)[b'surf'])
    assert len(hulls)==10
    tris = np.concatenate(hulls)
    sur = tris[...,[0,2,1]]*[1,-1,1]
    # MISC now points at the upgrade. The untouched Ku Tgk file has the
    # exact SHA256 of the original 289-triangle model.
    reference = MAT.parent/'arch_ast1.3db'
    assert hashlib.sha256(reference.read_bytes()).hexdigest()==SOURCE_SHA
    triangles, _ = source.mesh(reference)
    vertices = (triangles[:,:,[0,2,1]]*[1,-1,1]).reshape(-1,3)
    faces = np.arange(len(vertices)).reshape(-1,3)
    center = (vertices.max(0)+vertices.min(0))/2
    size = 1200
    step = 6000/size
    report = {}
    for view in ['angle','front','back','side','top']:
        ray = VIEWS[view]
        def mask(points,indices):
            return coverage(project(points-center,ray),indices,size)

        collision = mask(sur.reshape(-1,3),np.arange(tris.size//3).reshape(-1,3))
        previous = mask(vertices,faces)
        current = mask(model['v0'],model['f0'])
        # The projection is parallel. Only lines entirely free through the hulls count.
        path = window(current) & ~collision & ~previous
        distance = distance_transform_edt(path)
        v,u = np.unravel_index(distance.argmax(),distance.shape)
        direction = np.array(ray)/np.linalg.norm(ray)
        axes = project(np.eye(3),ray)
        origin = center + axes @ ((np.array([u,v])+.5-size/2)*step)
        row = dict(old_mismatch_pct=round(100*np.sum(previous^collision)/np.sum(previous|collision),3),
                   new_mismatch_pct=round(100*np.sum(current^collision)/np.sum(current|collision),3),
                   window_m2=int(window(current).sum()*step**2),clear_m2=int(path.sum()*step**2),
                   clear_radius_m=round(float(distance[v,u]*step),2))
        if path.any():
            row.update(point_fl=(origin[[0,2,1]]*[1,1,-1]).round(3).tolist(),
                       direction_fl=(direction[[0,2,1]]*[1,1,-1]).round(6).tolist())
        report[view]=row
        print(view,row,flush=True)
    return report


if __name__ == '__main__':
    out = BASE/'15_asteroid/native'
    out.mkdir(exist_ok=True)
    data = np.load(BASE/'15/checked_geometry.npz')
    result = compare(data)
    (out/'collision.json').write_text(json.dumps(result,indent=2),encoding='utf8')

