"""Export series 03 separately. No installation, settings or game configuration."""
from concurrent.futures import ProcessPoolExecutor
import json
import secrets
import sys

from debris_large import X,Y,Z
from debris_large_series import OUT,TITLES,length,study
import debris_large_review as pilot
import debris_release as native
import debris_release_views as views

SWITCH = (0.,800.,1000000.)
TESTS = dict(pilot.TESTS)
TESTS.update({
    'D146': [('upper frame',(0,0,26),Y,False),('upper beam',(0,0,40),Y,True)],
    'D147': [('turn',(6,0,-9),Y,True),('low gap',(-20,0,-25),Y,False)],
    'D149': [('top channel',(38,0,23),Y,False),('back rail',(38,0,35),Y,True)],
    'D151': [('bore',(0,0,1),X,False)],
    'D155': [('bore',(0,0,0),Z,False)],
    'D156': [('half hoop',(-19,0,-40),Y,True),('between rims',(3,0,-22),Y,False)],
    'D158': [('branch gap',(54,0,8),Y,False),('top branch',(54,0,28),Y,True)],
    'D159': [('shaft',(15,0,12),Y,True),('top gap',(15,0,34),Y,False)],
    'D162': [('fork gap',(-29,0,-14),Y,False),('fork',(-29,0,-38),Y,True)],
    'D165': [('low gap',(10,0,-8),Y,False),('elbow',(10,0,22),Y,True)],
    'D166': [('deck gap',(-15,0,1),Y,False),('deck',(-15,0,31),Y,True)],
    'D170': [('brace',(28,0,10),Y,True),('gap',(15,0,-6),Y,False)],
    'D172': [('lower opening',(0,0,-6),Y,False),('girder',(0,0,15),Y,True)],
    'D175': [('axle',(0,0,0),X,False),('dish',(0,-30,0),X,True)],
    'D179': [('hub',(0,0,0),X,False),('belt',(0,-26,0),X,True)],
    'D180': [('rotor',(0,0,0),X,False),('arm',(0,31,4),X,True)],
    'D185': [('tube',(0,0,0),X,False)],
    'D186': [('left',(-62,0,19),Y,False),('middle',(-24,0,13),Y,False),
             ('right',(8,0,19),Y,False),('bottom pipe',(0,0,-40),Y,True)],
    'D188': [('upper triangle',(-6,0,18),Y,False),('cross member',(0,0,2),Y,True)],
    'D190': [('bellows',(0,21,6),X,False),('stay',(0,-4,0),X,True)],
    'D193': [('rail split',(10,0,0),Y,False),('ram',(-21,0,18),Y,True)],
    'D195': [('wheel air',(-59,0,16),Y,False),('girder',(57,0,0),Y,True)],
    'D197': [('between rails',(5,0,-14),Y,False),('keel',(5,0,-23),Y,True)],
    'D198': [('missing pipe',(16,0,0),Y,False),('bridge',(16,0,40),Y,True)],
    'D200': [('door',(0,0,0),Y,False),('upper corner',(18,0,19),Y,False),
             ('lower corner',(-20,0,-17),Y,False),('jamb',(-43,0,0),Y,True)],
    'D204': [('below spool',(4,0,-22),Y,False),('wheel',(4,0,11),Y,True)]
})


def camera(n):
    if n==188:
        return (.18,-1,.12)
    if n in [183,186,195]:
        return (-.46,-1,.22)
    if n in [151,153,154,156,164,175,179,180,187,190,192,203]:
        return (-1.6,-1,.54)
    if n in [152,155,163,166,178,189,199]:
        return (-.68,-1,.94)
    if n in [162,168,173,177,193,194,198,200,201,204]:
        return (-.47,-1,.42)
    if n==176:
        return (-.33,-1,.43)
    if n==181:
        return (-.72,-1,.48)
    if n==202:
        return (.65,-1,.46)
    return (-.72,-1,.53)


def export():
    inv = json.loads((study.TOPIC/'inventory.json').read_text('utf8'))['models']
    source = study.validate_sources(inv,1)
    (OUT/'DATA/SOLAR/ASTEROIDS_MOD/DEBRIS').mkdir(parents=True,exist_ok=True)
    salt = secrets.token_hex(6)
    rows = []
    for n in sorted(TITLES):
        try:
            row = native.release(n,salt,source,OUT,TESTS,SWITCH)
            row.update(length=length(n),family=(n-145)//6+1,camera=camera(n),
                       folder=str(OUT/'models'/row['name']))
            rows.append(row)
        except Exception as exc:
            print(n,type(exc),exc,flush=True)
            if '--stop' in sys.argv:
                raise
    assert len(rows)==60
    assert len(set(m['crc'] for row in rows for m in row['resources']))==120
    report = dict(salt=salt,switch=SWITCH,models=rows)
    (OUT/'release.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
    print('Verified',len(rows),'3DB / SUR pairs',salt)


def render():
    rows = json.loads((OUT/'release.json').read_text('utf8'))['models']
    modes = ['study','distance','reverse','clay','front','top','side','scale']
    selected = [k for k in sys.argv if k in modes] or modes
    jobs = [(row,selected) for row in rows]
    with ProcessPoolExecutor(max_workers=5) as pool:
        list(pool.map(views.render,jobs))
    for start in range(145,205,6):
        for mode in ('study','reverse','distance','clay'):
            if mode in selected:
                views.sheet(rows,start,mode,OUT)
    print('Rendered',len(jobs),selected)


if __name__=='__main__':
    if 'render' in sys.argv:
        render()
    else:
        export()
