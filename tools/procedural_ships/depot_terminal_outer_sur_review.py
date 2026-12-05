"""Read back the exterior SUR, check coverage and draw its actual triangle edges."""
import json
import math
import struct
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial import ConvexHull
import depot_terminal_outer_sur as build

OUT=build.OUT
source=build.source


def surfaces(path):
    result={}
    for pid,chunks in source.sur_check.read_sur(path.read_bytes()):
        blob=dict(chunks)[b'surf']
        hulls=[]
        def walk(offset):
            right,ledge=struct.unpack_from('<ii',blob,offset)
            if right:
                walk(offset+28)
                walk(offset+right)
                return
            start=offset+ledge
            point_offset,hid,flags,count,unused=struct.unpack_from('<iIIHH',blob,start)
            faces=np.array([[struct.unpack_from('<H',blob,start+16+f*16+4+e*4)[0]
                             for e in range(3)] for f in range(count)])
            indices=sorted(set(faces.ravel()))
            points=np.array([struct.unpack_from('<3f',blob,start+point_offset+i*16) for i in indices])
            remap={v:i for i,v in enumerate(indices)}
            faces=np.array([[remap[v] for v in f] for f in faces])
            hulls.append(dict(id=hid,points=points,faces=faces))
        walk(struct.unpack_from('<i',blob,32)[0])
        result[pid]=hulls
    return result


def draw_panel(hulls, width, height, direction, center, span, title, filled=False):
    im=Image.new('RGB',(width,height),(19,25,32))
    draw=ImageDraw.Draw(im)
    font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',22)
    forward=np.array(direction,dtype=float)
    forward/=np.linalg.norm(forward)
    right=np.cross([0,1,0],forward)
    right/=np.linalg.norm(right)
    up=np.cross(forward,right)
    scale=(width-70)/span
    pixels=np.array(im) if filled else None
    depth_buffer=np.full((height,width),-np.inf) if filled else None
    for h in hulls:
        p=h['points']-center
        screen=np.column_stack((p@right*scale+width/2,-p@up*scale+height*.56))
        edges={tuple(sorted((int(a),int(b)))) for face in h['faces'] for a,b in zip(face,np.roll(face,-1))}
        color=(241,191,70) if h.get('moving') else (54,202,214)
        if filled:
            for face in h['faces']:
                tri=h['points'][face]
                normal=np.cross(tri[1]-tri[0],tri[2]-tri[0])
                normal/=np.linalg.norm(normal)
                if normal@forward<=0:
                    continue
                light=np.array([.3,1,.6]);light/=np.linalg.norm(light)
                shade=.55+.45*max(0,normal@light)
                fill=tuple(int(c*shade) for c in (168,195,211))
                projected=screen[face]
                x0=max(0,int(np.floor(projected[:,0].min())))
                x1=min(width-1,int(np.ceil(projected[:,0].max())))
                y0=max(0,int(np.floor(projected[:,1].min())))
                y1=min(height-1,int(np.ceil(projected[:,1].max())))
                if x0>x1 or y0>y1:
                    continue
                a,b,c=projected
                denominator=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
                if abs(denominator)<1e-10:
                    continue
                yy,xx=np.mgrid[y0:y1+1,x0:x1+1]
                xx=xx+.5
                yy=yy+.5
                wa=((b[1]-c[1])*(xx-c[0])+(c[0]-b[0])*(yy-c[1]))/denominator
                wb=((c[1]-a[1])*(xx-c[0])+(a[0]-c[0])*(yy-c[1]))/denominator
                wc=1-wa-wb
                z=tri@forward
                depth=wa*z[0]+wb*z[1]+wc*z[2]
                target=depth_buffer[y0:y1+1,x0:x1+1]
                visible=(wa>=-1e-9)&(wb>=-1e-9)&(wc>=-1e-9)&(depth>target)
                target[visible]=depth[visible]
                pixels[y0:y1+1,x0:x1+1][visible]=fill
            continue
        for a,b in edges:
            draw.line([tuple(screen[a]),tuple(screen[b])],fill=color,width=1)
    if filled:
        im=Image.fromarray(pixels)
        draw=ImageDraw.Draw(im)
    draw.rectangle((0,0,width,45),fill=(19,25,32))
    draw.text((20,10),title,font=font,fill=(230,235,239))
    return im


def main():
    global OUT
    if len(sys.argv)>1:
        OUT=Path(sys.argv[1]).resolve()
    manifest=json.loads((OUT/'manifest.json').read_text('utf8'))
    data=json.loads(Path(manifest['geometry']).read_text('utf8'))
    sur=Path(manifest['sur']['path'])
    assert source.sha(sur)==manifest['sur']['sha256']
    assert source.sha(Path(manifest['cmp']))==manifest['cmp_sha256']
    decoded=surfaces(sur)
    root=decoded[source.mesh.crc('Root')]
    equations=[ConvexHull(h['points']).equations for h in root]
    coverage=[]
    omitted_detail=[]
    for owner in ('Root','port_bank','starboard_bank','upper_tower','lower_tower'):
        skip={o['name'] for o in data['objects'] if manifest['sur'].get('cargo_wells_open_to_floor')
              and o['owner']==owner and o['name'].startswith('Bank bridge')}
        for obj in data['objects']:
            if obj['name'] not in skip:
                continue
            points=np.array([c[:3] for g in obj['groups'] for t in g['corners'] for c in t])
            error=np.min([np.max(points@eq[:,:3].T+eq[:,3],axis=1) for eq in equations],axis=0).max()
            assert error<.7,(obj['name'],error)
            omitted_detail.append(dict(name=obj['name'],max_outside_support_distance=float(max(0,error))))
        triangles=np.array([[[*c[:3]] for c in t] for o in data['objects'] if o['owner']==owner
                            and o['name'] not in skip
                            for g in o['groups'] for t in g['corners']])
        samples=np.concatenate((triangles.reshape(-1,3),triangles.mean(1)))
        # Ignore the deliberate docking passage through the main envelope.
        keep=~((abs(samples[:,0])<build.BODY_OPENING)&
               (abs(samples[:,1]-build.CENTER_Y)<build.BODY_OPENING))
        samples=samples[keep]
        distance=np.min([np.max(samples@eq[:,:3].T+eq[:,3],axis=1) for eq in equations],axis=0)
        tolerance=1.0 if owner=='upper_tower' else .01
        assert distance.max()<tolerance,(owner,distance.max())
        coverage.append(dict(owner=owner,samples=len(samples),max_outside_support_distance=float(max(0,distance.max())),
                             tolerance=tolerance,small_window_rims_ignored=(owner=='upper_tower')))
    # Manifold edges and positive hull volumes on the bytes delivered to the user.
    for hulls in decoded.values():
        for h in hulls:
            edges={}
            for f in h['faces']:
                for a,b in zip(f,np.roll(f,-1)):
                    key=tuple(sorted((int(a),int(b))))
                    edges.setdefault(key,[]).append((int(a),int(b)))
            assert all(len(v)==2 and v[0]==v[1][::-1] for v in edges.values())
            assert ConvexHull(h['points']).volume>1e-6
    # A full open entrance must remain clear, including the translated leaves.
    ray_count=0
    for dock in manifest['docks']:
        sign=dock['outward']
        origin_z=dock['origin'][2]+sign*25
        for radius in (0,3,7,11.15):
            for angle in np.linspace(0,2*math.pi,48,endpoint=False):
                point=np.array([radius*math.cos(angle),build.CENTER_Y+radius*math.sin(angle),origin_z])
                direction=np.array([0,0,-sign])
                for leaf in dock['leaves']:
                    hulls=decoded[source.mesh.crc(leaf['name'])]
                    origin=np.array(manifest['resource_mapping'][leaf['name']]['origin'])
                    opened=origin+np.array(leaf['axis'])*leaf['travel']
                    assert not source.sur_check.ray_hits([(h['id'],ConvexHull(h['points'])) for h in hulls],point-opened,direction)
                assert not source.sur_check.ray_hits([(h['id'],ConvexHull(h['points'])) for h in root],point,direction)
                ray_count+=1
    old=surfaces(Path(manifest['sur']['previous_path']))
    def whole(table):
        result=list(table[source.mesh.crc('Root')])
        for dock in manifest['docks']:
            for leaf in dock['leaves']:
                origin=np.array(manifest['resource_mapping'][leaf['name']]['origin'])
                shifted=origin+np.array(leaf['axis'])*leaf['travel']
                result.extend(dict(h,points=h['points']+shifted,moving=True) for h in table[source.mesh.crc(leaf['name'])])
        return result
    before=whole(old)
    after=whole(decoded)
    canvas=Image.new('RGB',(2000,1450),(19,25,32))
    for column,(hulls,label) in enumerate(((before,'До'),(after,'После'))):
        panel=draw_panel(hulls,1000,880,(1,.55,1.3),np.array([0,-35,0]),320,label+' — корпус и башни, двери открыты')
        canvas.paste(panel,(1000*column,0))
        tower_ids={source.mesh.crc('upper_tower'),source.mesh.crc('lower_tower')}
        base=[h for h in hulls if h['id'] not in tower_ids]
        panel=draw_panel(base,1000,570,(.8,.65,1.3),np.array([0,-12,0]),250,label+' — корпус крупнее')
        canvas.paste(panel,(1000*column,880))
    canvas.save(OUT/'sur_comparison.png')
    report=dict(cmp_sha256=manifest['cmp_sha256'],sur_sha256=source.sha(sur),
                exterior_coverage=coverage,small_omitted_bridge_details=omitted_detail,
                open_dock_rays=ray_count,all_serialized_hulls_closed=True,
                preview='Actual serialized triangle edges; static assembly once plus translated doors. No hidden diagonal edges.',
                game_launched=False,installed=False)
    build.write(OUT/'review_check.json',report)
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
