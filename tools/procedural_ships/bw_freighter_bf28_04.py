"""BF28 rebuilt from shared SIDE/TOP/REAR sections; no perspective tracing.

Every view uses the same XYZ mesh. Only native glazing/frame are copied.
This is an untextured volume study, without export or rig work.
"""
import copy
import hashlib
import json
import shutil
from pathlib import Path

import numpy as np

import bw_freighter_bf28 as mesh

ROOT = mesh.ROOT
TOPIC = mesh.TOPIC
OUT = TOPIC / 'prototypes/bf28_04'
ANALYSIS = TOPIC / 'analysis/bf28_volume_04'
ART = TOPIC.parent / 'concepts/round_07/bw_freighter_BF28_sheet.png'
B = mesh.B
P = mesh.P
OBJECTS = []

# z, roof half-width, roof height, maximum half-width, shoulder height,
# belt top, belt bottom, keel bottom. SIDE supplies z/y; TOP supplies width.
SECTIONS = np.array([
    [-20.8125, .08, .22, .20, .12, .02, -.12, -.18],
    [-18.0, .38, .62, .62, .36, .10, -.35, -.45],
    [-15.0, .85, 1.24, 1.32, .88, .45, -.55, -.65],
    [-14.58, 1.30, 1.34, 1.54, 1.14, .45, -.55, -.62],
    [-12.03, 1.33, 1.34, 1.85, 1.12, .60, -.60, -.65],
    [-10.40, 1.52, 2.45, 2.32, 1.65, .60, -.60, -.75],
    [-7.65, 1.75, 2.55, 3.35, 1.95, .60, -.60, -.85],
    [-3.50, 2.65, 6.90, 5.05, 5.40, .60, -.60, -4.15],
    [5.80, 2.65, 6.90, 5.05, 5.40, .60, -.60, -4.15],
    [8.50, 2.75, 3.90, 4.45, 2.80, .60, -.60, -4.15],
    [10.10, 2.60, 3.80, 4.00, 2.90, .60, -.60, -2.80],
])
SIDE_SLOPE = .23
BELLY_SLOPE = .80


def add(name, builder, **tags):
    groups = builder.groups() if isinstance(builder, B) else builder
    OBJECTS.append(dict(name=name, groups=groups, **tags))


def at(z, column):
    return np.interp(z, SECTIONS[:, 0], SECTIONS[:, column])


def section(row):
    z, roof, height, width, shoulder, belt, lower, bottom = row
    shoulder_width = width - SIDE_SLOPE * (shoulder - belt)
    bottom_width = max(.04, width + BELLY_SLOPE * (bottom - lower))
    xy = [[-roof,height], [roof,height], [shoulder_width,shoulder],
          [width,belt], [width,lower], [bottom_width,bottom],
          [-bottom_width,bottom], [-width,lower], [-width,belt],
          [-shoulder_width,shoulder]]
    return np.c_[xy, np.full(len(xy),z)]


def clip(poly, axis, value, keep_high):
    result = []
    for a, b in zip(poly, poly[1:]+poly[:1]):
        da, db = a[axis]-value, b[axis]-value
        ina = da >= -1e-9 if keep_high else da <= 1e-9
        inb = db >= -1e-9 if keep_high else db <= 1e-9
        if ina:
            result.append(a)
        if ina != inb:
            result.append(a+(b-a)*da/(da-db))
    return result


def refine(loop):
    points = []
    loop = np.asarray(loop, float)
    for a, b in zip(loop, np.roll(loop,-1,axis=0)):
        t = [0.0]
        if abs(b[0]-a[0]) > 1e-9:
            t += [(z-a[0])/(b[0]-a[0]) for z in SECTIONS[:,0]
                  if 1e-8 < (z-a[0])/(b[0]-a[0]) < 1-1e-8]
        points += [a+(b-a)*v for v in sorted(set(t))]
    return np.array(points)


def surface(builder, outline, mapping, normal, holes=()):
    points, triangles, loops = mesh.planar_mesh(refine(outline), [refine(h) for h in holes])
    for tri in triangles:
        pieces = [list(points[tri])]
        for z in SECTIONS[:,0]:
            split = []
            for poly in pieces:
                if min(p[0] for p in poly)+1e-8 < z < max(p[0] for p in poly)-1e-8:
                    split += [clip(poly,0,z,True),clip(poly,0,z,False)]
                else:
                    split.append(poly)
            pieces = [p for p in split if len(p)>2]
        for poly in pieces:
            builder.face(mapping(np.array(poly)),P,normal=normal)
    return loops


def flank(points, sign=1, depth=0):
    z, y = points[:,0], points[:,1]
    x = at(z,3) - SIDE_SLOPE*(y-at(z,5)) - depth
    return np.c_[sign*x, y, z]


def belly(points, sign=1, depth=0):
    z, y = points[:,0], points[:,1]
    x = at(z,3) + BELLY_SLOPE*(y-at(z,6)) - depth
    return np.c_[sign*x, y, z]


def recess(builder, loop, mapping, depth, normal):
    outer = mapping(np.array(loop))
    inner = outer - np.array(normal)*depth
    mesh.bridge(builder,outer,inner,P,inward=True)
    shifted = lambda q: mapping(q)-np.array(normal)*depth
    surface(builder,loop,shifted,normal)


def native_window():
    source = TOPIC/'prototypes/bf28_03/geometry.json'
    data = json.loads(source.read_text('utf8'))
    for entry in data['objects']:
        if entry.get('native'):
            add(entry['name'],copy.deepcopy(entry['groups']),native=True,
                glass=entry.get('glass',False),category='Native window')


def hull():
    # Continuous closed envelope. Only the two flank patches and belly patches
    # are replaced by recessed versions; all share these same ring coordinates.
    builder = B()
    rings = [section(row) for row in SECTIONS]
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        omit = (2,8,4,6) if i >= 6 else ()
        # Primary frontal/roof/aft panels are made separately with real depths.
        if i in (6,7,8):
            omit += (0,)
        mesh.loft(builder,[a,b],caps=False,omit=omit)
    builder.face(rings[0],P,normal=(0,0,-1))
    builder.face(rings[-1],P,normal=(0,0,1))
    add('Continuous forebody shoulders waist and keel',builder,category='Primary hull')

    # The missing top surfaces join exact section edges, not floating strips.
    for i,name in [(6,'Frontal cargo ramp'),(7,'Cargo roof'),(8,'Aft cargo descent')]:
        a,b = SECTIONS[i:i+2]
        z0,z1 = a[0],b[0]
        outline = [[-a[1],z0],[a[1],z0],[b[1],z1],[-b[1],z1]]
        fn = lambda q,a=a,b=b: np.c_[q[:,0],np.interp(q[:,1],[a[0],b[0]],[a[2],b[2]]),q[:,1]]
        normal = np.array([0,1,-(b[2]-a[2])/(z1-z0)])
        normal /= np.linalg.norm(normal)
        margin = .22
        cuts = []
        ranges = [(z0+.22,(z0+z1)/2-.08),((z0+z1)/2+.08,z1-.22)] if i==6 else [(z0+.25,z1-.25)]
        for za,zb in ranges:
            wa,wb = np.interp([za,zb],[z0,z1],[a[1],b[1]])-margin
            cuts.append([[-wa,za],[wa,za],[wb,zb],[-wb,zb]])
        builder = B()
        loops = mesh.surface(builder,outline,fn,normal,cuts)
        for loop in loops[1:]:
            mesh.well(builder,loop,fn,normal,.06,P)
        add(name+' | fitted panel fields',builder,category='Primary hull')

    outline = [[r[0],r[4]] for r in SECTIONS[6:]]
    outline += [[r[0],r[5]] for r in SECTIONS[6:][::-1]]
    opening = [[-6.65,1.10],[-2.85,4.95],[4.55,4.95],[7.55,1.10]]
    panel = [[-5.20,2.15],[-2.60,4.68],[2.05,4.68],[-.90,2.15]]
    inset = [[-4.74,2.40],[-2.43,4.42],[1.43,4.42],[-1.15,2.40]]
    lower_outline = [[r[0],r[6]] for r in SECTIONS[6:]]
    lower_outline += [[r[0],r[7]] for r in SECTIONS[6:][::-1]]
    triangle = [[-3.20,-1.30],[.65,-1.30],[-1.10,-3.52]]
    for sign,label in [(-1,'Port'),(1,'Starboard')]:
        builder = B()
        fn = lambda q,sign=sign: flank(q,sign)
        loops = surface(builder,outline,fn,[sign,0,0],[opening])
        recess(builder,loops[1],fn,.64,[sign,0,0])
        add(label+' | Structural flank and closed chevron well',builder,category='Cargo flank')
        builder = B()
        fn = lambda q,sign=sign: flank(q,sign,.14)
        loops = surface(builder,panel,fn,[sign,0,0],[inset])
        recess(builder,loops[1],fn,.10,[sign,0,0])
        mesh.bridge(builder,fn(loops[0]),flank(loops[0],sign,.65),P)
        add(label+' | Raised field inside the common well',builder,category='Cargo flank')
        builder = B()
        for y in [1.45,2.30,3.15,4.00]:
            z0 = -.90 + (y-1.45)*1.02
            z1 = 7.55-(y-1.10)*(3.0/3.85)-.20
            q = refine([[z0,y-.09],[z1,y-.09],[z1-.12,y+.14],[z0+.18,y+.14]])
            back = flank(q,sign,.65)
            front = flank(q,sign,.24)
            front[:,1] -= .06
            mesh.bridge(builder,back,front,P)
            surface(builder,q,lambda p,sign=sign:flank(p,sign,.24)-[0,.06,0],[sign,0,0])
        add(label+' | Four louvers rooted in recess backing',builder,category='Cargo flank')
        builder = B()
        fn = lambda q,sign=sign: belly(q,sign)
        loops = surface(builder,lower_outline,fn,[sign,-.8,0],[triangle])
        recess(builder,loops[1],fn,.14,[sign,0,0])
        add(label+' | Tapered lower hull with triangular field',builder,category='Primary hull')

    # Cabin rear cover connects the native frame to the low neck.
    builder = B()
    front = [[-.27,2.48,-12.03],[.27,2.48,-12.03],[1.33,1.34,-12.03],[-1.33,1.34,-12.03]]
    back = [[-1.52,2.45,-10.40],[1.52,2.45,-10.40],[1.80,1.25,-10.40],[-1.80,1.25,-10.40]]
    mesh.loft(builder,[front,back])
    add('Native window to low neck transition',builder,category='Primary hull')
    builder = B()
    profile = [[-16.00,-.50],[-13.10,-.62],[-14.55,-2.48],[-15.70,-2.48]]
    mesh.slab(builder,profile,lambda p:np.c_[np.full(len(p),.20),p[:,1],p[:,0]],[1,0,0],.40)
    add('Single forebody keel',builder,category='Primary hull')


def wing_and_mount(sign):
    label = 'Port' if sign<0 else 'Starboard'
    plan = np.array([[4.30,-.75],[5.15,-.45],[9.55,4.60],[10.25,4.60],[10.25,6.80],[4.30,6.80]])
    fn = lambda q: np.c_[sign*q[:,0],1.65-.055*(q[:,0]-4.3),q[:,1]]
    builder = B()
    field = [[5.2,.65],[5.65,.85],[9.60,4.94],[9.60,6.22],[5.20,6.22]]
    mesh.slab(builder,plan,fn,[0,1,0],.38,P,[field])
    add(label+' | Swept trapezoid wing',builder,category='Wing')
    # Broad sloping fore-and-aft surfaces link the root, hull and engine body.
    builder = B()
    a = np.array([[3.95, .0, .25],[4.85,1.65,1.0],[6.35,1.54,1.55],[6.05,-.72,1.55],[4.25,-.75,.25]])
    b = a.copy();b[:,2] = [7.0,7.0,7.0,7.0,7.0]
    a[:,0]*=sign;b[:,0]*=sign
    mesh.loft(builder,[a,b])
    add(label+' | Continuous sloped engine saddle',builder,category='Engine mount')


def engine_ring(z,cx,cy,width,height,cut=.28):
    xy = [[-width*(1-cut),height],[width*(1-cut),height],
          [width,height*(1-cut)],[width,-height*(1-cut)],
          [width*(1-cut),-height],[-width*(1-cut),-height],
          [-width,-height*(1-cut)],[-width,height*(1-cut)]]
    return np.c_[np.array(xy)+[cx,cy],np.full(8,z)]


def engine(cx,cy,stations,label,small=False):
    builder = B()
    rings = [engine_ring(z,cx,cy,w,h,.32 if small else .42) for z,w,h in stations]
    mesh.loft(builder,rings,caps=False)
    # Closed intake and outlet wells: their material remains the same clay.
    for index,depth,direction in [(0,.40,-1),(-1,-.48,1)]:
        outer = rings[index]
        center = outer.mean(0)
        mouth = center+(outer-center)*.78
        bed = mouth+[0,0,depth]
        mesh.bridge(builder,outer,mouth,P,normal=(0,0,direction))
        mesh.bridge(builder,mouth,bed,P,inward=True)
        builder.face(bed,P,normal=(0,0,direction))
        if small:
            for offset in [-.85,-.42,0,.42,.85]:
                w = stations[index][1]*.70
                q = np.array([[cx-w,cy+offset-.055,bed[0,2]-direction*.1],
                              [cx+w,cy+offset-.055,bed[0,2]-direction*.1],
                              [cx+w,cy+offset+.055,bed[0,2]-direction*.1],
                              [cx-w,cy+offset+.055,bed[0,2]-direction*.1]])
                mesh.loft(builder,[q,q+[0,0,direction*.18]])
        else:
            for offset in [-1.65,-1.10,-.55,0,.55,1.10,1.65]:
                h = stations[index][2]*.68
                q=np.array([[cx+offset-.055,cy-h,bed[0,2]-direction*.1],
                            [cx+offset+.055,cy-h,bed[0,2]-direction*.1],
                            [cx+offset+.055,cy+h,bed[0,2]-direction*.1],
                            [cx+offset-.055,cy+h,bed[0,2]-direction*.1]])
                mesh.loft(builder,[q,q+[0,0,direction*.18]])
    add(label,builder,category='Engine')


def engines():
    for sign in (-1,1):
        engine(sign*5.40,-1.65,[(1.30,1.30,1.45),(1.65,1.55,1.60),
               (2.25,1.65,1.67),(8.35,1.65,1.67),(9.40,1.53,1.57),
               (9.80,1.32,1.43)],('Port' if sign<0 else 'Starboard')+' | Lower engine',True)
    engine(0,1.05,[(8.55,4.15,2.95),(9.30,4.15,2.95),(10.60,3.80,2.88),
           (11.00,3.72,2.82),(11.18,3.90,2.94),(11.65,3.90,2.94),
           (11.80,3.35,2.78),(13.55,2.87,2.60),(14.25,2.72,2.50)],
           'Central stepped engine integrated into aft hull')
    # Aft lowered service deck seen in TOP and REAR 3/4.
    builder=B()
    plan=[[-2.8,7.85],[2.8,7.85],[3.05,9.95],[-3.05,9.95]]
    fn=lambda q:np.c_[q[:,0],4.08-(q[:,1]-7.85)*.065,q[:,1]]
    mesh.slab(builder,plan,fn,[0,1,.065],.28,P,
              [[[-1.6,8.15],[1.6,8.15],[1.6,9.57],[-1.6,9.57]]])
    add('Lower aft deck above engine collar',builder,category='Primary hull')


def gallery():
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 280">',
           '<rect width="1200" height="280" fill="#242b33"/>']
    for col,(index,title) in enumerate([(5,'A — шея'),(6,'B — начало подъёма'),(7,'C — грузовой горб'),(9,'D — корма')]):
        ring=section(SECTIONS[index]);cx=150+300*col
        points=' '.join(f'{cx+v[0]*19:.2f},{186-v[1]*19:.2f}' for v in ring)
        svg += [f'<path d="M {cx} 25 V 266" stroke="#6d7680" stroke-dasharray="4 5"/>',
                f'<polygon points="{points}" fill="#5c7386" stroke="#f1c780" stroke-width="2"/>',
                f'<text x="{cx}" y="22" text-anchor="middle" font-family="sans-serif" font-size="17" fill="#fff">{title}</text>',
                f'<text x="{cx}" y="274" text-anchor="middle" font-family="sans-serif" font-size="14" fill="#c5ced7">Z = {SECTIONS[index,0]:g}</text>']
    svg.append('</svg>');(OUT/'sections.svg').write_text('\n'.join(svg),encoding='utf8')
    rows=[]
    for key,title,description in [
        ('side','Профиль','Высоты, длина крыши, передний подъём, нижний клин.'),
        ('top','Верх','Ширина тех же продольных сечений, стреловидность крыла и задний кожух.'),
        ('rear','Корма','Сужение крыши и днища, широкие плечи, треугольная компоновка двигателей.')]:
        src='../../analysis/bf28_volume_04/'+key+'_source.png'
        rows.append(f'<section><h2>{title}</h2><p>{description}</p><div class="pair"><figure><img src="{src}"><figcaption>BF28</figcaption></figure><figure class="clay"><img src="{key}.png"><figcaption>Одна общая модель /04</figcaption></figure></div><details><summary>Наложение без растяжения по осям</summary><p><input type="range" min="0" max="100" value="50" oninput="this.parentNode.nextElementSibling.lastElementChild.style.opacity=this.value/100"></p><div class="overlay"><img src="{src}"><img src="{key}.png" style="opacity:.5"></div></details></section>')
    for key,source,title in [('front_quarter','front','Передний 3/4'),('rear_quarter','rear_quarter','Задний 3/4')]:
        rows.append(f'<section><h2>{title}</h2><div class="pair"><figure><img src="../../analysis/bf28_volume_04/{source}_source.png"><figcaption>Объём и связь поверхностей в арте</figcaption></figure><figure class="clay"><img src="{key}.png"><figcaption>Новый корпус без текстур</figcaption></figure></div></section>')
    page='''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>BF28/04 — объём по пяти видам</title><style>
body{margin:24px auto;max-width:1550px;padding:0 22px;font:17px/1.5 system-ui;background:#20262d;color:#e8edf1}h1{font-size:30px}h2{font-size:23px}p{max-width:1150px;color:#bdc8d2}a{color:#f1c780}img{display:block;width:100%;height:auto}figure{margin:0}figcaption{padding:8px 12px;color:#b9c5cf}.pair{display:grid;grid-template-columns:1fr 1fr;align-items:center;gap:16px}.clay{background:#424951}section{margin:32px 0;padding-top:10px;border-top:1px solid #47515b}.overlay{position:relative;max-width:1100px}.overlay img:last-child{position:absolute;inset:0}summary{cursor:pointer}input{width:340px;max-width:100%}.note{border-left:3px solid #e8b86c;padding-left:16px}code{overflow-wrap:anywhere;font-size:14px}@media(max-width:850px){.pair{grid-template-columns:1fr}}
</style><h1>BF28/04 — один объём, пять видов</h1>
<p>/03 отклонён: линии одного 3/4 не задали правильный объём. Здесь профиль определяет высоту и длину, верх — ширину, корма — сечение. Обе перспективы проверяют, как плоскости соединяются. Во всех кадрах одна геометрия.</p>
<p class="note">Главное исправление: широкая цельная оболочка со скошенными плечами и днищем. Бортовая рама — часть этой оболочки вокруг закрытой ниши. Крыша уже корпуса; кормовой кожух и посадки двигателей продолжают его объём.</p>
<p><a href="../../analysis/bf28_volume_04/README.md">Полный разбор всех проекций и оговорённые расхождения</a> · <a href="bw_pir_freighter_bf28.blend">Blender</a></p>
<h2>Поперечные сечения новой модели</h2><p>Одинаковый масштаб. Это построенные сечения, а не извлечённый из картинки чертёж.</p><img src="sections.svg">
'''+''.join(rows)+'''
<p>Рисованные виды не полностью совпадают по положению малых двигателей и размеру заднего сопла. В модели выбрана единая компоновка; каждый вид сопоставляется с равномерным масштабом. Совпадение силуэта само по себе не подтверждает правильное понимание всех поверхностей.</p>
<p>Пока только серый черновик объёма и существующих вырезов. Окно с переплётами исходное. Дополнительные вырезы, UV, анимации и игровой экспорт отложены.</p>
<p><code>D:\\work\\Freelancer-Decomp\\out\\ship_design\\bw_family\\freighter\\prototypes\\bf28_04\\bw_pir_freighter_bf28.blend</code></p></html>'''
    (OUT/'index.html').write_text(page,encoding='utf8')


def main():
    assert shutil.disk_usage(ROOT).free > 2*1024**3
    OUT.mkdir(parents=True,exist_ok=True)
    native_window();hull()
    for sign in (-1,1):
        wing_and_mount(sign)
    engines()
    for entry in OBJECTS:
        for group in entry['groups']:
            group['corners']=np.asarray(group['corners'])
    count=sum(len(g['corners']) for o in OBJECTS for g in o['groups'])
    data=dict(objects=OBJECTS,sections=SECTIONS,section_rings=[section(r) for r in SECTIONS],
              art=ART.as_posix(),art_sha256=hashlib.sha256(ART.read_bytes()).hexdigest(),
              triangles=count,scope='Shared multiview volume study. No UV, rig or game exports.',
              source_views=['SIDE','TOP','REAR','FRONT 3/4','REAR 3/4'],
              analysis=(ANALYSIS/'README.md').as_posix())
    mesh.dump(OUT/'geometry.json',data)
    shutil.copyfile(TOPIC/'prototypes/bf28_03/authoring_controls.json',OUT/'authoring_controls.json')
    gallery()
    print(json.dumps(dict(triangles=count,objects=len(OBJECTS),output=str(OUT))))


if __name__=='__main__':
    main()
