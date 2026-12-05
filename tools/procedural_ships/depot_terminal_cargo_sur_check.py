"""Check real cargo envelopes, free well mouths, floors and walls in written SUR."""
import json
import sys
from pathlib import Path
import numpy as np
from scipy.spatial import ConvexHull
import depot_terminal_outer_sur as build
from depot_terminal_outer_sur_review import surfaces,draw_panel

OUT=build.current.wire.TOPIC/'prototypes/dt16_sur_02'
source=build.source


def ray_entry(hulls,point,direction):
    nearest=float('inf')
    for hull in hulls:
        near,far=0.,float('inf')
        for plane in hull.equations:
            a=plane[:3]@direction
            b=plane[:3]@point+plane[3]
            if abs(a)<1e-10:
                if b>1e-6:
                    far=-1
                    break
            elif a<0:
                near=max(near,-b/a)
            else:
                far=min(far,-b/a)
        if far>=near:
            nearest=min(nearest,near)
    return nearest


def box_intersects_hull(low,high,hull):
    # Exact separating-axis test for an axis-aligned swept cargo box and a convex
    # SUR hull: face normals plus all hull-edge/box-edge cross products.
    axes=[*np.eye(3),*hull.equations[:,:3]]
    for face in hull.simplices:
        for a,b in zip(face,np.roll(face,-1)):
            edge=hull.points[b]-hull.points[a]
            axes.extend(np.cross(edge,np.eye(3)))
    axes=np.array(axes)
    lengths=np.linalg.norm(axes,axis=1)
    axes=axes[lengths>1e-7]/lengths[lengths>1e-7,None]
    axes=np.unique(np.round(axes,7),axis=0)
    projected=hull.points@axes.T
    center=(low+high)/2
    radius=abs(axes)@((high-low)/2)
    q=axes@center
    separated=(q+radius<projected.min(0)-.0001)|(q-radius>projected.max(0)+.0001)
    return not separated.any()


def main():
    global OUT
    if len(sys.argv)>1:
        OUT=Path(sys.argv[1]).resolve()
    manifest=json.loads((OUT/'manifest.json').read_text('utf8'))
    clearance=json.loads((build.BASE/'clearance_check.json').read_text('utf8'))
    routes=json.loads((build.BASE/'container_routes.json').read_text('utf8'))
    assert clearance['cmp_sha256']==manifest['cmp_sha256']
    path=Path(manifest['sur']['path'])
    assert source.sha(path)==manifest['sur']['sha256']
    decoded=surfaces(path)
    root=decoded[source.mesh.crc('Root')]
    hulls=[ConvexHull(h['points']) for h in root]
    regression_path=build.current.wire.TOPIC/'prototypes/dt16_sur_01/assets/depot_terminal.sur'
    old=[ConvexHull(h['points']) for h in surfaces(regression_path)[source.mesh.crc('Root')]]
    half=np.array(clearance['containers_native_size'])/2
    rows=[]
    for route,bay in zip(routes['routes'],clearance['bays']):
        assert route['receiver']==bay['receiver']
        low,high=np.array(bay['floor_bounds'])
        floor=low[1]
        bottom=np.array(route['bottom_position'])
        entry=np.array(route['entry'])
        swept_low=np.minimum(bottom,entry)-half
        swept_high=np.maximum(bottom,entry)+half
        assert not any(box_intersects_hull(swept_low,swept_high,h) for h in hulls),route['receiver']
        assert any(box_intersects_hull(swept_low,swept_high,h) for h in old),'Regression probe did not reproduce SUR01'
        floor_errors=[]
        for x in np.linspace(low[0]+.05,high[0]-.05,5):
            for z in np.linspace(low[2]+.05,high[2]-.05,5):
                point=np.array([x,60,z])
                distance=ray_entry(hulls,point,np.array([0,-1,0]))
                floor_errors.append(abs((60-distance)-floor))
        assert max(floor_errors)<.003,(route['receiver'],max(floor_errors))
        point=bottom.copy();point[1]=-10
        walls=[]
        for axis in (0,2):
            for sign in (-1,1):
                direction=np.eye(3)[axis]*sign
                expected=point[axis]-low[axis] if sign<0 else high[axis]-point[axis]
                actual=ray_entry(hulls,point,direction)
                assert abs(actual-expected)<.003,(route['receiver'],axis,sign,actual,expected)
                walls.append(float(actual))
        rows.append(dict(receiver=route['receiver'],floor_bounds=[low.tolist(),high.tolist()],
                         full_descent_box_clear=True,old_sur_blocked_descent=True,
                         floor_rays=25,max_floor_error=max(floor_errors),four_walls_hit=True,
                         bottom_clearance=float(bottom[1]-half[1]-floor)))
    # Close-up of the actual serialized bank volumes. No triangle edges hidden.
    ids={source.mesh.crc(n) for n in ('Root','port_bank','starboard_bank')}
    base=[h for h in root if h['id'] in ids]
    title=OUT.name.upper()+' — все 12 ячеек открыты до дна'
    draw_panel(base,1400,950,(.45,1.3,1),np.array([0,-12,0]),310,title).save(OUT/'cargo_wells.png')
    # Opaque view makes the free wells legible without the hidden back edges.
    draw_panel(base,1400,950,(.45,1.3,1),np.array([0,-12,0]),310,title,filled=True).save(OUT/'cargo_wells_solid.png')
    report=dict(cmp_sha256=manifest['cmp_sha256'],sur_sha256=source.sha(path),
                container_size=clearance['containers_native_size'],bays=rows,clear_wells=12,
                floor_rays=300,wall_rays=48,swept_box_checks=12,previous_sur01_blocked_all_12=True,
                regression_source=str(regression_path),regression_sha256=source.sha(regression_path),
                scope='Physical access from above to floor. Fictional movement through the inner wall is unchanged.',
                installed=False,game_launched=False)
    build.write(OUT/'cargo_clearance_check.json',report)
    print('PASS: 12 full cargo descents, 300 floor rays, 48 wall rays; SUR01 fails all 12 descent probes.')


if __name__=='__main__':main()
