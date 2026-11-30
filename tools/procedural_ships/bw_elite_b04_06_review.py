import json
from pathlib import Path
import bw_elite_b04_03_review as common

OUT=Path(__file__).resolve().parents[2]/'out/ship_design/bw_family/elite/prototypes/b04_06'
common.OUT=OUT
report=common.validate()
figures=''.join(f'<figure><img src="{f}" style="width:100%"><figcaption>{caption}</figcaption></figure>' for f,caption in common.VIEWS)
files=''.join(f'<p><a href="{f}">{(OUT/f).as_posix()}</a></p>' for f in ['bw_pir_elite_b04.blend','bw_pir_elite_b04_review_open.cmp','README.md','native_profile_comparison.svg'])
(OUT/'index.html').write_text('<!doctype html><meta charset="utf-8"><title>B04/06</title><style>body{background:#20262b;color:#ddd;font:16px system-ui;max-width:1300px;margin:auto;padding:24px}a{color:#a9d9ff}figure{margin:15px 0}p{overflow-wrap:anywhere}</style><h1>B04/06 — нижнее крыло B01 и стойка по исходному профилю</h1><p>Верхний корпус и верхние крылья сохранены. Статичный прототип; UV и HP предварительные. Рендер OptiX / RTX 5080.</p>'+files+figures,encoding='utf8')
print(json.dumps(dict(status=report['status'],triangles=report['triangles'])))
