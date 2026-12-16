"""Hand-traced LF47/09 HUD lines, snapped to their own LOD0 component."""
import json
import struct
import sys
import numpy as np
from scipy.spatial import cKDTree
from li_freighter_lf47_09_export import (MODEL, RELEASE, ORIGINS, TRAVEL, native, build_ship,
    extract, test, read, sha, mesh)
from li_freighter_lf47_09 import DONOR
from li_freighter_lf47_07_verify import audit, pose

OUT = RELEASE.parent / 'wire_revision'
TARGET = OUT / MODEL.name


def authored(level):
    # Measurements below are in metres in the extended, closed model.
    # Snap to the full-precision vertices before converting to component space.
    vertices = {name: [] for name in ORIGINS}
    for obj in level:
        for _, tri in obj['triangles']:
            vertices[obj['owner']].extend(p[:3] for p in tri)
    trees = {k: cKDTree(v) for k, v in vertices.items()}
    parts = {k: [] for k in vertices}

    def trace(owner, points, closed=False):
        distances, indices = trees[owner].query(points)
        if max(distances) > .002:
            raise ValueError((owner, points[np.argmax(distances)], max(distances)))
        p = trees[owner].data[indices] - ORIGINS[owner]
        if closed:
            p = np.concatenate((p, p[:1]))
        parts[owner].extend(zip(p[:-1], p[1:]))

    def across(x, y, z, owner='Root'):
        trace(owner, [(-x, y, z), (x, y, z)])

    for sign, side in ((-1, 'port'), (1, 'starboard')):
        shoulder = 'Li_' + side + '_sidepanel_lod1'
        fan = 'Li_' + side + '_sidepanel2_lod1'
        door = 'BayDoor01_lod1' if sign < 0 else 'BayDoor02_lod1'

        def chain(*points, owner='Root', closed=False):
            trace(owner, [(sign*x, y, z) for x, y, z in points], closed)

        # The paired guards step forward past the central nose.
        lip = (1.809, .226, -14.887)
        chin = (1.809, -1.356, -15.061)
        nose = (1.35, .847, -14.341)
        brow = (1.35, 1.582, -13.826)
        jaw = (1.35, -1.356, -14.040)
        chain(lip, chin, (1.231,-1.356,-15.061), (1.231,.226,-14.887), closed=True)
        chain(lip, (1.97,.791,-14.26), (2.31,1.099,-13.378), (2.35,1.162,-12.355),
              (2.15,.629,-11.422), (2.15,-1.251,-11.628), (2.35,-1.558,-12.654),
              (2.31,-1.664,-13.682), (1.97,-1.695,-14.534), chin)
        chain((1.231,.226,-14.887), nose, brow, (1.84,1.582,-13.248),
              (1.9,2.034,-11.318), (1.9,2.034,-7.653), (1.77,3.164,-6.817))
        chain(nose, jaw, (1.231,-1.356,-15.061))
        chain(jaw, (1.36,-1.864,-12.341), (1.9,-1.864,-11.318), (1.9,-1.864,-9.26),
              (1.9,-1.525,-7.653), (1.87,-2.316,-4.695), (1.89,-2.429,-1.929),
              (1.89,-2.429,7.138), (1.89,-2.147,9.389))
        chain((1.9,2.034,-11.318), (2.18,1.729,-11.318), (2.18,-1.525,-11.318),
              (1.9,-1.864,-11.318))
        chain((2.15,.629,-11.422), (2.18,1.729,-11.318), (2.18,1.729,-7.653),
              (1.9,2.034,-7.653))
        chain(jaw, (.86,-1.695,-13.376), (1.11,-2.203,-12.54), (1.25,-2.203,-9.775),
              (1.34,-1.864,-7.588), (1.9,-1.525,-7.653))
        # Two recessed window frames and the service panel aft of the fan.
        for front, back in [(-11.061,-9.518), (-9.158,-7.719)]:
            low = .48 if front == -11.061 else .481
            chain((2.18,low,front), (2.18,1.299,front), (2.18,1.299,back),
                  (2.18,low,back), closed=True)
        chain((2.29,-1.113,7.331), (2.29,1.13,7.331), (2.29,1.977,7.331),
              (2.29,1.977,9.196), (2.29,1.13,9.196), (2.29,-1.113,9.196), closed=True)
        chain((2.29,1.13,7.331), (2.29,1.13,9.196))

        # Continuous canopy, rear fairing and the small raised bridge.
        chain((0,1.698,-13.569), (.896,1.798,-13.063), (1.091,1.73,-12.363),
              (1.166,1.86,-11.87), (1.227,2.217,-11.463), (1.188,2.817,-11.463),
              (.991,3.205,-11.934), (.533,3.475,-12.291), (0,3.474,-12.081), owner='glass_lod1')
        chain((0,1.698,-13.569), (.261,2.032,-13.536), (.261,2.654,-13.351),
              (.261,3.223,-12.94), (.261,3.491,-12.392), (.533,3.475,-12.291), owner='glass_lod1')
        chain((.896,1.798,-13.063), (.79,2.015,-13.268), (.741,2.635,-13.245),
              (.851,3.183,-12.834), (.991,3.205,-11.934), owner='glass_lod1')
        chain(brow, (.695,1.698,-13.567), (.896,1.798,-13.063))
        chain((1.227,2.217,-11.463), (1.228,2.216,-10.407), (1.46,1.977,-9.132),
              (1.58,1.977,-8.103), (1.9,2.034,-7.653))
        chain((1.188,2.817,-11.463), (1.188,2.817,-10.406), (.866,3.473,-10.406),
              (.533,3.475,-12.291))
        chain((.866,3.473,-10.406), (.5,2.825,-9.132), (.18,2.203,-8.103),
              (1.32,2.498,-7.846))
        chain((.866,3.473,-10.406), (.37,3.52,-8.039), (1.04,3.446,-7.846),
              (1.26,3.672,-7.524), (1.26,3.672,-7.01), (1.59,3.249,-7.074),
              (1.759,3.531,-6.045), (1.759,3.661,-5.377))
        chain((1.04,3.446,-7.846), (1.32,2.498,-7.846), (1.47,2.768,-7.395),
              (1.77,3.164,-6.817), (1.99,3.164,-4.695), (2.01,3.164,.836), (2.01,3.164,9.389))

        # Forward foot and the eight actual notches along the transverse floor.
        base = (1.39,-5.198,-9.35)
        heel = (1.39,-5.198,-7.691)
        chain((1.71,-1.695,-8.81), (1.355,-4.915,-9.711), (1.22,-5.198,-9.518),
              base, heel, (1.355,-4.915,-7.267), (1.865,-2.147,-4.823),
              (1.55,-2.712,-5.322))
        chain((1.355,-4.915,-9.711), (1.525,-4.915,-9.543), (1.525,-4.915,-8.489), (1.525,-4.915,-7.434),
              (1.355,-4.915,-7.267))
        chain((1.525,-4.915,-8.489), (2.035,-2.147,-6.688))
        chain((1.71,-1.695,-8.81), (2.035,-2.147,-8.386), (2.035,-2.147,-6.688), (2.035,-2.147,-4.99),
              (1.87,-2.316,-4.695))
        teeth = [p for p in vertices['Root'] if abs(p[0]-1.55)<.001 and p[1] < -2.65
                 and -5.33 < p[2] < 7.98]
        profile = sorted(set(map(tuple, teeth)), key=lambda p:p[2])
        assert len(profile) == 32, len(profile)
        chain(*profile, (1.39,-1.977,9.196), (1.89,-2.147,9.389))
        chain((1.71,-1.695,-8.81), (1.9,-1.864,-9.26))
        chain((1.865,-2.147,-4.823), (2.035,-2.147,-4.99))

        # Carry the unbroken curved shoulder on the fixed, detachable side panel.
        chain((2.56,-1.13,-7.395), (2.56,1.751,-6.302), (2.56,2.316,-5.852),
              (2.56,2.768,-4.887), (2.56,2.938,-4.116), (2.56,3.051,-2.186),
              (2.44,3.051,-1.929), (2.4,3.051,8.36), (2.15,2.881,10.161),
              (2.15,2.429,10.161), (2.4,2.316,8.36), (2.44,2.316,.707),
              (2.56,2.09,-2.122), (2.56,1.921,-3.344), (2.56,1.469,-4.437),
              (2.56,1.073,-4.823), (2.56,-1.751,-5.852), (2.38,-1.864,-6.174),
              (2.38,-1.412,-7.267), owner=shoulder, closed=True)
        chain((2.56,-1.13,-7.395), (1.86,-1.13,-7.395), (1.86,1.751,-6.302),
              (1.86,2.768,-4.887), (1.86,3.051,-2.186), (2.56,3.051,-2.186), owner=shoulder)

        # The fan has a stepped crown over three recessed sectors and a hexagonal hub.
        rim = [(2.57,-.621,-4.437), (3.08,.791,-3.923), (3.07,1.412,-3.087),
               (3.07,1.751,-1.415), (3.18,2.316,-.322), (3.18,2.316,2.122),
               (3.07,1.751,3.215), (3.07,1.412,4.887), (3.08,.791,5.723),
               (2.57,-.621,6.238), (2.49,-1.243,3.859), (2.49,-1.243,-2.058)]
        hub = [(4.11,-1.017,-.419), (4.11,-.346,-.003), (4.11,-.346,1.803),
               (4.11,-1.017,2.22), (4.11,-1.688,1.803), (4.11,-1.688,-.003)]
        chain(*rim, owner=fan, closed=True)
        chain(*hub, owner=fan, closed=True)
        for i,j in [(0,0),(1,0),(2,0),(3,1),(4,1),(5,2),(6,2),(7,3),(8,3),(9,3),(10,4),(11,5)]:
            chain(rim[i], hub[j], owner=fan)
        back = [(1.95,-.678,-4.759),(1.95,1.751,-3.473),(1.95,2.599,-.643),
                (1.95,2.599,2.444),(1.95,1.751,5.273),(1.95,-.678,6.559)]
        chain(*back, owner=fan)
        for start,end in zip(back,[0,2,4,5,7,9]):
            chain(start, rim[end], owner=fan)
        pad = [(4.47,-1.311,.606),(4.47,-.723,.606),(4.47,-.723,1.194),(4.47,-1.311,1.194)]
        chain(*pad, owner=fan, closed=True)
        for start,end in zip(pad,[5,1,2,4]):
            chain(start,hub[end],owner=fan)

        # Each moving lid owns its outer rail, its half of the crown and the end caps.
        crown_a = (.224,3.671,-5.36)
        crown_b = (.224,5.437,1.36)
        front = (1.759,3.665,-5.36)
        rear = (1.759,5.128,1.36)
        chain(crown_a, (.224,4.237,-4.051), crown_b, (1.311,5.128,1.36), rear, front,
              (1.311,3.665,-5.36), owner=door, closed=True)
        chain(front, (1.772,3.254,-5.36), (1.772,4.437,1.36), rear, owner=door)
        chain((1.311,3.665,-5.36), (1.311,5.128,1.36), owner=door)
        chain((1.26,3.672,-7.01), (.055,3.616,-6.817), (.224,3.898,-5.788),
              (.224,3.671,-5.377), (1.759,3.661,-5.377))
        chain((1.58,6.102,4.414), (.224,5.706,3.601), (.224,5.447,1.402),
              (1.759,5.138,1.402), (1.759,5.339,3.344), (1.8,5.763,3.92))
        chain((1.759,3.661,-5.377), (1.99,3.164,-4.695))
        chain((2.01,3.164,.836), (1.775,3.164,1.286), (1.8,5.763,3.92), (1.58,6.102,4.414),
              (1.58,6.102,8.447), (1.8,5.763,8.878), (1.929,4.806,9.389))
        chain((1.997,3.584,2.672), (1.838,5.343,4.048), (1.838,5.343,7.114),
              (1.838,5.343,8.584), (1.997,3.584,9.263), (1.997,3.584,7.193), closed=True)
        chain((1.997,3.584,7.193), (1.838,5.343,7.114))
        # Sloped engine shroud, bevels and the continuous rim around both bells.
        top = (1.486,3.548,13.17)
        bottom = (1.486,-.76,13.17)
        end = (1.39,3.257,13.78)
        foot = (1.39,-.497,13.78)
        chain((1.8,5.763,8.878), (1.578,5.157,9.389), (1.676,4.688,10.49), top, end)
        chain((1.89,-2.147,9.389), (1.676,-1.743,10.49), bottom, foot)
        chain((2.01,3.164,9.389), (1.929,4.806,9.389), (2.222,4.142,10.49),
              (1.931,3.103,13.17), (1.931,-.315,13.17), (2.222,-1.197,10.49),
              (2.29,-1.795,9.389), (1.89,-2.147,9.389))
        chain((1.929,4.806,9.389), (2.29,2.918,9.389), (2.29,-1.795,9.389))
        chain(top, (1.931,3.103,13.17), (1.738,2.909,13.78), end)
        chain(bottom, (1.931,-.315,13.17), (1.738,-.149,13.78), foot)
        chain((1.738,2.909,13.78), (1.738,-.149,13.78))
        chain((2.207,3.585,10.631),(1.946,2.82,13.029),
              (1.946,-.023,13.029),(2.207,-.648,10.631), closed=True)
    for section in [(1.35,.847,-14.341), (1.35,1.582,-13.826), (1.35,-1.356,-14.04),
                    (.866,3.473,-10.406), (1.26,3.672,-7.524), (1.39,-5.198,-9.35),
                    (1.39,-5.198,-7.691), (1.89,-2.147,9.389),
                    (1.58,6.102,4.414), (1.58,6.102,8.447),
                    (1.486,3.548,13.17), (1.486,-.76,13.17),
                    (1.39,3.257,13.78), (1.39,-.497,13.78)]:
        across(*section)
    for x,y,z in profile[1::4]:
        across(x,y,z)

    for engine in ('Engine01_lod1', 'Engine02_lod1'):
        # Use the actual, slightly flattened hexagons of the housing and aperture.
        p = np.unique(trees[engine].data,axis=0)
        rings = []
        for z, width in [(13.724,.912), (14.07,1.136), (15.11,.972), (15.11,.843)]:
            ring = p[np.isclose(p[:,2],z,atol=.001)]
            ring = ring[np.isclose(abs(ring[:,0]),width,atol=.001) |
                        np.isclose(abs(ring[:,0]),width/2,atol=.001)]
            assert len(ring)==6
            angles = np.arctan2(ring[:,1]-ORIGINS[engine][1],ring[:,0])
            ring = ring[np.argsort(np.round(angles*3/np.pi).astype(int) % 6)]
            trace(engine,ring,True)
            rings.append(ring)
        for column in zip(*rings[:3]):
            trace(engine,column)

    result = {}
    for owner, lines in parts.items():
        edges = np.array(lines)
        assert np.linalg.norm(edges[:,0]-edges[:,1],axis=1).min() > .02
        assert len({tuple(sorted(map(tuple,line))) for line in edges}) == len(lines)
        result[owner] = edges
    return result


def decode(nodes, resources):
    library = {mesh.crc(n.name): n for n in mesh.child(nodes[0],'VMeshLibrary').children}
    lines = {}
    for path,node in mesh.walk(nodes):
        if not path.endswith('/VWireData'):
            continue
        owner = resources[path.split('/')[2]]['owner']
        size, crc, base, count, n, unique = struct.unpack_from('<II4H',node.blob)
        backing = library[crc]
        record = resources[backing.name]
        assert record['owner'] == owner and record['edges']*2 == n
        pool = audit.decode(mesh.child(backing,'VMeshData').blob)[0]
        ids = np.frombuffer(node.blob,'<u2',offset=size)
        assert size == 16 and len(ids) == n and n%2 == 0
        assert base+count == len(pool) and ids.max()<count and len(set(ids))==unique==count
        lines[owner] = pool[base+ids,:3].reshape(-1,2,3)
    assert lines.keys() == ORIGINS.keys()
    return lines


def place(lines, matrices):
    result = {}
    for owner,edges in lines.items():
        rotation,position = matrices[owner.lower()]
        result[owner] = edges @ rotation.T + position
    return result


def view(direction):
    axis = np.array(direction)/np.linalg.norm(direction)
    right = np.cross([0,1,0],axis)
    right /= np.linalg.norm(right)
    return np.array([right,np.cross(right,axis)]).T


def compare(old, new, filename):
    from PIL import Image, ImageDraw, ImageFont
    scale = 3
    canvas = Image.new('RGB',(1680*scale,1360*scale),'#0a1420')
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',19*scale)
    bold = ImageFont.truetype('C:/Windows/Fonts/seguisb.ttf',24*scale)
    for i,(title,lines) in enumerate([('Установлен',old),('Новый контур',new)]):
        draw.text(((i*840+35)*scale,18*scale),title+'    /    '+str(sum(map(len,lines.values())))+' линий',
                  fill='#e8f4ff',font=bold)
    draw.line([(840*scale,0),(840*scale,1360*scale)],fill='#24384c',width=scale)
    rows = [('Борт',[-1,0,0],219,274),('В три четверти',[-1,.5,-.63],550,350),
            ('Сверху',[-.00001,1,0],885,265),('Корма',[0,0,1],1155,253)]
    for label,axis,y,h in rows:
        projection = view(axis)
        p = np.concatenate(list(new.values())).reshape(-1,3) @ projection
        extent = np.ptp(p,axis=0)
        center = p.min(axis=0)+extent/2
        for col,lines in enumerate([old,new]):
            x = col*840
            draw.text(((x+30)*scale,(y-h/2)*scale),label,fill='#90afc5',font=font)
            for span,height,offset,weight in [(620,h-24,338,4),(148,134,736,2)]:
                ratio = min(span/extent[0],height/extent[1])
                for owner,part in lines.items():
                    color = '#91dbf7'
                    edges = ((part @ projection-center)*ratio+[x+offset,y+10])*scale
                    for line in edges:
                        draw.line(line.flatten().tolist(),fill=color,width=weight)
    draw.text((30*scale,1316*scale),'li_pir_freighter    /    VMeshWire    •    Полёт    •    Все линии, включая дальнюю сторону    •    Справа в каждой паре показан малый размер',fill='#9db9ca',font=font)
    canvas.resize((1680,1360), Image.Resampling.LANCZOS).save(OUT/filename)


def verify_payload(nodes, resources):
    # Compare every leaf outside the ten HUD meshes and index streams. Resolve
    # salted resource names to owner and level, including the CRC in each VMeshRef.
    by_crc = {v['crc']:k for k,v in resources.items()}
    keys = {}
    for name,item in resources.items():
        assert mesh.crc(name) == item['crc']
        if name.endswith('.3db'):
            keys[name] = item['owner'] + '.3db'
        elif 'level' in item:
            keys[name] = item['owner'] + '_' + str(item['level']) + '.vms'
    assert len(by_crc) == len(resources) == 50 and len(keys) == 40
    payload = {}
    for path,node in mesh.walk(nodes):
        if not node.blob or path.endswith('/VWireData'):
            continue
        chunks = path.split('/')
        if path.endswith('/VMeshData') and 'edges' in resources[chunks[-2]]:
            continue
        key = '/'.join(keys.get(part, part) for part in chunks)
        blob = node.blob
        if key.endswith('/VMeshRef'):
            name = by_crc[struct.unpack_from('<I',blob,4)[0]]
            blob = (keys[name],blob[:4],blob[8:])
        if key.endswith('/File name'):
            blob = keys[mesh.string(blob)]
        assert key not in payload
        payload[key] = blob
    return payload


def main():
    before = read(RELEASE/'manifest.json')['animated']
    working = read(RELEASE/'working.json')
    assert sha(DONOR) == sha(MODEL) == before['sha256'] == working['cmp']
    assert sha(Path(working['path'])) == working['sha256']
    assert sha(RELEASE/'levels.json') == read(RELEASE/'manifest.json')['levels']
    control = read(RELEASE/'controls.json')
    points = control['hardpoints']
    assert extract(DONOR)['hardpoints'] == points and len(points)==63
    header,old = mesh.read_tree(DONOR.read_bytes())
    previous = decode(old,before['resources'])
    levels = read(RELEASE/'levels.json')['ship']
    lines = authored(levels[0])
    root,salt,resources = build_ship(levels,points,True,ORIGINS,contour=lines.get,roof_travel=TRAVEL)
    assert all(salt in name for name in resources) and salt != before['salt']
    raw = mesh.write_tree(header,[root])
    OUT.mkdir(exist_ok=True)
    if TARGET.exists():
        raise FileExistsError('Keep issued HUD revisions')
    nodes = mesh.read_tree(raw)[1]
    reference = verify_payload(old,before['resources'])
    assert verify_payload(nodes,resources) == reference
    result = test(nodes,resources,levels,points,animated=True)
    assert result['counts'] == before['counts']
    assert result['edges'] == sum(map(len,lines.values()))
    current = decode(nodes,resources)
    errors = {k:float(np.abs(current[k]-v).max()) for k,v in lines.items()}
    assert max(errors.values()) < .000006
    # Read the published file back before generating the review.
    with TARGET.open('xb') as stream:
        stream.write(raw)
    nodes = mesh.read_tree(TARGET.read_bytes())[1]
    assert TARGET.read_bytes() == raw
    current = decode(nodes,resources)
    next_control = extract(TARGET)
    next_control['flight_placements'] = control['flight_placements']
    for a,b in zip(points,next_control['hardpoints'],strict=True):
        assert b == dict(a,source_submodel=a['source_submodel'].replace(before['salt'],salt))
    assert len(next_control['hardpoints']) == 63
    matrices = pose(nodes,True,False)
    poses = {'flight':matrices,'dock':pose(nodes,False,False),'open':pose(nodes,True,True)}
    flight = place(current,matrices)
    for name,tf in poses.items():
        expected = place(current,pose(old,name!='dock',name=='open'))
        actual = place(current,tf)
        for k,edges in actual.items():
            assert np.array_equal(edges,expected[k])
            if name=='open':
                travel = {'BayDoor01_lod1':-TRAVEL,'BayDoor02_lod1':TRAVEL}.get(k,0)
                assert np.allclose(edges-flight[k],[travel,0,0],atol=1.e-6)
            if name=='dock' and 'sidepanel2' not in k:
                assert np.allclose(edges,flight[k])
    compare(place(previous,matrices),flight,'comparison.png')
    report = dict(source=str(DONOR),source_sha256=sha(DONOR),path=str(TARGET),sha256=sha(TARGET),
                  blend_source=working['path'],blend_source_sha256=working['sha256'],
                  salt=salt,resources=resources,hardpoints=len(points),preserved_leaves=len(reference),
                  edges_by_part={k:len(v) for k,v in current.items()},vertex_error=errors,
                  previous_edges=sum(map(len,previous.values())),installed=False,**result)
    report['resource_names'] = {k:k.replace(before['salt'],salt) for k in before['resources']}
    assert set(report['resource_names'].values()) == set(resources)
    (OUT/'manifest.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    (OUT/'controls.json').write_text(json.dumps(next_control,indent=2),encoding='utf8')
    wire = dict(origins=ORIGINS,parts={k:v.tolist() for k,v in current.items()})
    (OUT/'wire.json').write_text(json.dumps(wire),encoding='utf8')
    print(sha(TARGET),result['edges'],report['edges_by_part'],result['counts'],max(errors.values()))


if __name__ == '__main__':
    main()
