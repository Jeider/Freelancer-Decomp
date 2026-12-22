"""Plan of the piloting band, drawn from the actual SUR solids and original meshes."""
import json
import sys

import numpy as np
from scipy.spatial import ConvexHull

from sphere_power_export import TOPIC,sur_check


def xy(point):
    x,y,z = point
    return 800+(1650-z)*.077,555+(x+24750)*.077


def outline(points):
    p = np.array([xy(v) for v in points])
    ids = ConvexHull(p).vertices
    return ' '.join('%.1f,%.1f'%tuple(q) for q in p[ids])


def strip(hull,pos):
    # Clip each convex leaf to the full height of the entry and exit.
    points = hull.points + pos
    sides = hull.simplices
    a = points[sides.ravel()]
    b = points[np.roll(sides,1,axis=1).ravel()]
    keep = [points[abs(points[:,1])<=1650]]
    for y in [-1650,1650]:
        cross = (a[:,1]<y)&(b[:,1]>y) | (a[:,1]>y)&(b[:,1]<y)
        x,d = a[cross],b[cross]-a[cross]
        keep.append(x+d*((y-x[:,1])/d[:,1])[:,None])
    return np.vstack(keep)


def draw(out):
    data = json.loads((out/'context.json').read_text())
    manifest = json.loads((out/'manifest.json').read_text())
    source = np.load(out/'source/context.npz')
    svg = ['''<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1080" viewBox="0 0 1600 1080">
    <defs><pattern id="cells" width="127.05" height="127.05" x="291.8" y="173.85" patternUnits="userSpaceOnUse"><path d="M0 127V0H127" stroke="#30434e" fill="none"/></pattern></defs>
    <rect width="1600" height="1080" fill="#09141e"/>
    <g font-family="Segoe UI, sans-serif" fill="#eefaff">
    <text x="56" y="60" font-size="32" font-weight="600">План зала лаборатории</text>
    <text x="1540" y="58" font-size="22" text-anchor="end" fill="#a2c2d0">Вид сверху　 /　высота от −1650 до +1650 м</text>
    <rect x="292" y="174" width="1016" height="762" fill="#10212a" stroke="#526978" stroke-width="2"/>
    <rect x="292" y="174" width="1016" height="762" fill="url(#cells)"/>
    <g fill="#163a3c" stroke="#59c1af" stroke-width="2">
    <path d="M52 682H746V936H52" />
    <path d="M1548 809H927V936H1548" />
    <path d="M1548 428H1181V555H1548" fill="#1e303c" stroke="#5d7f8e"/>
    </g>''']
    lab = xy((-25500,-500,4000))
    svg.append('<circle cx="%.1f" cy="%.1f" r="154" fill="#174344" stroke="#71dcc2" stroke-width="2"/>'%lab)
    for row in manifest['sections']:
        path = out/'assets'/row['sur']['file']
        (_,chunks), = sur_check.read_sur(path.read_bytes())
        for _,hull in sur_check.leaf_hulls(dict(chunks)[b'surf']):
            pts = strip(hull,np.array(row['position']))
            if len(pts)>2:
                svg.append(f'<polygon points="{outline(pts)}" fill="#80b3cc" stroke="#bddced" stroke-width="1"/>')
    for row in data['previous']:
        pts = source[row['archetype']][:,:,:3].reshape(-1,3)@np.array(row['matrix']).T + row['position']
        svg.append(f'<polygon points="{outline(pts)}" fill="none" stroke="#ffbf64" stroke-width="2.8" stroke-dasharray="9 5"/>')
    for row in data['models']:
        if row['name'].startswith(('sphere_core','sphere_transport','sphere_shipping')):
            pts = source[row['model']][:,:,:3].reshape(-1,3)@np.array(row['matrix']).T + row['position']
            svg.append(f'<polygon points="{outline(pts)}" fill="#485465" stroke="#94a1aa"/>')
    for row in data['models']:
        if row['name'].startswith(('lab_shield','sphere_laboratory')):
            svg.append('<circle cx="%.1f" cy="%.1f" r="4" fill="white"/>'%xy(row['position']))
    svg.append('''<g font-size="24" font-weight="600" text-anchor="middle">
    <text x="360" y="108">B · Боковой</text>
    <text x="862" y="108">M · Средний</text>
    <text x="1102" y="108">K · Пролёт</text>
    <text x="619" y="450">Лаборатория</text>
    <text x="619" y="544" fill="#86e4d4" font-size="21">Бой · R 2000 м</text>
    <text x="163" y="791" fill="#8de5d3">← Выход</text>
    <text x="1430" y="878" fill="#8de5d3">← Вход</text>
    <text x="1430" y="500" fill="#aac0cb" font-size="21">Шлюзы</text>
    </g>
    <g font-size="21" fill="#b9ccd4">
    <path d="M62 1021h55" stroke="#80b3cc" stroke-width="13"/><text x="133" y="1028">Новые SUR в полосе полёта</text>
    <path d="M480 1021h55" stroke="#ffbf64" stroke-width="3" stroke-dasharray="9 5"/><text x="548" y="1028">Границы прежних блоков на всех высотах</text>
    <path d="M1007 1021h55" stroke="#59c1af" stroke-width="6"/><text x="1076" y="1028">Свободно от K, M и B</text>
    <path d="M1380 1013v10h127v-10" stroke="#adcedb" stroke-width="2" fill="none"/><text x="1443" y="1005" text-anchor="middle">1650 м</text>
    </g></g></svg>''')
    (out/'review/Clearance.svg').write_text('\n'.join(svg),encoding='utf8')


if __name__=='__main__':
    draw(TOPIC/f'gk_{int(sys.argv[1]):02d}')
