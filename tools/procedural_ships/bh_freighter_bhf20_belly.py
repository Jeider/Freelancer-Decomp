"""Continuous keel charts on the verified BHF20 05 loft. Keep CMP/01 available for HP edits."""
import json
import sys
import numpy as np

from bh_freighter_bhf20_cmp import (
    STUDY, OUT as PREVIOUS, REVIEW, ANIMATED, MAT, NAME, read, sha, extract, decode,
    mesh, groups_by_part, export, verify, intersections,
)

OUT = PREVIOUS.with_name('bhf20_cmp_02')
LI = 'liberty1_256'
BH = 'elite_256LB'
DRIVE = 'freighter1'


def remap(data):
    # The indices refer to the first triangle of each quad in the pinned 05 scene.
    # Preserve the artist's original edges, including the triangulation on each bend.
    objects = {o['label']:o['triangles'] for o in data['objects'] if o['owner']=='Root'}
    stats = {}

    def band(label,quads,material,origin,along,across,center=0.,slope=0.):
        triangles = objects[label]
        faces = [triangles[j] for i in quads for j in (i,i+1)]
        rows = {}
        for _,tri in faces:
            for x,y,z,*_ in tri:
                rows.setdefault(z,set()).add((x,y))
        # Use the actual section slope for the green chamfers. Integrate length
        # normal to the section so a change of width does not stretch the UV.
        assert len(rows)==len(quads)+1 and all(len(row)==2 for row in rows.values()),label
        scale = np.hypot(1.,slope)
        path = np.array([[np.mean([(y-slope*x)/scale for x,y in rows[z]]),z] for z in sorted(rows)])
        length = np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
        distance = dict(zip(path[:,1],length))
        stats.setdefault(label,[]).append(dict(faces=quads,material=material,length=length[-1]))
        uv = {}
        for face in faces:
            face[0] = material
            for v in face[1]:
                width = (v[0]+slope*v[1])/scale-center
                uv[tuple(v[:3])] = origin+distance[v[2]]*np.array(along)+width*np.array(across)
        if label.endswith('swept shoulder'):
            # The last cross-section twists upwards. Hinge the two tip triangles
            # around their common edges, keeping the previous row fixed.
            locked = {p for p in uv if p[2]<path[-1,1]}
            for _,tri in reversed(faces[-2:]):
                points = [tuple(v[:3]) for v in tri]
                a,b = [p for p in points if p in locked]
                c, = [p for p in points if p not in locked]
                edge = np.subtract(b,a)
                arm = np.subtract(c,a)
                tangent = (uv[b]-uv[a])/np.dot(edge,edge)
                normal = np.array([-tangent[1],tangent[0]])
                sign = np.sign(normal @ (uv[c]-uv[a]))
                uv[c] = uv[a]+tangent*(arm @ edge)+sign*normal*np.linalg.norm(np.cross(edge,arm))
                locked.add(c)
        for _,tri in faces:
            for v in tri:
                coord = uv[tuple(v[:3])]
                assert coord.min()>0 and coord.max()<1024,(label,coord)
                v[6:] = (coord/1024).tolist()

    # Fore plate, a single bank of vents, then the tapered LI housing. The latter
    # crosses four bends and ends under the central exchanger between the engines.
    cargo = 'Cargo body'
    band(cargo,[4,66],LI,[468,703],[0,-110],[110,0])
    band(cargo,[128],DRIVE+'D',[446,810],[0,122],[122,0])
    band(cargo,[190,252,322,350],DRIVE,[749,534],[-130,0],[0,130])
    # Join the fairing to the centre intake. The two overlap just forward of the hold.
    band('Continuous dorsal fairing',[10,38,66,94,122,150,210,254,282,314,346],
         LI,[420,127],[0,136],[136,0])
    band('Centre intake',[8,22,54,72],LI,[61,674],[132,0],[0,132])
    band('Centre intake',[88,104],LI,[54,365],[131,0],[0,131])
    band('Ventral keel',[8,24],DRIVE+'B',[321,535],[138,0],[0,138])
    band('Ventral keel',[40],LI,[337,8],[0,128],[128,0])
    band('Ventral keel',[56,72],BH,[76,664],[129,0],[0,129])

    for side,s in [('port',-1),('starboard',1)]:
        faces = [4,66,128,190,252,322,350]
        band(cargo,[i-2*s for i in faces],BH,[26,566],[132,0],[0,s*132],slope=s)
        # The longitudinal panel lines follow the shoulder's sweep in plan view.
        band(side+' swept shoulder',[10,26,42,58,74],BH,[114,490],[109.44,31.92],
             [-s*31.92,s*109.44],s*3.1)
        band(side+' swept shoulder',[12,28,44,60,76],LI,[26,621],[120,0],[0,s*120],s*1.92)
        start = 6 if s==-1 else 4
        band(side+' chine duct',[start+i for i in (0,16,32,84,108)],
             LI,[67,898],[124,0],[0,s*124],s*4.27)
        band(side+' drive pylon',[8,24,40,56],LI,[30,655],[118,0],[0,s*118],s*2.83)
        band(side+' ventral fin',[6,18,28,58,70],LI,[37,724],[132,0],[0,s*132],s*3.28)
    return stats


def prepare():
    source = STUDY/'geometry.json'
    assert sha(source)==read(PREVIOUS/'manifest.json')['geometry_sha256']
    data = read(source)
    bands = remap(data)
    other = read(source)
    changes = []
    ratios = []
    for before,after in zip(other['objects'],data['objects']):
        count = 0
        for a,b in zip(before['triangles'],after['triangles']):
            if a==b:
                continue
            assert after['owner']=='Root'
            tri = np.array(b[1])
            assert np.array_equal(tri[:,:6],np.array(a[1])[:,:6])
            d = tri[1:]-tri[0]
            scale = np.linalg.svd(np.linalg.solve(d[:,6:]*1024,d[:,:3]),compute_uv=False)
            ratios.append(scale[0]/scale[1])
            count += 1
        if count:
            changes.append((after['label'],count))
    assert len(ratios)==sum(2*len(b['faces']) for rows in bands.values() for b in rows)
    print(changes,len(ratios),max(ratios))
    assert max(ratios)<1.02
    (OUT/'geometry.json').write_text(json.dumps(data)+'\n',encoding='utf8')
    result = dict(bands=bands,changed_triangles=len(ratios),max_aspect_error=max(ratios)-1,
                  original=sha(source),revised=sha(OUT/'geometry.json'))
    (OUT/'uv_check.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')


def align_thrusters(points,parts):
    pair = {node.name:(owner,mesh.child(node,'Position')) for owner,kind,node,_ in points
            if node.name in ('HpThruster01','HpThruster02')}
    original = [np.frombuffer(node.blob,'<f4') for owner,node in pair.values()]
    assert len(original)==2
    _,y,z = np.mean(original,axis=0)
    positions = {}
    for name,side,engine in [('HpThruster01',1,'starboard_engine_lod1'),
                             ('HpThruster02',-1,'port_engine_lod1')]:
        owner,node = pair[name]
        assert owner==engine
        low,high = intersections([dict(groups=parts[owner])],0,np.array([y,z]))
        x = high if side>0 else low
        assert abs(x-side*1.38)<1.e-6
        target = np.array([x,y,z],'<f4')
        assert np.linalg.norm(target-np.frombuffer(node.blob,'<f4'))<.015
        node.blob = target.tobytes()
        positions[name] = target.tolist()
    assert np.array_equal(positions['HpThruster01'],np.multiply([-1,1,1],positions['HpThruster02']))
    return positions


def build(directory,align):
    source = OUT if align else PREVIOUS
    review = source/REVIEW.name
    manifest = read(source/'manifest.json')
    assert sha(MAT)==manifest['mat_sha256']
    assert sha(STUDY/(NAME+'.blend'))==manifest['blend_sha256']
    assert sha(OUT/'geometry.json')==read(OUT/'views.json')['geometry_sha256']
    original = read(source/'authoring_controls.json')
    manual = extract(review)
    assert manual['components']==original['components']
    assert manual['control_trees']==original['control_trees']
    header,nodes = mesh.read_tree(review.read_bytes())
    library = mesh.child(nodes[0],'VMeshLibrary')
    previous_geometry = (OUT if align else STUDY)/'geometry.json'
    assert sha(previous_geometry)==manifest['geometry_sha256']
    for owner,groups in groups_by_part(read(previous_geometry)).items():
        name = manifest['exports'][0]['resources'][owner]['mesh']
        assert mesh.child(mesh.child(library,name),'VMeshData').blob==mesh.pack(groups)[0]

    # Keep the entire HP subtree, including the owner's local coordinate system.
    points = [(h['owner'],h['kind'],decode(h['tree']),'manual') for h in manual['hardpoints']]
    data = read(OUT/'geometry.json')
    motion = read(PREVIOUS/'motion.json')
    parts = groups_by_part(data)
    if align:
        assert sha(REVIEW)==manifest['hp_source']['sha256']
        manifest['thrusters'] = align_thrusters(points,parts)
        print(manifest['thrusters'])
    origins = {k:np.array(p['origin']) for k,p in data['parts'].items()}
    records = []
    for old in (REVIEW,ANIMATED):
        path = directory/old.name
        record = export(path,header,parts,origins,points,motion,old==ANIMATED)
        checked = verify(path,record,parts,points,motion)
        if old==REVIEW:
            (directory/'authoring_controls.json').write_text(json.dumps(checked,indent=2)+'\n',encoding='utf8')
        records.append(record)
    assert sha(review)==manual['source']['sha256']
    assert len({r['salt'] for r in manifest['exports']+records})==4
    manifest.pop('placement',None)
    stage = 'BHF20 CMP/03 paired thrusters' if align else 'BHF20 CMP/02 underside UV'
    manifest.update(stage=stage,hp_source=manual['source'],hp_authority=str(directory/REVIEW.name),
                    exports=records,geometry=str(OUT/'geometry.json'),geometry_sha256=sha(OUT/'geometry.json'))
    (directory/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf8')
    print('Read',len(points),'HP from',manual['source'])


if __name__=='__main__':
    align = 'thrusters' in sys.argv
    directory = OUT.with_name('bhf20_cmp_03') if align else OUT
    directory.mkdir(exist_ok=True)
    if (directory/REVIEW.name).exists() or (directory/ANIMATED.name).exists():
        raise FileExistsError('Keep previous CMPs intact. Use a new directory.')
    if 'export' in sys.argv or align:
        build(directory,align)
    else:
        prepare()
