"""Offline native Patriot references for the Dixie light fighter art."""
import shutil

import numpy as np

from bw_family_audit import bounds, frame, write_json
from li_elite_concept_audit import a, active_ships, read_ship
from rh_redesign_paths import TOPIC


OUT = TOPIC/'li_fighter/confederation/df01_df02/refs'


def project(scene, camera, x, y, width, height):
    # Fit the 3D geometry in a rectangle of the common orthographic sheet.
    front = np.array(camera, float)
    front /= np.linalg.norm(front)
    right = np.cross([0, 1, 0], front)
    right /= np.linalg.norm(right)
    rotation = np.stack((right, np.cross(front, right), front))
    points = np.concatenate([g['corners'][..., :3].reshape(-1, 3) for g in scene]) @ rotation.T
    mid = (points.min(0) + points.max(0))/2
    w, h, _ = np.ptp(points, axis=0)
    scale = min(width/w, height/h)
    result = []
    for group in scene:
        corners = group['corners'].copy()
        corners[..., :3] = (corners[..., :3] @ rotation.T - mid)*scale + (x, y, 0)
        corners[..., 3:6] = corners[..., 3:6] @ rotation.T
        result.append(dict(group, corners=corners))
    return result


def sheet(path, groups, mats, size):
    img = a.source.render(groups, mats, np.zeros(3), .46, (0, 0, 1), size, 'texture')
    img.save(OUT/path)


def main():
    assert shutil.disk_usage(TOPIC).free > 512*1024**2
    OUT.mkdir(parents=True, exist_ok=True)
    ships = active_ships()
    report = {}
    glass_points = []
    for alias in ['li_fighter', 'li_fighter_pir']:
        src, path, rest, mats, stats, record, names, flight = read_ship(alias, ships[alias])
        folded = a.motion.scene_at(record, rest, 1.5, a.SCRIPT)
        launch = a.motion.scene_at(record, rest, 6.5, 'sc_launch extend')
        opened = a.motion.scene_at(record, rest, 2.133334, 'sc_open baydoor')
        for pose, endpoint in [(rest, folded), (flight, launch)]:
            for g, h in zip(pose, endpoint):
                assert np.allclose(g['corners'], h['corners'], atol=1e-4)
        parts = {}
        for name in sorted(set(names.values())):
            groups = [g for g in flight if names[g['part']] == name]
            if groups:
                parts[name] = bounds(groups)
        report[alias] = dict(source=path.as_posix(), sha256=stats['sha256'],
            materials=src['materials'], triangles=stats['triangles'], flight=bounds(flight),
            folded=bounds(folded), parts=parts, channels=record['channels'],
            warnings=stats['non_pose_channel_warnings'])
        glass = [g for g in flight if names[g['part']] == 'glass_lod1']
        glass_points.append(np.concatenate([g['corners'][..., :3] for g in glass]))
        assert a.sha(path) == stats['sha256']
        if alias == 'li_fighter':
            front = (-1, .52, -.85)
            rear = (1, .48, .97)
            side = (-1, 0, 0)
            top = (0, 1, .000001)
            views = project(flight, front, -.25, .234, .463, .442)
            views += project(flight, rear, .25, .234, .463, .442)
            views += project(flight, side, 0, -.2, .92, .37)
            sheet('patriot.png', views, mats, 1500)
            center, radius = frame(glass)
            a.source.render(flight, mats, center, radius*1.27, (-1, .33, -1.05),
                            730, 'texture').save(OUT/'canopy.png')
            views = project(flight, top, -.296, 0, .34, .89)
            views += project(folded, top, .028, 0, .32, .77)
            views += project(opened, (0, -1, .000001), .34, 0, .29, .75)
            sheet('travel.png', views, mats, 1100)
            poses = []
            for time, y in [(0, .305), (1.06666, 0), (2.13334, -.305)]:
                scene = a.motion.scene_at(record, rest, time, 'sc_open baydoor')
                poses += project(scene, (-1, .74, .36), 0, y, .82, .29)
            sheet('hatch.png', poses, mats, 1180)
            aft = project(flight, (.36, .34, 1), 0, .18, .8, .57)
            aft += project(flight, (0, 0, 1), 0, -.285, .48, .36)
            sheet('aft.png', aft, mats, 1000)
        else:
            views = project(flight, (-1,.5,-.88), 0,.19,.85,.53)
            views += project(flight, (-1,0,0), 0,-.246,.91,.32)
            sheet('pir.png', views, mats, 1000)
    assert np.array_equal(*glass_points)
    write_json(OUT/'source.json',report)


if __name__ == '__main__':
    main()
