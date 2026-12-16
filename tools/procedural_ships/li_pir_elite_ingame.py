"""DX06 first in-game review. Use non-emissive exterior trim throughout."""
from pathlib import Path
import hashlib
import io
from PIL import Image
import li_elite as mesh
import li_pir_elite_cmp as cmp
import li_pir_elite_verify as verify
import li_pir_elite_native as native
from li_pir_elite_release import DAMAGE, TAIL, ENGINES, NAME, cap_path, sha, read, extract, crc, audit
from li_pir_elite_uv import OUT as UV, REVIEW, HULL, write
from li_pir_elite_uv_export import groups, check_skin
from li_pir_elite_publish_04 import OUT as RELEASE, SOURCE, MAT, DATA, FOLDER

OUT = UV.parent/'ingame_01'
ASSETS = OUT/'assets'
SHIP = DATA/FOLDER/(NAME+'.cmp')
MODEL = ASSETS/SHIP.name
OLD = 'pir_freighter1W'
PLAIN = 'pir_freighter1'


def verify_materials():
    table = audit.material_table([MAT])
    lit,plain = (table[crc(k)] for k in (OLD,PLAIN))
    assert lit['kind']=='DcDtEt' and plain['kind']=='DcDt'
    assert lit['texture']==plain['texture']=='pir_freighter1.tga'
    assert lit['image'].tobytes()==plain['image'].tobytes()
    # Inspect the exact emissive source. The Liberty MAT supplies the same
    # window mask unprefixed as the pirated library supplies with pir_.
    lib = mesh.read_tree(MAT.read_bytes())[1][0]
    entry = mesh.child(mesh.child(lib,'material library'),OLD)
    key = mesh.child(entry,'Et_name').blob.rstrip(b'\0').decode('ascii')
    retail = mesh.read_tree((MAT.parent/'li_playerships.mat').read_bytes())[1][0]
    def mask(root,name):
        layer = mesh.child(root,'texture library')
        item = next(n for n in layer.children if n.name.lower()==name.lower())
        return mesh.child(item,'MIPS').blob
    pixels = mask(retail,key)
    assert pixels==mask(lib,'pir_'+key)
    Image.open(io.BytesIO(pixels)).convert('RGB').save(OUT/'diagnostic_et.png')
    return table,dict(old=OLD,material=PLAIN,diffuse=plain['texture'],emission=key,
                      emission_hash=hashlib.sha256(pixels).hexdigest(),
                      old_colour=lit['colour'].tolist(),colour=plain['colour'].tolist())


def trim(levels):
    counts=[]
    for level in levels:
        count=0
        for obj in level:
            for face in obj['faces']:
                if face[0]==OLD:
                    face[0]=PLAIN
                    count+=1
        counts.append(count)
    return counts


def validate(model,report,files):
    data = read(OUT/'levels.json')
    assert sha(OUT/'levels.json')==report['levels']
    points = read(RELEASE/'installed_controls.json')['hardpoints']
    live = verify.read_model(model,report['animated'],data['ship'],data['lines'],points=points)
    review = verify.read_model(REVIEW,report['review'],read(UV/'levels.json')['ship'],data['lines'],points=points)
    scripts=verify.motion(live,review)
    previous = read(RELEASE/'installed_controls.json')
    current = extract(model)
    for h in current['hardpoints']:
        source=next(old for old in points if old['name']==h['name'])
        assert h['kind']==source['kind'] and source['tree']==h['tree'] and h['owner']==source['owner']
    for ctrl in previous['control_trees']:
        new=next(t for t in current['control_trees'] if t['name']==ctrl['name'])
        if ctrl['name']=='Cmpnd':
            assert next(n for n in new['children'] if n['name']=='Cons')==next(n for n in ctrl['children'] if n['name']=='Cons')
        else:
            assert new==ctrl
    for part in DAMAGE:
        file = files[cap_path(part).name]
        verify.read_model(file,report['caps'][part],data['caps'][part],part=part)
    used={m for lods in (data['ship'],*data['caps'].values()) for level in lods for obj in level for m,t in obj['faces']}
    assert OLD not in used and PLAIN in used
    table = audit.material_table([MAT])
    assert not any('Et' in table[crc(m)]['kind'] for m in used)
    seams=[]
    for i,objects in enumerate(data['ship']):
        caps={p:levels[i] for p,levels in data['caps'].items()}
        seams.append(verify.check_damage(objects,caps,i))
        for p in DAMAGE:
            check_skin(objects,caps[p],p)
    return dict(cmp=sha(model),hp=len(points),wire=report['wire'],levels=report['levels'],
                scripts=scripts,seams=seams,states=96,materials=sorted(used),
                native=native.check(model,True,OUT))


def export():
    assert not MODEL.exists() and not (OUT/'installation.json').exists()
    ASSETS.mkdir(exist_ok=True,parents=True)
    release=read(RELEASE/'manifest.json')
    assert sha(SHIP)==release['animated']['sha256']
    assert sha(MAT)==release['source'][str(MAT)]
    assert sha(REVIEW)==release['review']['sha256']
    assert sha(RELEASE/'li_pir_elite_04.blend')==read(RELEASE/'blender.json')['scene']
    assert sha(UV/'levels.json')==release['levels']
    files={}
    for name,value in release['assets'].items():
        assert sha(DATA/FOLDER/name)==sha(SOURCE/name)==value
        files[name]=DATA/FOLDER/name
    controls=extract(SHIP)
    assert controls==read(RELEASE/'installed_controls.json')
    table,material=verify_materials()
    data=read(UV/'levels.json')
    counts={'ship':trim(data['ship'])}
    for part,levels in data['caps'].items():
        counts[part]=trim(levels)
    affected=[p for p in DAMAGE if sum(counts[p])]
    assert affected==[TAIL,ENGINES[1]] and counts['ship']==[384,88,48]
    props=data['materials']
    props[PLAIN]=props.pop(OLD)
    for key,info in props.items():
        m=table[crc(key)]
        assert m['texture']==info['texture']
        info['colour']=m['colour'].tolist()
    write(OUT/'levels.json',data,None)
    header,_=mesh.read_tree(SHIP.read_bytes())
    hp=controls['hardpoints']
    animated=cmp.export(header,MODEL,groups(data['ship']),hp,data['lines'],True,HULL)
    outputs={MODEL.name:animated['sha256']}
    caps=release['caps'].copy()
    for part in affected:
        path=ASSETS/cap_path(part).name
        info=cmp.damage_model(header,part,groups(data['caps'][part]),path)
        info['sur_sha256']=caps[part]['sur_sha256']
        caps[part]=info
        outputs[path.name]=info['sha256']
        files[path.name]=path
    salts={animated['salt'],*[v['salt'] for v in caps.values()]}
    assert len(salts)==6 and release['animated']['salt'] not in salts
    assert all(release['caps'][p]['salt'] not in salts for p in affected)
    report=dict(name=NAME,source_cmp=sha(SHIP),source_blend=sha(RELEASE/'li_pir_elite_04.blend'),
                source_mat=sha(MAT),animated=animated,review=release['review'],assets=outputs,
                caps=caps,levels=sha(OUT/'levels.json'),ranges=release['ranges'],triangles=release['triangles'],
                wire=release['wire'],sur=release['sur'],counts=counts,material=material)
    write(OUT/'manifest.json',report)
    write(OUT/'controls.json',extract(MODEL))
    result=validate(MODEL,report,files)
    write(OUT/'verified.json',result)
    print(counts,outputs)


if __name__=='__main__':
    export()
