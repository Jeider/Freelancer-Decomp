"""Compare the existing world wire with a depth-tested part mask on D3D9."""
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / 'out/targeting_hud/part_outline'
sys.path.insert(0, str(ROOT/'tools/nebula_control'))
sys.path.insert(0, str(ROOT/'tools/procedural_ships'))
from build_asf_hq import compiler_env
from style_audit import DATA, load, mesh, sections, transforms, decode


def ship():
    info = next(v for k,v in sections(DATA/'SHIPS/shiparch.ini')
                if v.get('nickname') == ['ku_battleship_m13_assault'])
    path = info['da_archetype'][0]
    groups, mats, stats = load(dict(model=path, materials=info['material_library']))
    _, nodes = mesh.read_tree((DATA/path).read_bytes())
    pose, warnings = transforms(nodes)
    assert not warnings
    part = next(p for p in pose if p.startswith('ku_port_engine01_lod1'))
    nodes = list(mesh.walk(nodes))
    wire = edges(nodes, pose, part)
    print(len(wire)//2, 'wire edges', stats['triangles'], 'ship triangles',flush=True)
    return pack(groups, mats, wire, {part})


def edges(nodes, pose, part):
    data = next(n.blob for p,n in nodes if p.lower().endswith('/'+part+'/vmeshwire/vwiredata'))
    _, crc, start, _, count, _ = struct.unpack_from('<II4H',data)
    name, library = next((p,n) for p,n in nodes if p.lower().endswith('/vmeshdata')
                         and mesh.crc(p.split('/')[-2]) == crc)
    indices = np.frombuffer(data,'<u2',count,16).astype(int)
    r,t = pose[part]
    return decode(library.blob)[0][start+indices,:3] @ r.T + t


def turret(elevation):
    info = next(v for k,v in sections(DATA/'EQUIPMENT/weapon_equip.ini')
                if v.get('nickname') == ['ku_double_turret01'])
    path = info['da_archetype'][0]
    groups, mats, stats = load(dict(model=path, materials=info['material_library']))
    _, nodes = mesh.read_tree((DATA/path).read_bytes())
    pose, warnings = transforms(nodes)
    assert not warnings and len(pose) == 2
    nodes = list(mesh.walk(nodes))
    rev = next(n.blob for p,n in nodes if p.lower().endswith('/cmpnd/cons/rev'))
    axis = np.frombuffer(rev,'<f4',5,188)
    angle = np.deg2rad(elevation)
    assert np.allclose(axis[:3],[1,0,0]) and axis[3] <= angle <= axis[4]
    c, s = np.cos(angle), np.sin(angle)
    rotation = np.array([[1,0,0],[0,c,-s],[0,s,c]])
    barrel = next(p for p in pose if p.startswith('barrel'))
    r, pivot = pose[barrel]
    pose[barrel] = rotation @ r, pivot
    # Neighbouring gun, same archetype. Only the first instance owns the selection.
    neighbour = []
    for group in groups:
        v = group['corners']
        other = v.copy()
        other[...,:3] += [15,0,-1]
        neighbour.append(dict(group, corners=other, part='other'))
        if group['part'].lower() == barrel:
            v[...,:3] = (v[...,:3]-pivot) @ rotation.T + pivot
            v[...,3:6] = v[...,3:6] @ rotation.T
    wire = np.concatenate([edges(nodes, pose, part) for part in pose])
    print(path, elevation, 'degrees', stats['triangles'], 'triangles per gun',flush=True)
    return pack(groups + neighbour, mats, wire, set(pose))


def pack(groups, mats, wire, parts):
    payload = bytearray(struct.pack('<I',len(wire)))
    payload.extend(wire.astype('<f4').tobytes())
    materials = sorted({g['material'] for g in groups})
    payload.extend(struct.pack('<I',len(materials)))
    for key in materials:
        image = mats[key]['image']
        payload.extend(struct.pack('<II',*image.size))
        payload.extend(image.convert('RGBA').tobytes('raw','BGRA'))
    payload.extend(struct.pack('<I',len(groups)))
    for g in groups:
        v = g['corners'].reshape(-1,8)
        mat = mats[g['material']]
        key = np.maximum(0,v[:,3:6] @ [-.52,.72,.46])
        fill = np.maximum(0,v[:,3:6] @ [.75,.14,-.64])
        light = [.30,.39,.61] + np.outer(key,[1.22,1.31,1.42]) + np.outer(fill,[.39,.51,.73])
        if 'Et' in mat['kind']:
            light += .64
        rgb = np.clip(light*mat['colour']*127.5,0,255)
        vertex = np.empty(len(v),dtype=[('xyz','<f4',3),('bgra','u1',4),('uv','<f4',2)])
        vertex['xyz'],vertex['uv'] = v[:,:3],v[:,6:8]
        vertex['bgra'][:,:3] = rgb[:,::-1]
        vertex['bgra'][:,3] = 255
        payload.extend(struct.pack('<III',materials.index(g['material']),g['part'].lower() in parts,len(v)))
        payload.extend(vertex.tobytes())
    return payload


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    if shutil.disk_usage(OUT).free < 1024**3:
        raise RuntimeError('Insufficient space for preview')
    compiler, env = compiler_env()
    sdk = Path('C:/DXSDK_Jun10')
    env['INCLUDE'] += ';'+str(sdk/'Include')
    env['LIB'] += ';'+str(sdk/'Lib/x86')
    live = (ROOT/'src/freelancer/Client/hud_vulnerable.cpp').read_text(encoding='utf-8-sig')
    with tempfile.TemporaryDirectory(dir=OUT) as directory:
        work = Path(directory)
        (work/'wire.inl').write_text(live[live.index('    bool BuildWireQuad('):live.index('    void ApplyWireViewSpace(')])
        exe = work/'outline.exe'
        subprocess.run([compiler/'cl.exe','/nologo','/std:c++17','/EHsc','/MT','/O2','/I'+str(work),
                        HERE/'outline.cpp','/link','d3d9.lib','d3dx9.lib','user32.lib'],
                       env=env,cwd=work,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        shader = ROOT/'DATA_EXTRA/SHADERS/target_outline.hlsl'
        for scene, payload in [('ship',ship()), ('turret',turret(0)), ('raised',turret(42))]:
            subprocess.run([exe,HERE/'outline.hlsl',shader,scene],input=payload,cwd=OUT,
                           check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    shutil.copyfile(HERE/'outline.html',OUT/'index.html')


if __name__ == '__main__':
    main()
