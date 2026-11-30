import json
from pathlib import Path
import bw_elite_b04_03_review as common

OUT=Path(__file__).resolve().parents[2]/'out/ship_design/bw_family/elite/prototypes/b04_07'
common.OUT=OUT
report=common.validate()
motion=json.loads((OUT/'motion_study_validation.json').read_text(encoding='utf8'))
assert motion['reopened'] and not motion['free_fold_contacts']
assert common.sha(motion['blend_path'])==motion['blend_sha256']
files=''.join(f'<p><a href="{f}">{(OUT/f).as_posix()}</a></p>' for f in ['bw_pir_elite_b04.blend','bw_pir_elite_b04_review_open.cmp','bw_pir_elite_b04_motion_study.blend','README.md'])
views=[('form_rear_34.png','Симметричные нижние крылья'),('form_top.png','Верхний вид'),
       ('motion_flight.png','Полёт'),('motion_mid.png','Выдвижение и встречный поворот'),
       ('motion_folded.png','Предложенное сложенное положение'),('motion_folded_rear.png','Сложено — сзади'),
       ('form_front_34.png','Спереди'),('form_belly.png','Снизу'),('form_side.png','Сбоку')]
figures=''.join(f'<figure><a href="{f}"><img src="{f}" style="width:100%"></a><figcaption>{caption}</figcaption></figure>' for f,caption in views)
(OUT/'index.html').write_text('<!doctype html><meta charset="utf-8"><title>B04/07</title><style>body{background:#20262b;color:#ddd;font:16px system-ui;max-width:1300px;margin:auto;padding:24px}a{color:#a9d9ff}figure{margin:15px 0}p{overflow-wrap:anywhere}</style><h1>B04/07 — симметричные нижние крылья</h1><p>Заполнена задняя часть по отражению переднего контура. Остальное сохранено из 06.</p><h2>Предложение анимации</h2><p>Опоры выходят наружу, затем верхние крылья поворачиваются вниз на 55°, нижние с небольшой задержкой — вверх на 45°. В отдельном Blender нажмите Play: кадры 1–154, сложенное положение 70.</p><p>Это проверка идеи движения, не финальный игровой механизм. Посадочные соединения и зазор с реальными пушками ещё нужно проработать. После выхода из посадочных мест пересечений поверхностей в 61 проверенной позе не найдено.</p>'+files+figures,encoding='utf8')
print(json.dumps(dict(status=report['status'],triangles=report['triangles'],free_fold_contacts=0)))
