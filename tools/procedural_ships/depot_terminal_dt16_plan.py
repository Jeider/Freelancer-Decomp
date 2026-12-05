"""Dimensioned DT16 assembly proposal; reads native cargo, writes only design notes."""
import hashlib
import html
import json
import math
import shutil
from pathlib import Path

from ship_collision_audit import sur_parts, surface


ROOT = Path(__file__).resolve().parents[2]
TOPIC = ROOT / 'out/ship_design/depot_terminal'
OUT = TOPIC / 'analysis/dt16_assembly'
DATA = Path('D:/Games/FL_MOD/DATA')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def diagram(plan):
    """Plain SVG construction diagram, not a generated concept or model render."""
    width = plan['body']['width']
    depth = plan['body']['depth']
    scale = 3.0
    lines = ['<svg xmlns="http://www.w3.org/2000/svg" width="1400" height="1040" viewBox="0 0 1400 1040">',
             '<defs><marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 Z" fill="#208178"/></marker></defs>',
             '<style>text{font-family:Arial,sans-serif;fill:#25353b} .small{font-size:13px} .label{font-size:15px} .title{font-size:22px;font-weight:bold} .dim{stroke:#208178;stroke-width:1.5;marker-start:url(#arrow);marker-end:url(#arrow)}</style>',
             '<rect width="1400" height="1040" fill="#f4f3ed"/>']

    def label(x, y, text, kind='label', anchor='start'):
        lines.append(f'<text x="{x:.2f}" y="{y:.2f}" class="{kind}" text-anchor="{anchor}">{html.escape(text)}</text>')

    def rect(x, y, w, h, fill, stroke='#53636b', extra=''):
        lines.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{fill}" stroke="{stroke}" {extra}/>')

    def poly(points, fill, stroke='#53636b', extra=''):
        coords = ' '.join(f'{x:.2f},{y:.2f}' for x, y in points)
        lines.append(f'<polygon points="{coords}" fill="{fill}" stroke="{stroke}" {extra}/>')

    def line(x1, y1, x2, y2, extra='stroke="#53636b"'):
        lines.append(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" {extra}/>')

    label(45, 37, 'DT16 — предварительная размерная схема сборки', 'title')
    label(45, 62, 'Арт выбран. Метры ниже — предложение для макета; геометрия, SUR и игровая механика ещё не созданы.')
    label(80, 104, 'План: 6 приёмных + 6 выдающих мест', 'title')
    px = lambda x: 355 + scale * x
    pz = lambda z: 320 - scale * z
    half_w, half_d = width / 2, depth / 2
    cut = 14.0
    contour = [(-half_w+cut,-half_d),(half_w-cut,-half_d),(half_w,-half_d+cut),
               (half_w,half_d-cut),(half_w-cut,half_d),(-half_w+cut,half_d),
               (-half_w,half_d-cut),(-half_w,-half_d+cut)]
    poly([(px(x),pz(z)) for x,z in contour], '#d7dcda')
    rect(px(-35),pz(half_d),70*scale,depth*scale,'#c0cbc7')
    for bay in plan['bays']:
        x0,x1 = bay['opening_x']
        z0,z1 = bay['opening_z']
        rect(px(x0),pz(z1),(x1-x0)*scale,(z1-z0)*scale,'#3b4548','#e5b25c')
        hidden = bay['hidden_envelope_x']
        rect(px(hidden[0]),pz(z1),(hidden[1]-hidden[0])*scale,(z1-z0)*scale,
             '#5ca6bf','#367c93','fill-opacity="0.28" stroke-dasharray="5 3"')
        side = -1 if bay['role']=='intake' else 1
        label(px(side*77),pz(bay['z_center'])+4,bay['id'],'small','middle')
        if bay['index'] == 3:
            start,end = bay['mouth_center'],bay['hidden_center']
            if bay['role']=='dispatch':
                start,end=end,start
            line(px(start[0]),pz(bay['z_center']),px(end[0]),pz(bay['z_center']),
                 'stroke="#208178" stroke-width="2" marker-end="url(#arrow)"')
    tower = plan['tower']
    rect(px(-12),pz(half_d),24*scale,24*scale,'#b7b1a3')
    rect(px(-9),pz(half_d),18*scale,16*scale,'none','#756c57','stroke-dasharray="3 2"')
    label(px(0),pz(half_d)-12,'корма / башня','small','middle')
    lines.append(f'<circle cx="{px(0)}" cy="{pz(0)}" r="39" fill="none" stroke="#8c7873" stroke-dasharray="5 4"/>')
    label(px(0),pz(0)+5,'нижний узел','small','middle')
    rect(px(-16),pz(-half_d),32*scale,3*scale,'#b9bcae')
    label(px(0),pz(-half_d)-10,'глухой круг / перед','small','middle')
    line(px(-half_w),554,px(half_w),554,'class="dim"')
    label(355,578,f'Ширина корпуса {width:.2f} м','label','middle')
    line(53,pz(half_d),53,pz(-half_d),'class="dim"')
    label(64,315,f'{depth:.2f} м','small')
    label(80,606,'Синие пунктиры — места груза под крышей; они не являются верхними отверстиями.','small')

    label(760,104,'Разрез через пару грузовых каналов','title')
    label(760,130,'Только коробочные габариты, без проверки готовой сетки.','small')
    cx = lambda x: 1040 + scale*x
    cy = lambda y: 310 - scale*y
    rect(cx(-half_w),cy(0),width*scale,20*scale,'#d7dcda')
    for side in (-1,1):
        lo,hi = sorted([side*35,side*(35+plan['cargo']['visual_size_station'][0])])
        rect(cx(lo),cy(0),(hi-lo)*scale,18*scale,'#f4f3ed')
    rect(cx(-35),cy(-3),70*scale,15*scale,'#f4f3ed')
    half = plan['cargo']['conservative_half_station']
    for side in (-1,1):
        bay = next(b for b in plan['bays'] if b['side']==side)
        for key,color,dash in [('mouth_center','#63a28c','stroke-dasharray="4 3"'),
                               ('seated_center','#ddad60',''),('hidden_center','#77b0c1','stroke-dasharray="5 3"')]:
            x,y,_ = bay[key]
            rect(cx(x-half[0]),cy(y+half[1]),2*half[0]*scale,2*half[1]*scale,
                 color,'#53636b',dash+' fill-opacity="0.55"')
        start,end=bay['seated_center'],bay['hidden_center']
        if bay['role']=='dispatch':
            start,end=end,start
        line(cx(start[0]),cy(start[1]),cx(end[0]),cy(end[1]),
             'stroke="#208178" stroke-width="2" marker-end="url(#arrow)"')
    line(cx(-half_w),cy(-18),cx(half_w),cy(-18),'stroke="#283d45" stroke-width="2"')
    label(760,225,'1. Груз выровнен над отверстием; низ на 0,10 м выше палубы.','small')
    label(760,250,'Приём: вниз 18 м, внутрь 32,12 м. Выдача: обратный путь.','small')
    label(760,408,'Потолок канала: −3 м. Пол: −18 м. Низ корпуса: −20 м.','small')
    label(760,433,f'Запас над грузом {plan["checks"]["headroom"]:.2f} м; между встречными объёмами {plan["checks"]["opposing_gap"]:.2f} м.','small')
    label(760,458,'Путь не пересекается стенками, опорами башни или нижнего узла.','small')
    label(760,483,'Скрытие перед удалением проверить с камер: 2 м под крышей сами по себе','small')
    label(760,503,'не доказывают, что контейнер не виден под острым углом.','small')
    label(760,544,'Зелёный: над палубой. Охра: в колодце. Синий: под крышей.','small')

    label(80,650,'Профиль: высота и расположение узлов', 'title')
    sz = lambda z: 355 + 3*z
    sy = lambda y: 795 - 3*y
    rect(sz(-half_d),sy(0),depth*3,20*3,'#c9d0ce')
    a,b = half_d-16,half_d
    profile = [(a,0),(b,0),(b,37),(b-6,40),(a-5,40),(a-8,34),(a-8,30),(a,25),(a+2,22),(a,18)]
    poly([(sz(z),sy(y)) for z,y in profile],'#b7b1a3')
    rect(sz(a-2),sy(21),18*3,5*3,'#92998e')
    pod = [(-8,-20),(8,-20),(8,-25),(13,-30),(12,-37),(5,-45),(0,-48),(-5,-45),(-12,-37),(-13,-30),(-8,-25)]
    poly([(sz(z),sy(y)) for z,y in pod],'#b7b1a3')
    line(sz(0),sy(-48),sz(0),sy(-53),'stroke="#53636b" stroke-width="3"')
    lines.append(f'<ellipse cx="{sz(-half_d-1.5):.2f}" cy="{sy(-10):.2f}" rx="4.5" ry="48" fill="#b9bcae" stroke="#53636b"/>')
    line(615,sy(40),615,sy(0),'class="dim"')
    label(628,735,'40 м','small')
    line(685,sy(40),685,sy(-53),'class="dim"')
    label(700,850,'≈93 м','small')
    label(80,1000,'Корпус: около 178 × 124 × 20 м. Башня: 40 м над палубой. Нижний узел: 28 + 5 м ниже днища.','small')
    label(810,690,'Неизменные условия сборки', 'title')
    for i,text in enumerate([
        '• Башня сзади, рубка выступает вперёд.',
        '• Основная крыша ровная, без постамента.',
        '• Круг спереди закрыт: стыковки и цифры нет.',
        '• Нижний узел крепится под центром днища.',
        '• Вырез в плане 30,068 × 9,959 м.',
        '• Скрытая коллизия учитывает SUR груза.',
        '• DT16 выбран по виду, не по точным метрам.',
        '• Каналы и подходы проверяются на модели.']):
        label(810,728+i*30,text,'label')
    lines.append('</svg>')
    (OUT/'layout.svg').write_text('\n'.join(lines)+'\n',encoding='utf8')


def main():
    assert shutil.disk_usage(ROOT).free > 8*1024**3
    OUT.mkdir(parents=True,exist_ok=True)
    record = json.loads((TOPIC/'analysis/container_audit.json').read_text(encoding='utf8'))
    cargo = DATA/record['path']
    collision = cargo.with_suffix('.sur')
    assert sha(cargo)==record['sha256']
    visual = record['render_stats']
    low,high = visual['min'],visual['max']
    center = [(a+b)/2 for a,b in zip(low,high)]
    hulls = []
    for _,chunks in sur_parts(collision.read_bytes()):
        for tag,blob in chunks:
            if tag==b'surf':
                hulls.extend(surface(blob)['hulls'])
    assert hulls
    collision_low = [min(h['bounds'][0][i] for h in hulls) for i in range(3)]
    collision_high = [max(h['bounds'][1][i] for h in hulls) for i in range(3)]
    native_half = [max(abs(min(low[i],collision_low[i])-center[i]),
                       abs(max(high[i],collision_high[i])-center[i])) for i in range(3)]
    half = [native_half[2],native_half[1],native_half[0]]
    breadth,height,length = visual['dimensions']
    old = json.loads((TOPIC/'analysis/outpost_six_bays/layout_dimensions.json').read_text(encoding='utf8'))
    previous = next(v for v in old['variants'] if v['id']=='DT06')
    depth,width = previous['overall_depth'],previous['overall_width']
    core = 70.0
    floor,ceiling = -18.0,-3.0
    clearance,cover = 0.1,2.0
    mouth_y = half[1]+clearance
    seated_y = floor+half[1]+clearance
    mouth_x = core/2+length/2
    travel = length/2+half[0]+cover
    hidden_x = mouth_x-travel
    bays=[]
    for side,role,prefix in [(-1,'intake','I'),(1,'dispatch','O')]:
        for well in previous['wells']:
            z0,z1 = well['z_min']-depth/2,well['z_max']-depth/2
            z = (z0+z1)/2
            bays.append(dict(id=f'{prefix}{well["index"]:02d}',index=well['index'],role=role,side=side,
                opening_x=sorted([side*core/2,side*(core/2+length)]),opening_z=[z0,z1],z_center=z,
                mouth_center=[side*mouth_x,mouth_y,z],seated_center=[side*mouth_x,seated_y,z],
                hidden_center=[side*hidden_x,seated_y,z],
                hidden_envelope_x=[side*hidden_x-half[0],side*hidden_x+half[0]]))
    headroom = ceiling-(seated_y+half[1])
    gap = 2*(hidden_x-half[0])
    channel_width = 2*(half[2]+clearance)
    assert len(bays)==12 and headroom>0 and gap>0
    assert math.isclose(mouth_y-seated_y,18.0)
    for bay in bays:
        assert max(abs(x) for x in bay['hidden_envelope_x']) <= core/2-cover+1e-8
        assert bay['opening_z'][0]>-depth/2 and bay['opening_z'][1]<depth/2
    pitch = min(bays[i+1]['z_center']-bays[i]['z_center'] for i in range(5))
    assert pitch>channel_width
    result=dict(status='proposal_for_blockout_not_accepted_dimensions',selected_art='DT16',
        selected_art_sha256='264b3155f346b1eba483b35707d51e8d7588678c268d602f25ad05862d8906de',
        units='native model units, treated as metres for the blockout',
        axes=dict(x='right in top plan; intake negative, dispatch positive',y='up; deck is zero',
                  z='aft positive; front circle at negative Z',origin='centre of main deck'),
        cargo=dict(path=str(cargo),sha256=sha(cargo),sur_path=str(collision),sur_sha256=sha(collision),
                   native_visual_min=low,native_visual_max=high,native_visual_center=center,
                   visual_size_station=[length,height,breadth],native_collision_min=collision_low,
                   native_collision_max=collision_high,conservative_half_station=half,
                   nominal_visible_opening=[length,breadth]),
        body=dict(width=width,depth=depth,thickness=20,closed_central_band=core,
                  outer_shoulder_per_side=(width-core-2*length)/2,front_service_reservation=24,
                  aft_service_reservation=12,mid_row_separator=10,normal_separator=2.5,end_margin=4),
        previous_trial=dict(core_width=previous['core_width'],outer_shoulder=4,
                            note='Earlier dock-era trial, not selected model geometry. DT16 proposal redistributes the same total width.'),
        cargo_path=dict(floor=floor,ceiling=ceiling,clearance=clearance,cover=cover,
                        vertical_travel=18,inward_travel=travel,hidden_channel_width=channel_width,
                        intake_order=['mouth','seated','hidden'],dispatch_order=['hidden','seated','mouth']),
        tower=dict(height=40,footprint=[18,16],head=[24,24],head_forward_overhang=8,
                   base_z=[depth/2-16,depth/2],head_z=[depth/2-24,depth/2]),
        lower_module=dict(center_x=0,center_z=0,neck_diameter=16,max_diameter=26,
                          solid_length_below_hull=28,antenna_length=5),
        front_circle=dict(diameter=32,center_y=-10,front_projection=3,function='solid, no dock'),
        total_height=93,bays=bays,
        checks=dict(headroom=headroom,opposing_gap=gap,hidden_partition_min=pitch-channel_width,
                    all_12_boxes_fit=True,exact_mesh_collision_checked=False,visual_occlusion_checked=False,
                    carrier_clearance_checked=False,installed=False),
        assumptions=['Dimensions other than cargo measurements and six-per-side count are draft blockout choices.',
                     'DT16 PNG has 3+4 bays per side; build the user-requested 3+3, retaining the selected overall form.',
                     'SVG is a numerical diagram, not a new selected concept or 3D model.',
                     '2m cover does not prove hiding from every view; check occlusion before despawn.',
                     'Native centre and HPs are preserved; transforms must account for asymmetric native bounds.'])
    image = TOPIC/'concepts/round_09/DT16.png'
    assert sha(image)==result['selected_art_sha256']
    (OUT/'dimensions.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    diagram(result)
    page=['<!doctype html><meta charset="utf-8"><title>DT16 — задание на сборку</title>',
          '<style>body{max-width:1450px;margin:auto;padding:28px;background:#1b242c;color:#e5e9ec;font:17px/1.6 system-ui}a{color:#b6d2d7}img{width:100%;height:auto}.path{font:13px monospace;overflow-wrap:anywhere}</style>',
          '<h1>DT16 выбран для сборки</h1>',
          '<p>Арт — утверждённый визуальный ориентир. Размерная схема — проверяемое предложение для первого макета.</p>',
          '<p>Поправка для сборки: нужны 6+6 мест, по две тройки на борту. В PNG нижние группы имеют лишнюю четвёртую ячейку; её не переносить в модель.</p>']
    for path in [TOPIC/'DT16_BUILD_SPEC.md',TOPIC/'SELECTED_CONCEPT.md',OUT/'README.md']:
        page.append(f'<p class="path"><a href="{path.as_uri()}">{html.escape(str(path))}</a></p>')
    page.append(f'<h2>Выбранный арт</h2><a href="{image.as_uri()}"><img src="{image.as_uri()}" alt="Выбран DT16"></a>')
    svg=OUT/'layout.svg'
    page.append(f'<h2>Размерная схема</h2><a href="{svg.as_uri()}"><img src="{svg.as_uri()}" alt="Расчётная схема DT16"></a>')
    page.append(f'<p class="path">{html.escape(str(svg))}</p>')
    (OUT/'index.html').write_text('\n'.join(page)+'\n',encoding='utf8')
    print(json.dumps(dict(width=width,depth=depth,cargo_half=half,inward_travel=travel,
                         headroom=headroom,opposing_gap=gap,partition=pitch-channel_width),indent=2))


if __name__=='__main__':
    main()
