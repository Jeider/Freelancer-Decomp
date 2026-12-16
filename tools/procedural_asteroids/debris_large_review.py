"""Check the series 03 studies and publish the local model / concept viewer."""
import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.spatial import ConvexHull

from debris_large import OUT, BUILD
from debris_studies import TOPIC, X, Y, Z, unit, sha, validate_sources, metrics
from debris_studies_check import contacts, hits, triangles

TITLES = {'D145':'Вал с двумя полуободами', 'D181':'Распоротая магистраль',
          'D176':'Барабаны на косой оси', 'D202':'Четверть купола'}
COMMON = ['scale','front','side','top']
VIEWS = ['study','distance','clay','reverse']+COMMON

# Control rays in the design coordinates. A ray crosses the whole assembly
# even when the probe is offset from the centre of a 200 m part.
t = np.radians(17)
pivot = np.array([np.sin(t),0,np.cos(t)])
TESTS = {
 'D145': [('bore',(0,0,0),X,False),('between hoops',(-20,0,-23),Y,False),
          ('lower rail',(-14,0,-36),Y,True),('axle',(-10,0,4),Y,True)],
 'D181': [('bore',(0,0,0),X,False),('above conduit',(14,0,14),unit(Y-.45*Z),False),
          ('seam',(24,0,-15),Y,True),('core',(-35,0,1),Z,True)],
 'D176': [('bore',(0,0,0),pivot,False),('centre',(0,0,0),Y,True),
          ('open cage',(-18,0,0),Y,False),('drum',(18,0,22),Y,True)],
 'D202': [('door',(18,0,4),Y,False),('crown',(4,32,41),X,True),
          ('shaft',(1,-20,-22),Z,True),('upper light',(-20,5,14),Y,False)]
}


def images(folder, views):
    result = {}
    for view in views:
        path = folder/(view+'.png')
        with Image.open(path) as frame:
            assert frame.size==(1200,1200)
            frame.verify()
        result[view] = path.as_uri()
    return result


def check(name,source):
    folder = OUT/name
    scene = json.loads((folder/'scene.json').read_text('utf8'))
    path = folder/(name+'.blend')
    assert scene['id']==name and scene['reopened'] and scene['sha256']==sha(path)
    assert scene['geometry_sha256']==sha(folder/'geometry.json')
    data = json.loads((folder/'geometry.json').read_text('utf8'))
    assert data['source']==source
    xyz = np.vstack([p['vertices'] for p in data['LOD0']])
    envelope = [200,100,100] if name in ('D145','D181') else [100,100,100]
    dims = np.ptp(xyz,axis=0)
    assert np.all(dims<=np.array(envelope)+1.e-5) and np.isclose(max(dims),max(envelope))
    assert np.allclose(xyz.min(0),-xyz.max(0))
    assert data['stats']['xyz']==dims.round(2).tolist()
    radius = np.linalg.norm(xyz,axis=1).max()
    # Check that every visual vertex is within the union of the draft hulls.
    errors = []
    for hull in data['collision']:
        planes = ConvexHull(hull['vertices']).equations
        errors.append((xyz@planes[:,:3].T+planes[:,3]).max(1))
    assert np.min(errors,axis=0).max()<1.e-4
    tests = {}
    for key in ('LOD0','LOD1','collision'):
        parts = data[key]
        mesh = np.vstack([triangles(part) for part in parts])
        assert len(mesh)==scene['triangles'][key]
        if key!='collision':
            assert not contacts(parts)
            assert metrics(parts)==data['stats']['near' if key=='LOD0' else 'far']
        tests[key] = {}
        for label,point,axis,want in TESTS[name]:
            q = (point-np.array(data['center']))*data['scale']
            ray = axis*(radius+np.linalg.norm(q)+10)
            traces = [bool(hits(q-ray*sign,ray*2*sign,mesh).any()) for sign in (-1,1)]
            assert traces==[want,want],(name,label,key,traces)
            tests[key][label] = traces
    stats = data['stats']
    stats['radius'] = round(float(radius),1)
    return dict(scene=scene,source=source,stats=stats,blend=str(path),probes=tests,
                collision_cells=len(data['collision']),visual_vertices=len(xyz),
                render_sha256={v:sha(folder/(v+'.png')) for v in VIEWS})


def main():
    models = json.loads((TOPIC/'inventory.json').read_text('utf8'))['models']
    source = validate_sources(models,1)
    report = {}
    rows = []
    for name in BUILD:
        result = check(name,source)
        report[name] = result
        path = Path(result['blend'])
        n = int(name[1:])
        tile = (n-145)%6
        first = n-tile
        sheet = TOPIC/'concepts/series_03'/f'D{first}-D{first+5}.png'
        assert sheet.is_file()
        pos = f'{tile%3*50}% {tile//3*100}%'
        rows.append(dict(name=name,title=TITLES[name],stats=result['stats'],mat=source['material'],
                         images=images(path.parent,VIEWS),art=sheet.as_uri(),pos=pos,
                         path=str(path),url=path.as_uri()))
        print(name,result['scene']['triangles'],result['stats']['xyz'],result['collision_cells'])
    rows[0]['reference'] = dict(name='Труба',title='dyn_debris_1',stats=dict(xyz=[106.4,106,220.7]),
                                images=images(OUT/'pipe',COMMON))
    template = Path(__file__).with_name('debris_studies_gallery.html').read_text('utf8')
    template = template.replace('пробная серия 01','D145 · D181 · D176 · D202')
    template = template.replace('ПРОБА 01','СЕРИЯ 03 &nbsp; / &nbsp; ПРОБА 02')
    template = template.replace('Максимальный габарит 50 м · поле камеры 67 м',
                                'Верхний ряд в одном масштабе · ширина кадра 252 м')
    template = template.replace('aspect-ratio:1.5;background-size','aspect-ratio:1;background-size')
    html = template.replace('__MODELS__',json.dumps(rows,ensure_ascii=False))
    (OUT/'validation.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    (OUT/'index.html').write_text(html,encoding='utf8')


if __name__=='__main__':
    main()
