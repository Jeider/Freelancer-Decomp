"""Offline paint comparison against the untouched DX06 release 03."""
import json
from pathlib import Path
import struct
import uuid
import li_elite as mesh
from li_pir_elite_release import WORK,REVIEW,MAT,ENV,SHIP,read,sha,crc,audit

FIT=WORK.parent/'pir_fit_01'
PIR=MAT.with_name('li_pir_playerships.mat')
SAMPLE=FIT/'li_pir_elite_pir_review_open.cmp'


def remap(nodes,old_salt,salt,materials):
    # Only the references and material IDs change. Preserve the native vertex,
    # index, hardpoint and wire buffers of the approved flight-pose CMP.
    root=nodes[0]
    resources={}
    for entry in mesh.child(root,'Cmpnd').children:
        if entry.name=='Cons':
            continue
        ref=mesh.child(entry,'File name')
        old=mesh.string(ref.blob)
        new=old.replace(old_salt,salt)
        assert old!=new
        mesh.child(root,old).name=new
        ref.blob=new.encode()+b'\0'
        resources[old]=new
    for part in mesh.child(root,'VMeshLibrary').children:
        old=part.name
        part.name=old.replace(old_salt,salt)
        assert old!=part.name
        resources[old]=part.name
        leaf=mesh.child(part,'VMeshData')
        buf=bytearray(leaf.blob)
        for i in range(struct.unpack_from('<H',buf,8)[0]):
            offset=16+12*i
            mat=struct.unpack_from('<I',buf,offset)[0]
            struct.pack_into('<I',buf,offset,materials[mat])
        leaf.blob=bytes(buf)
    refs={crc(a):crc(b) for a,b in resources.items()}
    assert len(set(refs.values()))==len(resources)
    for path,node in mesh.walk(nodes):
        if path.endswith(('/VMeshRef','/VWireData')):
            buf=bytearray(node.blob)
            index=struct.unpack_from('<I',buf,4)[0]
            struct.pack_into('<I',buf,4,refs[index])
            node.blob=bytes(buf)
    return {a:dict(name=b,crc=crc(b)) for a,b in resources.items()}


def build():
    source=read(WORK/'manifest.json')
    scene=read(WORK/'blender.json')
    assert scene['scene']==sha(WORK/'li_pir_elite.blend')
    assert source['levels']==scene['levels']==sha(WORK/'levels.json')
    assert source['animated']['sha256']==sha(SHIP)
    assert source['review']['sha256']==sha(REVIEW)
    assert not SAMPLE.exists() and not (FIT/'fit.json').exists()
    (FIT/'maps').mkdir(parents=True,exist_ok=True)
    table=audit.material_table([PIR,ENV])
    materials={}
    images={}
    for name in read(WORK/'levels.json')['materials']:
        target=name if name in ('weaponplate2','engine_grill01') else 'pir_'+name
        m=table[crc(target)]
        assert m['name']==target
        path=''
        if m['texture']:
            path='maps/'+Path(m['texture']).stem+'.png'
            if path not in images:
                m['image'].save(FIT/path)
                images[path]=sha(FIT/path)
        materials[name]=dict(name=target,texture=m['texture'],image=path,
                             colour=m['colour'].tolist(),kind=m['kind'])
    _,tree=mesh.read_tree(PIR.read_bytes())
    emission=next(mesh.string(n.blob) for path,n in mesh.walk(tree)
                  if path.endswith('/pir_freighter1W/Et_name'))
    texture_names={path.split('/')[-2].lower() for file in (PIR,ENV)
                   for path,n in mesh.walk(mesh.read_tree(file.read_bytes())[1])
                   if path.lower().endswith('/mips')}
    old=source['review']['salt']
    salt=uuid.uuid4().hex[:12]
    header,nodes=mesh.read_tree(REVIEW.read_bytes())
    ids={crc(k):crc(m['name']) for k,m in materials.items()}
    resources=remap(nodes,old,salt,ids)
    SAMPLE.write_bytes(mesh.write_tree(header,nodes))
    _,check=mesh.read_tree(SAMPLE.read_bytes())
    remap(check,salt,old,{v:k for k,v in ids.items()})
    _,original=mesh.read_tree(REVIEW.read_bytes())
    assert [(p,n.blob) for p,n in mesh.walk(check)]==[(p,n.blob) for p,n in mesh.walk(original)]
    report=dict(scene=scene['scene'],levels=scene['levels'],review=sha(REVIEW),pirate=sha(PIR),
                liberty=sha(MAT),environment=sha(ENV),materials=materials,images=images,
                emission=dict(name=emission,resolved=emission.lower() in texture_names),
                sample=sha(SAMPLE),salt=salt,resources=resources,roundtrip=True)
    (FIT/'fit.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
    print(len(materials),len(images),len(resources),report['pirate'],report['emission'])


if __name__=='__main__':
    build()
