"""Additional families for the native [Cube] set. Work in retail model axes."""
import numpy as np
from scipy.spatial import ConvexHull

LABELS = {
    'rock':'Камень','minedout':'Выработка','beryl':'Бериллий','ice':'Лёд',
    'ice_block':'Ледяной блок','icecrystal':'Кристалл','ice_spike':'Ледяная игла',
    'lava01':'Лава I','lava02':'Лава II','ice_carbon':'Углеродный лёд',
    'mineable':'Руда I','mineable02':'Руда II','mineable_plain':'Пустая порода',
    'uranium':'Уран','planet_frag':'Кора планеты','nomad01':'Номады I',
    'nomad02':'Номады II','badlands':'Обсидиан','pumice':'Пемза',
}

NOTES = {
    'rock':'Массивный камень с асимметричными плечами и плоскостями скола. Мелкое зерно даёт материал.',
    'minedout':'Проходы резца выстроены по рисунку ритейла. Стенки, ступени и дно можно рассмотреть сбоку без текстуры.',
    'beryl':'Бериллий залегает прожилкой внутри породы. На разломе виден срез жилы без выступающих кристаллов.',
    'ice':'Цельная глыба с крупными сколами и холодным светом на кромках.',
    'ice_block':'Сохранены плоские стороны блока. На углах видны ступени отломившегося льда.',
    'icecrystal':'Длинные грани сходятся у вершины. Вращение света показывает, где меняется плоскость.',
    'ice_spike':'Боковые иглы соединены с центральным стержнем. Проверьте зазоры между ветвями с наложением SUR.',
    'lava01':'Трещины прорезают тёмную корку. В тени видны раскалённые участки и изменение яркости со временем.',
    'lava02':'Лава выходит на поверхность широкими участками между пластинами застывшей породы.',
    'ice_carbon':'Наклонный пласт делит толщу льда. Вдоль него проходит узкий уступ.',
    'mineable':'Дуга рудной жилы пересекает скол и меняет внешний контур на выходе из породы.',
    'mineable02':'Два параллельных излома обрамляют центральную полосу руды.',
    'mineable_plain':'Плотный обломок с выступающим плечом и сдвигом пластов.',
    'uranium':'Косой глубокий раскол с выступающей кромкой пересекает рудное тело.',
    'planet_frag':'Изгиб слоёв повторяет кривизну обломка. Яркость перенесена с вершин оригинала.',
    'nomad01':'Изогнутые рёбра идут вдоль панциря. У самого крупного фрагмента сохранены дальние LOD из FL_MOD.',
    'nomad02':'Поперечные рёбра панциря переходят в боковой выступ. У размера 200 сохранены дальние LOD из FL_MOD.',
    'badlands':'Узкие грани обсидиана повёрнуты вдоль линии раскола. Оцените силуэт сбоку и включите SUR.',
    'pumice':'Самый маленький обломок показан крупно. Сохранены исходные точки крепления.',
}

# The first byte identifies the field finish in the exported 0x252 stream.
# Planet fragments keep their authored colour. Nomad and obsidian are already
# handled by their own native material profiles.
FINISH = {
    'rock':(1,'ROCK'), 'minedout':(2,'QUARRY_CUT'), 'beryl':(3,'BERYL_SEAM'),
    'ice':(4,'ICE'), 'ice_block':(5,'BLOCK'), 'icecrystal':(6,'CRYSTAL'),
    'ice_spike':(6,'CRYSTAL'), 'lava01':(7,'FISSURE'), 'lava02':(8,'CALDERA'),
    'ice_carbon':(9,'CARBON'), 'mineable':(10,'ORE'), 'mineable02':(11,'ORE2'),
    'mineable_plain':(1,'ROCK'), 'uranium':(12,'URANIUM'), 'pumice':(1,'ROCK'),
    'nomad01':(0,'SHELL'), 'nomad02':(0,'SHELL2'), 'badlands':(0,'OBSIDIAN'),
    'planet_frag':(0,'CRUST'),
}


def finish(key):
    return FINISH[key.rsplit('_',1)[0]]


def unpack(colour):
    # Quantisation matches the GPU path. RGB stays close to white for clients
    # using the fixed-function diffuse stream.
    colour[:,:2] = np.clip((colour[:,:2]*255-224)/31,0,1)
    colour[:,2] = 0


# Keep the original Badlands 3DBs. Their planar normals give a single glint per facet.
MODELS = {
    'ice_carbon_10':('02E',128),'ice_carbon_30':('02F',400),
    'ice_carbon_60':('02G',656),'ice_carbon_90':('02H',848),
    'ice_spike_50':('01F',464),'ice_spike_125':('01G',800),'ice_spike_200':('01H',1120),
    'mineable_10':('07A',192),'mineable_30':('07B',416),'mineable_60':('07C',672),'mineable_90':('07D',896),
    'mineable02_30':('07F',416),'mineable02_60':('07G',672),'mineable02_90':('07H',896),
    'mineable_plain_10':('06A',160),'mineable_plain_30':('06B',336),
    'mineable_plain_60':('06C',592),'mineable_plain_90':('06D',800),
    'uranium_30':('08F',416),'uranium_60':('08G',688),'uranium_90':('08H',896),
    'planet_frag_10':('04E',144),'planet_frag_30':('04F',336),
    'planet_frag_60':('04G',576),'planet_frag_90':('04H',784),
    'nomad01_10':('09A',176),'nomad01_30':('09B',368),'nomad01_60':('09C',576),
    'nomad01_90':('09D',672),'nomad01_200':('10A',1152),
    'nomad02_10':('09E',192),'nomad02_30':('09F',368),'nomad02_60':('09G',624),
    'nomad02_90':('09H',752),'nomad02_200':('10E',1120),
    'pumice':('10H',96)
}


def needles(points,faces,grid):
    # Retail has a six-vertex shaft and twelve open, four-vertex tips. Close
    # each root into the shaft without bridging the empty space between tips.
    groups = []
    for face in faces:
        group = set(face)
        for other in groups[:]:
            if group.intersection(other):
                group.update(other)
                groups.remove(other)
        groups.append(group)
    parts = sorted([points[sorted(g)] for g in groups],key=len,reverse=True)
    assert [len(g) for g in parts]==[6]+[4]*12
    core = parts[0][np.argsort(parts[0][:,2])]
    axis = np.stack([core[0],core[1:5].mean(axis=0),core[5]])
    field = np.full(grid.shape[1:],np.inf,np.float32)
    for i,part in enumerate(parts):
        if i:
            z = part[:,2].mean()
            stem = np.array([np.interp(z,axis[:,2],p) for p in axis.T])
            part = np.vstack((part,stem+[0,0,1.3],stem-[0,0,1.3]))
        wall = np.full_like(field,-np.inf)
        for x,y,z,d in ConvexHull(part).equations.astype(np.float32):
            np.maximum(wall,grid[0]*x+grid[1]*y+grid[2]*z+d,out=wall)
        np.minimum(field,wall-(.22 if i else .45),out=field)
    return field,np.zeros_like(field)


def shape(key,grid,field):
    family = key.rsplit('_',1)[0]
    x,y,z = grid
    phase = MODELS[key][1]*.031
    fault = .66*np.sin(.25*x+.17*z+phase)+.39*np.cos(.38*y-.23*z)
    bed = y+.31*x+.16*z+fault
    cross = x-.27*y-.38*z+.7*fault
    mask = np.zeros_like(field)
    if family=='ice_carbon':
        seam = bed-3+.21*z
        field += 1.22*np.tanh(seam)+2.25*np.maximum(0,1-abs(seam)*.35)
        field += .88*np.maximum(0,1-abs(bed+8)*.46)
        field -= 1.4*np.exp(-((cross+9)/6)**2-((bed-12)/9)**2)
        mask = np.clip(1-abs(seam-2.8)/4,0,1)
    elif family=='mineable':
        vein = bed-.35*z-2-1.6*np.cos(.18*cross)
        field += 2.45*np.maximum(0,1-abs(vein)/5)+.78*np.tanh(vein+5)
        field += .88*np.sin(.41*cross+.22*bed)*np.sin(.22*y+.14*z)
        mask = np.clip(1.3-abs(vein)/3.7,0,1)
    elif family=='mineable02':
        vein = cross+.08*z-2+2*np.sin(.18*bed)
        field += 1.94*np.maximum(0,1-abs(vein+4)/3.4)+2.3*np.maximum(0,1-abs(vein-4)/3.8)
        field += 1.22*np.tanh(.53*(bed+9))+.63*fault
        mask = np.clip(1.2-abs(vein)/3.1,0,1)
    elif family=='mineable_plain':
        field -= 2.2*np.exp(-((bed+7)/6)**2-((cross-12)/9)**2)
        field += 1.15*np.tanh(.84*(bed-9))+.91*np.sin(.28*cross)*np.cos(.19*bed-.21*z)
        field += .74*np.tanh(cross+13)+.6*fault
    elif family=='uranium':
        split = cross+.45*y+1.35*np.sin(.24*z)
        field += 2.98*np.maximum(0,1-abs(split)*.3)+.91*np.tanh(.76*(bed+6))
        field -= 1.46*np.exp(-((split+8)/6)**2)
        field += .76*fault
        mask = np.clip(1-abs(split)*.19,0,1)
    elif family=='planet_frag':
        crust = y+.009*(x*x+z*z)+.15*x+fault
        field += 1.13*np.tanh(.73*(crust-10))-.97*np.tanh(.71*(crust+3))
        field += 1.32*np.maximum(0,1-abs(crust+13)/3.2)
        field += .73*np.sin(.42*crust+.13*cross)*np.cos(.26*cross+.22*z)
    elif family.startswith('nomad'):
        # Sweeping carapace ribs and a tapered return, varying with plate size.
        a = z+.29*x+3.1*np.sin(.096*x+phase)
        if family=='nomad02':
            a = x-.42*z+2.7*np.sin(.14*z+phase)
            field -= 2.3*np.exp(-((a+10)/3.7)**2)*np.clip(.6+.055*z,0,1)
            field += 1.34*np.maximum(0,1-abs(a-12)*.28)
        rib = abs(a)-5.8-.11*x
        field -= 1.9*np.exp(-(rib/3.3)**2)
        field += 1.15*np.exp(-((rib-4.1)/2.1)**2)
        field += .62*np.sin(.33*x+.26*z+.14*y)
        mask = np.clip(1-abs(rib-4.15)*.37,0,1)
    elif family=='badlands':
        shear = x-.21*y+.14*z
        field += .77*np.tanh(.8*(y+.95*x-7))+.86*np.tanh(shear+1.3)
        field += .72*np.maximum(0,1-abs(z-.31*y+2)/2.7)
        field += .45*fault
    elif family=='pumice':
        field += 2.5*np.maximum(0,1-abs(cross-3)/5)*np.clip((z-5)*.11,0,1)
        field += 1.22*np.sin(.21*cross+.24*z)*np.cos(.27*bed)
    else:
        raise ValueError(family)
    return field,mask
