"""Offline correction for EngBase's Root/Part* compound enumeration."""
import copy
import secrets
import json
import numpy as np
import bw_freighter_final as d
import bw_freighter_final_build as build
from rh_pir_elite_build import salt_tree
import full_ship_audit as audit

OUT=d.OUT/'lod_revision'


def main():
    OUT.mkdir(exist_ok=True)
    source=d.GAME/'DATA/ships/border_world/bw_pir_freighter/bw_pir_freighter.cmp'
    header,nodes=d.tree(source)
    before=copy.deepcopy(nodes)
    renamed=build.native_parts(nodes)
    assert len(renamed)==3,renamed
    salt=secrets.token_hex(6);mapping=salt_tree(nodes,salt)
    path=OUT/'bw_pir_freighter_native_fixed.cmp'
    path.write_bytes(d.f.mesh.write_tree(header,nodes))
    _,nodes=d.tree(path)
    for lv in range(3):
        a=build.world(before,lv);b=build.world(nodes,lv)
        for owner in a:
            assert [(g['material'],g['corners'].tobytes()) for g in a[owner]]==[(g['material'],g['corners'].tobytes()) for g in b[owner]]
    a=d.hardpoints(before);b=d.hardpoints(nodes)
    assert a.keys()==b.keys()
    for key in a:
        assert a[key]['owner']==b[key]['owner'] and a[key]['kind']==b[key]['kind']
        assert np.array_equal(a[key]['position'],b[key]['position'])
        assert np.array_equal(a[key]['orientation'],b[key]['orientation'])
        assert a[key]['leaves']==b[key]['leaves']
    def control(ns):
        return {p:n.blob for p,n in d.f.mesh.walk(ns) if '/Cmpnd/Cons/' in p or '/Animation/' in p}
    assert control(before)==control(nodes)
    expected=set(d.f.component_map(nodes).values())
    native={d.f.mesh.string(d.f.mesh.child(e,'Object name').blob) for e in d.f.mesh.child(nodes[0],'Cmpnd').children if e.name=='Root' or e.name.lower().startswith('part')}
    assert native==expected
    joints=audit.constructs({p.lower():n.blob for p,n in d.f.mesh.walk(nodes)})
    assert all(j['name'] in native and j['parent'] in native for j in joints)
    report=dict(source=str(source),source_sha256=d.f.digest(source),sha256=d.f.digest(path),
        renamed=renamed,salt=salt,resources=mapping,geometry_all_lods_exact=True,
        hardpoints=59,native_parts=len(native),native_joints=len(joints),controls_exact=True,
        installed=False,engine_rule='src/EngBase/EngBase.cpp ParseCmpndChildren; G_NamePartStar=Part*')
    (OUT/'native_fix.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print('FIXED',renamed,'PARTS',len(native),'JOINTS',len(joints))


if __name__=='__main__':main()
