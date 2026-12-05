"""Simple exterior collision for DT16; docking openings stay usable."""
import copy
import json
import math
import shutil
import struct
import sys
from pathlib import Path
import numpy as np
from scipy.spatial import ConvexHull, HalfspaceIntersection
import depot_terminal_scale as current
from depot_terminal_lod_reference import write

source = current.source
BASE = current.OUT
OUT = current.wire.TOPIC / 'prototypes/dt16_sur_01'
CENTER_Y = -12.0
BODY_OPENING = 14.6
DOCK_APOTHEM = 11.5
RELIEF_PREFIXES = ('Roof central housing', 'Roof shoulder housing', 'Roof end housing',
                   'Belly structural housing', 'Belly central utility')


def support_envelope(points, normals):
    """Use a few deliberate support planes instead of every mesh facet."""
    points = np.asarray(points)
    normals = np.asarray(normals, dtype=float)
    normals /= np.linalg.norm(normals, axis=1)[:,None]
    distances = (points @ normals.T).max(0) + .002
    planes = np.column_stack((normals, -distances))
    return HalfspaceIntersection(planes, points.mean(0)).intersections


def prism_profile(points, angles, axes=(0,1), depth=2):
    normals = []
    for angle in angles:
        n = np.zeros(3)
        n[list(axes)] = [math.cos(angle), math.sin(angle)]
        normals.append(n)
    for sign in (-1,1):
        n = np.zeros(3)
        n[depth] = sign
        normals.append(n)
    return support_envelope(points, normals)


def clipped(points, normal, bound):
    """Keep one half of a convex solid, including exact cut-plane vertices."""
    hull = ConvexHull(points)
    clipped_points = []
    for face in hull.simplices:
        clipped_points.extend(source.clip_plane(hull.points[face], np.array(normal), bound, True))
    return np.unique(np.round(clipped_points, 5), axis=0)


def vertical_band(triangles, low, high):
    points = []
    for triangle in triangles:
        p=source.sur.clip(triangle,1,low,True)
        if len(p):
            points.extend(source.sur.clip(p,1,high,False))
    return np.array(points)


def make_proxies(data, cargo_bays=None, hull_relief=False):
    objects = {o['name']:o for o in data['objects']}
    def points(obj):
        return np.array([c[:3] for g in obj['groups'] for t in g['corners'] for c in t])
    own = {name:[] for name in data['triangles_by_part']}
    labels = []
    def add(owner, label, p):
        # Millimetre quantization eliminates UV seam noise without adding facets.
        hull = source.sur.make_hull(np.round(p,3),source.mesh.crc(owner))
        own[owner].append(hull)
        labels.append(dict(owner=owner,label=label,points=hull.points,faces=hull.faces))

    # One outer envelope, split into four adjoining solids. No cavity walls,
    # bay floors or intersecting half-station wedges are used as hull seeds.
    body = np.concatenate([points(o) for o in objects.values()
        if o['owner'] in ('Root','port_bank','starboard_bank')
        and (not hull_relief or not o['name'].startswith(RELIEF_PREFIXES+('Bank bridge',)))])
    rim = np.concatenate([points(o) for name,o in objects.items() if 'continuous outer rim' in name])
    body = np.concatenate((body,rim))
    normals = [[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],[0,0,1],[0,0,-1]]
    for sign in (-1,1):
        normals.extend([[sign*.25,1,0],[sign*.5,1,0],[sign*.18,-1,0],[sign*.3,-1,0]])
        if hull_relief:
            normals.extend([[sign*slope,1,0] for slope in (.1181818,.2230769,.3166667,.3666667,.42978)])
            normals.extend([[sign*slope,-1,0] for slope in (.0909091,.1153846,.1666667,.2083333,.25072)])
        for end in (-1,1):
            normals.append([sign,0,end])
    body = support_envelope(body,normals)
    if cargo_bays is None:
        add('port_bank','port exterior',clipped(body,[-1,0,0],BODY_OPENING))
        add('starboard_bank','starboard exterior',clipped(body,[1,0,0],BODY_OPENING))
    else:
        # Cargo wells are functional openings, unlike decorative facade recesses.
        # Partition each bank into two rails, one bottom and seven cross-members.
        bare_points=np.concatenate([points(o) for name,o in objects.items()
            if name.startswith('Hull | one convex') or 'single mouth bevel' in name])
        bare_normals=list(normals)
        for sign in (-1,1):
            bare_normals.extend([[sign*slope,1,0] for slope in (.1181818,.2230769,.3166667)])
        bare=body if hull_relief else support_envelope(bare_points,bare_normals)
        for owner,sign in [('port_bank',-1),('starboard_bank',1)]:
            bays=[b for b in cargo_bays if np.sign(b['floor_bounds'][0][0])==sign]
            bays.sort(key=lambda b:b['floor_bounds'][0][2])
            low=np.array(bays[0]['floor_bounds'][0]);high=np.array(bays[0]['floor_bounds'][1])
            x0,x1=low[0],high[0];floor=low[1]
            bank=clipped(body,[sign,0,0],BODY_OPENING)
            add(owner,'cargo rail negative X',clipped(bank,[-1,0,0],-x0))
            add(owner,'cargo rail positive X',clipped(bank,[1,0,0],x1))
            middle=clipped(clipped(bank,[1,0,0],x0),[-1,0,0],-x1)
            add(owner,'cargo bottom',clipped(middle,[0,-1,0],-floor))
            above=clipped(middle,[0,1,0],floor)
            thin=clipped(clipped(clipped(bare,[1,0,0],x0),[-1,0,0],-x1),[0,1,0],floor)
            zmin,zmax=above[:,2].min(),above[:,2].max()
            ends=[(zmin,bays[0]['floor_bounds'][0][2])]
            ends.extend((a['floor_bounds'][1][2],b['floor_bounds'][0][2]) for a,b in zip(bays,bays[1:]))
            ends.append((bays[-1]['floor_bounds'][1][2],zmax))
            for index,(za,zb) in enumerate(ends):
                # End headers retain their large raised housings. Dividers follow
                # the visible hull roof instead of the tallest nearby housing.
                block=above if index in (0,len(ends)-1) else thin
                block=clipped(clipped(block,[0,0,1],za),[0,0,-1],-zb)
                add(owner,f'cargo cross-member {index+1}',block)
    center=clipped(clipped(body,[1,0,0],-BODY_OPENING),[-1,0,0],-BODY_OPENING)
    add('Root','upper exterior',clipped(center,[0,1,0],CENTER_Y+BODY_OPENING))
    add('Root','lower exterior',clipped(center,[0,-1,0],-CENTER_Y+BODY_OPENING))

    if hull_relief:
        # These authored housings are already simple convex 12-vertex caps.
        # Keep their actual inclined sides; do not extend their height across
        # the neighbouring bare hull or bridge the gaps between separate caps.
        for name,obj in objects.items():
            if name.startswith(RELIEF_PREFIXES):
                add(obj['owner'],'hull relief | '+name,points(obj))

    # Only the projecting dock rim needs a separate surface. Recessed ribs and
    # window housings are already inside the main exterior envelope.
    for owner,sign,z in [('front_face',1,74.25254974365234),('rear_face',-1,-81.45254974365234)]:
        p = np.concatenate([points(o) for name,o in objects.items() if o['owner']==owner
                            and ('white gas_miner' in name or 'ventilation annulus' in name)])
        # A regular octagonal rim gives each sector exactly eight vertices.
        # Clipping triangulated render faces introduced almost-collinear points.
        p[:,1]-=CENTER_Y
        radius=max(np.max(p[:,:2] @ np.array([math.cos(a),math.sin(a)]))
                   for a in np.arange(8)*math.pi/4)+.002
        boundary = float(rim[:,2].max() if sign>0 else rim[:,2].min()) + sign*.002
        end=float(p[:,2].max() if sign>0 else p[:,2].min())+sign*.002
        for i in range(8):
            angle=i*math.pi/4
            n=np.array([math.cos(angle),math.sin(angle),0])
            t=np.array([-math.sin(angle),math.cos(angle),0])
            q=np.array([n*r+t*r*math.tan(math.pi/8)*side+[0,0,depth]
                        for depth in (boundary,end) for r in (DOCK_APOTHEM,radius) for side in (-1,1)])
            q[:,1]+=CENTER_Y
            add(owner,f'exterior docking sector {i+1}',q)

    # Named architectural volumes; decorative windows and their rims are not
    # collision parts. The antenna never broadens the entire tower footprint.
    tower_groups=[('stem',['Tower | tapered occupied stem','Tower | load bearing spine','Tower | sloping structural rib']),
                  ('service collar',['Tower | undercut cantilever','Tower | service collar']),
                  ('command head',['Tower | two occupied command decks']),
                  ('antenna',['Mast |'])]
    for label,prefixes in tower_groups:
        p=np.concatenate([points(o) for name,o in objects.items() if any(name.startswith(prefix) for prefix in prefixes)])
        add('upper_tower',label,prism_profile(p,np.arange(8)*math.pi/4,axes=(0,2),depth=1))

    lower=np.concatenate([np.array(g['corners'])[...,:3] for o in objects.values() if o['owner']=='lower_tower' for g in o['groups']])
    low,high=lower[:,:,1].min(),lower[:,:,1].max()
    sections=[('lower collar',-36.35,high,[0]),
              ('lower neck',-47.83,-36.35,[0]),
              ('lower occupied module',-104.15,-47.83,[-.24,0,.7]),
              ('lower cone',-119.08,-104.15,[-.6,0]),
              ('lower antenna',low,-119.08,[0])]
    for label,bottom,top,slopes in sections:
        p=vertical_band(lower,bottom,top)
        normals=[[0,-1,0],[0,1,0]]
        for slope in slopes:
            normals.extend([[math.cos(a),slope,math.sin(a)] for a in np.arange(8)*math.pi/4])
        add('lower_tower',label,support_envelope(p,normals))
    for name in own:
        if name.startswith('dock_'):
            p=np.concatenate([points(o) for o in objects.values() if o['owner']==name])
            add(name,'moving leaf',prism_profile(p,np.arange(8)*math.pi/4))
    return own,labels


def main():
    global OUT
    relief_mode='--hull-relief' in sys.argv
    cargo_mode='--cargo-wells' in sys.argv or relief_mode
    if relief_mode:
        OUT=current.wire.TOPIC/'prototypes/dt16_sur_03'
    elif cargo_mode:
        OUT=current.wire.TOPIC/'prototypes/dt16_sur_02'
    assert shutil.disk_usage(BASE).free>3*1024**3
    (OUT/'assets').mkdir(parents=True,exist_ok=True)
    manifest=json.loads((BASE/'manifest.json').read_text('utf8'))
    previous_dir=BASE
    if cargo_mode:
        previous_dir=current.wire.TOPIC/('prototypes/dt16_sur_02' if relief_mode else 'prototypes/dt16_sur_01')
    previous=json.loads((previous_dir/'manifest.json').read_text('utf8'))
    assert previous['cmp_sha256']==manifest['cmp_sha256']
    cmp=Path(manifest['cmp']);blend=Path(manifest['source']['working_blend'])
    assert source.sha(cmp)==manifest['cmp_sha256']
    assert source.sha(blend)==manifest['source']['working_blend_sha256']
    live=source.DATA/'solar/DOCKABLE/depot_terminal.cmp'
    assert source.sha(live)==source.sha(cmp),'Inspect user CMP changes first'
    data=json.loads((BASE/'geometry.json').read_text('utf8'))
    clearance=json.loads((BASE/'clearance_check.json').read_text('utf8'))
    assert clearance['cmp_sha256']==manifest['cmp_sha256']
    own,labels=make_proxies(data,clearance['bays'] if cargo_mode else None,relief_mode)
    resources=manifest['resource_mapping']
    moving={name for name in own if name.startswith('dock_')}
    raw=bytearray(b'vers'+struct.pack('<f',2))
    stats=[]
    for name in own:
        # World-space assembly only on Root. Child surfaces use local coordinates.
        hulls=[h for owner,hs in own.items() if owner not in moving for h in hs] if name=='Root' else own[name]
        origin=np.array(resources[name]['origin'])
        local=[source.sur.make_hull(h.points-origin,h.hull_id) for h in hulls]
        blob,lo,hi=source.sur.encode_surface(local)
        raw+=struct.pack('<II',source.mesh.crc(name),3 if name=='Root' else 2)
        if name=='Root':raw+=b'!fxd'
        raw+=b'exts'+struct.pack('<6f',*lo,*hi)+b'surf'+struct.pack('<I',len(blob))+blob
        stats.append(dict(name=name,own_hulls=len(own[name]),surface_hulls=len(local),triangles=sum(len(h.faces) for h in local)))
    target=OUT/'assets/depot_terminal.sur';target.write_bytes(raw)
    decoded={pid:source.sur_check.leaf_hulls(dict(chunks)[b'surf']) for pid,chunks in source.sur_check.read_sur(target.read_bytes())}
    root=decoded[source.mesh.crc('Root')]
    # Explicit coverage of the authored exterior proxies, not every decorative
    # render recess. Inward-facing niche surfaces are intentionally out of scope.
    for owner,hulls in own.items():
        origin=np.array(resources[owner]['origin'])
        for h in hulls:
            expected=h.points-origin
            candidates=[v for hid,v in decoded[source.mesh.crc(owner)] if hid==h.hull_id]
            covered=np.zeros(len(expected),bool)
            for v in candidates:
                covered|=np.all(expected@v.equations[:,:3].T+v.equations[:,3]<.002,axis=1)
            assert covered.all(),owner
    # The docking corridor remains clear with leaves translated fully outwards.
    for dock in manifest['docks']:
        sign=dock['outward'];z=dock['origin'][2]
        for angle in np.linspace(0,2*math.pi,48,endpoint=False):
            p=np.array([11.15*math.cos(angle),CENTER_Y+11.15*math.sin(angle),z+sign*25])
            assert not source.sur_check.ray_hits(root,p,np.array([0,0,-sign])),('blocked dock',dock['label'],angle)
        direction=np.array([0,0,-sign])
        for leaf in dock['leaves']:
            # Test the middle of this leaf, not the shared center seam.
            p=np.array([5*leaf['axis'][0],CENTER_Y,z+sign*25])
            hs=decoded[source.mesh.crc(leaf['name'])]
            origin=np.array(resources[leaf['name']]['origin'])
            assert source.sur_check.ray_hits(hs,p-origin,direction),'closed leaf must block'
            shifted=origin+np.array(leaf['axis'])*leaf['travel']
            assert not source.sur_check.ray_hits(hs,p-shifted,direction),'open leaf must clear'
    # Body sectors form a partition: pairwise interiors do not overlap.
    body_labels=[p for p in labels if p['owner'] in ('Root','port_bank','starboard_bank')
                 and not p['label'].startswith('hull relief |')]
    for a in body_labels:
        for b in body_labels:
            if a is b:continue
            hull=ConvexHull(b['points'])
            assert not np.any(np.all(a['points']@hull.equations[:,:3].T+hull.equations[:,3]<-.002,axis=1))
    old={pid:source.sur_check.leaf_hulls(dict(chunks)[b'surf']) for pid,chunks in source.sur_check.read_sur(Path(previous['sur']['path']).read_bytes())}
    old_root=old[source.mesh.crc('Root')]
    check=dict(path=str(target),sha256=source.sha(target),parts=stats,
        previous_path=previous['sur']['path'],previous_sha256=previous['sur']['sha256'],
        root_hulls_before=len(old_root),root_hulls_after=len(root),
        root_triangles_before=sum(len(h.simplices) for _,h in old_root),
        root_triangles_after=next(s['triangles'] for s in stats if s['name']=='Root'),
        body_partition=True,no_technical_niche_surfaces=True,cargo_wells_open_to_floor=12 if cargo_mode else 0,
        separate_hull_relief=sum(p['label'].startswith('hull relief |') for p in labels),
        clear_dock_corridor_radius=11.15,
        both_docks_open_clear_closed_blocked=True,static_root_excludes_leaves=True,cmp_unchanged=True,installed=False)
    write(OUT/'collision.json',check)
    write(OUT/'collision_geometry.json',dict(coordinates='native world',hulls=labels))
    result=copy.deepcopy(manifest)
    result.update(sur=check,geometry=str(BASE/'geometry.json'),source=previous['source'],
                  previous_revision=str(previous_dir),
                  collision_revision='SUR03 exterior relief' if relief_mode else ('SUR02 open cargo wells' if cargo_mode else 'exterior only SUR01'),installed=False)
    write(OUT/'manifest.json',result)
    print(json.dumps(check,indent=2))


if __name__=='__main__':main()
