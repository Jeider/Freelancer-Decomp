"""Three service groups in the original Sphere room. Local axes match the game."""
import numpy as np

from sphere_power_model import (Section, k_core, ORIGIN, AXES, X, Y, Z, SILVER,
                                BASALT, SLATE, BELT, rectangle, bevel)

# The three axes are derived from gen02/07/06, gen01/03 and gen04/05.
K = np.array([-25580,0,-2240])
M = np.array([-26000,0,825])
B = np.array([-25740,0,7300])


def place(parts,center):
    # The existing exporter reads the design frame. Convert once, including
    # both the collision geometry and every flat-shaded face normal.
    for part in parts:
        part.pivot = (part.pivot+center-ORIGIN)*AXES
        for cloud in part.cells:
            cloud[:] = (cloud+center-ORIGIN)*AXES
        for faces in part.faces.values():
            for f in faces:
                f[:,:3] = (f[:,:3]+center-ORIGIN)*AXES
                f[:,3:6] *= AXES
    return parts


def right(lod):
    # Keep the pressure group and loops intact. Fan the outlets out above
    # and below the playable opening. The foot lands at the old gen06.
    parts = k_core(lod,[(-2670,1450,0),(-3160,1450,0),(-3720,2460,-240),(-4350,2460,-240)],(1,.50))
    high = Section('sph_k_high',(3310,1540,-680),lod)
    high.pipe([(1710,537,-303),(2310,890,-686),(2800,1850,-870),
               (3240,2340,-880),(4260,2340,-880),(6010,2340,-880)],
              225,[(1,.45),(3,.52)],True)
    side = Section('sph_k_side',(3410,-925,-1130),lod)
    side.pipe([(1620,312,-360),(2080,81,-937),(2460,-681,-1320),
               (2670,-1770,-1440),(3170,-2330,-1440),(6010,-2330,-1440)],
              200,[(1,.44),(2,.63),(4,.50)],True)
    drop = Section('sph_k_drop',(2190,-1490,250),lod)
    drop.pipe([(1630,336,220),(1690,-180,230),(1750,-1210,230),
               (2570,-1990,186),(3320,-2450,110),(3320,-3540,110)],
              278,[(1,.49),(3,.42),(4,.30)],True)
    parts.extend([high,side,drop])
    return place(parts,K)


def casing(body,center,half_x,half_z,height,shift):
    # Closed, broad chamfered accumulator. Deep lower shoe, a dark bevelled
    # middle, then a short blue joint recessed under the overhanging shoulder.
    outline = rectangle(half_x,half_z,min(half_x,half_z)*.46)
    if not body.far:
        outline = bevel(outline,.064)
    cross = np.column_stack((outline[:,0],np.zeros(len(outline)),-outline[:,1]))
    profile = [(0,.64,BASALT),(.055,.81,SLATE),(.18,.978,SILVER),(.22,1.,SLATE),
               (.268,1.,SILVER),(.293,.932,BASALT),(.748,.932,BASALT),
               (.777,1.,SLATE),(.823,1.,SILVER),(.84,.966,BASALT),
               (.884,.966,BELT),(.899,1.023,SLATE),(.935,1.023,SILVER),
               (1,.748,SILVER)]
    if body.far:
        profile = [profile[i] for i in [0,2,4,6,8,9,10,12,13]]
    rise = Y*height + np.array(shift)
    rings = [center + rise*t + cross*scale for t,scale,mat in profile]
    body.skin('Armoured case',rings,[mat for t,s,mat in profile[1:]],span=450)
    # A shallow series of raked horseshoe ribs across the dark faces.
    for i,t in enumerate([.335,.485,.635]):
        shape = rectangle(half_x*1.065,half_z*1.065,min(half_x,half_z)*.49)
        if not body.far:
            shape = bevel(shape,.07)
        strip = np.column_stack((shape[:,0],np.zeros(len(shape)),-shape[:,1]))
        strip[:,1] = -strip[:,2]*height*.059/half_z
        bands = [(0,.86,SLATE),(.024,1.,SLATE),(.09,1.,SILVER),(.115,.88,SILVER)]
        if body.far:
            bands = [(0,.97,SLATE),(.107,.97,SILVER)]
        rings = [center+rise*(t+dt)+strip*s for dt,s,mat in bands]
        body.skin('Swept band',rings,[m for dt,s,m in bands[1:]],cap=SLATE,span=390)


def middle(lod):
    # Foot and massive pressure block at the old floor-through-ceiling pair.
    foot = Section('sph_m_chamber',(0,-1530,0),lod)
    foot.pipe([(314,-1750,0),(314,-3550,0)],446,[],True)
    casing(foot,np.array([-25,-2310,-50]),974,811,2310,(85,0,55))

    # Two independent knees transfer the load to the offset upper block.
    heads = Section('sph_m_head',(-170,1830,35),lod)
    casing(heads,np.array([-195,1110,39]),738,581,1210,(-140,0,-217))
    heads.pipe([(-299,2070,0),(-299,3550,0)],408,[],True)
    rise = Section('sph_m_risers',(0,542,0),lod)
    rise.pipe([(-246,-270,99),(-246,364,99),(-454,832,32),(-454,1380,32)],
              404,[(1,.48)])
    rise.pipe([(376,-214,-135),(376,313,-135),(121,796,-140),(121,1390,-140)],
              276,[(0,.64),(2,.41)])

    # A single large angular bypass climbs the visible flank. The second,
    # narrow return on the back connects to a separate ceiling socket.
    bypass = Section('sph_m_bypass',(382,75,-362),lod)
    bypass.pipe([(662,-1160,140),(1025,-1160,140),(1272,-633,54),
                 (1272,392,54),(903,1090,-76),(542,1591,-119),(109,1591,-119)],
                191,[(2,.51),(4,.42)])
    bypass.pipe([(-612,-790,65),(-1128,-510,148),(-1456,285,282),
                 (-1456,951,282),(-1850,1480,160),(-1850,3550,160)],
                179,[(1,.56),(3,.52),(4,.45)],True)
    # The high-pressure feed disappearing into the left wall is deliberately
    # kept behind the machinery, well away from the laboratory.
    feed = Section('sph_m_intake',(-2023,-1540,-150),lod)
    feed.pipe([(-436,-1664,-178),(-1470,-1664,-178),(-2101,-1110,-59),
               (-2760,-1010,-59),(-3950,-1010,-59)],324,[(1,.40),(2,.62)],True)
    return place([foot,heads,rise,bypass,feed],M)


def flank(lod):
    # A rising elbow planted in the gen04 footprint forks into two differently
    # sized wall feeds. Nothing projects to the right into the exit aperture.
    foot = Section('sph_b_knee',(112,-1840,-20),lod)
    foot.pipe([(20,-1020,0),(20,-1830,0),(492,-2570,88),(492,-3560,88)],
              412,[(1,.47)],True)
    casing(foot,np.array([267,-2000,-45]),824,718,1460,(-337,0,5))

    # The broad pipe cants over the return. Individual mitres leave the
    # inside of the bend empty for a strongly asymmetric silhouette.
    bend = Section('sph_b_bend',(-444,864,82),lod)
    bend.pipe([(-162,-904,-69),(-162,-43,-69),(-739,712,-174),
               (-739,1520,-174),(-45,2360,374),(-45,2360,1230)],
              367,[(0,.68),(2,.45)],True)
    bend.pipe([(177,-877,202),(177,358,202),(486,866,375),(486,1210,816),
               (486,1210,1240)],184,[(0,.59),(1,.54)],True)
    brace = Section('sph_b_saddle',(-1498,-128,0),lod)
    brace.pipe([(-354,-1250,-61),(-1210,-1250,-61),(-1710,-692,-264),
                (-1710,288,-264),(-1290,868,-174),(-624,868,-174)],
               193,[(1,.49),(3,.52)])
    brace.pipe([(-146,-1390,253),(-1243,-1620,325),(-1930,-1970,235),
                (-2802,-1970,235),(-4300,-1970,235)],231,[(1,.61),(3,.39)],True)
    return place([foot,bend,brace],B)


def build(lod=0):
    return right(lod)+middle(lod)+flank(lod)
