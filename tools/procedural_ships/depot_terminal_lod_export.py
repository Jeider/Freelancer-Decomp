"""Append LOD1–3 to the accepted CMP, preserving its near mesh and native rig."""
import copy
import json
import shutil
import struct
import uuid
from collections import defaultdict
from pathlib import Path
import numpy as np
import depot_terminal_dock_cmp as source
from depot_terminal_lod_reference import ROOT,read_levels,write

TOPIC=ROOT/'out/ship_design/depot_terminal'
BASE=TOPIC/'prototypes/dt16_cmp_02'
OUT=TOPIC/'prototypes/dt16_lod_01'
RANGES=[0,2000,4000,8000,100000]


def main():
    original=json.loads((BASE/'manifest.json').read_text('utf8'))
    src=Path(original['cmp']);assert source.sha(src)==original['cmp_sha256']
    header,nodes=source.mesh.read_tree(src.read_bytes());root=nodes[0]
    library=source.mesh.child(root,'VMeshLibrary');cmpnd=source.mesh.child(root,'Cmpnd')
    levels=json.loads((OUT/'lod_geometry.json').read_text('utf8'))
    mapping=copy.deepcopy(original['resource_mapping']);stats=[]
    for level,data in enumerate(levels,1):
        parts=defaultdict(lambda:defaultdict(list))
        for obj in data['objects']:
            for group in obj['groups']:parts[obj['owner']][group['material']].extend(group['corners'])
        rows=[]
        for name,resource in mapping.items():
            origin=np.array(resource['origin']);groups=[]
            for material,triangles in sorted(parts[name].items()):
                corners=np.array(triangles);corners[:,:,:3]-=origin
                p=corners[:,:,:3].astype('<f4')
                areas=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)
                assert (areas>1e-8).all(),(name,level,'collapsed float32 face')
                groups.append(dict(material=material,unused=0,corners=corners))
            multi=source.mesh.child(source.mesh.child(root,resource['file']),'MultiLevel')
            if groups:
                blob,vertices=source.mesh.pack(groups);triangles=sum(len(g['corners']) for g in groups)
                assert len(vertices)<16384 and triangles<4096
                vms=f'dt16_{name}_lod{level}.vms'
                library.children.append(source.folder(vms,source.mesh.Node('VMeshData',blob)))
                ref=source.reference(vms,blob,vertices)
            else:
                vertices=[];triangles=0
                ref=struct.pack('<II6H10f',60,0,*([0]*16))
            multi.children.append(source.folder(f'Level{level}',source.folder('VMeshPart',source.mesh.Node('VMeshRef',ref))))
            source.mesh.child(multi,'Switch2').blob=struct.pack('<5f',*RANGES)
            rows.append(dict(name=name,triangles=triangles,vertices=len(vertices),materials=len(groups)))
        stats.append(dict(level=level,triangles=sum(r['triangles'] for r in rows),parts=rows))
    # Private filenames/CRCs are new on every export; semantic names and shared MAT names are stable.
    salt=uuid.uuid4().hex[:12];renamed={};crcs={}
    for i,node in enumerate(library.children):
        old=node.name;new=f'dt16_lod_{i:02d}_{salt}.vms'
        renamed[old]=new;crcs[source.mesh.crc(old)]=source.mesh.crc(new);node.name=new
    for path,node in source.mesh.walk(nodes):
        if path.lower().endswith('/vmeshref'):
            raw=bytearray(node.blob);old=struct.unpack_from('<I',raw,4)[0]
            if old:struct.pack_into('<I',raw,4,crcs[old])
            node.blob=bytes(raw)
    for entry in cmpnd.children:
        if entry.name=='Cons':continue
        file=source.mesh.child(entry,'File name');old=source.mesh.string(file.blob)
        name=source.mesh.string(source.mesh.child(entry,'Object name').blob)
        new=f'dt16_{name}_{salt}.3db';source.mesh.child(root,old).name=new;file.blob=new.encode()+b'\0'
        renamed[old]=new;mapping[name]['file']=new;mapping[name]['mesh']=renamed[mapping[name]['mesh']]
    assets=OUT/'assets';assets.mkdir(exist_ok=True)
    target=assets/'depot_terminal.cmp';target.write_bytes(source.mesh.write_tree(header,nodes))
    old_levels,_=read_levels(src);new_levels,readback=read_levels(target)
    assert [(g['part'],g['material'],g['corners'].tobytes()) for g in old_levels[0]]==[
        (g['part'],g['material'],g['corners'].tobytes()) for g in new_levels[0]],'LOD0 changed'
    old_controls=source.controls.extract(src);new_controls=source.controls.extract(target)
    assert [(h['name'],h['values']) for h in old_controls['hardpoints']]==[(h['name'],h['values']) for h in new_controls['hardpoints']]
    _,old_nodes=source.mesh.read_tree(src.read_bytes())
    rig=lambda ns:{p:n.blob for p,n in source.mesh.walk(ns) if '/Cmpnd/Cons/' in p or '/Animation/' in p}
    assert rig(old_nodes)==rig(nodes),'Native motion changed'
    for lv in range(4):write(OUT/f'readback_lod{lv}.json',dict(groups=new_levels[lv]))
    sur=assets/'depot_terminal.sur';shutil.copyfile(BASE/'assets/depot_terminal.sur',sur)
    assert source.sha(sur)==original['sur']['sha256']
    write(OUT/'authoring_controls.json',new_controls)
    geometry=json.loads((BASE/'geometry.json').read_text('utf8'));write(OUT/'geometry.json',geometry)
    work=json.loads((OUT/'source_check.json').read_text('utf8'))
    result=dict(original,cmp=str(target),cmp_sha256=source.sha(target),salt=salt,
        resource_mapping=mapping,lods=4,lod_ranges=RANGES,lod_stats=stats,
        lod_triangles=[original['triangles']]+[s['triangles'] for s in stats],source=work,
        sur=dict(path=str(sur),sha256=source.sha(sur),unchanged=True),
        new_external_material='depot_terminal_lod',shared_mat_modified=False,
        lod0_exact=True,native_controls_exact=True,private_resource_renames=renamed,
        empty_lod3_parts=['port_bank','starboard_bank'],installed=False)
    write(OUT/'manifest.json',result)
    print(json.dumps(dict(lod_triangles=result['lod_triangles'],cmp_sha256=result['cmp_sha256'],salt=salt),indent=2))


if __name__=='__main__':main()
