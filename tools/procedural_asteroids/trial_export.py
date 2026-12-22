"""Offline opaque prototype 3DBs. Reproject both UV channels and retain the original HUD wire positions."""
from pathlib import Path
import csv
import hashlib
import json
import secrets
import struct
import numpy as np
from numpy.linalg import norm
from scipy.ndimage import map_coordinates

from trial_shapes import OUT,WORK,MODELS,VIEW,retail,REVISED,FIRST,FIELDS,SHARP,source_work
import field_shapes
import retail_plan as plan
import refine

DEST = OUT/'models'
STYLES = {
    'rock_60':'ROCK', 'minedout_60':'QUARRY', 'ice_60':'ICE', 'ice_block_60':'BLOCK',
    'icecrystal_80':'CRYSTAL', 'beryl_60':'BERYL', 'lava01_60':'FISSURE', 'lava02_60':'CALDERA'
}
if REVISED:
    STYLES.update(minedout_60='QUARRY_CUT',beryl_60='BERYL_SEAM')
if FIELDS:
    STYLES = {key:field_shapes.finish(key)[1] for key in MODELS}


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def read(path):
    return refine.decode(next(n.blob for n in plan.nodes(path) if n.name=='VMeshData'))


def materials():
    mats = {}
    maps = {}
    for family in ['rock','minedout','ice','berylium','lava','mineable','fragments','uranium','nomad','badlands','toxic']:
        for n in plan.nodes(plan.SOURCE/'SOLAR'/('ast_'+family+'.mat')):
            if n.name.lower().endswith('.tga') and n.children:
                maps[n.name.lower()] = n.children[0].blob
            labels = {c.name:c.blob.rstrip(b'\0').decode('ascii') for c in n.children
                      if c.name in ('Dt_name','Bt_name','Type')}
            if 'Dt_name' in labels:
                mats[plan.utf.crc(n.name)] = (n.name,labels)
    return mats,maps


def surface(key,xyz,f,mask,atlas=None):
    # Store geometric accessibility and exposed edges per vertex. A disk at
    # every face centre approximates its solid angle in the outward hemisphere.
    a,b,c = xyz[f].transpose(1,0,2)
    fn = np.cross(b-a,c-a)
    area = norm(fn,axis=1)*.5
    fn /= 2*area[:,None]
    vn = refine.normals(xyz,f)
    rays = (a+b+c)[None]/3-xyz[:,None]
    d = norm(rays,axis=2)
    rays /= np.maximum(1.e-6,d[:,:,None])
    towards = np.maximum(0,(rays*vn[:,None]).sum(2))
    away = np.maximum(0,(-rays*fn[None]).sum(2))
    occlusion = (towards*away*area/(np.pi*d*d+area)).sum(1)
    ao = np.clip(np.exp(-1.85*occlusion),.23,1)
    edge = np.zeros(len(xyz))
    np.maximum.at(edge,f,1-(fn[:,None]*vn[f]).sum(2))
    rgba = np.c_[ao,mask,np.clip(edge*2.15,0,1),np.ones(len(xyz))]
    # Use connected smooth fans, splitting only real creases. Weight normals
    # by corner angle, so long triangles on a wall cannot pull a neighbouring lip.
    normals = np.empty((len(f),3,3))
    crease = {'icecrystal_80':28,'ice_block_60':32,'beryl_60':36}.get(key,45)
    if REVISED:
        crease = {'minedout_60':34,'rock_60':36,'beryl_60':39}[key]
    if FIELDS:
        crease = {'QUARRY_CUT':34,'ROCK':36,'BERYL_SEAM':39,'CRYSTAL':28,'BLOCK':32,
                  'OBSIDIAN':29,'SHELL':56,'SHELL2':54,'URANIUM':35}.get(STYLES[key],45)
    if SHARP:
        crease = 8 if key.startswith('badlands_') else 14
    for i in range(len(xyz)):
        ff,cc = np.where(f==i)
        x = xyz[f[ff,(cc+1)%3]]-xyz[i]
        y = xyz[f[ff,(cc+2)%3]]-xyz[i]
        weight = np.arctan2(norm(np.cross(x,y),axis=1),(x*y).sum(1))
        n = fn[ff]
        linked = n@n.T > np.cos(np.radians(crease))
        smooth = linked @ (weight[:,None]*n)
        if (REVISED or FIELDS) and key.startswith('rock_'):
            # Bias the lit normal towards large fracture planes.
            smooth = linked @ ((weight*np.sqrt(area[ff]))[:,None]*n)
        normals[ff,cc] = smooth/norm(smooth,axis=1)[:,None]
    if SHARP:
        a,b = atlas[:,1,:2]-atlas[:,0,:2],atlas[:,2,:2]-atlas[:,0,:2]
        ratio = abs(a[:,0]*b[:,1]-a[:,1]*b[:,0])/(area*2)*np.ptp(xyz,axis=0).max()**2
        assert ratio.min()>0 and area.min()>1.e-7
        assert field_shapes.finish(key)[0]==0
        corners = np.concatenate([xyz[f],normals,atlas,np.ones_like(rgba[f])],axis=2).reshape(-1,14)
        return corners,dict(min_area_m2=float(area.min()),min_uv_projection=float(ratio.min()),
                            dark_vertices=0,marked_vertices=0,crease_degrees=crease)
    # Per-axis projections are shared on neighbouring triangles. Use the same
    # scale on the wall and floor. UV seams duplicate attributes, never faces.
    axis = np.argmax(abs(fn),axis=1)
    uv = np.empty((len(f),3,2))
    for k,axes in enumerate(((2,1),(0,2),(0,1))):
        uv[axis==k] = xyz[f[axis==k]][:,:,axes]
    span = 54.
    if FIELDS and atlas is None:
        span = np.clip(.92*np.ptp(xyz,axis=0).max(),1.4,115.)
    uv *= [1/span,-1/span]
    uv += [.38,.6]
    if atlas is not None:
        uv = atlas
    du,dv = uv[:,1]-uv[:,0],uv[:,2]-uv[:,0]
    ratio = abs(du[:,0]*dv[:,1]-du[:,1]*dv[:,0])*(span**2)/(area*2)
    assert ratio.min()>(.001 if atlas is not None else .575) and area.min()>1.e-7
    if FIELDS:
        finish,_ = field_shapes.finish(key)
        if finish:
            rgba[:,:2] = (224+rgba[:,:2]*31)/255
            rgba[:,2] = (220+finish)/255
        elif key.startswith('planet_frag'):
            from scipy.spatial import cKDTree
            old = read(retail(key))[2]
            closest = cKDTree(old[:,:3]).query(xyz)[1]
            rgba = old[closest,10:14]
        else:
            rgba[:] = 1
    corners = np.concatenate([xyz[f],normals,uv,uv*3.1,rgba[f]],axis=2).reshape(-1,14)
    return corners,dict(min_area_m2=round(float(area.min()),4),min_uv_projection=round(float(ratio.min()),4),
                        dark_vertices=int((ao<.8).sum()),marked_vertices=int((mask>.5).sum()))


def write(key,source,points,faces,corners,salt):
    # The native 0x252 layout supplies a D3DCOLOR stream in addition to the two
    # retail UV sets. Original HUD indices still address the untouched position prefix.
    h,desc,old,_ = read(source)
    if h[4]==0x112:
        old = np.c_[old,old[:,6:8]]
    prefix = old if h[4]==0x252 else np.c_[old,np.ones((len(old),4))]
    blob = refine.pack_mesh((*h[:4],0x252,h[-1]),desc,prefix,corners)
    hh,_,v,idx = refine.decode(blob)
    assert np.array_equal(prefix,v[:len(old)])
    header,roots = refine.read_tree(source.read_bytes())
    root = roots[0]
    get = refine.child
    library = get(root,'VMeshLibrary')
    assert len(library.children)==1
    model = library.children[0]
    old_name = model.name
    model.name = f'ast_{key}_{salt}.vms'
    crc = plan.utf.crc(model.name)
    get(model,'VMeshData').blob = blob
    ref = get(get(root,'VMeshPart'),'VMeshRef')
    wire = get(get(root,'VMeshWire'),'VWireData')
    assert struct.unpack_from('<I',wire.blob,4)[0]==struct.unpack_from('<I',ref.blob,4)[0]==plan.utf.crc(old_name)
    wire.blob = wire.blob[:4]+struct.pack('<I',crc)+wire.blob[8:]
    b = bytearray(ref.blob)
    struct.pack_into('<I6H',b,4,crc,0,len(v),0,idx.size,0,1)
    lo,hi = v[:,:3].min(0),v[:,:3].max(0)
    center = (lo+hi)*.5
    radius = norm(v[:,:3]-center,axis=1).max()
    struct.pack_into('<10f',b,20,hi[0],lo[0],hi[1],lo[1],hi[2],lo[2],*center,radius)
    ref.blob = bytes(b)
    lod_map = []
    current = plan.CURRENT/plan.MODELS/source.name
    if FIELDS and any(n.name=='MultiLevel' for n in plan.nodes(current)):
        # Preserve the installed Switch2 ranges and far meshes, including
        # their material bindings. Only Level0 and wire come from this export.
        header,roots = refine.read_tree(current.read_bytes())
        root = roots[0]
        lib = get(root,'VMeshLibrary')
        levels = get(root,'MultiLevel')
        refs = [get(get(get(levels,'Level'+str(i)),'VMeshPart'),'VMeshRef') for i in range(len(lib.children))]
        for i,(part,level) in enumerate(zip(lib.children,refs)):
            assert plan.utf.crc(part.name)==struct.unpack_from('<I',level.blob,4)[0]
            name = model.name if not i else f'ast_{key}_lod{i}_{salt}.vms'
            lod_map.append([part.name,name])
            part.name = name
            if i==0:
                get(part,'VMeshData').blob = blob
                level.blob = ref.blob
            else:
                level.blob = level.blob[:4]+struct.pack('<I',plan.utf.crc(name))+level.blob[8:]
        get(get(root,'VMeshWire'),'VWireData').blob = wire.blob
    file = DEST/source.name
    file.write_bytes(refine.write_tree(header,roots))
    check, out_desc, vertex, triangles = read(file)
    assert out_desc==desc and check==hh and np.array_equal(vertex,v) and np.array_equal(triangles,idx)
    assert next(n.blob for n in plan.nodes(file) if n.name=='VWireData')==wire.blob
    result = plan.mesh(file)
    assert len(result[1])==len(faces) and result[2]['open_edges']==0 and result[2]['repeated']==0
    assert refine.topology(*result[:2])==2
    assert np.allclose(points[faces],v[idx,:3],atol=2e-5)
    return file,model.name,old_name,result,lod_map


def build(key,salt,mats,maps):
    source = retail(key)
    master = plan.mesh(source)
    base = master[0]
    basework = source_work(key)
    low = np.load(basework/(key+'_low.npz'))
    original = low['points']
    faces = low['faces']
    atlas = None
    if SHARP:
        mask,atlas = np.zeros(len(original)),low['uv']
    elif 'uv' in low:
        mask,atlas = low['mask'],low['uv']
    else:
        data = np.load(basework/(key+'.npz'))
        samples = original@VIEW if FIELDS and key in field_shapes.MODELS else original
        mask = map_coordinates(data['mask'],((samples-data['origin'])/data['step']).T,order=1)
    points = original if SHARP else original@VIEW
    # Preserve the three actual retail bounds, including the offset of the pivot.
    points = (points-points.min(0))/np.ptp(points,axis=0)*np.ptp(base,axis=0)+base.min(0)
    points = points.astype('f').astype(float)
    assert refine.topology(points,faces)==2
    corners,checks = surface(key,points,faces,mask,atlas)
    file,vms,old_vms,result,lod_map = write(key,source,points,faces,corners,salt)
    h,desc,v,f = read(file)
    mat,info = mats[desc[0]]
    diffuse = info['Dt_name'].lower()
    detail = info.get('Bt_name','').lower()
    texture = diffuse+'.dds'
    (WORK/texture).write_bytes(maps[diffuse])
    # Blender coordinates are Z-up. The view along -Y is the concept camera.
    to_blender = VIEW[[0,2,1]].copy()
    to_blender[1] *= -1
    uv = v[f.ravel(),6:10].copy()
    uv[:,[1,3]] = 1-uv[:,[1,3]]
    np.savez(WORK/(key+'_native.npz'),points=points@to_blender.T,faces=faces,uv0=uv[:,:2],
             uv1=uv[:,2:],color=v[f.ravel(),10:14],normals=v[f.ravel(),3:6]@to_blender.T)
    name = source.stem
    current = plan.CURRENT/plan.MODELS/source.name
    assert sha(current.with_suffix('.sur'))==sha(source.with_suffix('.sur'))
    iou = plan.silhouette(master,result)
    meta = dict(key=key,name=name,art=MODELS[key][0],style=STYLES[key],old_vms=old_vms,vms=vms,
                source_sha256=sha(source),sha256=sha(file),sur_sha256=sha(source.with_suffix('.sur')),
                mat=mat,texture=texture,detail=detail,retail=len(master[1]),current=plan.mesh(current)[2]['tri'],
                triangles=len(f),vertices=len(v),size=result[2]['dimensions'],iou=iou,**checks)
    if FIELDS:
        meta.update(lod_map=lod_map,finish=field_shapes.finish(key)[0],current_sha256=sha(current))
    print(key,len(f),len(v),'marked',checks['marked_vertices'],'overlap',min(iou),flush=True)
    return meta


def audit(rows):
    # Resolve each real slot with the current installation as the baseline.
    fields,_,_ = plan.fields()
    models = {r['name']:r for r in rows}
    native = {}
    for field in fields:
        for name in field['slots']:
            if name not in native:
                native[name] = plan.mesh(plan.CURRENT/plan.MODELS/(name+'.3db'))[2]
    audit_rows = []
    for field in fields:
        before = count = vertices = worst = updates = 0
        for name in field['slots']:
            old = native[name]
            before += old['tri']
            if name in models:
                updates += 1
                item = models[name]
                count += item['triangles']
                vertices += item['vertices']
                worst += max(old['tri'],item['triangles'])
            else:
                count += old['tri']
                vertices += old['v']
                worst += old['tri']
        assert 3*worst<=plan.INDEX_CAP and vertices<=plan.VERTEX_CAP
        audit_rows.append(dict(source=field['set'],file=field['file'],updated_slots=updates,
                               installed=before,trial=count,indices=count*3,vertices=vertices,
                               worst_partial=worst,spare_tri=plan.INDEX_CAP//3-count))
    plan.write_csv(OUT/'cubes.csv',audit_rows)
    touched = [r for r in audit_rows if r['updated_slots']]
    print('Fields',len(audit_rows),'updated',len(touched), 'peak',max(r['trial'] for r in touched),
          'vertices',max(r['vertices'] for r in touched),'all',max(r['trial'] for r in audit_rows))
    return audit_rows


def main():
    DEST.mkdir(parents=True,exist_ok=True)
    salt = secrets.token_hex(5)
    mats,maps = materials()
    rows = [build(k,salt,mats,maps) for k in MODELS]
    assert len(set(plan.utf.crc(r['vms']) for r in rows))==len(rows)
    if REVISED:
        prior = json.loads((FIRST/'manifest.json').read_text(encoding='utf-8'))['models']
        retained = [r for r in prior if r['key'] not in MODELS]
        for r in retained:
            assert sha(FIRST/'models'/(r['name']+'.3db'))==r['sha256']
        audit(rows+retained)
    else:
        audit(rows)
    (WORK/'editor.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
    (OUT/'manifest.json').write_text(json.dumps(dict(salt=salt,models=rows),indent=2),encoding='utf-8')


if __name__=='__main__':
    main()
