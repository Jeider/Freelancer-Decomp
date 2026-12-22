"""Rebuild the machined faces on the four retail ast_minedout UV layouts."""
import numpy as np
from numpy.linalg import norm
from scipy.spatial import Delaunay
import retail_plan as plan
import refine


# The upper 104 rows of minedout.tga are the striated rock. Row 104 starts
# the transition to the unworked crust. U is in texels on the 256-wide atlas.
FRONT = (14,15,34)
SIDE = (10,11,12,13,32,33,35)
FRONT_TRACKS = [97,115.5,130,147,161,179.5,190,204,219,231]
SIDE_TRACKS = [46,76,104,130,155,179,210,243]
PATCHES = {
    '10': ((10,11,14,15),(),[104,130,161,179],[]),
    '30': ((7,8,39),(4,5,6,12,13,14,15),[139,155,179,204,219],[104,130,161,190,210]),
    '60': (FRONT,SIDE,FRONT_TRACKS,SIDE_TRACKS),
    '90': ((21,22,40),(17,18,19,20,38,39,41,42,43),
           [46,76,97,115,130,147,161,179,204,219,243,268],
           [-46,-8,26,76,130,155,179,210,243,276,310]),
}


def passes(centres,depths,lead):
    if not centres:
        return np.array([]),np.array([])
    profile = []
    for i,(u,depth) in enumerate(zip(centres,depths)):
        # A long scoop, followed by the shorter, chipped exit of the cutter.
        pitch = u-centres[i-1] if i else centres[1]-u
        profile.extend([(u-lead*pitch,0),(u,depth)])
    return np.array(profile).T


def build(source,view,work,limit):
    mesh = next(n.blob for n in plan.nodes(source) if n.name=='VMeshData')
    _,_,v,idx = refine.decode(mesh)
    size = source.stem.split('_')[-1]
    primary,secondary,front_lines,side_lines = PATCHES[size]
    all_cuts = primary+secondary
    xyz = v[:,:3]@view.T
    names = {tuple(p):i for i,p in reversed(list(enumerate(xyz)))}
    faces = np.array([[names[tuple(p)] for p in xyz[f]] for f in idx])
    assert set(np.where(v[idx,7].min(axis=1)<.36)[0])==set(all_cuts)

    # Both sides of the lip share the same tool positions. On the return wall
    # the retail UV seam offsets the painted scratches by a few pixels.
    if size=='60':
        assert tuple(faces[15])==(10,31,17) and tuple(faces[12])==(18,22,9)
        station = {31:84.8,17:115.5,8:219,10:239.6,13:179.5,
                   4:22,6:67,18:83.7,22:167,9:187,23:229,50:258,27:270}
        front,depth = passes(front_lines,[.95,1.54,1.22,1.85,1.15,1.66,1.24,1.54,1.18,.74],.60)
        side,flank_depth = passes(side_lines,[.77,1.08,.96,1.32,.93,1.36,.91,.72],.68)
        spacing,outer_spacing,rail_width,relief_scale = 6.3,9.,7.,1.
    else:
        if size=='10':
            station = {10:86.7,5:151,3:143,12:188,4:182,7:98.6}
            spacing,outer_spacing,rail_width,relief_scale = 2.2,3.4,1.9,.19
        if size=='30':
            station = {13:215,15:229,14:147,3:127,39:172,
                       8:224,9:191,10:180,11:129,12:94,21:119,19:169,4:200}
            spacing,outer_spacing,rail_width,relief_scale = 6.2,8.8,7.2,.57
        if size=='90':
            station = {21:251,22:285,31:59,3:27,11:185,
                       15:-68,13:-8,34:164,19:260,30:26,23:197,17:336,20:229,14:-21,47:67}
            spacing,outer_spacing,rail_width,relief_scale = 12.5,17.,18.,1.0
        front,depth = passes(front_lines,np.resize([.91,1.29,1.12,1.47],len(front_lines)),.58)
        side,flank_depth = passes(side_lines,np.resize([.88,1.06,.83,1.23],len(side_lines)),.61)
    assert set(station)==set(faces[list(all_cuts)].ravel())
    out = list(xyz)
    # All polygons, including unworked neighbours, reference the same edge
    # vertices. This preserves a single closed shell across both UV seams.
    edges = {}
    def split_edge(a,b,ratios):
        chain = []
        for t in ratios:
            chain.append(len(out))
            out.append((1-t)*xyz[a]+t*xyz[b])
        edges[a,b] = chain
        edges[b,a] = chain[::-1]

    # Keep one shared station where a shoulder almost coincides with a corner.
    def levels(group,profile,lines):
        corners = sorted(station[i] for i in np.unique(faces[list(group)]))
        marks = [m for m in profile if m in lines or min(abs(m-u) for u in corners)>3]
        return np.array(sorted(set(marks+corners[1:-1])))
    main = front if size=='60' else levels(primary,front,front_lines)
    flank = levels(secondary,side,side_lines) if secondary else []
    track = {}
    for k in all_cuts:
        marks = main if k in primary else flank
        for a,b in zip(faces[k],np.roll(faces[k],-1)):
            u,w = station[a],station[b]
            if (a,b) not in edges:
                ratios = (marks-u)/(w-u)
                split_edge(a,b,sorted(ratios[(ratios>1.e-6)&(ratios<1-1.e-6)]))
            for i in [a,*edges[a,b]]:
                t = norm(out[i]-xyz[a])/norm(xyz[b]-xyz[a])
                track[i] = u+t*(w-u)
    for f in faces:
        for a,b in zip(f,np.roll(f,-1)):
            if (a,b) not in edges:
                divisions = int(np.ceil(norm(xyz[b]-xyz[a])/spacing))
                split_edge(a,b,np.arange(1,divisions)/divisions)

    triangles,uv,cut = [],[],[]
    for k,(a,b,c) in enumerate(faces):
        if size=='10' and k in (4,5):
            # The stock ten-metre mesh repeats faces 0 and 1 in the same winding.
            assert tuple(faces[k-4]) in ((a,b,c),(b,c,a),(c,a,b))
            continue
        origin = xyz[a]
        ex,ey = xyz[b]-origin,xyz[c]-origin
        local = np.stack([ex,ey])
        frame = np.linalg.pinv(local)
        axis = np.stack([ex/norm(ex),np.cross(np.cross(ex,ey),ex)])
        axis[1] /= norm(axis[1])
        group = [a,*edges[a,b],b,*edges[b,c],c,*edges[c,a]]
        machined = k in all_cuts
        if not machined:
            # Staggered relief on the outside. Leave the cutting planes alone.
            rows = max(3,int(np.ceil(max(norm(ex),norm(ey),norm(ex-ey))/outer_spacing)))
            for i in range(1,rows-1):
                for j in range(1,rows-i):
                    group.append(len(out))
                    out.append(origin+(i*ex+j*ey)/rows)
        chart = v[idx[k],6:8].copy()
        if machined:
            chart[:,0] = [station[i]/256 for i in (a,b,c)]
            chart[:,1] = np.clip(chart[:,1],.035,.379)
        else:
            chart[:,1] = np.maximum(.441,.441+(chart[:,1]-.38)*.78)
        pieces = [group]
        if machined:
            # Constrain every crest and trough. Unconstrained triangulation
            # would connect adjacent ridges across the bottom of the groove.
            steps = sorted(set(round(track[i],4) for i in group))
            for step in steps:
                rail = [i for i in group if abs(track[i]-step)<.0001]
                if len(rail)==2 and norm(out[rail[0]]-out[rail[1]])>rail_width:
                    track[len(out)] = step
                    group.append(len(out))
                    out.append((out[rail[0]]+out[rail[1]])*.5)
            pieces = []
            for left,right in zip(steps,steps[1:]):
                pieces.append([i for i in group if left-.0001<=track[i]<=right+.0001])
        for part in pieces:
            xy = (np.array([out[i] for i in part])-origin)@axis.T
            for f in Delaunay(xy).simplices:
                tri = [part[i] for i in f]
                ab = (np.array([out[i] for i in tri])-origin)@frame
                area = np.linalg.det(ab[1:]-ab[0])
                if abs(area)<1.e-9:
                    continue
                assert area>0
                triangles.append(tri)
                uv.append(chart[0]+ab@(chart[1:]-chart[0]))
                cut.append(k)

    points,inv = np.unique(np.array(out),axis=0,return_inverse=True)
    inv = inv.ravel()
    triangles = inv[np.array(triangles)]
    assert len(triangles)<=limit, len(triangles)
    cut = np.array(cut)
    mask = np.zeros(len(points))
    rim = np.unique(triangles[~np.isin(cut,all_cuts)])
    values = {inv[i]:s for i,s in track.items()}
    for group,marks,relief in [(primary,front,depth),(secondary,side,flank_depth)]:
        if not group:
            continue
        selected = np.unique(triangles[np.isin(cut,group)])
        coordinate = [values[i] for i in selected]
        incise = np.interp(coordinate,marks,relief,left=0,right=0)
        normals = np.zeros_like(points)
        for k in group:
            a,b,c = xyz[faces[k]]
            n = np.cross(b-a,c-a)
            normals[np.unique(triangles[cut==k])] += n/norm(n)
        n = normals[selected]
        n /= norm(n,axis=1)[:,None]
        mask[selected] = 1
        x,y,z = points[selected].T
        incise *= .85+.21*np.sin(.28*x-.38*y+.16*z)
        incise += .12*np.sin(.82*x-.77*y+.26*z)
        incise[np.isin(selected,rim)] *= .22
        if size=='60' and group==SIDE:
            # The first side groove ends on the thin return by vertex 6.
            incise *= np.clip(norm(points[selected]-xyz[6],axis=1)*.18,.24,1)
        points[selected] -= n*incise[:,None]*relief_scale
    rough = mask==0
    x,y,z = points[rough].T
    grain = .82*np.sin(.38*x+.19*y)*np.cos(.31*z-.17*y)+.58*np.cos(.28*y-.53*z)
    normals = refine.normals(points,triangles)
    points[rough] += normals[rough]*grain[:,None]*relief_scale
    a,b,c = xyz[faces[cut]].transpose(1,0,2)
    original = np.cross(b-a,c-a)
    a,b,c = points[triangles].transpose(1,0,2)
    assert (np.cross(b-a,c-a)*original).sum(1).min()>0
    print('Machined',len(points),len(triangles),'front',np.isin(cut,primary).sum(),
          'flank',np.isin(cut,secondary).sum(),flush=True)
    assert refine.topology(points,triangles)==2
    np.savez(work/('minedout_'+size+'_low.npz'),points=points,faces=triangles,mask=mask,
             uv=np.array(uv),source_faces=cut)
