"""BHF20 paint layout on the approved CMP02 topology, in native atlas pixels."""
import numpy as np
from numpy.linalg import norm

PALE = 'liberty1_256'
OXIDE = 'elite_256LB'
PLATE = 'freighter1'
DARK = 'freighter1D'

# First triangle of each recess() in the source loft. The number after it
# counts the bed triangles, including multi-bank grilles. None keeps the
# original painted vent/latch. The other beds specify a square texel scale.
SEAM = (DARK,875,535,140)
COVER = (PLATE,874,536,140)
LOUVRE = (DARK,385,839,168)
PANEL = (DARK,564,396,136)
NOSE_VENT = (PLATE,375,909,130)
RECESSES = {
    # Both rows of freighter vents fit the sloped bed with the same U/V scale.
    'Centre intake': [(30,2,NOSE_VENT), (112,6,None)],
    'Continuous dorsal fairing': [(164,2,None),(182,2,None),(222,2,LOUVRE)],
    'Cargo body': [(14,2,None),(40,2,None),(76,2,None),(102,2,None),
                   (138,2,None),(164,2,None),(200,2,COVER),(226,2,COVER),
                   (262,6,None),(292,6,None)],
    'stern stile': [(22,6,None)],
    'rolled coaming': [(20,2,None),(78,2,None)],
    'Roof hatch': [(30,2,None),(62,2,PANEL),(110,2,(DARK,541,691,130)),(142,2,None)],
    'sliding foreplane': [(34,4,None),(151,2,SEAM)],
    'chine duct': [(44,6,None),(66,2,SEAM)],
    'swept cutwater': [(30,2,(PLATE,581,533,134))],
    'intake ramp': [(62,2,None),(94,2,SEAM)],
    'Octagonal intake and casing': [(44,2,SEAM),(62,2,LOUVRE),(82,2,SEAM)],
    'ventral fin': [(34,2,SEAM)],
}


def points(faces):
    return {tuple(v[:3]) for _,tri in faces for v in tri}


def paint(faces,material,chart):
    for face in faces:
        face[0] = material
        for v in face[1]:
            v[6:] = (chart[tuple(v[:3])]/1024).tolist()


def recess(faces,start,count,patch,sides=4):
    # Recover all three loops from shared corners. This also catches changes
    # to the source triangle order before applying a chart to the wrong part.
    rims = [faces[i:i+2] for i in range(start,start+4*sides,4)]
    walls = [faces[i+2:i+4] for i in range(start,start+4*sides,4)]
    bed = faces[start+4*sides:start+4*sides+count]
    outer,lip,back = [],[],[]
    for i in range(sides):
        a = points(rims[i]) & points(rims[i-1])
        b = points(walls[i]) & points(walls[i-1])
        x, = a-b
        y, = a&b
        z, = b-a
        outer.append(x)
        lip.append(y)
        back.append(z)
    assert set(back)<=points(bed)
    wall = DARK if sides==8 else OXIDE
    reveal = (wall,119,476,77) if patch==NOSE_VENT else (wall,335,895,137)
    # The long sides share the same scale on their mates. Actual bevel
    # lengths keep the painted borders straight even on swept openings.
    for i in range(sides):
        j = (i+1)%sides
        p = np.array(lip[i])
        axis = lip[j]-p
        axis /= norm(axis)
        for strip,loop,mat,u,v,scale in [(rims[i],outer,PALE,424,811,137),(walls[i],back,*reveal)]:
            center = (p+lip[j])*.5
            chart = {}
            for key in [lip[i],lip[j],loop[i],loop[j]]:
                delta = key-center
                chart[key] = np.array([u+scale*(delta@axis),v-scale*norm(np.cross(delta,axis))])
            paint(strip,mat,chart)
    if patch:
        mat,u,v,scale = patch
        a,b,c,d = np.array(back)
        along,across = b+c-a-d,c+d-a-b
        if norm(along)<norm(across):
            along,across = across,along
        along /= norm(along)
        across -= along*(along@across)
        across /= norm(across)
        center = np.mean(back,axis=0)
        basis = np.array([along,across]).T
        chart = {key:(key-center)@basis*scale+[u,v] for key in back}
        paint(bed,mat,chart)
    assert all(m not in (PALE,wall) for m,t in bed)
    return dict(first=start,sides=sides,bed=count,materials=[PALE,wall,bed[0][0]])


def rail(faces,starts,material,row,offset=0,scale=130):
    # Carry the atlas along the actual curve of a complete rib. Mirrored
    # rails use the same increasing U from the nose, inner edge first.
    sections = []
    for start in starts:
        quad = faces[start:start+2]
        a,b,c,d = sorted(points(quad),key=lambda p:(p[2],abs(p[0])))
        assert a[2]==b[2]<c[2]==d[2]
        if not sections:
            sections.append((a,b))
        assert sections[-1]==(a,b)
        sections.append((c,d))
    center = np.mean(sections,axis=1)
    tangents = np.gradient(center,axis=0)
    chart = {}
    for i,(a,b) in enumerate(sections):
        if i:
            offset += norm(center[i]-center[i-1])*scale
        tangent = tangents[i]/norm(tangents[i])
        width = np.subtract(b,a)
        skew = (width@tangent)*scale/2
        chart[a] = np.array([offset-skew,row])
        chart[b] = np.array([offset+skew,row+norm(np.cross(width,tangent))*scale])
    for start in starts:
        paint(faces[start:start+2],material,chart)
    return offset


def match_pair(left,right):
    # Keep the source diagonals, normals and vertex order. The winding of
    # the original port quads differs from the starboard loft.
    charts = {}
    for i in range(0,len(right),2):
        pair = right[i:i+2]
        chart = {(-v[0],v[1],v[2]):v[6:] for m,t in pair for v in t}
        charts[frozenset(chart)] = chart
    for i in range(0,len(left),2):
        pair = left[i:i+2]
        chart = charts[frozenset(points(pair))]
        for mat,tri in pair:
            for v in tri:
                v[6:] = chart[tuple(v[:3])]


def map_panels(data):
    report = []
    objects = {o['label']:o['triangles'] for o in data['objects']}
    for obj in data['objects']:
        label = obj['label'].removeprefix('port ').removeprefix('starboard ')
        faces = obj['triangles']
        for start,count,patch in RECESSES.get(label,[]):
            entry = recess(faces,start,count,patch)
            report.append(dict(label=obj['label'],owner=obj['owner'],**entry))
        if label=='Aft service hatch':
            # Retain the oxide back of the octagonal door and its lenses.
            entry = recess(faces,16,6,None,8)
            report.append(dict(label=label,owner=obj['owner'],**entry))

    left,right = [next(o['triangles'] for o in data['objects']
                       if o['owner']==side+'_engine_lod1' and o['label']=='Octagonal intake and casing')
                  for side in ('port','starboard')]
    # Opposite loft winding had put the taller vent below the other one.
    # Mirror only this local panel between the two unchanged station rings.
    for i in range(44,100):
        mat,tri = right[i]
        reflected = np.array(tri[::-1])
        reflected[:,[0,3]] *= -1
        left[i] = [mat,reflected.tolist()]

    spine = objects['Continuous dorsal fairing']
    match_pair(spine[164:182],spine[182:200])
    for name in ('chine duct','swept cutwater'):
        for start,count,patch in RECESSES[name]:
            section = slice(start,start+16+count)
            match_pair(objects['port '+name][section],objects['starboard '+name][section])
    rise = [0,28,56,84,112,140,200,244,272,304,336]
    roof = [0,14,44,58,72,102,116,130,144,158,172]
    ramp = [0,16,32,48,80,112,128,144,160]
    for side in ('port ','starboard '):
        brow = objects[side+'brow']
        scoop = objects[side+'intake ramp']
        # Use the pale, inset-free part of the Liberty sheet for the crowns.
        # Keep each panel aligned from bow to stern. Split at section seams
        # before the dark neighbouring tile enters the strip.
        rail(brow,[0,16],PALE,648,312,118)
        rail(brow,[32,48,64],PALE,565,178,118)
        rail(scoop,ramp[:3],PALE,707,211,118)
        rail(scoop,ramp[3:6],PALE,570,235,118)
        rail(scoop,ramp[6:],PALE,665,379,118)
        # Two sections omit the side quad where the scoops are recessed.
        inner = [0,16,32,46,78,112,128,144,160]
        for sections,lip,bevel in [(ramp,2,4),(inner,14,12)]:
            run = rail(brow,range(lip,80,16),DARK,723,86,118)
            # At the aft turn the tangent changes sharply. Unfold the
            # sloped return separately, carrying the length across the bend.
            pale_run = run
            for strip in (sections[:6],sections[6:7],sections[7:]):
                pale_run = rail(scoop,[i+lip for i in strip],PALE,694,pale_run)
                run = rail(scoop,[i+bevel for i in strip],DARK,723,run,118)
        # Reversed section winding on the port half of the continuous loft.
        coaming = objects[side+'rolled coaming']
        for band,mat,row in [(0,DARK,884),(1,PALE,713),(2,OXIDE,884)]:
            index = 20-2*band if side=='port ' else 2*band
            run = rail(spine,[i+index for i in rise],mat,row,206)
            rail(coaming,[i+2*band for i in roof],mat,row,run)
    return report
